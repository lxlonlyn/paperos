from __future__ import annotations

from ...core.events import WorkflowEvent


class NullStandaloneProgressSink:
    async def emit(self, event: WorkflowEvent) -> None:
        return None

