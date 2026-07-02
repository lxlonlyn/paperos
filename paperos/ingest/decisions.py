from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ImportDecision:
    action: str
    reason: str = ""
    existing_paper_id: str | None = None

