from __future__ import annotations

import os
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Mapping

from ..acquisition import AcquisitionService
from ..adapters.standalone import OpenAICompatibleEmbeddingProvider, OpenAICompatibleLLMProvider
from ..indexes.graph import MemoryGraphStore, Neo4jGraphStore
from ..storage.config import StorageConfig
from ..storage.factory import create_storage_context
from ..workflows.index_chunks import index_chunks_workflow
from ..workflows.import_pdf import import_pdf_workflow
from ..workflows.process_document import process_document_workflow
from ..workflows.discovery import (
    discover_and_import_workflow,
    discover_papers_workflow,
    import_search_result_workflow,
)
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
        self.legacy_cfg = cfg.to_legacy_config()
        self.acquisition = None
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
        self._register_configured_standalone_providers()
        storage_cfg = self.legacy_cfg.storage
        legacy_cfg = SimpleNamespace(storage=storage_cfg)
        self.storage = await create_storage_context(legacy_cfg)
        self.acquisition = AcquisitionService(
            cfg=self.legacy_cfg,
            tmp_dir=self.paths.acquisition_tmp_dir,
            llm_provider=self._default_llm_provider(),
        )
        self.graph_store = self._create_graph_store()
        await self.graph_store.connect()
        if self.cfg.indexes.graph.ensure_schema:
            await self.graph_store.ensure_schema()
        setattr(self.storage, "graph_store", self.graph_store)
        self.state = self.storage.repository
        self.workflows.register("discover_papers", discover_papers_workflow)
        self.workflows.register("import_search_result", import_search_result_workflow)
        self.workflows.register("discover_and_import", discover_and_import_workflow)
        self.workflows.register("import_pdf", import_pdf_workflow)
        self.workflows.register("process_document", process_document_workflow)
        self.workflows.register("retrieve_evidence", retrieve_evidence_workflow)
        self.workflows.register("index_chunks", index_chunks_workflow)
        self._register_placeholder_workflows()

    async def aclose(self) -> None:
        if self.graph_store is not None:
            await self.graph_store.close()
        if self.acquisition is not None:
            await self.acquisition.aclose()
        if self.storage is not None:
            await self.storage.aclose()

    def _default_llm_provider(self):
        provider_id = self.cfg.providers.llm_query_analyzer or self.cfg.providers.llm_default
        if not provider_id and not self.providers.default_llm:
            return None

    def _register_configured_standalone_providers(self) -> None:
        providers_cfg = self.cfg.raw.get("providers", {}) if isinstance(self.cfg.raw, dict) else {}
        llm_cfg = providers_cfg.get("llm", {}) if isinstance(providers_cfg, dict) else {}
        emb_cfg = providers_cfg.get("embedding", {}) if isinstance(providers_cfg, dict) else {}

        for provider_id, item in (llm_cfg.items() if isinstance(llm_cfg, dict) else []):
            if provider_id in {"default", "query_analyzer", "wiki_compiler"} or not isinstance(item, dict):
                continue
            if item.get("type") not in {"openai_compatible", "openai-compatible"}:
                continue
            self.providers.register_llm(
                provider_id,
                OpenAICompatibleLLMProvider(
                    provider_id=provider_id,
                    base_url=str(item.get("base_url", "") or ""),
                    api_key=str(item.get("api_key", "") or ""),
                    api_key_env=str(item.get("api_key_env", "") or ""),
                    model=str(item.get("model", "") or ""),
                    timeout_seconds=float(item.get("timeout_seconds", 60.0) or 60.0),
                ),
                default=(self.cfg.providers.llm_default == provider_id),
            )

        for provider_id, item in (emb_cfg.items() if isinstance(emb_cfg, dict) else []):
            if provider_id in {"default", "batch_size"} or not isinstance(item, dict):
                continue
            if item.get("type") not in {"openai_compatible_embedding", "openai-compatible-embedding"}:
                continue
            self.providers.register_embedding(
                provider_id,
                OpenAICompatibleEmbeddingProvider(
                    provider_id=provider_id,
                    base_url=str(item.get("base_url", "") or ""),
                    api_key=str(item.get("api_key", "") or ""),
                    api_key_env=str(item.get("api_key_env", "") or ""),
                    model=str(item.get("model", "") or ""),
                    dim=int(item.get("dimensions", item.get("dim", 0)) or 0),
                    timeout_seconds=float(item.get("timeout_seconds", 60.0) or 60.0),
                ),
                default=(self.cfg.providers.embedding_default == provider_id),
            )
        try:
            return self.providers.llm(provider_id or None)
        except KeyError:
            return None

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
            "wiki_compile_paper",
        ]:
            self.workflows.register(name, placeholder)
