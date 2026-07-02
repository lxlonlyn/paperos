from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class WorkflowEvent:
    run_id: str
    event_type: str
    message: str
    level: str = "info"
    stage_id: str | None = None
    payload: dict[str, Any] = field(default_factory=dict)

