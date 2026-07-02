from __future__ import annotations

from typing import Any

from .base import WorkflowContext


async def index_chunks_workflow(ctx: WorkflowContext, params: dict[str, Any]) -> dict[str, Any]:
    if ctx.storage is None:
        return {"status": "skipped", "reason": "storage disabled"}

    paper_id = params.get("paper_id")
    parser_run_id = params.get("parser_run_id")
    targets = set(params.get("index_targets") or ["graph"])
    if not paper_id and not parser_run_id:
        raise ValueError("index_chunks requires paper_id or parser_run_id")

    async with ctx.stage(
        "load_chunks",
        "Load chunks",
        input={"paper_id": paper_id, "parser_run_id": parser_run_id},
    ):
        if parser_run_id:
            chunks = await ctx.storage.repository.get_chunks_for_parser_run(str(parser_run_id))
        else:
            chunks = await ctx.storage.repository.get_chunks_for_paper(str(paper_id))
        if not paper_id and chunks:
            paper_id = chunks[0].paper_id
        await ctx.progress(f"loaded {len(chunks)} chunks", current=len(chunks))

    graph_nodes = 0
    graph_edges = 0
    if "graph" in targets and paper_id:
        async with ctx.stage("upsert_graph_index", "Upsert graph index"):
            metadata = await ctx.storage.repository.get_paper_citation_metadata(str(paper_id))
            paper_node_id = f"paper:{paper_id}"
            title = metadata.get("title") or str(paper_id)
            await ctx.storage.graph_store.upsert_node(
                node_id=paper_node_id,
                labels=["Paper"],
                properties={
                    "paper_id": str(paper_id),
                    "canonical_name": str(title).lower(),
                    "display_name": title,
                    "title": title,
                    "year": metadata.get("year"),
                    "venue": metadata.get("venue"),
                    "source": "sqlite",
                },
            )
            graph_nodes += 1
            for chunk in chunks:
                chunk_node_id = f"chunk:{chunk.chunk_id}"
                await ctx.storage.graph_store.upsert_node(
                    node_id=chunk_node_id,
                    labels=["Chunk"],
                    properties={
                        "chunk_id": chunk.chunk_id,
                        "paper_id": chunk.paper_id,
                        "parser_run_id": chunk.parser_run_id,
                        "canonical_name": chunk.chunk_id,
                        "display_name": f"{title} chunk {chunk.chunk_index}",
                        "section": chunk.section_title,
                        "chunk_type": chunk.chunk_type,
                        "text_preview": chunk.text[:500],
                        "token_count": chunk.token_count,
                        "source": "sqlite",
                    },
                )
                await ctx.storage.graph_store.upsert_edge(
                    src_id=paper_node_id,
                    dst_id=chunk_node_id,
                    rel_type="HAS_CHUNK",
                    properties={
                        "evidence_chunk_ids": [chunk.chunk_id],
                        "evidence_paper_ids": [chunk.paper_id],
                        "evidence_parser_run_ids": [chunk.parser_run_id] if chunk.parser_run_id else [],
                        "confidence": 1.0,
                        "source": "sqlite_chunks",
                    },
                )
                graph_nodes += 1
                graph_edges += 1
            await ctx.storage.repository.update_index_status(
                paper_id=str(paper_id),
                index_name="graph",
                status="succeeded",
                profile="neo4j" if ctx.cfg.indexes.graph.backend == "neo4j" else "memory",
                message=f"graph nodes={graph_nodes} edges={graph_edges}",
            )
            await ctx.progress(
                f"wrote graph nodes={graph_nodes} edges={graph_edges}",
                current=graph_nodes,
                payload={"graph_nodes": graph_nodes, "graph_edges": graph_edges},
            )

    return {
        "paper_id": paper_id,
        "parser_run_id": parser_run_id,
        "chunk_count": len(chunks),
        "graph_nodes": graph_nodes,
        "graph_edges": graph_edges,
    }

