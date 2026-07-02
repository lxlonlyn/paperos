from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Any, Awaitable, Callable

from ..storage.ids import new_id
from ..workflows.base import NullProgressSink, WorkflowContext
from ..workflows.state import WorkflowEventRecord, WorkflowRunRecord

WorkflowCallable = Callable[[WorkflowContext, dict[str, Any]], Awaitable[dict[str, Any]]]


@dataclass
class WorkflowRunHandle:
    id: str
    _task: asyncio.Task[dict[str, Any]]

    async def wait(self) -> dict[str, Any]:
        return await self._task


class WorkflowRegistry:
    def __init__(self, runtime: Any):
        self.runtime = runtime
        self._workflows: dict[str, WorkflowCallable] = {}

    def register(self, name: str, workflow: WorkflowCallable) -> None:
        self._workflows[name] = workflow

    async def run(self, name: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        handle = await self.start(name, params or {})
        return await handle.wait()

    async def start(self, name: str, params: dict[str, Any] | None = None) -> WorkflowRunHandle:
        if name not in self._workflows:
            raise KeyError(f"Unknown workflow: {name}")
        params = params or {}
        run_id = new_id("run")
        await self.runtime.state.create_workflow_run(
            run_id=run_id,
            workflow_name=name,
            input=params,
            adapter=self.runtime.cfg.runtime.mode,
        )
        task = asyncio.create_task(self._execute(run_id, name, params))
        return WorkflowRunHandle(id=run_id, _task=task)

    async def get_run(self, run_id: str) -> WorkflowRunRecord | None:
        return await self.runtime.state.get_workflow_run(run_id)

    async def list_events(self, run_id: str) -> list[WorkflowEventRecord]:
        return await self.runtime.state.list_workflow_events(run_id)

    async def _execute(self, run_id: str, name: str, params: dict[str, Any]) -> dict[str, Any]:
        await self.runtime.state.start_workflow_run(run_id, message=f"{name} started")
        await self.runtime.state.append_workflow_event(
            run_id=run_id,
            event_type="workflow_started",
            message=f"{name} started",
        )
        ctx = WorkflowContext(
            run_id=run_id,
            cfg=self.runtime.cfg,
            providers=self.runtime.providers,
            storage=self.runtime.storage,
            state=self.runtime.state,
            progress_sink=self.runtime.progress_sink or NullProgressSink(),
            acquisition=getattr(self.runtime, "acquisition", None),
        )
        try:
            result = await self._workflows[name](ctx, params)
        except Exception as exc:
            error = str(exc) or repr(exc)
            await self.runtime.state.fail_workflow_run(run_id, error)
            await self.runtime.state.append_workflow_event(
                run_id=run_id,
                event_type="workflow_failed",
                level="error",
                message=error,
            )
            raise
        await self.runtime.state.finish_workflow_run(
            run_id,
            result=result,
            message=f"{name} succeeded",
        )
        await self.runtime.state.append_workflow_event(
            run_id=run_id,
            event_type="workflow_succeeded",
            message=f"{name} succeeded",
            payload=result,
        )
        return result
