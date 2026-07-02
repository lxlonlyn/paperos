from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping


@dataclass(frozen=True)
class RuntimeSection:
    mode: str = "standalone"
    debug: bool = False


@dataclass(frozen=True)
class RuntimePathsConfig:
    root_dir: str = "data/paperos"
    tmp_dir: str = ""
    object_dir: str = ""
    database_path: str = ""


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
class WorkflowRuntimeConfig:
    persist_state: bool = True
    emit_progress_events: bool = True


@dataclass(frozen=True)
class PaperOSRuntimeConfig:
    runtime: RuntimeSection = field(default_factory=RuntimeSection)
    paths: RuntimePathsConfig = field(default_factory=RuntimePathsConfig)
    acquisition: AcquisitionConfig = field(default_factory=AcquisitionConfig)
    indexes: IndexesConfig = field(default_factory=IndexesConfig)
    workflows: WorkflowRuntimeConfig = field(default_factory=WorkflowRuntimeConfig)
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_mapping(cls, raw: Mapping[str, Any] | None) -> "PaperOSRuntimeConfig":
        data = dict(raw or {})
        runtime = _section(data, "runtime")
        paths = _section(data, "paths")
        acquisition = _section(data, "acquisition")
        indexes = _section(data, "indexes")
        graph = _section(indexes, "graph")
        neo4j = _section(graph, "neo4j")
        workflows = _section(data, "workflows")
        return cls(
            runtime=RuntimeSection(
                mode=str(runtime.get("mode", "standalone") or "standalone"),
                debug=_bool(runtime.get("debug"), False),
            ),
            paths=RuntimePathsConfig(
                root_dir=str(paths.get("root_dir", "data/paperos") or "data/paperos"),
                tmp_dir=str(paths.get("tmp_dir", "") or ""),
                object_dir=str(paths.get("object_dir", "") or ""),
                database_path=str(paths.get("database_path", "") or ""),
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
    def from_file(cls, path: str | Path) -> "PaperOSRuntimeConfig":
        path = Path(path)
        text = path.read_text(encoding="utf-8")
        if path.suffix.lower() == ".json":
            return cls.from_mapping(json.loads(text))
        try:
            import yaml  # type: ignore
        except Exception as exc:
            raise RuntimeError("Reading YAML config requires pyyaml") from exc
        return cls.from_mapping(yaml.safe_load(text) or {})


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

