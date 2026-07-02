from __future__ import annotations

from typing import Protocol

from ..storage.models import ChunkRecord
from .models import RetrievalFilters, RetrievedChunk, retrieved_chunk_from_record


class ChunkSearchRepository(Protocol):
    async def search_chunks_fts(
        self,
        query: str,
        *,
        paper_id: str | None = None,
        limit: int = 20,
    ) -> list[ChunkRecord]: ...


class FTSRetriever:
    def __init__(self, repository: ChunkSearchRepository):
        self.repository = repository

    async def retrieve(self, query: str, *, filters: RetrievalFilters | None = None) -> list[RetrievedChunk]:
        filters = filters or RetrievalFilters()
        records = await self.repository.search_chunks_fts(
            query,
            paper_id=filters.paper_id,
            limit=filters.limit,
        )
        return [retrieved_chunk_from_record(record, source="fts") for record in records]

