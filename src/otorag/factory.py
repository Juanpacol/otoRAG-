"""Ensambla el sistema a partir de settings.yaml."""
from functools import lru_cache

from otorag.agent.agent import Agent
from otorag.config import load_settings, path
from otorag.generation.extractive import ExtractiveGenerator
from otorag.generation.llm import MetaGenerator
from otorag.retrieval.embeddings import Embedder
from otorag.retrieval.hybrid import HybridRetriever
from otorag.retrieval.rerank import CrossEncoderReranker, NoReranker
from otorag.retrieval.store import LocalStore


@lru_cache
def _store() -> LocalStore:
    cfg = load_settings()
    return LocalStore.load(path("index") / cfg["index_version"],
                           Embedder(cfg["embeddings"]["model"]))


@lru_cache
def _reranker():
    model = load_settings()["reranker"]["model"]
    return NoReranker() if model == "none" else CrossEncoderReranker(model)


def build_generator():
    cfg = load_settings()
    base = ExtractiveGenerator(cfg["generation"]["max_passages"])
    return MetaGenerator(base, **cfg["generation"]["llm"]) if cfg["generator"] == "meta" else base


def build_agent(mode: str = "hybrid", rerank: bool = True) -> Agent:
    cfg = load_settings()
    return Agent(HybridRetriever(_store(), cfg["retrieval"]["rrf_k"], mode),
                 _reranker() if rerank else NoReranker(),
                 build_generator(),
                 k=cfg["retrieval"]["k"], top_n=cfg["retrieval"]["rerank_top_n"],
                 min_score=cfg["generation"]["min_rerank_score"] if rerank else float("-inf"))
