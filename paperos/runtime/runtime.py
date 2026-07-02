from __future__ import annotations

import os
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Mapping

from ..indexes.graph import MemoryGraphStore, Neo4jGraphStore
from ..storage.config import StorageConfig
from ..storage.factory import create_storage_context
from ..workflows.index_chunks import index_chunks_workflow
from ..workflows.retrieve_evidence import retrieve_evidence_workflow
from .config import PaperOSRuntimeConfig
from .paths import RuntimePaths
from .providers import ProviderRegistry
from .workflow_registry import WorkflowRegistry


class PaperOSRuntime:
    def __init__(
        self,
        *,
        cfg: PaperOSRuntimeConfig,
        paths: RuntimePaths,
        providers: ProviderRegistry | None = None,
        progress_sink: Any | None = None,
    ):
        self.cfg = cfg
        self.paths = paths
        self.providers = providers or ProviderRegistry()
        self.progress_sink = progress_sink
        self.storage = None
        self.state = None
        self.graph_store = None
        self.workflows = WorkflowRegistry(self)

    @classmethod
    async def from_config_dict(
        cls,
        raw: Mapping[str, Any] | None,
        *,
        providers: ProviderRegistry | None = None,
        progress_sink: Any | None = None,
    ) -> "PaperOSRuntime":
        cfg = PaperOSRuntimeConfig.from_mapping(raw)
        runtime = cls(
            cfg=cfg,
            paths=RuntimePaths.from_config(cfg),
            providers=providers,
            progress_sink=progress_sink,
        )
        await runtime.initialize()
        return runtime

    @classmethod
    async def from_config_file(
        cls,
        path: str | Path,
        *,
        providers: ProviderRegistry | None = None,
        progress_sink: Any | None = None,
    ) -> "PaperOSRuntime":
        cfg = PaperOSRuntimeConfig.from_file(path)
        runtime = cls(
            cfg=cfg,
            paths=RuntimePaths.from_config(cfg),
            providers=providers,
            progress_sink=progress_sink,
        )
        await runtime.initialize()
        return runtime

    async def initialize(self) -> None:
        self.paths.ensure_dirs()
        storage_cfg = StorageConfig(
            enabled=True,
            root_dir=str(self.paths.root_dir),
            database_path=str(self.paths.database_path),
            object_dir=str(self.paths.object_dir),
            auto_init=True,
        )
        legacy_cfg = SimpleNamespace(storage=storage_cfg)
        self.storage = await create_storage_context(legacy_cfg)
        self.graph_store = self._create_graph_store()
        await self.graph_store.connect()
        if self.cfg.indexes.graph.ensure_schema:
            await self.graph_store.ensure_schema()
        setattr(self.storage, "graph_store", self.graph_store)
        self.state = self.storage.repository
        self.workflows.register("retrieve_evidence", retrieve_evidence_workflow)
        self.workflows.register("index_chunks", index_chunks_workflow)
        self._register_placeholder_workflows()

    async def aclose(self) -> None:
        if self.graph_store is not None:
            await self.graph_store.close()
        if self.storage is not None:
            await self.storage.aclose()

    def _create_graph_store(self):
        graph_cfg = self.cfg.indexes.graph
        if not graph_cfg.enabled or graph_cfg.backend == "memory":
            return MemoryGraphStore()
        if graph_cfg.backend == "neo4j":
            password = graph_cfg.neo4j_password or os.environ.get(graph_cfg.neo4j_password_env, "")
            return Neo4jGraphStore(
                graph_cfg.neo4j_uri,
                graph_cfg.neo4j_username,
                password,
                graph_cfg.neo4j_database,
            )
        raise ValueError(f"Unsupported graph backend: {graph_cfg.backend}")

    def _register_placeholder_workflows(self) -> None:
        async def placeholder(ctx, params):
            async with ctx.stage("not_implemented", "Workflow placeholder"):
                await ctx.progress("workflow skeleton is registered")
            return {"status": "not_implemented", "input": params}

        for name in [
            "discover_papers",
            "import_search_result",
            "import_pdf",
            "process_document",
            "discover_and_import",
            "wiki_compile_paper",
        ]:
            self.workflows.register(name, placeholder)
