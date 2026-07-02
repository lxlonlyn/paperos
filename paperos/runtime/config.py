from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping

from ..config import (
    CoreAPIConfig,
    CrawlerConfig,
    GeneralConfig,
    PaperOSConfig,
    QueryAnalyzerConfig,
    RagConfig,
    SearchPolicyConfig,
)
from ..storage.config import StorageConfig


@dataclass(frozen=True)
class RuntimeSection:
    mode: str = "standalone"
    debug: bool = False


@dataclass(frozen=True)
class RuntimePathsConfig:
    output_path: str = "data"
    root_dir: str = ""
    tmp_dir: str = ""
    object_dir: str = ""
    database_path: str = ""


@dataclass(frozen=True)
class ProviderConfig:
    llm_default: str = ""
    llm_query_analyzer: str = ""
    llm_wiki_compiler: str = ""
    embedding_default: str = ""
    embedding_batch_size: int = 16


@dataclass(frozen=True)
class AcquisitionConfig:
    enabled: bool = True
    tmp_subdir: str = "tmp/acquisition/fulltext"
    cleanup_verified_tmp_after_import: bool = False
    max_pdf_size_mb: int = 100
    download_timeout_seconds: int = 60


@dataclass(frozen=True)
class GraphIndexConfig:
    enabled: bool = True
    backend: str = "memory"
    neo4j_uri: str = "bolt://localhost:7687"
    neo4j_username: str = "neo4j"
    neo4j_password: str = ""
    neo4j_password_env: str = "NEO4J_PASSWORD"
    neo4j_database: str = "neo4j"
    ensure_schema: bool = True


@dataclass(frozen=True)
class IndexesConfig:
    graph: GraphIndexConfig = field(default_factory=GraphIndexConfig)


@dataclass(frozen=True)
class DocumentConfig:
    grobid_base_url: str = "http://localhost:8070"
    grobid_timeout_seconds: float = 120.0


@dataclass(frozen=True)
class StorageRuntimeConfig:
    enabled: bool = True
    auto_init: bool = True
    sqlite_timeout_seconds: float = 30.0
    sqlite_busy_timeout_ms: int = 5000
    sqlite_journal_mode: str = "WAL"
    sqlite_synchronous: str = "NORMAL"
    vector_backend: str = "lancedb"
    vector_table_name: str = "chunk_embeddings"


@dataclass(frozen=True)
class WorkflowRuntimeConfig:
    persist_state: bool = True
    emit_progress_events: bool = True


