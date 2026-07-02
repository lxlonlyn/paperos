from __future__ import annotations

from typing import Any

from ..retrieval.models import RetrievalFilters
from ..retrieval.service import RetrievalService
from ..retrieval.graph_retrieval import GraphRetriever
from .base import WorkflowContext


async def retrieve_evidence_workflow(ctx: WorkflowContext, params: dict[str, Any]) -> dict[str, Any]:
    if ctx.storage is None:
        return {"query": params.get("query", ""), "items": [], "warning": "storage disabled"}

    query = str(params.get("query", "") or "")
    limit = int(params.get("limit", 8) or 8)
    filters = RetrievalFilters(paper_id=params.get("paper_id"), limit=limit)
    use_graph = bool(params.get("use_graph", True))

    async with ctx.stage("fts_retrieve", "FTS retrieve", input={"query": query, "limit": limit}):
        embedding_provider = None
        if bool(params.get("use_vector", True)):
            try:
                embedding_provider = ctx.providers.embedding()
            except KeyError:
                embedding_provider = None
        retrieval = RetrievalService(
            repository=ctx.storage.repository,
            vector_index=ctx.storage.vector_index,
            embedding_provider=embedding_provider,
        )
        chunks = await retrieval.retrieve_local(query, filters=filters)
        await ctx.progress(f"retrieved {len(chunks)} seed chunks", current=len(chunks), total=limit)

    if use_graph:
        async with ctx.stage("graph_expand", "Graph expand", input={"seed_chunks": len(chunks)}):
            graph = GraphRetriever(graph_store=ctx.storage.graph_store, repository=ctx.storage.repository) if hasattr(ctx.storage, "graph_store") else None
            if graph is not None:
                chunks = await graph.expand_chunks(chunks, depth=1, limit=limit * 2)
            await ctx.progress(f"graph expanded to {len(chunks)} chunks", current=len(chunks))

    async with ctx.stage("build_evidence_pack", "Build evidence pack"):
        pack = await retrieval.build_evidence_pack(query, chunks[:limit], filters=filters)
        await ctx.progress(f"built evidence pack with {len(pack.items)} items", current=len(pack.items), total=limit)

    return {
        "query": pack.query,
        "items": [
            {
                "chunk_id": item.chunk.chunk_id,
                "paper_id": item.chunk.paper_id,
                "title": item.chunk.title,
                "text": item.chunk.text,
                "score": item.chunk.score,
                "citation": item.citation,
                "neighbors": [neighbor.chunk_id for neighbor in item.neighbors],
            }
            for item in pack.items
        ],
    }
