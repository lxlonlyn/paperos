from __future__ import annotations

from typing import Any


def papers_to_markdown(papers: list[dict[str, Any]]) -> str:
    lines: list[str] = []
    for idx, paper in enumerate(papers, start=1):
        title = str(paper.get("title") or "Untitled")
        authors = ", ".join(str(item) for item in paper.get("authors", []) if item)
        year = paper.get("year")
        suffix = f" ({year})" if year else ""
        lines.append(f"{idx}. **{title}**{suffix}")
        if authors:
            lines.append(f"   {authors}")
        if paper.get("doi"):
            lines.append(f"   DOI: `{paper['doi']}`")
        if paper.get("arxiv_id"):
            lines.append(f"   arXiv: `{paper['arxiv_id']}`")
    return "\n".join(lines)


def workflow_result_to_markdown(result: dict[str, Any]) -> str:
    status = result.get("status") or "unknown"
    lines = [f"Status: `{status}`"]
    search = result.get("search") if isinstance(result.get("search"), dict) else {}
    candidates = search.get("selected") or search.get("candidates") or []
    if candidates:
        lines.append("")
        lines.append(papers_to_markdown(list(candidates)))
    return "\n".join(lines)
