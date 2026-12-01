"""Evalúa el generador LLM contra el set de preguntas.

Métricas (solo preguntas respondibles que el sistema responde):
- citas válidas: la síntesis cita al menos un [n] y todos los [n] existen entre los pasajes.
- fidelidad: un LLM juez dice si cada afirmación de la síntesis está respaldada por los pasajes
  (APOYADA=1, PARCIAL=0.5, NO_APOYADA=0). Limitación: el juez es el mismo modelo que genera.
- degradó: la API falló y se devolvió la respuesta extractiva (sin síntesis).
Además: abstención correcta en las no respondibles y latencia. La abstención la decide el reranker,
no el LLM. Uso: OTORAG_GENERATOR=meta python -m otorag.evaluation.llm_eval
"""
import json
import re
import statistics
import time
from concurrent.futures import ThreadPoolExecutor

from otorag.config import load_settings, path
from otorag.factory import build_agent
from otorag.generation.llm import chat

JUDGE = ("Eres un evaluador estricto. Se te da una RESPUESTA y los PASAJES en los que debe basarse. "
         "Responde con una sola palabra: APOYADA si todas las afirmaciones de la respuesta están "
         "respaldadas por los pasajes; PARCIAL si algunas no lo están; NO_APOYADA si la mayoría no.")


def judge(summary: str, passages: list[dict], llm: dict) -> float:
    ctx = "\n\n".join(f"[{i}] {p['text']}" for i, p in enumerate(passages, 1))
    out = chat(f"PASAJES:\n{ctx}\n\nRESPUESTA:\n{summary}", JUDGE, **llm).upper()
    return 0.0 if "NO_APOYADA" in out else 0.5 if "PARCIAL" in out else 1.0 if "APOYADA" in out else 0.0


def main() -> None:
    llm = load_settings()["generation"]["llm"]
    questions = [json.loads(line) for line in open(path("eval"), encoding="utf-8") if line.strip()]
    agent = build_agent("hybrid", True)
    rows = []
    for q in questions:
        t = time.time()
        a = agent.ask(q["question"])[0]
        rows.append({"id": q["id"], "answerable": q["answerable"], "question": q["question"],
                     "grounded": a.grounded, "summary": a.summary, "passages": a.passages,
                     "seconds": round(time.time() - t, 1)})
        print(rows[-1]["id"], rows[-1]["grounded"], bool(a.summary), rows[-1]["seconds"], flush=True)

    answered = [r for r in rows if r["answerable"] and r["grounded"]]
    with_sum = [r for r in answered if r["summary"]]

    def valid(r) -> bool:
        ns = {int(n) for n in re.findall(r"\[(\d+)\]", r["summary"])}
        return bool(ns) and all(1 <= n <= len(r["passages"]) for n in ns)

    with ThreadPoolExecutor(4) as ex:
        scores = list(ex.map(lambda r: judge(r["summary"], r["passages"], llm), with_sum))
    for r, s in zip(with_sum, scores):
        r["faithfulness"] = s

    una = [r for r in rows if not r["answerable"]]
    res = {"preguntas_respondibles": sum(r["answerable"] for r in rows),
           "respondidas": len(answered), "con_sintesis_llm": len(with_sum),
           "degradó_a_extractivo": len(answered) - len(with_sum),
           "citas_validas": sum(map(valid, with_sum)) / len(with_sum) if with_sum else None,
           "fidelidad": statistics.mean(scores) if scores else None,
           "apoyada_total": sum(s == 1.0 for s in scores) / len(scores) if scores else None,
           "abstencion_correcta": sum(not r["grounded"] for r in una) / len(una) if una else None,
           "seg_mediana": statistics.median(r["seconds"] for r in rows),
           "seg_p90": sorted(r["seconds"] for r in rows)[int(len(rows) * 0.9)]}
    out = path("eval").with_name("llm_results.json")
    out.write_text(json.dumps({"resumen": res, "preguntas": rows}, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
