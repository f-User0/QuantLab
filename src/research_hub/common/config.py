"""Centralized configuration and directory path resolution."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field


def _find_project_root(start: Path | None = None) -> Path:
    cur = (start or Path.cwd()).resolve()
    for candidate in (cur, *cur.parents):
        if (candidate / "pyproject.toml").is_file():
            return candidate
    return cur


class WebConfig(BaseModel):
    host: str = "127.0.0.1"
    port: int = 8765


class QualityConfig(BaseModel):
    min_chars_wechat: int = 60
    min_chars_policy: int = 60
    min_chars_news: int = 12
    max_garble_ratio: float = 0.03
    auto_refresh_views: bool = True


class ETLConfig(BaseModel):
    pdf_enable_ocr: bool = True
    pdf_enable_vlm: bool = False
    pdf_ocr_workers: int = 8
    default_llm_model: str = "deepseek-chat"
    trad_to_simp: bool = True


class HubConfig(BaseModel):
    project_root: Path
    data_root: Path
    timezone: str = "+08:00"
    web: WebConfig = Field(default_factory=WebConfig)
    quality: QualityConfig = Field(default_factory=QualityConfig)
    etl: ETLConfig = Field(default_factory=ETLConfig)

    @property
    def inbox_dir(self) -> Path:
        return self.data_root / "inbox"

    @property
    def raw_dir(self) -> Path:
        return self.data_root / "raw"

    @property
    def quarantine_dir(self) -> Path:
        return self.data_root / "quarantine"

    @property
    def catalog_dir(self) -> Path:
        return self.data_root / "catalog"

    @property
    def catalog_db_path(self) -> Path:
        return self.catalog_dir / "catalog.db"

    @property
    def catalog_views_dir(self) -> Path:
        return self.catalog_dir / "views"

    @property
    def curated_dir(self) -> Path:
        return self.data_root / "curated"

    @property
    def state_dir(self) -> Path:
        return self.data_root / "state"

    @property
    def configs_dir(self) -> Path:
        return self.project_root / "configs"

    def ensure_dirs(self) -> None:
        for d in (
            self.data_root,
            self.inbox_dir,
            self.raw_dir,
            self.quarantine_dir,
            self.catalog_dir,
            self.catalog_views_dir,
            self.curated_dir,
            self.state_dir,
        ):
            d.mkdir(parents=True, exist_ok=True)


def load_config(
    config_path: Path | str | None = None,
    data_root: Path | str | None = None,
) -> HubConfig:
    """Load HubConfig from configs/hub.yaml with RHUB_DATA_ROOT env override."""
    project_root = _find_project_root()
    cfg_file = Path(config_path) if config_path else (project_root / "configs" / "hub.yaml")
    raw: dict[str, Any] = {}
    if cfg_file.is_file():
        with cfg_file.open("r", encoding="utf-8") as f:
            raw = yaml.safe_load(f) or {}

    env_data_root = os.environ.get("RHUB_DATA_ROOT")
    resolved_data = data_root or env_data_root or raw.get("data_root", "data")
    data_path = Path(resolved_data)
    if not data_path.is_absolute():
        data_path = (project_root / data_path).resolve()

    return HubConfig(
        project_root=project_root,
        data_root=data_path,
        timezone=str(raw.get("timezone", "+08:00")),
        web=WebConfig(**(raw.get("web") or {})),
        quality=QualityConfig(**(raw.get("quality") or {})),
        etl=ETLConfig(**(raw.get("etl") or {})),
    )
