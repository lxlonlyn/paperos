from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .config import PaperOSRuntimeConfig


@dataclass(frozen=True)
class RuntimePaths:
    root_dir: Path
    tmp_dir: Path
    acquisition_tmp_dir: Path
    object_dir: Path
    index_dir: Path
    database_path: Path

    @classmethod
    def from_config(cls, cfg: PaperOSRuntimeConfig) -> "RuntimePaths":
        root_value = cfg.paths.output_path or cfg.paths.root_dir or "data"
        root = Path(root_value).expanduser().resolve()
        tmp = Path(cfg.paths.tmp_dir).expanduser().resolve() if cfg.paths.tmp_dir else root / "tmp"
        object_dir = (
            Path(cfg.paths.object_dir).expanduser().resolve()
            if cfg.paths.object_dir
            else root / "objects"
        )
        database_path = (
            Path(cfg.paths.database_path).expanduser().resolve()
            if cfg.paths.database_path
            else root / "paperos.sqlite3"
        )
        acquisition_subdir = Path(cfg.acquisition.tmp_subdir)
        acquisition_tmp = acquisition_subdir if acquisition_subdir.is_absolute() else root / acquisition_subdir
        return cls(
            root_dir=root,
            tmp_dir=tmp,
            acquisition_tmp_dir=acquisition_tmp,
            object_dir=object_dir,
            index_dir=root / "indexes",
            database_path=database_path,
        )

    def ensure_dirs(self) -> None:
        for path in [
            self.root_dir,
            self.tmp_dir,
            self.acquisition_tmp_dir,
            self.object_dir,
            self.index_dir,
            self.database_path.parent,
        ]:
            path.mkdir(parents=True, exist_ok=True)
