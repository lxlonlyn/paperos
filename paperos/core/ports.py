from __future__ import annotations

from typing import Any, Mapping, Protocol, Sequence

from .events import WorkflowEvent


class LLMProvider(Protocol):
    async def generate(self, prompt: str, *, model: str | None = None, **kwargs: Any) -> str: ...


class EmbeddingProvider(Protocol):
    provider_id: str
    model: str
    dim: int

    async def embed_texts(self, texts: list[str], *, batch_size: int = 16) -> list[list[float]]: ...


class ProgressSink(Protocol):
    async def emit(self, event: WorkflowEvent) -> None: ...


class GraphStore(Protocol):
    async def connect(self) -> None: ...
    async def close(self) -> None: ...
    async def ensure_schema(self) -> None: ...

    async def upsert_node(
        self,
        *,
        node_id: str,
        labels: Sequence[str],
        properties: Mapping[str, Any],
    ) -> None: ...

    async def upsert_edge(
        self,
        *,
        src_id: str,
        dst_id: str,
        rel_type: str,
        properties: Mapping[str, Any],
    ) -> None: ...

    async def add_mention(
        self,
        *,
        node_id: str,
        paper_id: str | None,
        chunk_id: str | None,
        parser_run_id: str | None,
        mention_text: str,
        confidence: float,
        properties: Mapping[str, Any] | None = None,
    ) -> None: ...

    async def get_node(self, node_id: str) -> dict[str, Any] | None: ...

    async def neighbors(
        self,
        *,
        node_id: str,
        rel_types: Sequence[str] | None = None,
        direction: str = "both",
        depth: int = 1,
        limit: int = 50,
    ) -> list[dict[str, Any]]: ...

    async def search_nodes(
        self,
        *,
        query: str,
        labels: Sequence[str] | None = None,
        limit: int = 20,
    ) -> list[dict[str, Any]]: ...

    async def expand_from_chunks(
        self,
        *,
        chunk_ids: Sequence[str],
        depth: int = 1,
        limit: int = 50,
    ) -> list[dict[str, Any]]: ...

