from __future__ import annotations

from typing import Any


class AstrBotLLMProvider:
    def __init__(self, context: Any, *, provider_id: str = ""):
        self.context = context
        self.provider_id = provider_id

    async def generate(self, prompt: str, *, model: str | None = None, **kwargs: Any) -> str:
        resp = await self.context.llm_generate(
            chat_provider_id=model or self.provider_id,
            prompt=prompt,
            **kwargs,
        )
        return str(getattr(resp, "completion_text", resp))

