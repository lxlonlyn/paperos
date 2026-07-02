from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .adapters.astrbot import AstrBotEmbeddingProvider, AstrBotLLMProvider
from .config import PaperOSConfig
from .core.logging import get_logger
from .runtime import PaperOSRuntime, PaperOSRuntimeConfig, ProviderRegistry
from .storage.diagnostics import StorageDiagnostics
from .storage.presenter import StoragePresenter
from .workflows.upload_probe import UploadProbeWorkflow, format_upload_probe_result

logger = get_logger(__name__)


@dataclass(frozen=True)
class PaperOSCommandResponse:
    text: str
    file_path: str | None = None
    file_name: str | None = None


class PaperOSApp:
    """AstrBot adapter facade.

    Core behavior lives in PaperOSRuntime workflows. This class only translates
    AstrBot command calls into workflow inputs and formats compact responses.
    """

    def __init__(
        self,
        *,
        cfg: PaperOSConfig,
        astrbot_context: Any,
        plugin_name: str = "astrbot_plugin_paperos",
    ):
        self.cfg = cfg
        self.astrbot_context = astrbot_context
        self.plugin_name = plugin_name
        self.runtime: PaperOSRuntime | None = None
        self.storage_presenter = StoragePresenter()

    async def initialize(self) -> None:
        providers = ProviderRegistry()
        default_llm = self.cfg.query_analyzer.provider_id or self.cfg.general.default_provider_id
        if default_llm or hasattr(self.astrbot_context, "llm_generate"):
            providers.register_llm(
                default_llm or "astrbot",
                AstrBotLLMProvider(self.astrbot_context, provider_id=default_llm),
                default=True,
            )
        await self._register_astrbot_embeddings(providers)
        runtime_cfg = self._runtime_config_from_legacy()
        self.runtime = await PaperOSRuntime.from_config_dict(
            runtime_cfg.raw,
            providers=providers,
        )
        logger.info("[PaperOS] runtime initialized adapter=astrbot")

    async def search(self, query_text: str, *, event: Any | None = None) -> PaperOSCommandResponse:
        if not query_text:
            return PaperOSCommandResponse("用法：/paperos search attention is all you need")
        runtime = await self._ensure_runtime()
        run = await runtime.workflows.start(
            "discover_and_import",
            {
                "query": query_text,
                "need_fulltext": True,
                "process_document": True,
                "index_targets": ["fts", "vector", "graph"],
                "cleanup_temporary_pdf": False,
            },
        )
        result = await run.wait()
        return self._workflow_response("PaperOS Search", result)

    async def rag(self, query_text: str) -> PaperOSCommandResponse:
        if not query_text:
            return PaperOSCommandResponse("用法：/paperos rag attention mechanism")
        runtime = await self._ensure_runtime()
        result = await runtime.workflows.run(
            "retrieve_evidence",
            {"query": query_text, "limit": 8, "use_fts": True, "use_vector": True, "use_graph": True},
        )
        return self._workflow_response("PaperOS Evidence", result)

    async def storage_status(self) -> PaperOSCommandResponse:
        runtime = await self._ensure_runtime()
        diagnostics = StorageDiagnostics(runtime.storage)
        status = diagnostics.status(enabled=True)
        return PaperOSCommandResponse(self.storage_presenter.format_status(status))

    async def storage_info(self, query_text: str) -> PaperOSCommandResponse:
        if not query_text:
            return PaperOSCommandResponse("用法：/paperos storage info <paper_id|doi|arxiv|title>")
        runtime = await self._ensure_runtime()
        diagnostics = StorageDiagnostics(runtime.storage)
        info = diagnostics.paper_info(query_text)
        return PaperOSCommandResponse(self.storage_presenter.format_info(info))

    async def upload_tmp_dir(self) -> Path | None:
        runtime = await self._ensure_runtime()
        return runtime.paths.tmp_dir

    async def upload_probe(self, pdf_path: Path) -> PaperOSCommandResponse:
        workflow = UploadProbeWorkflow(storage_cfg=self.cfg.storage)
        result = await workflow.run(pdf_path)
        return PaperOSCommandResponse(format_upload_probe_result(result))

    def config_text(self) -> str:
        runtime = self.runtime
        output_path = runtime.cfg.paths.output_path if runtime is not None else self.cfg.storage.root_dir or "data"
        return (
            "PaperOS Config\n"
            f"- mode: astrbot\n"
            f"- output_path: {output_path}\n"
            f"- storage: enabled\n"
            f"- vector_table: {self.cfg.rag.vector_table_name}"
        )

    async def search_tool(self, query: str, *, event: Any | None = None) -> str:
        response = await self.search(query, event=event)
        return response.text

    async def close(self) -> None:
        if self.runtime is not None:
            await self.runtime.aclose()

    async def _ensure_runtime(self) -> PaperOSRuntime:
        if self.runtime is None:
            await self.initialize()
        assert self.runtime is not None
        return self.runtime

    async def _register_astrbot_embeddings(self, providers: ProviderRegistry) -> None:
        getter = getattr(self.astrbot_context, "get_all_embedding_providers", None)
        if getter is None:
            return
        try:
            raw = await getter()
        except Exception:
            return
        items = raw.items() if isinstance(raw, dict) else enumerate(raw or [])
        for key, provider in items:
            provider_id = str(getattr(provider, "id", "") or getattr(provider, "name", "") or key)
            dim = 0
            try:
                dim_getter = getattr(provider, "get_dim", None)
                if dim_getter is not None:
                    dim = int(await dim_getter())
            except Exception:
                dim = 0
            providers.register_embedding(
                provider_id,
                AstrBotEmbeddingProvider(
                    provider,
                    provider_id=provider_id,
                    model=str(getattr(provider, "name", provider_id)),
                    dim=dim,
                ),
                default=not providers.default_embedding,
            )

    def _runtime_config_from_legacy(self) -> PaperOSRuntimeConfig:
        raw = {
            "output_path": self.cfg.storage.root_dir or "data",
            "runtime": {"mode": "astrbot", "debug": self.cfg.general.debug},
            "providers": {
                "llm": {
                    "default": self.cfg.general.default_provider_id,
                    "query_analyzer": self.cfg.query_analyzer.provider_id,
                },
                "embedding": {
                    "default": self.cfg.rag.embedding_provider_id,
                    "batch_size": self.cfg.rag.embedding_batch_size,
                },
            },
            "acquisition": {
                "max_pdf_size_mb": self.cfg.search_policy.max_pdf_size_mb,
                "download_timeout_seconds": self.cfg.search_policy.download_timeout_seconds,
                "cleanup_verified_tmp_after_import": False,
            },
            "document": {
                "grobid_base_url": self.cfg.storage.grobid_base_url,
                "grobid_timeout_seconds": self.cfg.storage.grobid_timeout_seconds,
            },
            "storage": {
                "enabled": self.cfg.storage.enabled,
                "auto_init": self.cfg.storage.auto_init,
                "sqlite_timeout_seconds": self.cfg.storage.sqlite_timeout_seconds,
                "sqlite_busy_timeout_ms": self.cfg.storage.sqlite_busy_timeout_ms,
                "sqlite_journal_mode": self.cfg.storage.sqlite_journal_mode,
                "sqlite_synchronous": self.cfg.storage.sqlite_synchronous,
            },
            "indexes": {
                "vector": {
                    "backend": self.cfg.storage.vector_backend,
                    "table_name": self.cfg.storage.vector_table_name,
                },
                "graph": {"enabled": True, "backend": "memory"},
            },
        }
        return PaperOSRuntimeConfig.from_mapping(raw)

    def _workflow_response(self, title: str, result: dict[str, Any]) -> PaperOSCommandResponse:
        lines = [title]
        if "query" in result:
            lines.append(f"- query: {result['query']}")
        if "status" in result:
            lines.append(f"- status: {result['status']}")
        if "import" in result:
            imported = result["import"]
            lines.append(f"- imported: {imported.get('imported_count', 0)}")
            lines.append(f"- pdfs: {imported.get('pdf_count', 0)}")
        if "items" in result:
            lines.append(f"- evidence_items: {len(result.get('items') or [])}")
        if "index" in result:
            lines.append(f"- index_runs: {len(result.get('index') or [])}")
        return PaperOSCommandResponse("\n".join(lines))
