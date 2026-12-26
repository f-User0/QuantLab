"""Real-data chart series builders for Pillar 2 v3 Workbench (`/api/charts/*`).

Produces clean, self-contained JSON series with graceful empty-state fallback:
  - build_market_curves(store):
      1. futures_5m:    10Y CGB futures 5m intraday close + volume from raw/market_data/eastmoney_kline/
      2. cn_us_yield:   China 10Y vs US 10Y treasury yields & spread from raw/market_data/eastmoney_macro/
      3. policy_tone:   Historical POLICY__tone pulse from curated/features/low_freq/freq=event/
  - build_charts_overview(store):
      - monthly_ingestion (last 12 active months)
      - domain_readiness (asset count, agnostic count, avg readiness per domain)
      - headline KPIs
"""

from __future__ import annotations

import collections
import csv
import json
import statistics
from pathlib import Path
from typing import Any

from research_hub.raw_store.assets import AssetRepository
from research_hub.raw_store.sources_matrix import build_sources_matrix
from research_hub.raw_store.store import RawStore


def _safe_float(val: Any) -> float | None:
    if val is None or val == "":
        return None
    try:
        v = float(val)
        return v if v == v else None  # guard NaN
    except (TypeError, ValueError):
        return None


def _latest_file(base_dir: Path, pattern: str) -> Path | None:
    if not base_dir.is_dir():
        return None
    candidates = sorted(base_dir.rglob(pattern), key=lambda p: (p.stat().st_mtime, p.name), reverse=True)
    return candidates[0] if candidates else None


def _load_futures_5m(store: RawStore, max_points: int = 240) -> dict[str, Any]:
    kline_root = store.config.raw_dir / "market_data" / "eastmoney_kline"
    target = (
        _latest_file(kline_root / "kline_5m", "*.csv")
        or _latest_file(kline_root / "kline_1m", "*.csv")
        or _latest_file(kline_root / "kline_1d", "*.csv")
    )
    empty = {
        "id": "futures_5m",
        "title": "10Y 国债期货 5 分钟走势",
        "subtitle": "暂无东财国债期货 K 线快照（运行 `rhub ingest run --source eastmoney_kline` 后自动呈现）",
        "unit": "元",
        "available": False,
        "source_file": "",
        "latest": None,
        "change": None,
        "change_pct": None,
        "points": [],
    }
    if target is None:
        return empty

    raw_rows: list[dict[str, Any]] = []
    try:
        with target.open("r", encoding="utf-8-sig", errors="replace", newline="") as f:
            reader = csv.DictReader(f)
            for r in reader:
                dt = str(r.get("datetime") or r.get("date") or r.get("time") or "").strip()
                c = _safe_float(r.get("close"))
                if not dt or c is None or c <= 0:
                    continue
                raw_rows.append(
                    {
                        "t": dt,
                        "o": _safe_float(r.get("open")) or c,
                        "h": _safe_float(r.get("high")) or c,
                        "l": _safe_float(r.get("low")) or c,
                        "c": c,
                        "v": _safe_float(r.get("volume")) or 0.0,
                    }
                )
    except Exception:
        return empty

    if not raw_rows:
        return empty

    # Anchor to the median of the most recent 3 bars so historical exchange-roll scaling glitches
    # (even if they outnumber normal intraday bars) are cleanly excluded.
    tail_closes = [r["c"] for r in raw_rows[-min(len(raw_rows), 3) :]]
    anchor = statistics.median(tail_closes)
    cleaned = [r for r in raw_rows if anchor / 3.0 <= r["c"] <= anchor * 3.0]
    if not cleaned:
        cleaned = raw_rows

    points = cleaned[-max_points:]
    first_c = points[0]["c"]
    last_c = points[-1]["c"]
    change = round(last_c - first_c, 4)
    change_pct = round((change / first_c) * 100.0, 3) if first_c else 0.0

    rel = ""
    try:
        rel = target.resolve().relative_to(store.data_root.resolve()).as_posix()
    except ValueError:
        rel = target.name

    return {
        "id": "futures_5m",
        "title": "10Y 国债期货主连 · 5 分钟高频曲线",
        "subtitle": f"最近 {len(points)} 根 K 线（{points[0]['t']} 至 {points[-1]['t']}）· 自动过滤异常缩放点",
        "unit": "元",
        "available": True,
        "source_file": rel,
        "latest": round(last_c, 3),
        "change": change,
        "change_pct": change_pct,
        "points": points,
    }


