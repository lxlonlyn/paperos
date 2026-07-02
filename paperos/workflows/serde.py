from __future__ import annotations

from typing import Any

from ..acquisition.models import (
    FulltextLocation,
    FulltextStatus,
    HypothesisKind,
    PaperCandidate,
    PaperHypothesis,
    PaperSearchResult,
    SearchIntent,
    SearchPlan,
)
from .search_storage import SearchStorageImportSummary


def search_result_to_dict(result: PaperSearchResult) -> dict[str, Any]:
    return {
        "status": result.status,
        "message": result.message,
        "plan": search_plan_to_dict(result.plan) if result.plan else None,
        "candidates": [candidate_to_dict(candidate) for candidate in result.candidates],
        "selected": [candidate_to_dict(candidate) for candidate in result.selected],
    }


def search_result_from_dict(data: dict[str, Any]) -> PaperSearchResult:
    return PaperSearchResult(
        status=str(data.get("status", "")),
        message=str(data.get("message", "") or ""),
        plan=search_plan_from_dict(data["plan"]) if data.get("plan") else None,
        candidates=[candidate_from_dict(item) for item in data.get("candidates", [])],
        selected=[candidate_from_dict(item) for item in data.get("selected", [])],
    )


def import_summary_to_dict(summary: SearchStorageImportSummary) -> dict[str, Any]:
    return {
        "imported_count": summary.imported_count,
        "pdf_count": summary.pdf_count,
        "job_count": summary.job_count,
        "results": [
            {
                "paper_id": item.paper_id,
                "title": item.title,
                "source": item.source,
                "source_query": item.source_query,
                "object_id": item.object_id,
                "object_storage_key": item.object_storage_key,
                "object_path": item.object_path,
                "job_id": item.job_id,
                "rag_job_id": item.rag_job_id,
                "parser_run_id": item.parser_run_id,
                "imported_pdf": item.imported_pdf,
                "metadata_only": item.metadata_only,
                "temporary_pdf_path": item.temporary_pdf_path,
                "temporary_pdf_removed": item.temporary_pdf_removed,
                "message": item.message,
            }
            for item in summary.results
        ],
    }


def search_plan_to_dict(plan: SearchPlan) -> dict[str, Any]:
    return {
        "raw_query": plan.raw_query,
        "language": plan.language,
        "intent": plan.intent.value,
        "hypotheses": [hypothesis_to_dict(item) for item in plan.hypotheses],
        "topic_keywords": list(plan.topic_keywords),
        "translated_query": plan.translated_query,
        "max_candidates": plan.max_candidates,
        "final_limit": plan.final_limit,
        "need_fulltext": plan.need_fulltext,
        "allow_topic_expansion": plan.allow_topic_expansion,
        "raw_llm_output": dict(plan.raw_llm_output or {}),
    }


def search_plan_from_dict(data: dict[str, Any]) -> SearchPlan:
    return SearchPlan(
        raw_query=str(data.get("raw_query", "")),
        language=str(data.get("language", "unknown") or "unknown"),
        intent=SearchIntent(data.get("intent", SearchIntent.FIND_SPECIFIC.value)),
        hypotheses=[hypothesis_from_dict(item) for item in data.get("hypotheses", [])],
        topic_keywords=[str(item) for item in data.get("topic_keywords", [])],
        translated_query=data.get("translated_query"),
        max_candidates=int(data.get("max_candidates", 20) or 20),
        final_limit=int(data.get("final_limit", 5) or 5),
        need_fulltext=bool(data.get("need_fulltext", True)),
        allow_topic_expansion=bool(data.get("allow_topic_expansion", False)),
        raw_llm_output=dict(data.get("raw_llm_output") or {}),
    )


def hypothesis_to_dict(hypothesis: PaperHypothesis) -> dict[str, Any]:
    return {
        "kind": hypothesis.kind.value,
        "confidence": hypothesis.confidence,
        "title": hypothesis.title,
        "translated_title": hypothesis.translated_title,
        "doi": hypothesis.doi,
        "arxiv_id": hypothesis.arxiv_id,
        "url": hypothesis.url,
        "authors": list(hypothesis.authors),
        "year": hypothesis.year,
        "venue": hypothesis.venue,
        "search_queries": list(hypothesis.search_queries),
        "note": hypothesis.note,
    }


