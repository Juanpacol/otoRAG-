"""Índice local: matriz de vectores (numpy) + BM25. Implementa VectorStore."""
import json
import re
import unicodedata
from dataclasses import asdict
from pathlib import Path

import numpy as np
from rank_bm25 import BM25Okapi

from otorag.types import Chunk, Hit


def tokenize(text: str) -> list[str]:
    t = unicodedata.normalize("NFKD", text.lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    return re.findall(r"[a-z0-9]+", t)


class LocalStore:
    def __init__(self, embedder=None):
        self.embedder = embedder
        self.chunks: list[Chunk] = []
        self.vectors = np.zeros((0, 1), dtype=np.float32)
        self._bm25: BM25Okapi | None = None

    def _context(self, c: Chunk) -> str:
        # Contexto por chunk sin LLM: el nombre del documento antecede al texto indexado.
        sec = c.metadata.get("section")
        return f"{c.source}. {sec}. {c.text}" if sec else f"{c.source}. {c.text}"

    def upsert(self, chunks: list[Chunk]) -> None:
        by_id = {c.id: c for c in self.chunks}
        by_id.update({c.id: c for c in chunks})   # idempotente por id
        self.chunks = list(by_id.values())
        self.vectors = self.embedder.embed([self._context(c) for c in self.chunks])
        self._build_bm25()

    def _build_bm25(self) -> None:
        self._bm25 = BM25Okapi([tokenize(self._context(c)) for c in self.chunks])

    def search_dense(self, query: str, k: int) -> list[Hit]:
        q = self.embedder.embed([query])[0]
        scores = self.vectors @ q
        return [Hit(self.chunks[i], float(scores[i])) for i in np.argsort(-scores)[:k]]

    def search_keyword(self, query: str, k: int) -> list[Hit]:
        scores = self._bm25.get_scores(tokenize(query))
        return [Hit(self.chunks[i], float(scores[i])) for i in np.argsort(-scores)[:k]
                if scores[i] > 0]

    def save(self, directory: Path) -> None:
        directory.mkdir(parents=True, exist_ok=True)
        np.save(directory / "vectors.npy", self.vectors)
        with open(directory / "chunks.jsonl", "w", encoding="utf-8") as f:
            for c in self.chunks:
                f.write(json.dumps(asdict(c), ensure_ascii=False) + "\n")

    @classmethod
    def load(cls, directory: Path, embedder=None) -> "LocalStore":
        s = cls(embedder)
        with open(directory / "chunks.jsonl", encoding="utf-8") as f:
            s.chunks = [Chunk(**json.loads(line)) for line in f]
        s.vectors = np.load(directory / "vectors.npy")
        s._build_bm25()
        return s