def _load_cn_us_yield(store: RawStore, max_points: int = 240) -> dict[str, Any]:
    macro_root = store.config.raw_dir / "market_data" / "eastmoney_macro" / "treasury_yield_cn_us"
    target = _latest_file(macro_root, "*.json")
    empty = {
        "id": "cn_us_yield",
        "title": "中美国债 10Y 收益率与利差",
        "subtitle": "暂无中美国债收益率数据（运行 `rhub ingest run --source eastmoney_macro` 后自动呈现）",
        "unit": "%",
        "available": False,
        "source_file": "",
        "latest_cn10y": None,
        "latest_us10y": None,
        "latest_spread_bp": None,
        "points": [],
    }
    if target is None:
        return empty

    try:
        payload = json.loads(target.read_text(encoding="utf-8"))
    except Exception:
        return empty
    if not isinstance(payload, list) or not payload:
        return empty

    parsed: list[dict[str, Any]] = []
    for row in payload:
        if not isinstance(row, dict):
            continue
        dt = str(row.get("SOLAR_DATE") or row.get("TRADE_DATE") or row.get("date") or "")[:10]
        if not dt:
            continue
        cn10 = _safe_float(row.get("EMM00166466") if "EMM00166466" in row else row.get("cn10y"))
        us10 = _safe_float(row.get("EMG00001310") if "EMG00001310" in row else row.get("us10y"))
        cn2 = _safe_float(row.get("EMM00588704") if "EMM00588704" in row else row.get("cn2y"))
        us2 = _safe_float(row.get("EMG00001306") if "EMG00001306" in row else row.get("us2y"))
        if cn10 is None and us10 is None:
            continue
        spread = round(cn10 - us10, 4) if (cn10 is not None and us10 is not None) else None
        parsed.append(
            {
                "t": dt,
                "cn10y": round(cn10, 4) if cn10 is not None else None,
                "us10y": round(us10, 4) if us10 is not None else None,
                "cn2y": round(cn2, 4) if cn2 is not None else None,
                "us2y": round(us2, 4) if us2 is not None else None,
                "spread": spread,
            }
        )

    parsed.sort(key=lambda x: x["t"])
    # Forward-fill single-side holiday gaps cleanly for continuous dual-line rendering
    last_cn = last_us = None
    filled: list[dict[str, Any]] = []
    for p in parsed:
        if p["cn10y"] is not None:
            last_cn = p["cn10y"]
        if p["us10y"] is not None:
            last_us = p["us10y"]
        if last_cn is None or last_us is None:
            continue
        filled.append(
            {
                "t": p["t"],
                "cn10y": last_cn,
                "us10y": last_us,
                "cn2y": p["cn2y"],
                "us2y": p["us2y"],
                "spread": round(last_cn - last_us, 4),
            }
        )

    if not filled:
        return empty

    points = filled[-max_points:]
    last = points[-1]
    rel = ""
    try:
        rel = target.resolve().relative_to(store.data_root.resolve()).as_posix()
    except ValueError:
        rel = target.name

    return {
        "id": "cn_us_yield",
        "title": "中美国债 10Y 收益率与利差走势",
        "subtitle": f"近 {len(points)} 个交易日（{points[0]['t']} 至 {points[-1]['t']}）· 阴影区域为中美 10Y 利差",
        "unit": "%",
        "available": True,
        "source_file": rel,
        "latest_cn10y": round(last["cn10y"], 3),
        "latest_us10y": round(last["us10y"], 3),
        "latest_spread_bp": round((last["cn10y"] - last["us10y"]) * 100.0, 1),
        "points": points,
    }


def _load_policy_tone(store: RawStore, max_points: int = 120) -> dict[str, Any]:
    event_dir = store.config.curated_dir / "features" / "low_freq" / "freq=event"
    empty = {
        "id": "policy_tone",
        "title": "宏观政策语调脉冲曲线",
        "subtitle": "暂无政策语调特征（运行模块三事件特征流水线后自动呈现）",
        "unit": "指数",
        "available": False,
        "series_id": "",
        "latest": None,
        "points": [],
    }
    if not event_dir.is_dir():
        return empty

    pq_files = sorted(event_dir.rglob("*.parquet"))
    if not pq_files:
        return empty

    try:
        import pandas as pd

        frames = [pd.read_parquet(p) for p in pq_files]
        df = pd.concat(frames, ignore_index=True)
    except Exception:
        return empty

    if df.empty or "series_id" not in df.columns or "obs_date" not in df.columns or "value" not in df.columns:
        return empty

    available_series = set(df["series_id"].dropna().astype(str).unique())
    chosen = "POLICY__tone" if "POLICY__tone" in available_series else (
        next((s for s in sorted(available_series) if "tone" in s.lower()), None)
        or next((s for s in sorted(available_series) if s.startswith("POLICY__")), None)
    )
    if not chosen:
        return empty

    sub = df[df["series_id"] == chosen].copy()
    sub["ym"] = sub["obs_date"].astype(str).str.slice(0, 7)
    sub = sub[sub["ym"].str.match(r"^\d{4}-\d{2}$")]
    sub["value"] = pd.to_numeric(sub["value"], errors="coerce")
    sub = sub.dropna(subset=["value"])
    if sub.empty:
        return empty

    grouped = (
        sub.groupby("ym", as_index=False)
        .agg(value=("value", "mean"), count=("value", "count"))
        .sort_values("ym")
    )
    records = grouped.tail(max_points).to_dict("records")
    points = [
        {"t": str(r["ym"]), "value": round(float(r["value"]), 3), "count": int(r["count"])}
        for r in records
    ]
    latest_val = points[-1]["value"] if points else None

    return {
        "id": "policy_tone",
        "title": f"宏观政策语调脉冲（{chosen}）",
        "subtitle": f"按月聚合均值（{points[0]['t']} 至 {points[-1]['t']}，共 {len(points)} 个月）· 正值偏收紧（利率上行） / 负值偏宽松（利率下行）",
        "unit": "语调值",
        "available": True,
        "series_id": chosen,
        "latest": latest_val,
        "points": points,
    }


