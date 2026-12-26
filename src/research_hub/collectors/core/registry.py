"""Connector registry: loads configs/sources.yaml, merges global defaults, and instantiates connectors."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from research_hub.collectors.connectors.dm import DmMarketConnector
from research_hub.collectors.connectors.fxbaogao import FxbaogaoBrowserConnector
from research_hub.collectors.connectors.market import (
    CfetsRatesConnector,
    ChinaBondYieldConnector,
    EastmoneyKlineConnector,
    EastmoneyMacroConnector,
    SinaFuturesConnector,
)
from research_hub.collectors.connectors.media import (
    BilibiliMediaConnector,
    YoutubeMediaConnector,
)
from research_hub.collectors.connectors.news import (
    ClsTelegraphConnector,
    Eastmoney724Connector,
    Jin10FlashConnector,
    Sina724Connector,
    WscnLivesConnector,
)
from research_hub.collectors.connectors.policy import (
    Cf40PolicyConnector,
    GovJsonApiPolicyConnector,
    PbocPolicyConnector,
    StaticListPolicyConnector,
    WikisourceGwrConnector,
)
from research_hub.collectors.connectors.reports import (
    ArxivPaperConnector,
    CninfoAnnouncementConnector,
    EastmoneyReportConnector,
    GlobalCentralBankRssConnector,
    LocalInboxConnector,
    SseBondAnnouncementConnector,
)
from research_hub.collectors.connectors.wechat import WechatWereadConnector
from research_hub.collectors.core.base import BaseConnector
from research_hub.collectors.core.http import HttpClient
from research_hub.common.config import HubConfig, load_config

CONNECTOR_CLASSES: dict[str, type[BaseConnector]] = {
    # Policy (Tier 1-A)
    "static_list_policy": StaticListPolicyConnector,
    "gov_json_api": GovJsonApiPolicyConnector,
    "pboc_policy": PbocPolicyConnector,
    "cf40_policy": Cf40PolicyConnector,
    "wikisource_gwr": WikisourceGwrConnector,
    # Reports & Announcements (Tier 1-B)
    "eastmoney_reports": EastmoneyReportConnector,
    "cninfo_announcements": CninfoAnnouncementConnector,
    "sse_bonds": SseBondAnnouncementConnector,
    "global_cb_rss": GlobalCentralBankRssConnector,
    "arxiv_papers": ArxivPaperConnector,
    "local_inbox": LocalInboxConnector,
    # News Flash (Tier 1-C)
    "cls_telegraph": ClsTelegraphConnector,
    "wscn_lives": WscnLivesConnector,
    "jin10_flash": Jin10FlashConnector,
    "eastmoney_724": Eastmoney724Connector,
    "sina_724": Sina724Connector,
    # Market Data (Tier 1-D)
    "eastmoney_kline": EastmoneyKlineConnector,
    "sina_futures": SinaFuturesConnector,
    "eastmoney_macro": EastmoneyMacroConnector,
    "cfets_rates": CfetsRatesConnector,
    "chinabond_yield": ChinaBondYieldConnector,
    # Authenticated / Media / DM (Tier 2)
    "fxbaogao_browser": FxbaogaoBrowserConnector,
    "wechat_weread": WechatWereadConnector,
    "bilibili_media": BilibiliMediaConnector,
    "youtube_media": YoutubeMediaConnector,
    "dm_market": DmMarketConnector,
}

_GLOBAL_INHERITED_KEYS = (
    "timezone",
    "user_agent",
    "bot_user_agent",
    "proxy_mode",
    "proxy_url",
    "rate_limit_sec",
    "jitter_sec",
    "max_retries",
    "backoff_base_sec",
    "request_timeout_sec",
    "respect_robots",
    "incremental_buffer_days",
)


class ConnectorRegistry:
    """Configuration-driven catalog and factory for all Pillar 1 connectors."""

    def __init__(self, raw_cfg: dict[str, Any], hub_cfg: HubConfig) -> None:
        self.raw_cfg = raw_cfg
        self.hub_cfg = hub_cfg
        self.global_cfg: dict[str, Any] = dict(raw_cfg.get("global") or {})
        self.sources_cfg: dict[str, dict[str, Any]] = dict(raw_cfg.get("sources") or {})

    def list_sources(
        self,
        *,
        group: str | None = None,
        enabled_only: bool = False,
    ) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for sid, scfg in self.sources_cfg.items():
            enabled = bool(scfg.get("enabled", True))
            if enabled_only and not enabled:
                continue
            sgroup = str(scfg.get("group") or "")
            if group and sgroup != group:
                continue
            conn_key = str(scfg.get("connector") or "")
            cls = CONNECTOR_CLASSES.get(conn_key)
            out.append(
                {
                    "source_id": sid,
                    "name": str(scfg.get("name") or sid),
                    "group": sgroup,
                    "connector": conn_key,
                    "source_type": cls.source_type if cls else "report",
                    "auth_mode": str(scfg.get("auth_mode") or (cls.auth_mode if cls else "none")),
                    "enabled": enabled,
                    "blocked_reason": str(scfg.get("blocked_reason") or ""),
                    "alternative": str(scfg.get("alternative") or ""),
                    "notes": str(scfg.get("notes") or ""),
                }
            )
        return out

    def merged_source_cfg(self, source_id: str) -> dict[str, Any]:
        if source_id not in self.sources_cfg:
            raise KeyError(f"Unknown source_id: {source_id}")
        merged = dict(self.sources_cfg[source_id])
        for key in _GLOBAL_INHERITED_KEYS:
            if key not in merged and key in self.global_cfg:
                merged[key] = self.global_cfg[key]
        if "backfill_since" not in merged and "default_backfill_since" in self.global_cfg:
            merged["backfill_since"] = self.global_cfg["default_backfill_since"]
        return merged

    def resolve_source_ids(
        self,
        *,
        sources: list[str] | None = None,
        group: str | None = None,
        enabled_only: bool = True,
    ) -> list[str]:
        if sources:
            resolved: list[str] = []
            for item in sources:
                for token in str(item).split(","):
                    sid = token.strip()
                    if sid:
                        if sid not in self.sources_cfg:
                            raise KeyError(f"Unknown source_id: {sid}")
                        resolved.append(sid)
            return resolved
        return [
            item["source_id"]
            for item in self.list_sources(group=group, enabled_only=enabled_only)
        ]

    def build(self, source_id: str, *, http: HttpClient | None = None) -> BaseConnector:
        scfg = self.merged_source_cfg(source_id)
        if not scfg.get("enabled", True):
            reason = scfg.get("blocked_reason") or "source is disabled in configs/sources.yaml"
            alt = scfg.get("alternative") or ""
            raise ValueError(f"Source '{source_id}' is disabled: {reason}" + (f" (Alternative: {alt})" if alt else ""))
        conn_key = str(scfg.get("connector") or "")
        cls = CONNECTOR_CLASSES.get(conn_key)
        if cls is None:
            raise ValueError(f"Unknown connector '{conn_key}' for source '{source_id}'")
        return cls(
            source_id=source_id,
            source_cfg=scfg,
            hub_cfg=self.hub_cfg,
            http=http,
        )


def load_registry(
    *,
    sources_yaml: Path | str | None = None,
    hub_cfg: HubConfig | None = None,
) -> ConnectorRegistry:
    cfg = hub_cfg or load_config()
    yaml_path = Path(sources_yaml) if sources_yaml else (cfg.configs_dir / "sources.yaml")
    if not yaml_path.is_file():
        raise FileNotFoundError(f"Sources configuration not found: {yaml_path}")
    with yaml_path.open("r", encoding="utf-8") as f:
        raw = yaml.safe_load(f) or {}
    return ConnectorRegistry(raw, cfg)
