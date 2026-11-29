"""Evalúa variantes de recuperación contra el mismo set de preguntas.

Acierto (preguntas respondibles): algún pasaje del top-k viene de la fuente esperada
(si se indica) y contiene algún término esperado. Para las no respondibles, se mide
la abstención correcta. Uso: python -m otorag.evaluation.run
"""
import json
import time

from otorag.config import load_settings, path
from otorag.factory import build_agent

K = 5


def _norm(s: str) -> str:
    return s.lower()


def _hit(chunk, q) -> bool:
    if q["expect_source"] and q["expect_source"].lower() not in chunk.source.lower():
        return False
    return any(_norm(t) in _norm(chunk.text) for t in q["expect_terms"])


def evaluate(agent, questions: list[dict]) -> dict:
    cache: dict = {}
    inner = agent.reranker

    class Memo:   # el reranker es lo caro: no repetir la misma (consulta, candidatos)
        def rerank(self, query, hits, top_n):
            key = (query, tuple(h.chunk.id for h in hits), top_n)
            if key not in cache:
                cache[key] = inner.rerank(query, hits, top_n)
            return cache[key]

    agent.reranker = Memo()
    ans = [q for q in questions if q["answerable"]]
    una = [q for q in questions if not q["answerable"]]
    recall = mrr = 0.0
    t0 = time.time()
    for q in ans:
        hits = agent._search(q["question"])[:K]
        rank = next((i for i, h in enumerate(hits, 1) if _hit(h.chunk, q)), None)
        recall += rank is not None
        mrr += 1 / rank if rank else 0
    abst = sum(not agent.ask(q["question"])[0].grounded for q in una)
    e2e = false_abst = 0
    for q in ans:   # lo que ve el usuario: citas mostradas tras reformular y verificar
        a = agent.ask(q["question"])[0]
        false_abst += not a.grounded
        e2e += any(_hit(c, q) for c in a.citations)
    return {"recall@5": recall / len(ans), "mrr": mrr / len(ans), "e2e": e2e / len(ans),
            "abstencion_correcta": abst / len(una) if una else None,
            "abstencion_falsa": false_abst / len(ans),
            "seg_por_pregunta": (time.time() - t0) / len(questions)}


def main() -> None:
    questions = [json.loads(line) for line in open(path("eval"), encoding="utf-8") if line.strip()]
    variants = [("bm25", False), ("dense", False), ("hybrid", False), ("hybrid", True)]
    rows = []
    for mode, rerank in variants:
        r = evaluate(build_agent(mode, rerank), questions)
        rows.append((f"{mode}{'+rerank' if rerank else ''}", r))
    print("| variante | recall@5 | MRR | e2e | abst. correcta | abst. falsa | s/preg |")
    print("|---|---|---|---|---|---|---|")
    for name, r in rows:
        print(f"| {name} | {r['recall@5']:.2f} | {r['mrr']:.2f} | {r['e2e']:.2f} | {r['abstencion_correcta']:.2f} "
              f"| {r['abstencion_falsa']:.2f} | {r['seg_por_pregunta']:.2f} |")


if __name__ == "__main__":
    main()
