from __future__ import annotations

from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Any, AsyncIterator

from ..core.events import WorkflowEvent
from ..core.ports import ProgressSink
from ..runtime.config import PaperOSRuntimeConfig
from ..runtime.providers import ProviderRegistry
from ..storage.factory import PaperOSStorageContext
from .state import WorkflowStateRepository


class NullProgressSink:
    async def emit(self, event: WorkflowEvent) -> None:
        return None


@dataclass
class WorkflowContext:
    run_id: str
    cfg: PaperOSRuntimeConfig
    providers: ProviderRegistry
    storage: PaperOSStorageContext | None
    state: WorkflowStateRepository
    progress_sink: ProgressSink
    acquisition: object | None = None
    _stage_order: int = 0
    _current_stage_id: str | None = None

    @asynccontextmanager
    async def stage(
        self,
        stage_key: str,
        stage_name: str,
        *,
        input: dict[str, Any] | None = None,
    ) -> AsyncIterator[str]:
        self._stage_order += 1
        stage_id = await self.state.upsert_workflow_stage(
            run_id=self.run_id,
            stage_key=stage_key,
            stage_name=stage_name,
            order_index=self._stage_order,
            input=input,
        )
        previous = self._current_stage_id
        self._current_stage_id = stage_id
        await self.state.start_stage(stage_id, message=stage_name)
        await self.event("stage_started", stage_name, stage_id=stage_id)
        try:
            yield stage_id
        except Exception as exc:
            await self.state.fail_stage(stage_id, str(exc) or repr(exc))
            await self.event("stage_failed", str(exc) or repr(exc), level="error", stage_id=stage_id)
            raise
        else:
            await self.state.finish_stage(stage_id, message=stage_name)
            await self.event("stage_succeeded", stage_name, stage_id=stage_id)
        finally:
            self._current_stage_id = previous

    async def progress(
        self,
        message: str,
        *,
        current: int | None = None,
        total: int | None = None,
        payload: dict[str, Any] | None = None,
    ) -> None:
        if self._current_stage_id:
            await self.state.update_stage_progress(
                self._current_stage_id,
                current=current,
                total=total,
                message=message,
            )
        await self.event(
            "stage_progress",
            message,
            payload=payload,
            stage_id=self._current_stage_id,
        )

    async def event(
        self,
        event_type: str,
        message: str,
        *,
        level: str = "info",
        payload: dict[str, Any] | None = None,
        stage_id: str | None = None,
    ) -> None:
        await self.state.append_workflow_event(
            run_id=self.run_id,
            stage_id=stage_id,
            event_type=event_type,
            level=level,
            message=message,
            payload=payload,
        )
        await self.progress_sink.emit(
            WorkflowEvent(
                run_id=self.run_id,
                stage_id=stage_id,
                event_type=event_type,
                level=level,
                message=message,
                payload=payload or {},
            )
        )
