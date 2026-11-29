"""Recuperación híbrida: BM25 + densa fusionadas con RRF."""
from otorag.interfaces import VectorStore
from otorag.types import Hit


def rrf(rankings: list[list[Hit]], k_rrf: int = 60) -> list[Hit]:
    score: dict[str, float] = {}
    chunk = {}
    for ranking in rankings:
        for rank, h in enumerate(ranking, start=1):
            score[h.chunk.id] = score.get(h.chunk.id, 0.0) + 1.0 / (k_rrf + rank)
            chunk[h.chunk.id] = h.chunk
    return [Hit(chunk[i], s) for i, s in sorted(score.items(), key=lambda x: -x[1])]


class HybridRetriever:
    def __init__(self, store: VectorStore, rrf_k: int = 60, mode: str = "hybrid"):
        self.store, self.rrf_k, self.mode = store, rrf_k, mode  # hybrid | dense | bm25

    def stages(self, query: str, k: int) -> dict[str, list[Hit]]:
        """Resultado de cada etapa (para trazas) y el ranking final en 'final'."""
        if self.mode == "dense":
            d = self.store.search_dense(query, k)
            return {"dense": d, "final": d}
        if self.mode == "bm25":
            b = self.store.search_keyword(query, k)
            return {"bm25": b, "final": b}
        b, d = self.store.search_keyword(query, k), self.store.search_dense(query, k)
        fused = rrf([d, b], self.rrf_k)[:k]
        return {"bm25": b, "dense": d, "rrf": fused, "final": fused}

    def retrieve(self, query: str, k: int) -> list[Hit]:
        return self.stages(query, k)["final"]
