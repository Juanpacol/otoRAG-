"""Reranker cross-encoder local (BGE, multilingüe)."""
from otorag.types import Hit


class CrossEncoderReranker:
    def __init__(self, model: str):
        from fastembed.rerank.cross_encoder import TextCrossEncoder
        self._m = TextCrossEncoder(model_name=model)

    def rerank(self, query: str, hits: list[Hit], top_n: int) -> list[Hit]:
        if not hits:
            return []
        scores = list(self._m.rerank(query, [h.chunk.text for h in hits]))
        ranked = sorted(zip(hits, scores), key=lambda x: -x[1])[:top_n]
        return [Hit(h.chunk, float(s)) for h, s in ranked]


class NoReranker:
    def rerank(self, query: str, hits: list[Hit], top_n: int) -> list[Hit]:
        return hits[:top_n]
