from __future__ import annotations

from dataclasses import replace

from ..core.ports import EmbeddingProvider
from ..storage.interfaces import LocalVectorIndex
from .evidence import EvidenceBuilder
from .fts import FTSRetriever
from .hybrid import HybridRetriever
from .models import EvidencePack, RetrievalFilters, RetrievedChunk
from .vector import VectorRetriever


class RetrievalService:
    def __init__(
        self,
        *,
        repository,
        vector_index: LocalVectorIndex | None = None,
        embedding_provider: EmbeddingProvider | None = None,
    ):
        self.repository = repository
        self.fts = FTSRetriever(repository)
        self.vector = (
            VectorRetriever(
                repository=repository,
                vector_index=vector_index,
                embedding_provider=embedding_provider,
            )
            if vector_index is not None and embedding_provider is not None
            else None
        )
        self.hybrid = HybridRetriever(fts=self.fts, vector=self.vector) if self.vector else None
        self.evidence_builder = EvidenceBuilder(repository)

    async def retrieve_local(
        self,
        query: str,
        filters: RetrievalFilters | None = None,
    ) -> list[RetrievedChunk]:
        if self.hybrid is None:
            return await self.fts.retrieve(query, filters=filters)
        try:
            return await self.hybrid.retrieve(query, filters=filters)
        except Exception as exc:
            chunks = await self.fts.retrieve(query, filters=filters)
            return [_with_fallback_metadata(chunk, str(exc)) for chunk in chunks]

    async def build_evidence_pack(
        self,
        query: str,
        chunks: list[RetrievedChunk],
        filters: RetrievalFilters | None = None,
    ) -> EvidencePack:
        return await self.evidence_builder.build(query, chunks, filters=filters)

    async def retrieve_evidence(
        self,
        query: str,
        filters: RetrievalFilters | None = None,
    ) -> EvidencePack:
        chunks = await self.retrieve_local(query, filters=filters)
        return await self.build_evidence_pack(query, chunks, filters=filters)


def _with_fallback_metadata(chunk: RetrievedChunk, reason: str) -> RetrievedChunk:
    metadata = dict(chunk.metadata or {})
    metadata["vector_fallback"] = True
    metadata["vector_fallback_reason"] = reason
    return replace(chunk, metadata=metadata)

