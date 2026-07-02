from __future__ import annotations

from dataclasses import dataclass, field

from ..core.ports import EmbeddingProvider, LLMProvider


@dataclass
class ProviderRegistry:
    llm_providers: dict[str, LLMProvider] = field(default_factory=dict)
    embedding_providers: dict[str, EmbeddingProvider] = field(default_factory=dict)
    default_llm: str = ""
    default_embedding: str = ""

    def register_llm(self, provider_id: str, provider: LLMProvider, *, default: bool = False) -> None:
        self.llm_providers[provider_id] = provider
        if default or not self.default_llm:
            self.default_llm = provider_id

    def register_embedding(
        self,
        provider_id: str,
        provider: EmbeddingProvider,
        *,
        default: bool = False,
    ) -> None:
        self.embedding_providers[provider_id] = provider
        if default or not self.default_embedding:
            self.default_embedding = provider_id

    def llm(self, provider_id: str | None = None) -> LLMProvider:
        key = provider_id or self.default_llm
        if not key or key not in self.llm_providers:
            raise KeyError(f"LLM provider not registered: {key or '<default>'}")
        return self.llm_providers[key]

    def embedding(self, provider_id: str | None = None) -> EmbeddingProvider:
        key = provider_id or self.default_embedding
        if not key or key not in self.embedding_providers:
            raise KeyError(f"Embedding provider not registered: {key or '<default>'}")
        return self.embedding_providers[key]

