from __future__ import annotations

import os

import httpx


class OpenAICompatibleEmbeddingProvider:
    def __init__(
        self,
        *,
        provider_id: str,
        base_url: str,
        api_key: str = "",
        api_key_env: str = "",
        model: str,
        dim: int,
        timeout_seconds: float = 60.0,
    ):
        self.provider_id = provider_id
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key or (os.environ.get(api_key_env, "") if api_key_env else "")
        self.model = model
        self.dim = int(dim)
        self.timeout_seconds = timeout_seconds

    async def embed_texts(self, texts: list[str], *, batch_size: int = 16) -> list[list[float]]:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        vectors: list[list[float]] = []
        async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
            for start in range(0, len(texts), max(1, int(batch_size))):
                batch = texts[start : start + max(1, int(batch_size))]
                resp = await client.post(
                    f"{self.base_url}/embeddings",
                    headers=headers,
                    json={"model": self.model, "input": batch},
                )
                resp.raise_for_status()
                data = resp.json()
                rows = sorted(data.get("data", []), key=lambda item: int(item.get("index", 0)))
                vectors.extend([[float(value) for value in row["embedding"]] for row in rows])
        return vectors

