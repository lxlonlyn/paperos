from __future__ import annotations

import re
from dataclasses import replace
from typing import Protocol

from ..core.ports import EmbeddingProvider
from ..storage.interfaces import LocalVectorIndex
from ..storage.models import ChunkRecord
from .models import RetrievalFilters, RetrievedChunk, retrieved_chunk_from_record


class VectorRepository(Protocol):
    async def get_chunks_by_ids(self, ids: list[str]) -> list[ChunkRecord]: ...


class VectorRetriever:
    def __init__(
        self,
        *,
        repository: VectorRepository,
        vector_index: LocalVectorIndex,
        embedding_provider: EmbeddingProvider,
    ):
        self.repository = repository
        self.vector_index = vector_index
        self.embedding_provider = embedding_provider

    async def retrieve(self, query: str, *, filters: RetrievalFilters | None = None) -> list[RetrievedChunk]:
        filters = filters or RetrievalFilters()
        vectors = await self.embedding_provider.embed_texts([query], batch_size=1)
        if not vectors:
            return []
        profile = _vector_profile(self.embedding_provider.provider_id, self.embedding_provider.dim)
        hits = await self.vector_index.search(
            vectors[0],
            limit=filters.vector_limit or filters.limit,
            profile=profile,
        )
        if not hits:
            return []
        hit_by_id = {hit.chunk_id: hit for hit in hits}
        records = await self.repository.get_chunks_by_ids([hit.chunk_id for hit in hits])
        chunks: list[RetrievedChunk] = []
        for rank, record in enumerate(records, start=1):
            hit = hit_by_id.get(record.chunk_id)
            if hit is None:
                continue
            if filters.paper_id and record.paper_id != filters.paper_id:
                continue
            chunks.append(
                retrieved_chunk_from_record(
                    replace(record, score=hit.score, rank=rank),
                    source="vector",
                )
            )
        return chunks


def _vector_profile(provider_id: str, dim: int) -> str:
    raw = f"{provider_id or 'embedding'}:dim{dim}"
    return re.sub(r"[^A-Za-z0-9_.:-]+", "_", raw).strip("_")

