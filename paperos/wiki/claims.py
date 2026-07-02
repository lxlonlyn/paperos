from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Claim:
    claim_id: str
    claim_text: str
    claim_type: str = "summary"
    verified: bool = False

