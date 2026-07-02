from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ..document import DocumentProcessor
from .base import WorkflowContext


async def process_document_workflow(ctx: WorkflowContext, params: dict[str, Any]) -> dict[str, Any]:
    if ctx.storage is None:
        raise RuntimeError("runtime storage context is not initialized")

    paper_id = str(params.get("paper_id") or "")
    object_id = str(params.get("object_id") or "")
    object_path = Path(str(params.get("object_path") or ""))
    parse_job_id = params.get("parse_job_id")
    if not paper_id or not object_id or not object_path:
        raise ValueError("process_document requires paper_id, object_id and object_path")
    if not object_path.exists():
        raise FileNotFoundError(f"object_path does not exist: {object_path}")

    async with ctx.stage(
        "grobid_process_pdf",
        "GROBID process PDF",
        input={"paper_id": paper_id, "object_id": object_id, "object_path": str(object_path)},
    ):
        processor = DocumentProcessor(storage_cfg=ctx.storage.cfg)
        try:
            tei_xml, document, normalized, chunks = await processor.process_pdf(object_path)
        finally:
            await processor.aclose()
        await ctx.progress(f"GROBID produced {len(chunks)} chunks", current=len(chunks))

    async with ctx.stage("persist_document_rows", "Persist document rows"):
        raw_object = await ctx.storage.object_store.put_bytes(
            tei_xml.encode("utf-8"),
            kind="tei_xml",
            suffix=".tei.xml",
            mime_type="application/tei+xml",
        )
        raw_object_id = await ctx.storage.repository.register_object(raw_object)
        normalized_object = await ctx.storage.object_store.put_bytes(
            json.dumps(normalized, ensure_ascii=False).encode("utf-8"),
            kind="normalized_document",
            suffix=".json",
            mime_type="application/json",
        )
        normalized_object_id = await ctx.storage.repository.register_object(normalized_object)
        version_id = await ctx.storage.repository.current_version_id(paper_id)
        parser_run_id = await ctx.storage.repository.persist_document_processing_result(
            paper_id=paper_id,
            version_id=version_id,
            object_id=object_id,
            parser_name="grobid",
            parser_version=None,
            raw_output_object_id=raw_object_id,
            normalized_object_id=normalized_object_id,
            document=document,
            chunks=chunks,
            message="processed by runtime process_document workflow",
        )
        if parse_job_id:
            await ctx.storage.repository.mark_job_done(str(parse_job_id))
        await ctx.progress(
            f"persisted parser_run={parser_run_id}",
            current=len(chunks),
            payload={
                "parser_run_id": parser_run_id,
                "raw_object_id": raw_object_id,
                "normalized_object_id": normalized_object_id,
            },
        )

    return {
        "paper_id": paper_id,
        "object_id": object_id,
        "parser_run_id": parser_run_id,
        "raw_object_id": raw_object_id,
        "normalized_object_id": normalized_object_id,
        "chunk_count": len(chunks),
    }
