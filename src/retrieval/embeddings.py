from __future__ import annotations
import os
from typing import List
import numpy as np


class EmbeddingBackend:
    def __init__(self, backend_name: str = "auto", openai_model: str = "text-embedding-3-small", local_model: str = "all-MiniLM-L6-v2"):
        self.backend_name = backend_name
        self.openai_model = openai_model
        self.local_model = local_model
        self.backend = None
        self.kind = "tfidf_fallback"
        self._init_backend()

    def _init_backend(self):
        if self.backend_name in ("auto", "openai") and os.getenv("OPENAI_API_KEY"):
            try:
                from openai import OpenAI
                self.backend = OpenAI()
                self.kind = "openai"
                return
            except Exception:
                pass
        if self.backend_name in ("auto", "local"):
            try:
                from sentence_transformers import SentenceTransformer
                self.backend = SentenceTransformer(self.local_model)
                self.kind = "sentence_transformers"
                return
            except Exception:
                pass

    def encode(self, texts: List[str]) -> np.ndarray | None:
        if self.kind == "openai":
            resp = self.backend.embeddings.create(model=self.openai_model, input=texts)
            return np.array([d.embedding for d in resp.data], dtype=float)
        if self.kind == "sentence_transformers":
            arr = self.backend.encode(texts, normalize_embeddings=True)
            return np.array(arr, dtype=float)
        return None
