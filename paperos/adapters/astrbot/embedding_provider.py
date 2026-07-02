from __future__ import annotations

from typing import Any


class AstrBotEmbeddingProvider:
    def __init__(self, provider: Any, *, provider_id: str, model: str = "", dim: int = 0):
        self.provider = provider
        self.provider_id = provider_id
        self.model = model
        self.dim = dim

    async def embed_texts(self, texts: list[str], *, batch_size: int = 16) -> list[list[float]]:
        if hasattr(self.provider, "get_embeddings"):
            return await self.provider.get_embeddings(texts)
        if hasattr(self.provider, "embed_texts"):
            return await self.provider.embed_texts(texts, batch_size=batch_size)
        raise RuntimeError("AstrBot embedding provider does not expose embeddings")

