"""Embeddings multilingües locales (fastembed/ONNX, sin torch)."""
import numpy as np


class Embedder:
    def __init__(self, model: str):
        from fastembed import TextEmbedding
        self._m = TextEmbedding(model_name=model)

    def embed(self, texts: list[str]) -> np.ndarray:
        v = np.array(list(self._m.embed(texts, batch_size=32)), dtype=np.float32)
        return v / np.linalg.norm(v, axis=1, keepdims=True).clip(min=1e-9)
