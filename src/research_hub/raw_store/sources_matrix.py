"""Source infrastructure launch matrix combining configs/sources.yaml with catalog.db live telemetry."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from research_hub.raw_store.store import RawStore

_AUTH_MODES_NEEDING_SETUP = {"cookie", "browser_sso", "token", "login", "api_key", "oauth"}


def build_sources_matrix(store: RawStore, sources_yaml_path: Path | None = None) -> dict[str, Any]:
    """Return unified status matrix of configured collectors + live catalog.db counts + runs & quarantine."""
    yaml_path = sources_yaml_path or (store.config.configs_dir / "sources.yaml")
    configured: dict[str, dict[str, Any]] = {}
    if yaml_path.is_file():
        loaded = yaml.safe_load(yaml_path.read_text(encoding="utf-8")) or {}
        if isinstance(loaded.get("sources"), dict):
            configured = loaded["sources"]

    stats = store.stats()
    by_source_map: dict[str, dict[str, Any]] = {}
    wechat_agg = {"count": 0, "bytes": 0, "min_date": "", "max_date": "", "last_ingested_at": ""}

    for row in stats["by_source"]:
        sid = row["source_id"]
        by_source_map[sid] = row
        if row["source_type"] == "wechat":
            wechat_agg["count"] += row["count"]
            wechat_agg["bytes"] += row["bytes"]
            if row["min_date"] and (not wechat_agg["min_date"] or row["min_date"] < wechat_agg["min_date"]):
                wechat_agg["min_date"] = row["min_date"]
            if row["max_date"] and row["max_date"] > wechat_agg["max_date"]:
                wechat_agg["max_date"] = row["max_date"]
            if row["last_ingested_at"] and row["last_ingested_at"] > wechat_agg["last_ingested_at"]:
                wechat_agg["last_ingested_at"] = row["last_ingested_at"]

    entries: list[dict[str, Any]] = []
    matched_catalog_ids: set[str] = set()

    for sid, scfg in configured.items():
        if not isinstance(scfg, dict):
            continue
        enabled = bool(scfg.get("enabled", True))
        auth_mode = str(scfg.get("auth_mode") or "none").strip().lower()
        group = str(scfg.get("group") or "other").strip()
        connector = str(scfg.get("connector") or "").strip()
        name = str(scfg.get("name") or sid).strip()
        notes = str(scfg.get("notes") or "").strip()
        blocked_reason = str(scfg.get("blocked_reason") or "").strip()
        alternative = str(scfg.get("alternative") or "").strip()

        cat_row = by_source_map.get(sid)
        if cat_row is not None:
            matched_catalog_ids.add(sid)
            count = int(cat_row["count"])
            size_bytes = int(cat_row["bytes"])
            min_date = cat_row["min_date"] or ""
            max_date = cat_row["max_date"] or ""
            last_ingested = cat_row["last_ingested_at"] or ""
        elif sid == "wechat_weread" and wechat_agg["count"] > 0:
            count = wechat_agg["count"]
            size_bytes = wechat_agg["bytes"]
            min_date = wechat_agg["min_date"]
            max_date = wechat_agg["max_date"]
            last_ingested = wechat_agg["last_ingested_at"]
        else:
            count = 0
            size_bytes = 0
            min_date = ""
            max_date = ""
            last_ingested = ""

        # Classify launch status
        if not enabled and auth_mode not in _AUTH_MODES_NEEDING_SETUP:
            launch_status = "blocked"
        elif auth_mode in _AUTH_MODES_NEEDING_SETUP and count == 0:
            launch_status = "needs_auth_or_tool"
        elif auth_mode in _AUTH_MODES_NEEDING_SETUP and not enabled:
            launch_status = "needs_auth_or_tool"
        elif count > 0:
            launch_status = "active_with_data"
        elif enabled:
            launch_status = "ready_not_run"
        else:
            launch_status = "blocked"

        entries.append(
            {
                "source_id": sid,
                "name": name,
                "group": group,
                "connector": connector,
                "enabled": enabled,
                "auth_mode": auth_mode,
                "launch_status": launch_status,
                "origin": "configured",
                "count": count,
                "bytes": size_bytes,
                "min_date": min_date,
                "max_date": max_date,
                "last_ingested_at": last_ingested,
                "notes": notes,
                "blocked_reason": blocked_reason,
                "alternative": alternative,
            }
        )

    # Also include legacy / dynamic sources present in catalog.db (e.g., wind_legacy, fxbaogao_legacy, per-account wechat)
    catalog_only: list[dict[str, Any]] = []
    for row in stats["by_source"]:
        sid = row["source_id"]
        if sid in matched_catalog_ids:
            continue
        catalog_only.append(
            {
                "source_id": sid,
                "name": row["source_name"],
                "group": row["source_type"],
                "connector": "migrated_or_dynamic",
                "enabled": True,
                "auth_mode": "none",
                "launch_status": "active_with_data",
                "origin": "catalog_only",
                "count": int(row["count"]),
                "bytes": int(row["bytes"]),
                "min_date": row["min_date"] or "",
                "max_date": row["max_date"] or "",
                "last_ingested_at": row["last_ingested_at"] or "",
                "notes": "存量冷启动迁移或动态发现信源",
                "blocked_reason": "",
                "alternative": "",
            }
        )

    status_counts = {
        "active_with_data": sum(1 for e in entries if e["launch_status"] == "active_with_data"),
        "ready_not_run": sum(1 for e in entries if e["launch_status"] == "ready_not_run"),
        "needs_auth_or_tool": sum(1 for e in entries if e["launch_status"] == "needs_auth_or_tool"),
        "blocked": sum(1 for e in entries if e["launch_status"] == "blocked"),
        "catalog_only_sources": len(catalog_only),
    }

    return {
        "summary": {
            "total_configured": len(entries),
            **status_counts,
            "total_raw_items": stats["total_items"],
            "total_raw_bytes": stats["total_bytes"],
            "quarantine_open": stats["quarantine_open"],
            "quarantine_total": stats["quarantine_total"],
            "quarantine_by_reason": stats["quarantine_by_reason"],
        },
        "sources": entries,
        "catalog_only_sources": catalog_only,
        "recent_runs": store.catalog.list_runs(limit=30),
    }
