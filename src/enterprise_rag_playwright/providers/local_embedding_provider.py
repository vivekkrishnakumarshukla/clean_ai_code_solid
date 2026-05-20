from __future__ import annotations

import hashlib
import math
import re
from typing import Iterable, List

from enterprise_rag_playwright.config import Settings
from enterprise_rag_playwright.providers.base import LLMProvider

_TOKEN = re.compile(r"[A-Za-z0-9_]+")


class LocalHashEmbeddingProvider(LLMProvider):
    """Deterministic local embedding fallback.

    This is intentionally simple and dependency-free. It lets teams use Claude/Codex/Copilot CLI
    for chat/repair while still indexing private code without a hosted embedding API. For best
    semantic retrieval on enterprise projects, prefer OpenAI/Azure/Cohere embeddings.
    """

    def __init__(self, settings: Settings):
        self.dimensions = max(64, int(getattr(settings, "local_embedding_dimensions", 1024)))

    def complete_text(self, system_prompt: str, user_prompt: str, temperature: float = 0.0) -> str:
        raise NotImplementedError("LocalHashEmbeddingProvider only supports embeddings")

    def complete_json(self, system_prompt: str, user_prompt: str, temperature: float = 0.0):
        raise NotImplementedError("LocalHashEmbeddingProvider only supports embeddings")

    def _embed_one(self, text: str) -> List[float]:
        vector = [0.0] * self.dimensions
        tokens = [t.lower() for t in _TOKEN.findall(text or "")]
        if not tokens:
            return vector
        for token in tokens:
            digest = hashlib.sha1(token.encode("utf-8")).digest()
            idx = int.from_bytes(digest[:4], "big") % self.dimensions
            sign = 1.0 if digest[4] % 2 == 0 else -1.0
            vector[idx] += sign
        norm = math.sqrt(sum(v * v for v in vector)) or 1.0
        return [v / norm for v in vector]

    def embed_texts(self, texts: Iterable[str]) -> List[List[float]]:
        return [self._embed_one(text or "") for text in texts]

    def embed_query(self, query: str) -> List[float]:
        return self._embed_one(query or "")
