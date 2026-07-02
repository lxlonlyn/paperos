from __future__ import annotations

from typing import Any

from ..acquisition.models import SearchContext
from .base import WorkflowContext
from .index_chunks import index_chunks_workflow
from .process_document import process_document_workflow
from .search_storage import SearchStorageImportWorkflow
from .serde import (
    import_summary_to_dict,
    search_result_from_dict,
    search_result_to_dict,
)


async def discover_papers_workflow(ctx: WorkflowContext, params: dict[str, Any]) -> dict[str, Any]:
    result = await _discover_papers(ctx, params)
    return search_result_to_dict(result)


async def import_search_result_workflow(ctx: WorkflowContext, params: dict[str, Any]) -> dict[str, Any]:
    result_data = params.get("search_result")
    if not isinstance(result_data, dict):
        raise ValueError("import_search_result requires input.search_result")
    search_result = search_result_from_dict(result_data)
    summary = await _import_search_result(ctx, params, search_result=search_result)
    return import_summary_to_dict(summary)


async def discover_and_import_workflow(ctx: WorkflowContext, params: dict[str, Any]) -> dict[str, Any]:
    query = str(params.get("query", "") or "").strip()
    if not query:
        raise ValueError("discover_and_import requires a non-empty query")

    search_result = await _discover_papers(ctx, params)
    summary = await _import_search_result(ctx, params, search_result=search_result)
    summary_data = import_summary_to_dict(summary)

    process_results: list[dict[str, Any]] = []
    if bool(params.get("process_document", False)):
        for item in summary.results:
            if not item.paper_id or not item.object_id or not item.object_path:
                continue
            processed = await process_document_workflow(
                ctx,
                {
                    "paper_id": item.paper_id,
                    "object_id": item.object_id,
                    "object_path": item.object_path,
                    "parse_job_id": item.job_id,
                },
            )
            process_results.append(processed)

    index_targets = list(params.get("index_targets") or [])
    if bool(params.get("index_chunks", True)) and not index_targets:
        index_targets = ["fts", "vector", "graph"]

    index_results: list[dict[str, Any]] = []
    if index_targets:
        for item in summary.results:
            if not item.paper_id:
                continue
            processed_for_paper = next(
                (result for result in process_results if result.get("paper_id") == item.paper_id),
                None,
            )
            parser_run_id = (
                processed_for_paper.get("parser_run_id")
                if processed_for_paper
                else item.parser_run_id
            )
            if parser_run_id or "graph" in index_targets:
                result = await index_chunks_workflow(
                    ctx,
                    {
                        "paper_id": item.paper_id,
                        "parser_run_id": parser_run_id,
                        "index_targets": index_targets,
                    },
                )
                index_results.append(result)

    await ctx.event(
        "workflow_progress",
        "discover_and_import completed",
        payload={
            "candidate_count": len(search_result.candidates),
            "selected_count": len(search_result.selected),
            "imported_count": summary.imported_count,
            "index_count": len(index_results),
        },
    )
    return {
        "status": "succeeded",
        "query": query,
        "search": search_result_to_dict(search_result),
        "import": summary_data,
        "process_document": process_results,
        "index": index_results,
    }


async def _discover_papers(ctx: WorkflowContext, params: dict[str, Any]):
    if ctx.acquisition is None:
        raise RuntimeError("runtime acquisition service is not initialized")
    query = str(params.get("query", "") or "").strip()
    if not query:
        raise ValueError("discover_papers requires a non-empty query")
    need_fulltext = bool(params.get("need_fulltext", True))
    async with ctx.stage(
        "discover_papers",
        "Discover papers",
        input={"query": query, "need_fulltext": need_fulltext},
    ):
        result = await ctx.acquisition.discover_papers(
            query,
            need_fulltext=need_fulltext,
            context=_search_context(params.get("context")),
        )
        verified = [
            loc.local_path
            for candidate in (result.selected or result.candidates)
            for loc in candidate.fulltext_locations
            if loc.local_path
        ]
        await ctx.progress(
            f"discovered {len(result.candidates)} candidates, selected {len(result.selected)}",
            current=len(result.selected or result.candidates),
            total=max(1, len(result.candidates)),
            payload={
                "status": result.status,
                "candidate_count": len(result.candidates),
                "selected_count": len(result.selected),
                "verified_tmp_files": verified,
            },
        )
        return result


async def _import_search_result(ctx: WorkflowContext, params: dict[str, Any], *, search_result):
    if ctx.storage is None:
        raise RuntimeError("runtime storage context is not initialized")
    async with ctx.stage(
        "import_search_result",
        "Import search result",
        input={
            "selection": params.get("selection", "selected"),
            "process_document": bool(params.get("process_document", False)),
        },
    ):
        workflow = SearchStorageImportWorkflow(
            repository=ctx.storage.repository,
            object_store=ctx.storage.object_store,
            storage_cfg=ctx.storage.cfg,
        )
        summary = await workflow.import_search_result(
            search_result,
            source_query=params.get("query"),
            selection=str(params.get("selection", "selected") or "selected"),
            enqueue_parse=True,
            process_document=False,
            cleanup_temporary_pdf=bool(
                params.get(
                    "cleanup_temporary_pdf",
                    ctx.cfg.acquisition.cleanup_verified_tmp_after_import,
                )
            ),
        )
        await ctx.progress(
            f"imported {summary.imported_count} papers, archived {summary.pdf_count} PDFs",
            current=summary.imported_count,
            total=max(1, len(search_result.selected or search_result.candidates)),
            payload=import_summary_to_dict(summary),
        )
        return summary


def _search_context(value: Any) -> SearchContext | None:
    if value is None or isinstance(value, SearchContext):
        return value
    if not isinstance(value, dict):
        return None
    return SearchContext(
        original_query=value.get("original_query"),
        expanded_queries=[str(item) for item in value.get("expanded_queries", [])],
        known_titles=[str(item) for item in value.get("known_titles", [])],
        known_identifiers=[str(item) for item in value.get("known_identifiers", [])],
        preferred_concepts=[str(item) for item in value.get("preferred_concepts", [])],
        negative_hints=[str(item) for item in value.get("negative_hints", [])],
        local_context_summary=value.get("local_context_summary"),
    )