def hypothesis_from_dict(data: dict[str, Any]) -> PaperHypothesis:
    return PaperHypothesis(
        kind=HypothesisKind(data.get("kind", HypothesisKind.FUZZY_TITLE.value)),
        confidence=float(data.get("confidence", 0.5) or 0.5),
        title=data.get("title"),
        translated_title=data.get("translated_title"),
        doi=data.get("doi"),
        arxiv_id=data.get("arxiv_id"),
        url=data.get("url"),
        authors=[str(item) for item in data.get("authors", [])],
        year=data.get("year"),
        venue=data.get("venue"),
        search_queries=[str(item) for item in data.get("search_queries", [])],
        note=data.get("note"),
    )


def candidate_to_dict(candidate: PaperCandidate) -> dict[str, Any]:
    return {
        "title": candidate.title,
        "authors": list(candidate.authors),
        "year": candidate.year,
        "venue": candidate.venue,
        "publisher": candidate.publisher,
        "abstract": candidate.abstract,
        "doi": candidate.doi,
        "arxiv_id": candidate.arxiv_id,
        "core_id": candidate.core_id,
        "openalex_id": candidate.openalex_id,
        "semantic_scholar_id": candidate.semantic_scholar_id,
        "citation_count": candidate.citation_count,
        "landing_url": candidate.landing_url,
        "download_url": candidate.download_url,
        "fulltext_locations": [fulltext_location_to_dict(item) for item in candidate.fulltext_locations],
        "source": candidate.source,
        "raw": dict(candidate.raw or {}),
        "score": candidate.score,
        "score_reason": candidate.score_reason,
    }


def candidate_from_dict(data: dict[str, Any]) -> PaperCandidate:
    return PaperCandidate(
        title=str(data.get("title", "")),
        authors=[str(item) for item in data.get("authors", [])],
        year=data.get("year"),
        venue=data.get("venue"),
        publisher=data.get("publisher"),
        abstract=data.get("abstract"),
        doi=data.get("doi"),
        arxiv_id=data.get("arxiv_id"),
        core_id=data.get("core_id"),
        openalex_id=data.get("openalex_id"),
        semantic_scholar_id=data.get("semantic_scholar_id"),
        citation_count=data.get("citation_count"),
        landing_url=data.get("landing_url"),
        download_url=data.get("download_url"),
        fulltext_locations=[fulltext_location_from_dict(item) for item in data.get("fulltext_locations", [])],
        source=str(data.get("source", "unknown") or "unknown"),
        raw=dict(data.get("raw") or {}),
        score=float(data.get("score", 0.0) or 0.0),
        score_reason=str(data.get("score_reason", "") or ""),
    )


def fulltext_location_to_dict(loc: FulltextLocation) -> dict[str, Any]:
    return {
        "url": loc.url,
        "source": loc.source,
        "kind": loc.kind,
        "status": loc.status.value,
        "license": loc.license,
        "version": loc.version,
        "host_type": loc.host_type,
        "confidence": loc.confidence,
        "reason": loc.reason,
        "request_headers": dict(loc.request_headers or {}),
        "local_path": loc.local_path,
        "final_url": loc.final_url,
        "filename": loc.filename,
        "sha256": loc.sha256,
        "size_bytes": loc.size_bytes,
        "content_type": loc.content_type,
        "page_count": loc.page_count,
    }


def fulltext_location_from_dict(data: dict[str, Any]) -> FulltextLocation:
    return FulltextLocation(
        url=str(data.get("url", "")),
        source=str(data.get("source", "unknown") or "unknown"),
        kind=str(data.get("kind", "pdf") or "pdf"),
        status=FulltextStatus(data.get("status", FulltextStatus.CANDIDATE.value)),
        license=data.get("license"),
        version=data.get("version"),
        host_type=data.get("host_type"),
        confidence=float(data.get("confidence", 0.5) or 0.5),
        reason=data.get("reason"),
        request_headers=dict(data.get("request_headers") or {}),
        local_path=data.get("local_path"),
        final_url=data.get("final_url"),
        filename=data.get("filename"),
        sha256=data.get("sha256"),
        size_bytes=data.get("size_bytes"),
        content_type=data.get("content_type"),
        page_count=data.get("page_count"),
    )