@dataclass(frozen=True)
class PaperOSRuntimeConfig:
    runtime: RuntimeSection = field(default_factory=RuntimeSection)
    paths: RuntimePathsConfig = field(default_factory=RuntimePathsConfig)
    providers: ProviderConfig = field(default_factory=ProviderConfig)
    acquisition: AcquisitionConfig = field(default_factory=AcquisitionConfig)
    document: DocumentConfig = field(default_factory=DocumentConfig)
    storage: StorageRuntimeConfig = field(default_factory=StorageRuntimeConfig)
    indexes: IndexesConfig = field(default_factory=IndexesConfig)
    workflows: WorkflowRuntimeConfig = field(default_factory=WorkflowRuntimeConfig)
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_mapping(cls, raw: Mapping[str, Any] | None) -> "PaperOSRuntimeConfig":
        data = dict(raw or {})
        runtime = _section(data, "runtime")
        paths = _section(data, "paths")
        providers = _section(data, "providers")
        provider_llm = _section(providers, "llm")
        provider_embedding = _section(providers, "embedding")
        acquisition = _section(data, "acquisition")
        document = _section(data, "document")
        storage = _section(data, "storage")
        indexes = _section(data, "indexes")
        vector = _section(indexes, "vector")
        graph = _section(indexes, "graph")
        neo4j = _section(graph, "neo4j")
        workflows = _section(data, "workflows")
        return cls(
            runtime=RuntimeSection(
                mode=str(runtime.get("mode", "standalone") or "standalone"),
                debug=_bool(runtime.get("debug"), False),
            ),
            paths=RuntimePathsConfig(
                output_path=str(
                    data.get("output_path")
                    or paths.get("output_path")
                    or paths.get("root_dir")
                    or "data"
                ),
                root_dir=str(paths.get("root_dir", "") or ""),
                tmp_dir=str(paths.get("tmp_dir", "") or ""),
                object_dir=str(paths.get("object_dir", "") or ""),
                database_path=str(paths.get("database_path", "") or ""),
            ),
            providers=ProviderConfig(
                llm_default=str(provider_llm.get("default", "") or ""),
                llm_query_analyzer=str(provider_llm.get("query_analyzer", "") or ""),
                llm_wiki_compiler=str(provider_llm.get("wiki_compiler", "") or ""),
                embedding_default=str(provider_embedding.get("default", "") or ""),
                embedding_batch_size=_int(provider_embedding.get("batch_size"), 16, minimum=1),
            ),
            acquisition=AcquisitionConfig(
                enabled=_bool(acquisition.get("enabled"), True),
                tmp_subdir=str(
                    acquisition.get("tmp_subdir", "tmp/acquisition/fulltext")
                    or "tmp/acquisition/fulltext"
                ),
                cleanup_verified_tmp_after_import=_bool(
                    acquisition.get("cleanup_verified_tmp_after_import"), False
                ),
                max_pdf_size_mb=_int(acquisition.get("max_pdf_size_mb"), 100, minimum=1),
                download_timeout_seconds=_int(
                    acquisition.get("download_timeout_seconds"), 60, minimum=1
                ),
            ),
            document=DocumentConfig(
                grobid_base_url=str(
                    document.get("grobid_base_url", "http://localhost:8070")
                    or "http://localhost:8070"
                ).rstrip("/"),
                grobid_timeout_seconds=float(
                    document.get("grobid_timeout_seconds", 120.0) or 120.0
                ),
            ),
            storage=StorageRuntimeConfig(
                enabled=_bool(storage.get("enabled"), True),
                auto_init=_bool(storage.get("auto_init"), True),
                sqlite_timeout_seconds=float(storage.get("sqlite_timeout_seconds", 30.0) or 30.0),
                sqlite_busy_timeout_ms=_int(storage.get("sqlite_busy_timeout_ms"), 5000, minimum=1),
                sqlite_journal_mode=str(storage.get("sqlite_journal_mode", "WAL") or "WAL").upper(),
                sqlite_synchronous=str(storage.get("sqlite_synchronous", "NORMAL") or "NORMAL").upper(),
                vector_backend=str(vector.get("backend", storage.get("vector_backend", "lancedb")) or "lancedb").lower(),
                vector_table_name=str(vector.get("table_name", storage.get("vector_table_name", "chunk_embeddings")) or "chunk_embeddings"),
            ),
            indexes=IndexesConfig(
                graph=GraphIndexConfig(
                    enabled=_bool(graph.get("enabled"), True),
                    backend=str(graph.get("backend", "memory") or "memory"),
                    neo4j_uri=str(neo4j.get("uri", "bolt://localhost:7687") or "bolt://localhost:7687"),
                    neo4j_username=str(neo4j.get("username", "neo4j") or "neo4j"),
                    neo4j_password=str(neo4j.get("password", "") or ""),
                    neo4j_password_env=str(neo4j.get("password_env", "NEO4J_PASSWORD") or "NEO4J_PASSWORD"),
                    neo4j_database=str(neo4j.get("database", "neo4j") or "neo4j"),
                    ensure_schema=_bool(neo4j.get("ensure_schema"), True),
                )
            ),
            workflows=WorkflowRuntimeConfig(
                persist_state=_bool(workflows.get("persist_state"), True),
                emit_progress_events=_bool(workflows.get("emit_progress_events"), True),
            ),
            raw=data,
        )

    @classmethod
    def from_file(cls, path: str | Path = "config.json") -> "PaperOSRuntimeConfig":
        path = Path(path)
        text = path.read_text(encoding="utf-8")
        if path.suffix.lower() == ".json":
            return cls.from_mapping(json.loads(text))
        try:
            import yaml  # type: ignore
        except Exception as exc:
            raise RuntimeError("Reading YAML config requires pyyaml") from exc
        return cls.from_mapping(yaml.safe_load(text) or {})

    def to_legacy_config(self) -> PaperOSConfig:
        storage_cfg = StorageConfig(
            enabled=self.storage.enabled,
            root_dir=self.paths.output_path,
            database_path=self.paths.database_path,
            object_dir=self.paths.object_dir,
            auto_init=self.storage.auto_init,
            sqlite_timeout_seconds=self.storage.sqlite_timeout_seconds,
            sqlite_busy_timeout_ms=self.storage.sqlite_busy_timeout_ms,
            sqlite_journal_mode=self.storage.sqlite_journal_mode,
            sqlite_synchronous=self.storage.sqlite_synchronous,
            grobid_base_url=self.document.grobid_base_url,
            grobid_timeout_seconds=self.document.grobid_timeout_seconds,
            vector_backend=self.storage.vector_backend,
            vector_table_name=self.storage.vector_table_name,
        )
        return PaperOSConfig(
            general=GeneralConfig(
                default_provider_id=self.providers.llm_default,
                debug=self.runtime.debug,
            ),
            query_analyzer=QueryAnalyzerConfig(
                enabled=True,
                provider_id=self.providers.llm_query_analyzer or self.providers.llm_default,
            ),
            crawler=CrawlerConfig(),
            search_policy=SearchPolicyConfig(
                enable_fulltext_verify=True,
                max_pdf_size_mb=self.acquisition.max_pdf_size_mb,
                download_timeout_seconds=self.acquisition.download_timeout_seconds,
            ),
            core_api=CoreAPIConfig(),
            storage=storage_cfg,
            rag=RagConfig(
                embedding_provider_id=self.providers.embedding_default,
                embedding_batch_size=self.providers.embedding_batch_size,
                vector_table_name=self.storage.vector_table_name,
            ),
        )


def _section(raw: Mapping[str, Any], key: str) -> dict[str, Any]:
    value = raw.get(key, {})
    return dict(value) if isinstance(value, Mapping) else {}


def _bool(value: Any, default: bool) -> bool:
    if value is None:
        return default
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "on", "enabled"}
    return bool(value)


def _int(value: Any, default: int, *, minimum: int | None = None) -> int:
    try:
        out = int(value)
    except Exception:
        out = default
    return max(minimum, out) if minimum is not None else out
