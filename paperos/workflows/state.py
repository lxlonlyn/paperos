from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass(frozen=True)
class WorkflowRunRecord:
    id: str
    workflow_name: str
    status: str
    input: dict[str, Any] = field(default_factory=dict)
    result: dict[str, Any] = field(default_factory=dict)
    current_stage: str | None = None
    message: str | None = None
    error_message: str | None = None


@dataclass(frozen=True)
class WorkflowStageRecord:
    id: str
    run_id: str
    stage_key: str
    stage_name: str
    status: str
    order_index: int
    message: str | None = None
    error_message: str | None = None


@dataclass(frozen=True)
class WorkflowEventRecord:
    id: str
    run_id: str
    event_type: str
    level: str
    message: str
    payload: dict[str, Any] = field(default_factory=dict)
    stage_id: str | None = None
    created_at: str | None = None


class WorkflowStateRepository(Protocol):
    async def create_workflow_run(
        self,
        *,
        run_id: str,
        workflow_name: str,
        input: dict[str, Any],
        requested_by: str | None = None,
        adapter: str | None = None,
        parent_run_id: str | None = None,
    ) -> None: ...

    async def start_workflow_run(self, run_id: str, *, message: str | None = None) -> None: ...

    async def finish_workflow_run(
        self,
        run_id: str,
        *,
        result: dict[str, Any],
        message: str | None = None,
    ) -> None: ...

    async def fail_workflow_run(self, run_id: str, error_message: str) -> None: ...

    async def upsert_workflow_stage(
        self,
        *,
        run_id: str,
        stage_key: str,
        stage_name: str,
        order_index: int,
        input: dict[str, Any] | None = None,
    ) -> str: ...

    async def start_stage(self, stage_id: str, *, message: str | None = None) -> None: ...

    async def update_stage_progress(
        self,
        stage_id: str,
        *,
        current: int | None = None,
        total: int | None = None,
        message: str | None = None,
    ) -> None: ...

    async def finish_stage(
        self,
        stage_id: str,
        *,
        output: dict[str, Any] | None = None,
        message: str | None = None,
    ) -> None: ...

    async def fail_stage(self, stage_id: str, error_message: str) -> None: ...

    async def append_workflow_event(
        self,
        *,
        run_id: str,
        event_type: str,
        message: str,
        level: str = "info",
        payload: dict[str, Any] | None = None,
        stage_id: str | None = None,
    ) -> str: ...

    async def get_workflow_run(self, run_id: str) -> WorkflowRunRecord | None: ...

    async def list_workflow_events(self, run_id: str) -> list[WorkflowEventRecord]: ...

