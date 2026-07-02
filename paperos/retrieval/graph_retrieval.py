from __future__ import annotations

from dataclasses import replace
from typing import Any

from ..core.ports import GraphStore
from ..rag.models import RetrievedChunk
from ..rag.retrieval import retrieved_chunk_from_record


class GraphRetriever:
    def __init__(self, *, graph_store: GraphStore, repository: Any):
        self.graph_store = graph_store
        self.repository = repository

    async def expand_chunks(
        self,
        chunks: list[RetrievedChunk],
        *,
        depth: int = 1,
        limit: int = 50,
    ) -> list[RetrievedChunk]:
        graph_items = await self.graph_store.expand_from_chunks(
            chunk_ids=[chunk.chunk_id for chunk in chunks],
            depth=depth,
            limit=limit,
        )
        chunk_ids: list[str] = []
        for item in graph_items:
            node = item.get("node", {})
            chunk_id = node.get("chunk_id")
            if chunk_id and chunk_id not in chunk_ids:
                chunk_ids.append(str(chunk_id))
        if not chunk_ids:
            return chunks
        records = await self.repository.get_chunks_by_ids(chunk_ids)
        existing = {chunk.chunk_id for chunk in chunks}
        expanded = list(chunks)
        for record in records:
            if record.chunk_id in existing:
                continue
            chunk = retrieved_chunk_from_record(record)
            metadata = dict(chunk.metadata)
            metadata["retrieval_sources"] = sorted(set(metadata.get("retrieval_sources", [])) | {"graph"})
            expanded.append(replace(chunk, metadata=metadata))
        return expanded

