from __future__ import annotations

import os
from typing import Any

import httpx


class OpenAICompatibleLLMProvider:
    def __init__(
        self,
        *,
        provider_id: str,
        base_url: str,
        api_key: str = "",
        api_key_env: str = "",
        model: str,
        timeout_seconds: float = 60.0,
    ):
        self.provider_id = provider_id
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key or (os.environ.get(api_key_env, "") if api_key_env else "")
        self.model = model
        self.timeout_seconds = timeout_seconds

    async def generate(self, prompt: str, *, model: str | None = None, **kwargs: Any) -> str:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        payload = {
            "model": model or self.model,
            "messages": [{"role": "user", "content": prompt}],
            **kwargs,
        }
        async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
            resp = await client.post(
                f"{self.base_url}/chat/completions",
                headers=headers,
                json=payload,
            )
        resp.raise_for_status()
        data = resp.json()
        return str(data["choices"][0]["message"]["content"])

