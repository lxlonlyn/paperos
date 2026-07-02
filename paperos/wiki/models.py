from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class WikiBlock:
    block_id: str
    block_type: str
    text: str
    source_chunk_ids: list[str] = field(default_factory=list)
    source_paper_ids: list[str] = field(default_factory=list)
    verified: bool = False


@dataclass(frozen=True)
class WikiPage:
    page_id: str
    page_type: str
    title: str
    blocks: list[WikiBlock] = field(default_factory=list)

