from __future__ import annotations

from pathlib import Path
from typing import Any

from ..storage.models import FulltextLocationRecord, PaperRecordDraft
from .base import WorkflowContext
from .index_chunks import index_chunks_workflow
from .process_document import process_document_workflow


async def import_pdf_workflow(ctx: WorkflowContext, params: dict[str, Any]) -> dict[str, Any]:
    if ctx.storage is None:
        raise RuntimeError("runtime storage context is not initialized")

    pdf_path = Path(str(params.get("pdf_path") or "")).expanduser().resolve()
    metadata = dict(params.get("metadata") or {})
    if not pdf_path.exists():
        raise FileNotFoundError(f"pdf_path does not exist: {pdf_path}")

    async with ctx.stage("validate_local_pdf", "Validate local PDF", input={"pdf_path": str(pdf_path)}):
        with pdf_path.open("rb") as f:
            if not f.read(8).startswith(b"%PDF-"):
                raise ValueError(f"not a PDF file: {pdf_path}")
        await ctx.progress("local PDF passed magic-byte validation", current=1, total=1)

    async with ctx.stage("archive_pdf", "Archive PDF"):
        title = str(metadata.get("title") or pdf_path.stem)
        record = PaperRecordDraft(
            title=title,
            authors=[str(item) for item in metadata.get("authors", [])],
            year=metadata.get("year"),
            venue=metadata.get("venue"),
            publisher=metadata.get("publisher"),
            abstract=metadata.get("abstract"),
            doi=metadata.get("doi"),
            arxiv_id=metadata.get("arxiv_id"),
            source=str(metadata.get("source", "local_pdf")),
            fulltext_locations=[
                FulltextLocationRecord(
                    url=pdf_path.as_uri(),
                    source="local_pdf",
                    kind="pdf",
                    status="verified_pdf",
                    confidence=1.0,
                    reason="validated local PDF",
                    local_path=str(pdf_path),
                    filename=pdf_path.name,
                    content_type="application/pdf",
                )
            ],
            raw={"metadata": metadata},
        )
        paper_id = await ctx.storage.repository.upsert_paper(
            record,
            source_query=params.get("source_query"),
            decision="manual_import_pdf",
        )
        stored = await ctx.storage.object_store.put_file(
            pdf_path,
            kind="pdf",
            suffix=".pdf",
            mime_type="application/pdf",
        )
        object_id = await ctx.storage.repository.register_object(stored)
        await ctx.storage.repository.attach_object_to_current_version(
            paper_id=paper_id,
            object_id=object_id,
            role="pdf",
        )
        await ctx.storage.repository.attach_object_to_fulltext_location(
            paper_id=paper_id,
            url=pdf_path.as_uri(),
            object_id=object_id,
        )
        job_id = await ctx.storage.repository.enqueue_job(
            "storage_parse_pdf",
            dedupe_key=f"storage_parse_pdf:{object_id}",
            paper_id=paper_id,
            object_id=object_id,
            payload={"source_query": params.get("source_query")},
        )
        imported = {
            "paper_id": paper_id,
            "object_id": object_id,
            "object_path": str(stored.path),
            "job_id": job_id,
            "parser_run_id": None,
            "rag_job_id": None,
        }
        if bool(params.get("cleanup_source_file", False)):
            try:
                pdf_path.unlink(missing_ok=True)
            except OSError:
                pass
        await ctx.progress(
            f"archived paper={paper_id} object={object_id}",
            current=1,
            total=1,
            payload={
                "paper_id": paper_id,
                "object_id": object_id,
                "parser_run_id": None,
            },
        )

    process_result = None
    if bool(params.get("process_document", True)) and imported["object_id"] and imported["object_path"]:
        process_result = await process_document_workflow(
            ctx,
            {
                "paper_id": imported["paper_id"],
                "object_id": imported["object_id"],
                "object_path": imported["object_path"],
                "parse_job_id": imported["job_id"],
            },
        )

    index_result = None
    if bool(params.get("index_chunks", True)) or params.get("index_targets"):
        index_result = await index_chunks_workflow(
            ctx,
            {
                "paper_id": imported["paper_id"],
                "parser_run_id": (
                    process_result.get("parser_run_id")
                    if process_result
                    else imported["parser_run_id"]
                ),
                "index_targets": list(params.get("index_targets") or ["fts", "vector", "graph"]),
            },
        )

    return {
        "paper_id": imported["paper_id"],
        "object_id": imported["object_id"],
        "object_path": imported["object_path"],
        "parser_run_id": imported["parser_run_id"],
        "job_id": imported["job_id"],
        "rag_job_id": imported["rag_job_id"],
        "process_document": process_result,
        "index": index_result,
    }
