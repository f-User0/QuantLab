"""Full ingestion infrastructure status matrix combining sources.yaml, doctor, and Pillar 2 catalog.db."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any, Literal

from research_hub.collectors.connectors.fxbaogao import doctor_fxbaogao
from research_hub.collectors.core.auth import doctor_environment
from research_hub.collectors.core.registry import load_registry
from research_hub.common.config import HubConfig, load_config

StatusBucket = Literal[
    "active_with_data",       # 🟢 已启动并已有入库数据
    "ready_not_started",      # 🔵 已打通就绪、尚未首次启动
    "needs_auth_or_setup",    # 🟡 需用户登录态 / 工具配置（未启动或仅存历史迁移）
    "blocked_or_replaced",    # 🔴 实测受限/已替代
]


def query_catalog_source_stats(catalog_db: Path) -> dict[str, dict[str, Any]]:
    """Read-only SQLite summary of latest raw_items grouped by source_id."""
    if not catalog_db.is_file():
        return {}
    conn = sqlite3.connect(f"file:{catalog_db}?mode=ro", uri=True)
    try:
        rows = conn.execute(
            """
            SELECT source_id, source_type, COUNT(*), MAX(publish_date), MAX(ingested_at)
            FROM raw_items
            WHERE is_latest = 1
            GROUP BY source_id, source_type
            """
        ).fetchall()
    except sqlite3.Error:
        return {}
    finally:
        conn.close()

    stats: dict[str, dict[str, Any]] = {}
    for sid, stype, cnt, max_pub, max_ing in rows:
        stats[str(sid)] = {
            "source_type": str(stype or ""),
            "count": int(cnt or 0),
            "latest_publish_date": str(max_pub or ""),
            "latest_ingested_at": str(max_ing or ""),
        }
    return stats


def _auth_readiness_note(
    source_id: str,
    auth_mode: str,
    env_doc: dict[str, Any],
    fxb_doc: dict[str, Any],
) -> tuple[bool, str]:
    """Return (is_session_ready, human_note) for interactive/tool-dependent sources."""
    if source_id == "fxbaogao":
        cdp_ok = bool(fxb_doc["mode_1_cdp"]["reachable"])
        ss_ok = bool(fxb_doc.get("storage_state_logged_in"))
        ss_cnt = int(fxb_doc.get("storage_state_cookie_count", 0))
        prof_ok = bool(fxb_doc["mode_2_persistent_profile"]["initialized"])
        dl_cnt = int(fxb_doc["mode_3_downloads_sync"]["matching_pdf_count"])
        if cdp_ok:
            return True, f"CDP 9222 已连通（Downloads PDF={dl_cnt}）"
        if ss_ok:
            return True, f"fxbaogao_storage_state.json 登录态已就绪（{ss_cnt} cookies，支持无锁并发；Downloads PDF={dl_cnt}）"
        if prof_ok:
            return True, f"专属 Chrome Profile 已登录（Downloads PDF={dl_cnt}）"
        return False, f"待启用：运行 `rhub ingest fxbaogao login` 或开 Chrome 9222 端口或 `sync-downloads`（当前 Downloads 匹配={dl_cnt}）"

    if source_id == "wechat_weread":
        wr_info = env_doc["sessions"]["wechat_weread"]
        ready = bool(wr_info["configured"])
        return (
            ready,
            f"weread_session.json 登录态已就绪（{wr_info.get('cookie_count', 0)} cookies）"
            if ready
            else "需运行 `rhub ingest login wechat` 扫码并在 App 重关注",
        )

    if source_id == "dm_market":
        prof_ok = bool(env_doc["sessions"]["dm_chrome_profile"]["exists"])
        dm_ss = env_doc["sessions"].get("dm_storage_state") or {}
        ss_ok = bool(dm_ss.get("logged_in_hint"))
        if ss_ok:
            return True, f"dm_storage_state.json 登录态已就绪（{dm_ss.get('cookie_count', 0)} cookies）"
        if prof_ok:
            return True, "DM Chrome Profile 已就绪"
        return False, "需运行 `rhub ingest login dm` 完成本机 Chrome 单点登录"

    if source_id == "bilibili_media":
        has_ffmpeg = bool(env_doc.get("ffmpeg_cli"))
        bili_info = env_doc["sessions"]["bilibili_cookie"]
        has_cookie = bool(bili_info["configured"])
        missing = []
        if not has_ffmpeg:
            missing.append("缺 ffmpeg (`brew install ffmpeg`)")
        if not has_cookie:
            missing.append("未配 BILIBILI_COOKIE_FILE 或 data/state/bilibili_cookies.json（充电/AI字幕需要）")
        if not missing:
            return True, f"B站 Cookie 与 ffmpeg 均就绪（{bili_info.get('cookie_count', 0)} cookies）"
        return False, "；".join(missing)

    if source_id == "youtube_media":
        has_ffmpeg = bool(env_doc.get("ffmpeg_cli"))
        return has_ffmpeg, ("yt-dlp + ffmpeg 就绪" if has_ffmpeg else "yt-dlp 已就绪，但缺 ffmpeg (`brew install ffmpeg`)")

    return (auth_mode in ("none", "local_fs")), ""


def build_status_matrix(
    cfg: HubConfig | None = None,
    *,
    sources_yaml: Path | str | None = None,
    group: str | None = None,
) -> dict[str, Any]:
    """Build structured status matrix across all configured sources + legacy catalog rollups."""
    hub_cfg = cfg or load_config()
    reg = load_registry(sources_yaml=sources_yaml, hub_cfg=hub_cfg)
    db_stats = query_catalog_source_stats(hub_cfg.catalog_db_path)
    env_doc = doctor_environment(hub_cfg)
    fxb_doc = doctor_fxbaogao(hub_cfg.state_dir)

    # Aggregate legacy/migrated prefixes for helpful transparency
    wechat_legacy_cnt = sum(v["count"] for k, v in db_stats.items() if k.startswith("wechat_"))
    wechat_legacy_latest = max(
        (v["latest_publish_date"] for k, v in db_stats.items() if k.startswith("wechat_") and v["latest_publish_date"]),
        default="",
    )
    fxb_legacy_cnt = (db_stats.get("fxbaogao_legacy") or {}).get("count", 0)

    entries: list[dict[str, Any]] = []
    counts_by_bucket: dict[StatusBucket, int] = {
        "active_with_data": 0,
        "ready_not_started": 0,
        "needs_auth_or_setup": 0,
        "blocked_or_replaced": 0,
    }

    for src in reg.list_sources(group=group, enabled_only=False):
        sid = src["source_id"]
        st = db_stats.get(sid) or {"count": 0, "latest_publish_date": "", "latest_ingested_at": ""}
        cnt = st["count"]
        latest_pub = st["latest_publish_date"]
        note_parts: list[str] = []

        if not src["enabled"]:
            bucket: StatusBucket = "blocked_or_replaced"
            note_parts.append(src["blocked_reason"])
            if src["alternative"]:
                note_parts.append(f"替代：{src['alternative']}")
        else:
            session_ready, auth_note = _auth_readiness_note(sid, src["auth_mode"], env_doc, fxb_doc)
            if sid == "wechat_weread" and wechat_legacy_cnt > 0:
                note_parts.append(f"含历史迁入公众号文章 {wechat_legacy_cnt} 篇 (最新 {wechat_legacy_latest})")
            if sid == "fxbaogao" and fxb_legacy_cnt > 0:
                note_parts.append(f"含历史迁入 PDF {fxb_legacy_cnt} 篇 (fxbaogao_legacy)")

            if cnt > 0:
                bucket = "active_with_data"
                if auth_note:
                    note_parts.append(auth_note)
            elif not session_ready:
                bucket = "needs_auth_or_setup"
                if auth_note:
                    note_parts.append(auth_note)
            else:
                bucket = "ready_not_started"
                if auth_note:
                    note_parts.append(auth_note)
                note_parts.append("已就绪，可随时 `rhub ingest run --source " + sid + "` 启动")

        counts_by_bucket[bucket] += 1
        entries.append(
            {
                "source_id": sid,
                "name": src["name"],
                "group": src["group"],
                "source_type": src["source_type"],
                "auth_mode": src["auth_mode"],
                "bucket": bucket,
                "records_count": cnt,
                "latest_publish_date": latest_pub,
                "note": " | ".join(p for p in note_parts if p),
            }
        )

    total_catalog_records = sum(v["count"] for v in db_stats.values())
    return {
        "catalog_db": str(hub_cfg.catalog_db_path),
        "total_catalog_records": total_catalog_records,
        "summary": counts_by_bucket,
        "entries": entries,
    }