def build_market_curves(store: RawStore) -> dict[str, Any]:
    """Return all 3 real-data visualization curves for the Charts & Context tab."""
    return {
        "futures_5m": _load_futures_5m(store),
        "cn_us_yield": _load_cn_us_yield(store),
        "policy_tone": _load_policy_tone(store),
    }


def build_charts_overview(store: RawStore) -> dict[str, Any]:
    """Return 12-month ingestion trend, domain readiness breakdown, and quiet summary counters."""
    stats = store.stats()
    asset_repo = AssetRepository(store)
    all_assets = asset_repo.load_all(include_audit_queue=False)
    matrix = build_sources_matrix(store)

    # 1. Last 12 valid publish months (chronological ascending for line/area chart)
    valid_months = [m for m in stats["by_month"] if m["month"] != "unknown" and len(m["month"]) == 7]
    valid_months_asc = sorted(valid_months, key=lambda x: x["month"])[-12:]

    # Breakdown by source_type for those 12 months
    month_set = {m["month"] for m in valid_months_asc}
    month_type_counts: dict[str, dict[str, int]] = {
        m["month"]: {"report": 0, "policy": 0, "wechat": 0, "news": 0, "other": 0}
        for m in valid_months_asc
    }
    if month_set:
        with store.catalog.connect() as conn:
            rows = conn.execute(
                """
                SELECT substr(publish_date, 1, 7) AS ym, source_type, COUNT(*) AS cnt
                FROM raw_items
                WHERE is_latest = 1 AND publish_date != ''
                GROUP BY ym, source_type
                """
            ).fetchall()
            for r in rows:
                ym = r["ym"]
                if ym in month_type_counts:
                    st = r["source_type"]
                    bucket = st if st in ("report", "policy", "wechat", "news") else "other"
                    month_type_counts[ym][bucket] += int(r["cnt"])

    monthly_ingestion = [
        {
            "month": m["month"],
            "total": int(m["count"]),
            "bytes": int(m["bytes"]),
            **month_type_counts.get(m["month"], {}),
        }
        for m in valid_months_asc
    ]

    # 2. Research asset domain breakdown with avg readiness & agnostic count
    dom_buckets: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
    for a in all_assets:
        dom_buckets[a["domain"] or "other"].append(a)

    domain_readiness = []
    for dom, items in sorted(dom_buckets.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        avg_r = sum(float(x.get("data_readiness_score") or 0.0) for x in items) / len(items)
        domain_readiness.append(
            {
                "domain": dom,
                "count": len(items),
                "agnostic_count": sum(1 for x in items if x.get("is_asset_agnostic")),
                "mlx_count": sum(1 for x in items if x.get("extractor_type") in ("local_mlx", "llm")),
                "avg_readiness": round(avg_r, 3),
            }
        )

    return {
        "headline": {
            "total_raw_items": stats["total_items"],
            "total_raw_bytes": stats["total_bytes"],
            "total_assets": len(all_assets),
            "mlx_assets": sum(1 for a in all_assets if a.get("extractor_type") in ("local_mlx", "llm")),
            "agnostic_assets": sum(1 for a in all_assets if a.get("is_asset_agnostic")),
            "active_sources": matrix["summary"]["active_with_data"],
            "ready_sources": matrix["summary"]["ready_not_run"],
            "needs_auth_sources": matrix["summary"]["needs_auth_or_tool"],
            "blocked_sources": matrix["summary"]["blocked"],
            "quarantine_open": stats["quarantine_open"],
        },
        "monthly_ingestion": monthly_ingestion,
        "domain_readiness": domain_readiness,
    }
