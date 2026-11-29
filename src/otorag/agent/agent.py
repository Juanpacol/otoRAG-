"""Agente basado en reglas: recupera, verifica suficiencia de evidencia y reformula."""
from dataclasses import dataclass, field

from otorag.agent.glossary import expand
from otorag.interfaces import Generator, Reranker, Retriever
from otorag.retrieval.hybrid import rrf
from otorag.retrieval.rerank import NoReranker
from otorag.types import Answer, Hit


def _brief(hits: list[Hit], n: int = 5) -> list[dict]:
    return [{"id": h.chunk.id, "source": h.chunk.source, "page": h.chunk.page,
             "score": round(h.score, 4)} for h in hits[:n]]


@dataclass
class Trace:
    steps: list[dict] = field(default_factory=list)

    def add(self, **kw) -> None:
        self.steps.append(kw)


class Agent:
    def __init__(self, retriever: Retriever, reranker: Reranker, generator: Generator, *,
                 k: int = 30, top_n: int = 5, min_score: float = 0.0, max_attempts: int = 2):
        self.retriever, self.reranker, self.generator = retriever, reranker, generator
        self.k, self.top_n, self.min_score, self.max_attempts = k, top_n, min_score, max_attempts

    def _candidates(self, query: str, stages: dict | None = None) -> list[Hit]:
        """Candidatos de la consulta original y, si difiere, de su versión expandida es/en."""
        st = self.retriever.stages(query, self.k) if hasattr(self.retriever, "stages") else None
        cands = st["final"] if st else self.retriever.retrieve(query, self.k)
        expanded = expand(query)
        if expanded != query:
            cands = rrf([cands, self.retriever.retrieve(expanded, self.k)])[: self.k]
        if stages is not None and st:
            stages.update({n: _brief(h) for n, h in st.items() if n != "final"})
            if expanded != query:
                stages["rrf"] = _brief(cands)
        return cands

    def _rank(self, query: str, cands: list[Hit], stages: dict | None = None) -> list[Hit]:
        hits = self.reranker.rerank(query, cands, self.top_n)
        if stages is not None and not isinstance(self.reranker, NoReranker):
            stages["rerank"] = _brief(hits)
        return hits

    def _search(self, query: str, stages: dict | None = None) -> list[Hit]:
        return self._rank(query, self._candidates(query, stages), stages)

    def ask(self, query: str) -> tuple[Answer, Trace]:
        trace = Trace()
        stages: dict = {}
        cands = self._candidates(query, stages)
        # Intento 1: reordena con la pregunta original. Intento 2: con la versión expandida.
        queries = [query] + ([expand(query)] if expand(query) != query else [])
        for attempt, q in enumerate(queries[: self.max_attempts], start=1):
            st = dict(stages)
            hits = self._rank(q, cands, st)
            best = hits[0].score if hits else None
            ok = best is not None and best >= self.min_score
            trace.add(attempt=attempt, query=q, best_score=best, sufficient=ok,
                      min_score=self.min_score, stages=st)
            if ok:
                return self.generator.generate(
                    query, [h for h in hits if h.score >= self.min_score]), trace
        return self.generator.generate(query, []), trace
