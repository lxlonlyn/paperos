from __future__ import annotations

from dataclasses import replace

from .fts import FTSRetriever
from .models import RetrievalFilters, RetrievedChunk
from .vector import VectorRetriever


class HybridRetriever:
    def __init__(self, *, fts: FTSRetriever, vector: VectorRetriever):
        self.fts = fts
        self.vector = vector

    async def retrieve(self, query: str, *, filters: RetrievalFilters | None = None) -> list[RetrievedChunk]:
        filters = filters or RetrievalFilters()
        fts_chunks = await self.fts.retrieve(
            query,
            filters=replace(filters, limit=filters.fts_limit or filters.limit),
        )
        vector_chunks = await self.vector.retrieve(
            query,
            filters=replace(filters, limit=filters.vector_limit or filters.limit),
        )
        return fuse_retrieved_chunks(fts_chunks, vector_chunks, limit=filters.limit)


def fuse_retrieved_chunks(
    fts_chunks: list[RetrievedChunk],
    vector_chunks: list[RetrievedChunk],
    *,
    limit: int,
    rrf_k: int = 60,
) -> list[RetrievedChunk]:
    by_id: dict[str, RetrievedChunk] = {}
    scores: dict[str, float] = {}
    sources: dict[str, set[str]] = {}
    for rank, chunk in enumerate(fts_chunks, start=1):
        by_id.setdefault(chunk.chunk_id, chunk)
        scores[chunk.chunk_id] = scores.get(chunk.chunk_id, 0.0) + 1.0 / (rrf_k + rank)
        sources.setdefault(chunk.chunk_id, set()).add("fts")
    for rank, chunk in enumerate(vector_chunks, start=1):
        by_id.setdefault(chunk.chunk_id, chunk)
        scores[chunk.chunk_id] = scores.get(chunk.chunk_id, 0.0) + 1.0 / (rrf_k + rank)
        sources.setdefault(chunk.chunk_id, set()).add("vector")
    out: list[RetrievedChunk] = []
    for rank, chunk_id in enumerate(sorted(scores, key=scores.get, reverse=True)[: max(1, int(limit))], start=1):
        chunk = by_id[chunk_id]
        metadata = dict(chunk.metadata or {})
        metadata["retrieval_sources"] = sorted(sources.get(chunk_id, set()))
        out.append(replace(chunk, score=scores[chunk_id], rank=rank, metadata=metadata))
    return out

