"""Unified SQLite WAL + FTS5 repository for Research Assets, Documents, Sources, and Prompts.

Lives inside `data/catalog/catalog.db` alongside Pillar 2 raw tables (`raw_items`,
`attachments`, `ingestion_runs`, `quarantine_log`, `etl_checkpoints`, `raw_items_fts`),
providing a single authoritative relational database for the decoupled REST API backend.
"""

from __future__ import annotations

import collections
import json
import os
import re
import sqlite3
from pathlib import Path
from typing import Any

import yaml

from research_hub.common.db_schema import ensure_unified_curated_tables

try:
    from research_hub.curated.quality_gates import compute_quality_tier
except ImportError:  # pragma: no cover - compatibility with older checkouts
    compute_quality_tier = None  # type: ignore[assignment]
from research_hub.common.utils import new_ulid, now_iso
from research_hub.raw_store.assets import (
    VALID_ASSET_CATEGORIES,
    VALID_VERIFICATION_STATUSES,
    _atomic_write_text,
    normalize_asset,
)
from research_hub.raw_store.store import RawStore

VALID_AUDIT_STATUSES = {"main", "approved", "archived", "audit_queue", "review_queue", "rejected"}
VALID_BATCH_ACTIONS = {"set_status", "reclassify", "archive", "export"}

ASSET_CLASS_ORDER: list[str] = [
    "a_share",
    "hk_equity",
    "commodity_futures",
    "index_derivatives",
    "rates_bond",
    "etf",
    "overseas_equity",
    "agnostic",
]

ASSET_CLASS_LABELS: dict[str, str] = {
    "agnostic": "通用 / 跨资产",
    "a_share": "A股 / 股票",
    "hk_equity": "港股 / 港股通",
    "commodity_futures": "商品期货 / CTA",
    "index_derivatives": "股指期货 / 期权",
    "rates_bond": "债券 / 利率",
    "etf": "ETF / 基金",
    "overseas_equity": "海外股票 / 期货",
}

FREQ_BUCKET_ORDER: list[str] = [
    "tick",
    "minute",
    "hourly",
    "daily",
    "weekly",
    "monthly",
    "other",
]

FREQ_BUCKET_LABELS: dict[str, str] = {
    "tick": "逐笔 / Tick",
    "minute": "分钟频 (1m~30m)",
    "hourly": "小时频 (1h~4h)",
    "daily": "日频 (Daily)",
    "weekly": "周频 (Weekly)",
    "monthly": "月频 (Monthly)",
    "other": "季频 / 事件 / 其他",
}

_RATES_TENOR_RE = re.compile(r"\b(2y|5y|7y|10y|30y)\b", re.IGNORECASE)
_OVERSEAS_TOKEN_RE = re.compile(r"\b(aapl|bac|es|nasdaq|s&p|spy|us\s+equit\w*|us\s+stock\w*|order\s+books)\b", re.IGNORECASE)
_MINUTE_TOKEN_RE = re.compile(r"(?:^|[\s_/,-])(1m|3m|5m|10m|15m|30m|minute|intraday)(?:$|[\s_/,-])", re.IGNORECASE)
_HOURLY_TOKEN_RE = re.compile(r"(?:^|[\s_/,-])(1h|2h|4h|60m|hourly)(?:$|[\s_/,-])", re.IGNORECASE)
_TICK_TOKEN_RE = re.compile(r"(?:^|[\s_/,-])(tick|level2|level-2|l2|l3|orderbook|order_book)(?:$|[\s_/,-])", re.IGNORECASE)


def classify_asset_classes(asset: dict[str, Any]) -> list[str]:
    """Deterministically classify an asset into one or more standardized asset_class codes."""
    domain = str(asset.get("domain") or "").strip().lower()
    is_agnostic = bool(asset.get("is_asset_agnostic"))
    targets = asset.get("target_assets") or []
    if isinstance(targets, str):
        targets = _json_loads(targets, [])
    target_text = " ".join(str(t) for t in targets if str(t).strip())
    universe = str(asset.get("empirical_universe") or "")
    title = str(asset.get("title") or "")
    note = str(asset.get("asset_applicability_note") or "")

    combined = " ".join([target_text, universe, title, note]).strip()
    low = combined.lower()

    matched: set[str] = set()

    if (
        is_agnostic
        or any(k in combined for k in ("通用", "跨资产", "多资产", "无特定资产"))
        or any(k in low for k in ("multi_asset", "cross_asset", "agnostic", "universal"))
        or domain == "multi_asset"
    ):
        matched.add("agnostic")

    if (
        any(
            k in combined
            for k in (
                "A股",
                "股票",
                "全A",
                "沪深300",
                "中证500",
                "中证1000",
                "上证50",
                "万得全A",
                "申万",
                "行业指数",
                "北证",
                "全市场",
                "个股",
            )
        )
        or any(k in low for k in ("csi_all_share", "a_share", "csi300", "csi500", "csi1000"))
    ):
        matched.add("a_share")

    if any(k in combined for k in ("港股", "港股通", "恒生")) or any(
        k in low for k in ("hk_connect", "hang seng", "hk_equity")
    ):
        matched.add("hk_equity")

    if (
        any(k in combined for k in ("股指期货", "期权", "衍生品", "基差", "隐含波动率"))
        or any(k in low for k in ("vix", "pcr", "skew", "volatility surface", "option"))
    ):
        matched.add("index_derivatives")

    if (
        any(k in combined for k in ("国债", "利率", "美债", "中债", "债券", "可转债", "国债期货"))
        or any(k in low for k in ("cgb", "otr", "yield", "t_futures", "tf_futures", "dr007", "bond"))
        or bool(_RATES_TENOR_RE.search(combined))
        or domain in ("rates_bond", "credit_bond")
    ):
        matched.add("rates_bond")

    has_non_fin_futures = (
        "期货" in combined
        and not any(k in combined for k in ("股指期货", "国债期货"))
    )
    if (
        any(k in combined for k in ("商品期货", "螺纹", "原油", "黄金", "大宗商品", "南华商品"))
        or "cta" in low
        or has_non_fin_futures
        or (domain == "futures" and "rates_bond" not in matched and "index_derivatives" not in matched)
    ):
        matched.add("commodity_futures")

    if any(k in combined for k in ("ETF", "基金")) or "etf" in low:
        matched.add("etf")

    if (
        any(k in combined for k in ("美股", "海外股票", "标普", "纳斯达克"))
        or bool(_OVERSEAS_TOKEN_RE.search(combined))
        or "overseas" in low
    ):
        matched.add("overseas_equity")

    if not matched:
        if domain == "equity":
            matched.add("a_share")
        else:
            matched.add("agnostic")

    return [code for code in ASSET_CLASS_ORDER if code in matched]


def _classify_single_freq_token(raw_val: str) -> str | None:
    s = (raw_val or "").strip()
    if not s:
        return None
    if s == "1M":
        return "monthly"
    low = s.lower()

    if any(k in s for k in ("逐笔", "盘口")) or bool(_TICK_TOKEN_RE.search(low)) or low in ("tick", "level2", "l2", "l3", "orderbook"):
        return "tick"
    if any(k in s for k in ("分钟", "日内")) or bool(_MINUTE_TOKEN_RE.search(low)) or low in ("1m", "3m", "5m", "10m", "15m", "30m", "minute", "intraday"):
        return "minute"
    if "小时" in s or bool(_HOURLY_TOKEN_RE.search(low)) or low in ("1h", "2h", "4h", "60m", "hourly"):
        return "hourly"
    if any(k in s for k in ("日频", "日度", "日线")) or low in ("daily", "1d", "day"):
        return "daily"
    if any(k in s for k in ("周频", "周度", "周线")) or low in ("weekly", "1w", "week"):
        return "weekly"
    if any(k in s for k in ("月频", "月度", "月线")) or low in ("monthly", "month"):
        return "monthly"
    if low in ("quarterly", "event", "unknown", "yearly", "annual", "other") or any(k in s for k in ("季频", "事件", "年度")):
        return "other"
    return None


def classify_freq_bucket(
    freq_str: str,
    repro_spec: list[dict[str, Any]] | None = None,
    title: str = "",
    method_overview: str = "",
) -> str:
    """Map horizon_and_freq (with optional fallback to reproduction_data_spec & prose) into canonical bucket."""
    primary = _classify_single_freq_token(freq_str)
    if primary in ("tick", "minute", "hourly", "weekly", "monthly"):
        return primary

    # Fallback inspection for legacy rows defaulting to daily/unknown/other
    freq_priority = {"tick": 1, "minute": 2, "hourly": 3, "daily": 4, "weekly": 5, "monthly": 6, "other": 7}
    spec_hits: list[str] = []
    if isinstance(repro_spec, list):
        for item in repro_spec:
            if not isinstance(item, dict):
                continue
            cand = _classify_single_freq_token(str(item.get("frequency") or ""))
            if cand and cand != "other":
                spec_hits.append(cand)
            else:
                name_cand = _classify_single_freq_token(str(item.get("data_name") or ""))
                if name_cand in ("tick", "minute", "hourly"):
                    spec_hits.append(name_cand)

    if spec_hits:
        best_spec = min(spec_hits, key=lambda b: freq_priority[b])
        if primary == "daily":
            if best_spec in ("tick", "minute", "hourly"):
                return best_spec
        else:
            return best_spec

    if primary == "daily":
        return "daily"

    # If still unknown/other, check title & method_overview for explicit frequency cues
    prose = f"{title or ''} {method_overview or ''}"
    prose_hit = _classify_single_freq_token(prose)
    if prose_hit and prose_hit != "other":
        return prose_hit

    return "other"


def _json_dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False)


def _json_loads(raw: Any, default: Any) -> Any:
    if raw is None or raw == "":
        return default
    if isinstance(raw, (list, dict)):
        return raw
    try:
        parsed = json.loads(str(raw))
        return parsed if isinstance(parsed, type(default)) else default
    except (ValueError, TypeError):
        return default


def _quality_fields(raw_item: dict[str, Any], norm: dict[str, Any]) -> tuple[str, float, int]:
    """Compute the persisted quality facets from the normalized asset payload.

    ``quality_gates`` is intentionally optional so old installations can still
    open their catalog.  The helper currently returns a mapping, while the
    fallback accepts a plain tier string for compatibility with early versions.
    """
    metrics = norm.get("empirical_metrics")
    has_empirical = int(bool(metrics and isinstance(metrics, list)))
    payload = dict(raw_item)
    payload.update(norm)
    tier = ""
    alignment = 0.0
    if compute_quality_tier is not None:
        try:
            result = compute_quality_tier(payload, katex_valid=True)
            if isinstance(result, dict):
                tier = str(result.get("quality_tier") or result.get("tier") or "").strip()
                tier = {"S": "tier_s_empirical", "A": "tier_a_verified", "B": "tier_b_basic"}.get(tier, tier)
                score = result.get("symbol_alignment_score", result.get("alignment_score", result.get("symbol_score")))
                if score is not None:
                    alignment = float(score)
                if result.get("has_empirical_metrics") is not None:
                    has_empirical = int(bool(result.get("has_empirical_metrics")))
            elif result is not None:
                tier = str(result).strip()
                tier = {"S": "tier_s_empirical", "A": "tier_a_verified", "B": "tier_b_basic"}.get(tier, tier)
        except Exception:
            # Quality metadata must never prevent the core DB sync.
            tier = ""
    return tier, max(0.0, min(1.0, alignment)), has_empirical


def _build_fts_indicators_text(norm: dict[str, Any]) -> str:
    """Aggregate searchable non-prose tokens into the FTS5 `indicators_text` column."""
    parts: list[str] = [
        str(norm.get("summary") or ""),
        str(norm.get("phenomenon_or_factor") or ""),
        str(norm.get("formula_or_logic") or ""),
        str(norm.get("formula_latex") or ""),
        str(norm.get("factor_subtype") or ""),
        str(norm.get("methodology_subtype") or ""),
        str(norm.get("asset_applicability_note") or ""),
        " ".join(str(t) for t in (norm.get("target_assets") or [])),
        " ".join(str(t) for t in (norm.get("tags") or [])),
    ]
    for ind in norm.get("indicator_explanations") or []:
        if isinstance(ind, dict):
            parts.append(f"{ind.get('symbol', '')} {ind.get('name', '')} {ind.get('explanation', '')}")
    for spec in norm.get("reproduction_data_spec") or []:
        if isinstance(spec, dict):
            req = " ".join(str(x) for x in (spec.get("required_fields") or []))
            parts.append(f"{spec.get('data_name', '')} {req} {spec.get('notes', '')}")
    for inp in norm.get("inputs_required") or []:
        if isinstance(inp, dict):
            parts.append(f"{inp.get('raw_name', '')} {inp.get('canonical_name', '')} {inp.get('indicator_code', '')}")
    for eq in norm.get("evidence_quotes") or []:
        if isinstance(eq, dict):
            parts.append(f"{eq.get('title', '')} {eq.get('report_title', '')} {eq.get('quote', '')} {eq.get('author_or_org', '')}")
    return " ".join(p.strip() for p in parts if p and p.strip())


def _fts_quote_term(term: str) -> str:
    """Escape a query token safely for SQLite FTS5 trigram MATCH."""
    escaped = term.replace('"', '""')
    return f'"{escaped}"'


def _infer_extractor_type(extractor_meta: dict[str, Any], model_name: str = "") -> str:
    raw_ext_type = str(extractor_meta.get("extractor_type") or "").strip().lower()
    raw_ext_model = str(extractor_meta.get("model") or model_name or "").strip()
    if raw_ext_type in ("local_mlx", "mlx") or "mlx" in raw_ext_model.lower():
        return "local_mlx"
    if raw_ext_type in ("llm", "openai", "deepseek", "api_llm") or raw_ext_model:
        return "llm"
    return "rule"


class UnifiedResearchDB:
    """Authoritative SQLite WAL + FTS5 layer for curated documents, assets, sources, and prompt runs."""

    def __init__(self, store: RawStore) -> None:
        self.store = store
        self.assets_dir = store.config.curated_dir / "assets"
        self.main_jsonl = self.assets_dir / "research_assets.jsonl"
        self.audit_jsonl = self.assets_dir / "audit_queue.jsonl"
        self.parquet_path = self.assets_dir / "research_assets.parquet"
        self.cards_dir = self.assets_dir / "cards"
        self.docs_dir = store.config.curated_dir / "documents"
        self.ensure_tables()

    def ensure_tables(self) -> None:
        with self.store.catalog.connect() as conn:
            ensure_unified_curated_tables(conn)
            # Quality columns were added after the original unified schema.  Keep
            # this migration local to the repository so existing catalog.db files
            # are upgraded in place and a cold start remains idempotent.
            columns = {str(row["name"]) for row in conn.execute("PRAGMA table_info(research_assets)").fetchall()}
            migrations = (
                ("quality_tier", "TEXT NOT NULL DEFAULT ''"),
                ("symbol_alignment_score", "REAL NOT NULL DEFAULT 0.0"),
                ("has_empirical_metrics", "INTEGER NOT NULL DEFAULT 0 CHECK (has_empirical_metrics IN (0, 1))"),
            )
            for name, ddl in migrations:
                if name not in columns:
                    conn.execute(f"ALTER TABLE research_assets ADD COLUMN {name} {ddl}")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_assets_quality_tier ON research_assets(quality_tier)")

    # =========================================================================
    # Cold Sync: Curated JSONL / Parquet -> SQLite Unified Tables
    # =========================================================================
    def ensure_synced(self) -> dict[str, Any] | None:
        """Auto-sync from curated JSONL/Parquet if research_assets table is empty."""
        with self.store.catalog.connect() as conn:
            row = conn.execute("SELECT COUNT(*) AS cnt FROM research_assets").fetchone()
            existing = int(row["cnt"]) if row else 0
        if existing > 0:
            return None
        if self.main_jsonl.is_file() or self.parquet_path.is_file() or self.audit_jsonl.is_file():
            return self.sync_from_curated()
        return None

    def _read_jsonl_file(self, path: Path) -> list[dict[str, Any]]:
        if not path.is_file():
            return []
        rows: list[dict[str, Any]] = []
        with path.open("r", encoding="utf-8") as f:
            for line in f:
                s = line.strip()
                if not s:
                    continue
                try:
                    obj = json.loads(s)
                    if isinstance(obj, dict):
                        rows.append(obj)
                except json.JSONDecodeError:
                    continue
        return rows

    def _read_parquet_file(self, path: Path) -> list[dict[str, Any]]:
        if not path.is_file():
            return []
        try:
            import pandas as pd

            df = pd.read_parquet(path)
            records: list[dict[str, Any]] = []
            for raw in df.to_dict(orient="records"):
                cleaned: dict[str, Any] = {}
                for k, v in raw.items():
                    if v is None or (isinstance(v, float) and v != v):
                        cleaned[k] = None
                    elif isinstance(v, str) and v.startswith(("[", "{")) and v.endswith(("]", "}")):
                        try:
                            cleaned[k] = json.loads(v)
                        except json.JSONDecodeError:
                            cleaned[k] = v
                    else:
                        cleaned[k] = v
                records.append(cleaned)
            return records
        except Exception:
            return []

    def sync_from_curated(self) -> dict[str, Any]:
        """Idempotently ingest curated documents & research assets from JSONL/Parquet into SQLite."""
        self.ensure_tables()
        docs_synced = 0
        assets_synced = 0
        sources_synced = 0

        # 1. Load curated documents if present
        doc_rows: list[dict[str, Any]] = []
        for candidate in (
            self.docs_dir / "documents.jsonl",
            self.docs_dir / "curated_documents.jsonl",
        ):
            if candidate.is_file():
                doc_rows = self._read_jsonl_file(candidate)
                break
        if not doc_rows:
            for candidate in (
                self.docs_dir / "documents.parquet",
                self.docs_dir / "curated_documents.parquet",
            ):
                if candidate.is_file():
                    doc_rows = self._read_parquet_file(candidate)
                    break

        # 2. Load research assets (main JSONL preferred, Parquet fallback, plus optional audit_queue)
        main_rows = self._read_jsonl_file(self.main_jsonl)
        if not main_rows and self.parquet_path.is_file():
            main_rows = self._read_parquet_file(self.parquet_path)
        audit_rows = self._read_jsonl_file(self.audit_jsonl)

        with self.store.catalog.connect() as conn:
            for doc in doc_rows:
                doc_id = str(doc.get("doc_id") or "").strip()
                if not doc_id:
                    continue
                conn.execute(
                    """
                    INSERT OR REPLACE INTO curated_documents(
                        doc_id, raw_id, source_type, source_id, title, author_or_org,
                        publish_datetime, publish_date, page_count, char_count,
                        md_rel_path, content_sha256, dedup_group_id, cleaned_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        doc_id,
                        str(doc.get("raw_id") or ""),
                        str(doc.get("source_type") or "report"),
                        str(doc.get("source_id") or ""),
                        str(doc.get("title") or ""),
                        str(doc.get("author_or_org") or ""),
                        str(doc.get("publish_datetime") or ""),
                        str(doc.get("publish_date") or ""),
                        int(doc.get("page_count") or 0),
                        int(doc.get("char_count") or 0),
                        str(doc.get("md_rel_path") or ""),
                        str(doc.get("content_sha256") or ""),
                        str(doc.get("dedup_group_id") or ""),
                        str(doc.get("cleaned_at") or ""),
                    ),
                )
                docs_synced += 1

            seen_ids: set[str] = set()
            combined: list[tuple[dict[str, Any], str]] = [(r, "main") for r in main_rows]
            for r in audit_rows:
                combined.append((r, "audit_queue"))

            for raw_item, queue_name in combined:
                aid = str(raw_item.get("asset_id") or "").strip()
                if not aid or aid in seen_ids:
                    continue
                seen_ids.add(aid)
                norm = normalize_asset(raw_item, source_queue=queue_name, store=self.store, cards_dir=self.cards_dir)
                src_cnt = self._upsert_asset_conn(conn, raw_item, norm, queue_name=queue_name)
                assets_synced += 1
                sources_synced += src_cnt

            total_row = conn.execute("SELECT COUNT(*) AS cnt FROM research_assets").fetchone()
            total_in_db = int(total_row["cnt"]) if total_row else 0

        return {
            "ok": True,
            "documents_synced": docs_synced,
            "assets_synced": assets_synced,
            "sources_synced": sources_synced,
            "total_in_db": total_in_db,
        }

    def _upsert_asset_conn(
        self,
        conn: sqlite3.Connection,
        raw_item: dict[str, Any],
        norm: dict[str, Any],
        *,
        queue_name: str = "main",
    ) -> int:
        now = now_iso()
        asset_id = norm["asset_id"]
        ext_meta = raw_item.get("extractor_meta") if isinstance(raw_item.get("extractor_meta"), dict) else {}
        if not ext_meta and (norm.get("extractor_type") or norm.get("extractor_model")):
            ext_meta = {
                "extractor_type": norm.get("extractor_type") or "rule",
                "model": norm.get("extractor_model") or "",
            }
        prompt_version = str(raw_item.get("prompt_version") or ext_meta.get("prompt_version") or "")
        model_name = str(raw_item.get("model_name") or norm.get("extractor_model") or ext_meta.get("model") or "")
        audit_status = str(norm.get("audit_status") or "").strip()
        if not audit_status:
            audit_status = "audit_queue" if queue_name == "audit_queue" else "main"

        member_titles = [str(x).strip() for x in (raw_item.get("member_titles") or []) if str(x).strip()]
        reject_reason = str(raw_item.get("reject_reason") or "")
        confidence = float(norm["confidence"]) if norm.get("confidence") is not None else 0.0
        quality_tier, symbol_alignment_score, has_empirical_metrics = _quality_fields(raw_item, norm)
        created_at = norm.get("created_at") or now
        updated_at = norm.get("updated_at") or now

        conn.execute(
            """
            INSERT OR REPLACE INTO research_assets(
                asset_id, canonical_asset_id, asset_category, asset_type,
                factor_subtype, methodology_subtype, granularity, domain, horizon_and_freq,
                title, subtitle, summary, phenomenon_or_factor, core_hypothesis,
                hypothesis_rationale, method_overview, formula_latex, formula_or_logic,
                indicator_explanations_json, construction_steps_json,
                empirical_summary, empirical_sample_period, empirical_universe,
                empirical_metrics_json, empirical_figures_json,
                applicable_markets_and_regimes, is_asset_agnostic, asset_applicability_note,
                target_assets_json, inputs_required_json, reproduction_data_spec_json,
                missing_params_json, expected_direction, applicable_regime, failure_conditions,
                evidence_quotes_json, publish_datetime, faithfulness_status, audit_status,
                reject_reason, confidence, extractor_meta_json, prompt_version, model_name,
                verification_status, verification_note, data_readiness_score,
                merged_from_ids_json, member_titles_json, source_report_count,
                tags_json, backtest_refs_json, created_at, updated_at,
                quality_tier, symbol_alignment_score, has_empirical_metrics
            ) VALUES (
                ?, ?, ?, ?,
                ?, ?, ?, ?, ?,
                ?, ?, ?, ?, ?,
                ?, ?, ?, ?,
                ?, ?,
                ?, ?, ?,
                ?, ?,
                ?, ?, ?,
                ?, ?, ?,
                ?, ?, ?, ?,
                ?, ?, ?, ?,
                ?, ?, ?, ?, ?,
                ?, ?, ?,
                ?, ?, ?,
                ?, ?, ?, ?,
                ?, ?, ?
            )
            """,
            (
                asset_id,
                norm["canonical_asset_id"],
                norm["asset_category"],
                norm["asset_type"],
                norm["factor_subtype"],
                norm["methodology_subtype"],
                norm["granularity"],
                norm["domain"],
                norm["horizon_and_freq"],
                norm["title"],
                norm["subtitle"],
                norm["summary"],
                norm["phenomenon_or_factor"],
                norm["core_hypothesis"],
                norm["hypothesis_rationale"],
                norm["method_overview"],
                norm["formula_latex"],
                norm["formula_or_logic"],
                _json_dumps(norm["indicator_explanations"]),
                _json_dumps(norm["construction_steps"]),
                norm["empirical_summary"],
                norm["empirical_sample_period"],
                norm["empirical_universe"],
                _json_dumps(norm["empirical_metrics"]),
                _json_dumps(norm["empirical_figures"]),
                norm["applicable_markets_and_regimes"],
                1 if norm["is_asset_agnostic"] else 0,
                norm["asset_applicability_note"],
                _json_dumps(norm["target_assets"]),
                _json_dumps(norm["inputs_required"]),
                _json_dumps(norm["reproduction_data_spec"]),
                _json_dumps(norm["missing_params"]),
                norm["expected_direction"],
                norm["applicable_regime"],
                norm["failure_conditions"],
                _json_dumps(norm["evidence_quotes"]),
                norm["publish_datetime"],
                norm["faithfulness_status"],
                audit_status,
                reject_reason,
                confidence,
                _json_dumps(ext_meta),
                prompt_version,
                model_name,
                norm["verification_status"],
                norm["verification_note"],
                float(norm["data_readiness_score"]),
                _json_dumps(norm["merged_from_ids"]),
                _json_dumps(member_titles),
                int(norm["source_report_count"]),
                _json_dumps(norm["tags"]),
                _json_dumps(norm["backtest_refs"]),
                created_at,
                updated_at,
                quality_tier,
                symbol_alignment_score,
                has_empirical_metrics,
            ),
        )

        # Refresh normalized asset_sources join rows
        conn.execute("DELETE FROM asset_sources WHERE asset_id = ?", (asset_id,))
        quotes = norm.get("evidence_quotes") or []
        inserted_sources = 0
        for idx, eq in enumerate(quotes):
            if not isinstance(eq, dict):
                continue
            pdf_page_raw = eq.get("pdf_page")
            try:
                pdf_page = int(pdf_page_raw) if pdf_page_raw is not None and str(pdf_page_raw).strip() != "" else 1
            except (TypeError, ValueError):
                pdf_page = 1
            conn.execute(
                """
                INSERT INTO asset_sources(
                    asset_id, raw_id, doc_id, source_id, report_title,
                    publish_datetime, pdf_page, report_page, quote, is_primary
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    asset_id,
                    str(eq.get("raw_id") or ""),
                    str(eq.get("doc_id") or ""),
                    str(eq.get("source_id") or ""),
                    str(eq.get("title") or eq.get("report_title") or ""),
                    str(eq.get("publish_datetime") or ""),
                    pdf_page,
                    str(eq.get("report_page") or ""),
                    str(eq.get("quote") or ""),
                    1 if idx == 0 else 0,
                ),
            )
            inserted_sources += 1

        # Refresh FTS5 row
        self._refresh_fts_conn(conn, asset_id, norm)
        return inserted_sources

    def _refresh_fts_conn(self, conn: sqlite3.Connection, asset_id: str, norm: dict[str, Any]) -> None:
        conn.execute("DELETE FROM research_assets_fts WHERE asset_id = ?", (asset_id,))
        conn.execute(
            """
            INSERT INTO research_assets_fts(
                asset_id, title, subtitle, core_hypothesis,
                method_overview, empirical_summary, indicators_text
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                asset_id,
                str(norm.get("title") or ""),
                str(norm.get("subtitle") or ""),
                str(norm.get("core_hypothesis") or ""),
                str(norm.get("method_overview") or ""),
                str(norm.get("empirical_summary") or ""),
                _build_fts_indicators_text(norm),
            ),
        )

    # =========================================================================
    # Row Serialization + Raw Sources Join Enrichment
    # =========================================================================
    def _load_sources_map(self, conn: sqlite3.Connection, asset_ids: list[str]) -> dict[str, list[dict[str, Any]]]:
        if not asset_ids:
            return {}
        placeholders = ",".join("?" for _ in asset_ids)
        rows = conn.execute(
            f"""
            SELECT
                s.asset_id, s.raw_id, s.doc_id, s.source_id, s.report_title,
                s.publish_datetime, s.pdf_page, s.report_page, s.quote, s.is_primary,
                r.raw_rel_path, r.file_ext, r.author_or_org,
                r.publish_datetime AS raw_publish_datetime, r.publish_date AS raw_publish_date
            FROM asset_sources s
            LEFT JOIN raw_items r ON s.raw_id = r.raw_id AND s.raw_id != ''
            WHERE s.asset_id IN ({placeholders})
            ORDER BY s.is_primary DESC, s.id ASC
            """,
            asset_ids,
        ).fetchall()

        out: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
        for r in rows:
            pub = r["publish_datetime"] or r["raw_publish_datetime"] or r["raw_publish_date"] or ""
            entry: dict[str, Any] = {
                "raw_id": r["raw_id"] or "",
                "doc_id": r["doc_id"] or "",
                "source_id": r["source_id"] or "",
                "title": r["report_title"] or "",
                "report_title": r["report_title"] or "",
                "publish_datetime": pub,
                "pdf_page": int(r["pdf_page"]) if r["pdf_page"] is not None else 1,
                "report_page": r["report_page"] or "",
                "quote": r["quote"] or "",
                "is_primary": bool(r["is_primary"]),
            }
            if r["raw_rel_path"]:
                entry["raw_rel_path"] = r["raw_rel_path"]
            if r["file_ext"]:
                entry["file_ext"] = r["file_ext"]
            if r["author_or_org"]:
                entry["author_or_org"] = r["author_or_org"]
            out[r["asset_id"]].append(entry)
        return out

    def _row_to_asset_dict(
        self,
        row: sqlite3.Row,
        joined_sources: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        asset_id = str(row["asset_id"])
        indicator_explanations = _json_loads(row["indicator_explanations_json"], [])
        construction_steps = _json_loads(row["construction_steps_json"], [])
        empirical_metrics = _json_loads(row["empirical_metrics_json"], [])
        empirical_figures_raw = _json_loads(row["empirical_figures_json"], [])
        empirical_figures: list[dict[str, Any]] = []
        seen_fig_keys: set[tuple[Any, ...]] = set()
        for fig in empirical_figures_raw:
            if not isinstance(fig, dict):
                continue
            fkey = (
                int(fig.get("pdf_page") or 0),
                int(fig.get("width") or 0),
                int(fig.get("height") or 0),
                str(fig.get("caption") or "").strip(),
            )
            if fkey in seen_fig_keys:
                continue
            seen_fig_keys.add(fkey)
            empirical_figures.append(fig)
        target_assets = _json_loads(row["target_assets_json"], [])
        inputs_required = _json_loads(row["inputs_required_json"], [])
        repro_spec = _json_loads(row["reproduction_data_spec_json"], [])
        missing_params = _json_loads(row["missing_params_json"], [])
        merged_from_ids = _json_loads(row["merged_from_ids_json"], [])
        member_titles = _json_loads(row["member_titles_json"], [])
        tags = _json_loads(row["tags_json"], [])
        backtest_refs = _json_loads(row["backtest_refs_json"], [])
        ext_meta = _json_loads(row["extractor_meta_json"], {})

        if joined_sources:
            evidence_quotes = joined_sources
        else:
            evidence_quotes = _json_loads(row["evidence_quotes_json"], [])

        card_rel_path = ""
        card_file = self.cards_dir / f"{asset_id}.md"
        if card_file.is_file():
            try:
                card_rel_path = card_file.resolve().relative_to(self.store.data_root.resolve()).as_posix()
            except ValueError:
                card_rel_path = ""

        model_name = str(row["model_name"] or ext_meta.get("model") or "")
        extractor_type = _infer_extractor_type(ext_meta, model_name=model_name)
        formula = str(row["formula_or_logic"] or "")
        expected_dir = str(row["expected_direction"] or "")
        if formula:
            validation_method = f"依据逻辑/公式构造信号并结合预期方向（{expected_dir or '待定'}）开展样本内外检验与分组回测。"
        else:
            validation_method = "需结合原研报口径构造指标序列并进行相关性、分层回测及稳健性检验。"

        has_v4_rich = bool(
            row["formula_latex"]
            or empirical_metrics
            or empirical_figures
            or row["method_overview"]
            or row["hypothesis_rationale"]
        )
        audit_status = str(row["audit_status"] or "main")
        source_queue = "audit_queue" if audit_status == "audit_queue" else "main"

        result: dict[str, Any] = {
            "asset_id": asset_id,
            "canonical_asset_id": str(row["canonical_asset_id"] or asset_id),
            "asset_type": str(row["asset_type"] or "factor"),
            "asset_category": str(row["asset_category"] or "factor"),
            "methodology_subtype": str(row["methodology_subtype"] or ""),
            "factor_subtype": str(row["factor_subtype"] or ""),
            "granularity": str(row["granularity"] or ""),
            "domain": str(row["domain"] or "other"),
            "horizon_and_freq": str(row["horizon_and_freq"] or "unknown"),
            "title": str(row["title"] or ""),
            "subtitle": str(row["subtitle"] or ""),
            "summary": str(row["summary"] or ""),
            "phenomenon_or_factor": str(row["phenomenon_or_factor"] or ""),
            "core_hypothesis": str(row["core_hypothesis"] or ""),
            "hypothesis_rationale": str(row["hypothesis_rationale"] or ""),
            "method_overview": str(row["method_overview"] or ""),
            "formula_latex": str(row["formula_latex"] or ""),
            "indicator_explanations": indicator_explanations,
            "construction_steps": construction_steps,
            "empirical_summary": str(row["empirical_summary"] or ""),
            "empirical_sample_period": str(row["empirical_sample_period"] or ""),
            "empirical_universe": str(row["empirical_universe"] or ""),
            "empirical_metrics": empirical_metrics,
            "empirical_figures": empirical_figures,
            "applicable_markets_and_regimes": str(row["applicable_markets_and_regimes"] or ""),
            "merged_from_ids": merged_from_ids,
            "member_titles": member_titles,
            "source_report_count": int(row["source_report_count"] or 0),
            "has_v4_rich": has_v4_rich,
            "validation_method": validation_method,
            "is_asset_agnostic": bool(row["is_asset_agnostic"]),
            "asset_applicability_note": str(row["asset_applicability_note"] or ""),
            "target_assets": target_assets,
            "reproduction_data_spec": repro_spec,
            "inputs_required": inputs_required,
            "formula_or_logic": formula,
            "missing_params": missing_params,
            "expected_direction": expected_dir,
            "applicable_regime": str(row["applicable_regime"] or ""),
            "failure_conditions": str(row["failure_conditions"] or ""),
            "evidence_quotes": evidence_quotes,
            "publish_datetime": str(row["publish_datetime"] or ""),
            "faithfulness_status": str(row["faithfulness_status"] or ""),
            "audit_status": audit_status,
            "reject_reason": str(row["reject_reason"] or ""),
            "verification_status": str(row["verification_status"] or "untested"),
            "verification_note": str(row["verification_note"] or ""),
            "data_readiness_score": float(row["data_readiness_score"] or 0.0),
            "backtest_refs": backtest_refs,
            "tags": tags,
            "confidence": float(row["confidence"] or 0.0),
            "quality_tier": str(row["quality_tier"] or ""),
            "symbol_alignment_score": float(row["symbol_alignment_score"] or 0.0),
            "has_empirical_metrics": bool(row["has_empirical_metrics"]),
            "extractor_type": extractor_type,
            "extractor_model": model_name,
            "extractor_meta": ext_meta,
            "prompt_version": str(row["prompt_version"] or ""),
            "model_name": model_name,
            "source_queue": source_queue,
            "card_rel_path": card_rel_path,
            "created_at": str(row["created_at"] or ""),
            "updated_at": str(row["updated_at"] or ""),
        }
        result["asset_classes"] = classify_asset_classes(result)
        result["freq_bucket"] = classify_freq_bucket(
            result["horizon_and_freq"],
            repro_spec=repro_spec,
            title=result["title"],
            method_overview=result["method_overview"],
        )
        return result

    # =========================================================================
    # Pure SQL + FTS5 Query & KPI Aggregation
    # =========================================================================
    def _build_kpi_sql(
        self,
        conn: sqlite3.Connection,
        *,
        include_audit_queue: bool = False,
        category: str = "all",
    ) -> dict[str, Any]:
        if include_audit_queue:
            scope_where = "audit_status NOT IN ('archived', 'rejected')"
        else:
            scope_where = "audit_status NOT IN ('archived', 'audit_queue', 'review_queue', 'rejected')"

        agg = conn.execute(
            f"""
            SELECT
                COUNT(*) AS total_assets,
                SUM(CASE WHEN asset_category = 'factor' THEN 1 ELSE 0 END) AS factor_count,
                SUM(CASE WHEN asset_category = 'methodology' THEN 1 ELSE 0 END) AS methodology_count,
                SUM(CASE WHEN verification_status = 'ready_for_test'
                          OR (verification_status = 'untested' AND data_readiness_score >= 0.8)
                         THEN 1 ELSE 0 END) AS ready_for_test,
                SUM(CASE WHEN verification_status = 'ready_for_test' THEN 1 ELSE 0 END) AS explicit_ready_for_test,
                SUM(CASE WHEN is_asset_agnostic = 1 THEN 1 ELSE 0 END) AS agnostic_count,
                SUM(CASE WHEN is_asset_agnostic = 0 THEN 1 ELSE 0 END) AS specific_count,
                SUM(CASE WHEN verification_status = 'verified' THEN 1 ELSE 0 END) AS verified_count,
                SUM(CASE WHEN verification_status = 'falsified' THEN 1 ELSE 0 END) AS falsified_count,
                SUM(CASE WHEN verification_status = 'untested' THEN 1 ELSE 0 END) AS untested_count,
                SUM(CASE WHEN model_name != '' OR LOWER(extractor_meta_json) LIKE '%mlx%'
                          OR LOWER(extractor_meta_json) LIKE '%"llm"%'
                         THEN 1 ELSE 0 END) AS mlx_count
            FROM research_assets
            WHERE {scope_where}
            """
        ).fetchone()

        total_assets = int(agg["total_assets"] or 0) if agg else 0
        mlx_count = int(agg["mlx_count"] or 0) if agg else 0

        archived_row = conn.execute(
            "SELECT COUNT(*) AS cnt FROM research_assets WHERE audit_status = 'archived'"
        ).fetchone()
        archived_count = int(archived_row["cnt"] or 0) if archived_row else 0

        by_domain = [
            {"domain": r["domain"], "count": int(r["cnt"])}
            for r in conn.execute(
                f"SELECT domain, COUNT(*) AS cnt FROM research_assets WHERE {scope_where} GROUP BY domain ORDER BY cnt DESC, domain ASC"
            ).fetchall()
        ]
        by_type = [
            {"asset_type": r["asset_type"], "count": int(r["cnt"])}
            for r in conn.execute(
                f"SELECT asset_type, COUNT(*) AS cnt FROM research_assets WHERE {scope_where} GROUP BY asset_type ORDER BY cnt DESC, asset_type ASC"
            ).fetchall()
        ]
        by_freq = [
            {"freq": r["horizon_and_freq"], "count": int(r["cnt"])}
            for r in conn.execute(
                f"SELECT horizon_and_freq, COUNT(*) AS cnt FROM research_assets WHERE {scope_where} GROUP BY horizon_and_freq ORDER BY cnt DESC, horizon_and_freq ASC"
            ).fetchall()
        ]
        by_subtype = [
            {
                "subtype": r["subtype"],
                "category": r["asset_category"],
                "count": int(r["cnt"]),
            }
            for r in conn.execute(
                f"""
                SELECT
                    CASE WHEN asset_category = 'factor' THEN factor_subtype ELSE methodology_subtype END AS subtype,
                    asset_category,
                    COUNT(*) AS cnt
                FROM research_assets
                WHERE {scope_where}
                  AND (CASE WHEN asset_category = 'factor' THEN factor_subtype ELSE methodology_subtype END) != ''
                GROUP BY subtype, asset_category
                ORDER BY cnt DESC, subtype ASC
                """
            ).fetchall()
        ]
        by_target_asset = [
            {"target_asset": r["ta"], "count": int(r["cnt"])}
            for r in conn.execute(
                f"""
                SELECT j.value AS ta, COUNT(*) AS cnt
                FROM research_assets a, json_each(a.target_assets_json) j
                WHERE {scope_where} AND j.value != ''
                GROUP BY j.value
                ORDER BY cnt DESC, j.value ASC
                LIMIT 40
                """
            ).fetchall()
        ]

        quality_tier_counts = {
            str(r["quality_tier"] or ""): int(r["cnt"])
            for r in conn.execute(
                f"SELECT quality_tier, COUNT(*) AS cnt FROM research_assets WHERE {scope_where} GROUP BY quality_tier ORDER BY cnt DESC, quality_tier ASC"
            ).fetchall()
        }
        empirical_row = conn.execute(
            f"SELECT SUM(CASE WHEN has_empirical_metrics = 1 THEN 1 ELSE 0 END) AS cnt FROM research_assets WHERE {scope_where}"
        ).fetchone()
        empirical_count = int(empirical_row["cnt"] or 0) if empirical_row else 0
        empirical_coverage = round(empirical_count / total_assets, 6) if total_assets else 0.0
        alignment_row = conn.execute(
            f"SELECT AVG(symbol_alignment_score) AS score FROM research_assets WHERE {scope_where}"
        ).fetchone()
        avg_symbol_alignment_score = round(float(alignment_row["score"] or 0.0), 6) if alignment_row else 0.0

        # Category-scoped standardized facets: by_asset_class & by_freq_bucket
        cat_clean = (category or "").strip().lower()
        facet_where = scope_where
        facet_params: list[Any] = []
        if cat_clean in VALID_ASSET_CATEGORIES:
            facet_where = f"{scope_where} AND asset_category = ?"
            facet_params.append(cat_clean)

        facet_rows = conn.execute(
            f"""
            SELECT is_asset_agnostic, target_assets_json, empirical_universe, title, domain,
                   asset_applicability_note, horizon_and_freq, reproduction_data_spec_json, method_overview
            FROM research_assets
            WHERE {facet_where}
            """,
            facet_params,
        ).fetchall()

        asset_class_counter: collections.Counter[str] = collections.Counter()
        freq_bucket_counter: collections.Counter[str] = collections.Counter()
        for fr in facet_rows:
            repro = _json_loads(fr["reproduction_data_spec_json"], [])
            classes = classify_asset_classes(
                {
                    "is_asset_agnostic": bool(fr["is_asset_agnostic"]),
                    "target_assets": _json_loads(fr["target_assets_json"], []),
                    "empirical_universe": fr["empirical_universe"] or "",
                    "title": fr["title"] or "",
                    "domain": fr["domain"] or "",
                    "asset_applicability_note": fr["asset_applicability_note"] or "",
                }
            )
            for cls_code in classes:
                asset_class_counter[cls_code] += 1
            fb = classify_freq_bucket(
                str(fr["horizon_and_freq"] or ""),
                repro_spec=repro,
                title=str(fr["title"] or ""),
                method_overview=str(fr["method_overview"] or ""),
            )
            freq_bucket_counter[fb] += 1

        by_asset_class = [
            {
                "asset_class": code,
                "label": ASSET_CLASS_LABELS.get(code, code),
                "count": asset_class_counter[code],
            }
            for code in ASSET_CLASS_ORDER
            if asset_class_counter[code] > 0
        ]
        by_asset_class.sort(key=lambda x: (-x["count"], ASSET_CLASS_ORDER.index(x["asset_class"])))

        by_freq_bucket = [
            {
                "freq": code,
                "label": FREQ_BUCKET_LABELS.get(code, code),
                "count": freq_bucket_counter[code],
            }
            for code in FREQ_BUCKET_ORDER
            if freq_bucket_counter[code] > 0
        ]

        return {
            "total_assets": total_assets,
            "factor_count": int(agg["factor_count"] or 0) if agg else 0,
            "methodology_count": int(agg["methodology_count"] or 0) if agg else 0,
            "ready_for_test": int(agg["ready_for_test"] or 0) if agg else 0,
            "explicit_ready_for_test": int(agg["explicit_ready_for_test"] or 0) if agg else 0,
            "agnostic_count": int(agg["agnostic_count"] or 0) if agg else 0,
            "specific_count": int(agg["specific_count"] or 0) if agg else 0,
            "verified_count": int(agg["verified_count"] or 0) if agg else 0,
            "falsified_count": int(agg["falsified_count"] or 0) if agg else 0,
            "untested_count": int(agg["untested_count"] or 0) if agg else 0,
            "archived_count": archived_count,
            "mlx_count": mlx_count,
            "rule_count": max(0, total_assets - mlx_count),
            "quality_tier_counts": quality_tier_counts,
            "empirical_coverage": empirical_coverage,
            "empirical_coverage_rate": empirical_coverage,
            "empirical_count": empirical_count,
            "avg_symbol_alignment_score": avg_symbol_alignment_score,
            "by_domain": by_domain,
            "by_subtype": by_subtype,
            "by_type": by_type,
            "by_freq": by_freq,
            "by_asset_class": by_asset_class,
            "by_freq_bucket": by_freq_bucket,
            "by_target_asset": by_target_asset,
        }

    def query_assets(
        self,
        *,
        q: str = "",
        category: str = "all",
        subtype: str | None = None,
        domain: str | None = None,
        asset_type: str | None = None,
        asset_class: str | None = None,
        freq: str | None = None,
        asset_scope: str = "all",
        target_asset: str | None = None,
        verification_status: str | None = None,
        min_readiness: float | None = None,
        quality_tier: str | None = None,
        has_empirical: bool | None = None,
        has_empirical_metrics: bool | None = None,
        audit_status: str | None = "main",
        extractor: str | None = None,
        include_audit_queue: bool = False,
        sort_by: str = "default",
        limit: int = 30,
        offset: int = 0,
    ) -> dict[str, Any]:
        self.ensure_synced()

        clauses: list[str] = []
        params: list[Any] = []

        # Audit queue / archive visibility
        effective_audit = (audit_status or "main").strip().lower()
        if effective_audit == "main":
            if include_audit_queue:
                clauses.append("audit_status NOT IN ('archived', 'rejected')")
            else:
                clauses.append("audit_status NOT IN ('archived', 'audit_queue', 'review_queue', 'rejected')")
        elif effective_audit != "all":
            clauses.append("audit_status = ?")
            params.append(effective_audit)

        cat = (category or "").strip().lower()
        if cat in VALID_ASSET_CATEGORIES:
            clauses.append("asset_category = ?")
            params.append(cat)

        if subtype:
            clauses.append("(factor_subtype = ? OR methodology_subtype = ?)")
            params.extend([subtype, subtype])

        if domain:
            clauses.append("domain = ?")
            params.append(domain)

        if asset_type:
            clauses.append("asset_type = ?")
            params.append(asset_type)

        if asset_scope == "agnostic":
            clauses.append("is_asset_agnostic = 1")
        elif asset_scope == "specific":
            clauses.append("is_asset_agnostic = 0")

        if target_asset:
            clauses.append(
                "EXISTS (SELECT 1 FROM json_each(research_assets.target_assets_json) WHERE LOWER(value) = LOWER(?))"
            )
            params.append(target_asset)

        if verification_status:
            clauses.append("verification_status = ?")
            params.append(verification_status)

        if min_readiness is not None:
            clauses.append("data_readiness_score >= ?")
            params.append(float(min_readiness))

        if quality_tier and quality_tier.strip().lower() != "all":
            clauses.append("quality_tier = ?")
            params.append(quality_tier.strip())

        effective_empirical = has_empirical if has_empirical is not None else has_empirical_metrics
        if effective_empirical is not None:
            clauses.append("has_empirical_metrics = ?")
            params.append(1 if effective_empirical else 0)

        if extractor and extractor != "all":
            if extractor in ("local_mlx", "llm"):
                clauses.append(
                    "(model_name != '' OR LOWER(extractor_meta_json) LIKE '%mlx%' OR LOWER(extractor_meta_json) LIKE '%\"llm\"%')"
                )
            elif extractor == "rule":
                clauses.append(
                    "(model_name = '' AND LOWER(extractor_meta_json) NOT LIKE '%mlx%' AND LOWER(extractor_meta_json) NOT LIKE '%\"llm\"%')"
                )

        # Full-text search: >= 3 chars via FTS5 trigram, 1~2 chars via linear LIKE fallback
        terms = [t.strip() for t in (q or "").strip().split() if t.strip()]
        for term in terms:
            if len(term) >= 3:
                clauses.append(
                    "asset_id IN (SELECT asset_id FROM research_assets_fts WHERE research_assets_fts MATCH ?)"
                )
                params.append(_fts_quote_term(term))
            else:
                like_pat = f"%{term}%"
                clauses.append(
                    """(
                        title LIKE ? OR subtitle LIKE ? OR summary LIKE ?
                        OR core_hypothesis LIKE ? OR method_overview LIKE ?
                        OR empirical_summary LIKE ? OR formula_or_logic LIKE ?
                        OR factor_subtype LIKE ? OR methodology_subtype LIKE ?
                        OR target_assets_json LIKE ? OR tags_json LIKE ?
                        OR indicator_explanations_json LIKE ? OR reproduction_data_spec_json LIKE ?
                        OR inputs_required_json LIKE ? OR evidence_quotes_json LIKE ?
                    )"""
                )
                params.extend([like_pat] * 15)

        where_sql = " AND ".join(clauses) if clauses else "1=1"

        order_map = {
            "readiness": "data_readiness_score DESC, updated_at DESC, asset_id DESC",
            "updated_at": "updated_at DESC, asset_id DESC",
            "publish_datetime": "publish_datetime DESC, updated_at DESC, asset_id DESC",
            "source_count": "source_report_count DESC, data_readiness_score DESC, asset_id DESC",
            "title": "title ASC, asset_id ASC",
            "default": (
                "CASE WHEN formula_latex != '' OR empirical_metrics_json != '[]' "
                "OR empirical_figures_json != '[]' OR method_overview != '' "
                "OR hypothesis_rationale != '' THEN 1 ELSE 0 END DESC, "
                "CASE WHEN model_name != '' OR LOWER(extractor_meta_json) LIKE '%mlx%' "
                "OR LOWER(extractor_meta_json) LIKE '%\"llm\"%' THEN 1 ELSE 0 END DESC, "
                "data_readiness_score DESC, "
                "COALESCE(NULLIF(publish_datetime, ''), updated_at) DESC, "
                "asset_id DESC"
            ),
        }
        order_sql = order_map.get(sort_by or "default", order_map["default"])

        ac_filter = (asset_class or "").strip().lower()
        freq_filter = (freq or "").strip()
        freq_filter_low = freq_filter.lower()
        needs_post_filter = bool(ac_filter and ac_filter != "all") or bool(freq_filter and freq_filter_low != "all")

        with self.store.catalog.connect() as conn:
            kpi = self._build_kpi_sql(conn, include_audit_queue=include_audit_queue, category=cat or "all")
            if needs_post_filter:
                all_rows = conn.execute(
                    f"SELECT * FROM research_assets WHERE {where_sql} ORDER BY {order_sql}",
                    params,
                ).fetchall()
                matched_rows: list[sqlite3.Row] = []
                for r in all_rows:
                    if ac_filter and ac_filter != "all":
                        classes = classify_asset_classes(
                            {
                                "is_asset_agnostic": bool(r["is_asset_agnostic"]),
                                "target_assets": _json_loads(r["target_assets_json"], []),
                                "empirical_universe": r["empirical_universe"] or "",
                                "title": r["title"] or "",
                                "domain": r["domain"] or "",
                                "asset_applicability_note": r["asset_applicability_note"] or "",
                            }
                        )
                        if ac_filter not in classes:
                            continue
                    if freq_filter and freq_filter_low != "all":
                        raw_f = str(r["horizon_and_freq"] or "")
                        if freq_filter_low in FREQ_BUCKET_LABELS:
                            fb = classify_freq_bucket(
                                raw_f,
                                repro_spec=_json_loads(r["reproduction_data_spec_json"], []),
                                title=str(r["title"] or ""),
                                method_overview=str(r["method_overview"] or ""),
                            )
                            if fb != freq_filter_low:
                                continue
                        else:
                            if raw_f.strip().lower() != freq_filter_low:
                                continue
                    matched_rows.append(r)
                total = len(matched_rows)
                page_rows = matched_rows[int(offset) : int(offset) + int(limit)]
            else:
                total_row = conn.execute(
                    f"SELECT COUNT(*) AS cnt FROM research_assets WHERE {where_sql}",
                    params,
                ).fetchone()
                total = int(total_row["cnt"]) if total_row else 0
                page_rows = conn.execute(
                    f"SELECT * FROM research_assets WHERE {where_sql} ORDER BY {order_sql} LIMIT ? OFFSET ?",
                    [*params, int(limit), int(offset)],
                ).fetchall()

            asset_ids = [str(r["asset_id"]) for r in page_rows]
            sources_map = self._load_sources_map(conn, asset_ids)
            items = [self._row_to_asset_dict(r, sources_map.get(str(r["asset_id"]))) for r in page_rows]

        return {
            "total": total,
            "limit": limit,
            "offset": offset,
            "kpi": kpi,
            "summary": kpi,
            "items": items,
        }

    def list_assets(self, **kwargs: Any) -> dict[str, Any]:
        """Backward-compatible alias for :meth:`query_assets`."""
        return self.query_assets(**kwargs)

    def get_asset(self, asset_id: str) -> dict[str, Any] | None:
        self.ensure_synced()
        with self.store.catalog.connect() as conn:
            row = conn.execute("SELECT * FROM research_assets WHERE asset_id = ?", (asset_id,)).fetchone()
            if row is None:
                return None
            sources_map = self._load_sources_map(conn, [asset_id])
            return self._row_to_asset_dict(row, sources_map.get(asset_id))

    # =========================================================================
    # Mutations: Single Update, Cross-Category Reclassification, Batch Actions
    # =========================================================================
    def update_asset(
        self,
        asset_id: str,
        *,
        verification_status: str | None = None,
        verification_note: str | None = None,
        asset_category: str | None = None,
        factor_subtype: str | None = None,
        methodology_subtype: str | None = None,
        audit_status: str | None = None,
        backtest_refs: list[dict[str, Any]] | None = None,
        append_backtest_ref: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Atomically update a single asset in SQLite and flush curated JSONL + Parquet."""
        self.ensure_synced()

        if verification_status is not None and verification_status not in VALID_VERIFICATION_STATUSES:
            raise ValueError(
                f"Invalid verification_status: {verification_status}. Expected one of {sorted(VALID_VERIFICATION_STATUSES)}"
            )
        if asset_category is not None and asset_category not in VALID_ASSET_CATEGORIES:
            raise ValueError(
                f"Invalid asset_category: {asset_category}. Expected one of {sorted(VALID_ASSET_CATEGORIES)}"
            )
        if audit_status is not None and audit_status not in VALID_AUDIT_STATUSES:
            raise ValueError(
                f"Invalid audit_status: {audit_status}. Expected one of {sorted(VALID_AUDIT_STATUSES)}"
            )

        now = now_iso()
        with self.store.catalog.connect() as conn:
            row = conn.execute("SELECT * FROM research_assets WHERE asset_id = ?", (asset_id,)).fetchone()
            if row is None:
                raise KeyError(f"asset_id not found: {asset_id}")

            updates: dict[str, Any] = {"updated_at": now}
            if verification_status is not None:
                updates["verification_status"] = verification_status
            if verification_note is not None:
                updates["verification_note"] = verification_note
            if asset_category is not None:
                updates["asset_category"] = asset_category
                # Keep asset_type aligned when crossing factor <-> methodology boundary
                cur_type = str(row["asset_type"] or "")
                if asset_category == "methodology" and cur_type in ("factor", "hypothesis", "signal_rule"):
                    updates["asset_type"] = "methodology"
                elif asset_category == "factor" and cur_type in ("methodology", "strategy"):
                    updates["asset_type"] = "factor"
            if factor_subtype is not None:
                updates["factor_subtype"] = factor_subtype
            if methodology_subtype is not None:
                updates["methodology_subtype"] = methodology_subtype
            if audit_status is not None:
                updates["audit_status"] = audit_status

            if backtest_refs is not None:
                updates["backtest_refs_json"] = _json_dumps(backtest_refs)
            elif append_backtest_ref is not None:
                existing_refs = _json_loads(row["backtest_refs_json"], [])
                existing_refs.append(append_backtest_ref)
                updates["backtest_refs_json"] = _json_dumps(existing_refs)

            set_sql = ", ".join(f"{col} = ?" for col in updates)
            conn.execute(
                f"UPDATE research_assets SET {set_sql} WHERE asset_id = ?",
                [*updates.values(), asset_id],
            )
            new_row = conn.execute("SELECT * FROM research_assets WHERE asset_id = ?", (asset_id,)).fetchone()
            sources_map = self._load_sources_map(conn, [asset_id])
            updated_dict = self._row_to_asset_dict(new_row, sources_map.get(asset_id))
            self._refresh_fts_conn(conn, asset_id, updated_dict)

        self._flush_db_to_curated_files()
        return updated_dict

    def batch_action(
        self,
        asset_ids: list[str],
        action: str,
        *,
        status: str | None = None,
        note: str | None = None,
        asset_category: str | None = None,
        subtype: str | None = None,
    ) -> dict[str, Any]:
        """Execute transactional batch curation actions (set_status / reclassify / archive / export)."""
        self.ensure_synced()

        if action not in VALID_BATCH_ACTIONS:
            raise ValueError(f"Invalid batch action: {action}. Expected one of {sorted(VALID_BATCH_ACTIONS)}")

        dedup_ids = list(dict.fromkeys(str(aid).strip() for aid in asset_ids if str(aid).strip()))
        if not dedup_ids:
            raise ValueError("asset_ids must not be empty")

        if action == "export":
            pkg = self.build_export_package(dedup_ids)
            return {
                "ok": True,
                "action": "export",
                "updated_count": pkg["count"],
                "asset_ids": [a["asset_id"] for a in pkg["assets"]],
                "export_package": pkg,
            }

        if action == "set_status":
            if not status or status not in VALID_VERIFICATION_STATUSES:
                raise ValueError(
                    f"set_status requires valid status in {sorted(VALID_VERIFICATION_STATUSES)}"
                )
        elif action == "reclassify":
            if not asset_category or asset_category not in VALID_ASSET_CATEGORIES:
                raise ValueError(
                    f"reclassify requires valid asset_category in {sorted(VALID_ASSET_CATEGORIES)}"
                )

        now = now_iso()
        updated_ids: list[str] = []
        with self.store.catalog.connect() as conn:
            placeholders = ",".join("?" for _ in dedup_ids)
            existing_rows = conn.execute(
                f"SELECT * FROM research_assets WHERE asset_id IN ({placeholders})",
                dedup_ids,
            ).fetchall()
            if not existing_rows:
                return {"ok": True, "action": action, "updated_count": 0, "asset_ids": []}

            for row in existing_rows:
                aid = str(row["asset_id"])
                if action == "set_status":
                    if note is not None:
                        conn.execute(
                            "UPDATE research_assets SET verification_status = ?, verification_note = ?, updated_at = ? WHERE asset_id = ?",
                            (status, note, now, aid),
                        )
                    else:
                        conn.execute(
                            "UPDATE research_assets SET verification_status = ?, updated_at = ? WHERE asset_id = ?",
                            (status, now, aid),
                        )
                elif action == "reclassify":
                    new_type = "methodology" if asset_category == "methodology" else "factor"
                    if asset_category == "factor":
                        new_f_sub = subtype if subtype is not None else str(row["factor_subtype"] or "")
                        new_m_sub = ""
                    else:
                        new_f_sub = ""
                        new_m_sub = subtype if subtype is not None else str(row["methodology_subtype"] or "")
                    conn.execute(
                        """
                        UPDATE research_assets
                        SET asset_category = ?, asset_type = ?, factor_subtype = ?, methodology_subtype = ?, updated_at = ?
                        WHERE asset_id = ?
                        """,
                        (asset_category, new_type, new_f_sub, new_m_sub, now, aid),
                    )
                elif action == "archive":
                    conn.execute(
                        "UPDATE research_assets SET audit_status = 'archived', updated_at = ? WHERE asset_id = ?",
                        (now, aid),
                    )
                updated_ids.append(aid)

            # Refresh FTS5 for all touched records inside the same transaction
            touched_placeholders = ",".join("?" for _ in updated_ids)
            refreshed_rows = conn.execute(
                f"SELECT * FROM research_assets WHERE asset_id IN ({touched_placeholders})",
                updated_ids,
            ).fetchall()
            sources_map = self._load_sources_map(conn, updated_ids)
            for r in refreshed_rows:
                aid = str(r["asset_id"])
                self._refresh_fts_conn(conn, aid, self._row_to_asset_dict(r, sources_map.get(aid)))

        self._flush_db_to_curated_files()
        return {
            "ok": True,
            "action": action,
            "updated_count": len(updated_ids),
            "asset_ids": updated_ids,
        }

    def build_export_package(self, asset_ids: list[str]) -> dict[str, Any]:
        self.ensure_synced()
        dedup_ids = list(dict.fromkeys(str(aid).strip() for aid in asset_ids if str(aid).strip()))
        if not dedup_ids:
            return {
                "schema": "research_hub.asset_migration_pack.v2",
                "exported_at": now_iso(),
                "count": 0,
                "assets": [],
            }
        with self.store.catalog.connect() as conn:
            placeholders = ",".join("?" for _ in dedup_ids)
            rows = conn.execute(
                f"SELECT * FROM research_assets WHERE asset_id IN ({placeholders})",
                dedup_ids,
            ).fetchall()
            sources_map = self._load_sources_map(conn, [str(r["asset_id"]) for r in rows])
            by_id = {str(r["asset_id"]): self._row_to_asset_dict(r, sources_map.get(str(r["asset_id"]))) for r in rows}

        selected = [by_id[aid] for aid in dedup_ids if aid in by_id]
        return {
            "schema": "research_hub.asset_migration_pack.v2",
            "exported_at": now_iso(),
            "count": len(selected),
            "assets": selected,
        }

    def _flush_db_to_curated_files(self) -> None:
        """Atomically write back main research_assets.jsonl + research_assets.parquet to prevent DB/file drift."""
        with self.store.catalog.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM research_assets WHERE audit_status NOT IN ('audit_queue', 'review_queue') ORDER BY created_at ASC, asset_id ASC"
            ).fetchall()
            sources_map = self._load_sources_map(conn, [str(r["asset_id"]) for r in rows])
            serialized_records = [self._row_to_asset_dict(r, sources_map.get(str(r["asset_id"]))) for r in rows]

        if not serialized_records:
            return

        jsonl_text = "\n".join(json.dumps(r, ensure_ascii=False) for r in serialized_records) + "\n"
        _atomic_write_text(self.main_jsonl, jsonl_text)

        # Sync Parquet atomically (best-effort if pyarrow/pandas installed)
        try:
            import pandas as pd

            flat_rows = []
            for rec in serialized_records:
                flat = {
                    k: (json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else v)
                    for k, v in rec.items()
                }
                flat_rows.append(flat)
            df = pd.DataFrame(flat_rows)
            self.parquet_path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.parquet_path.parent / f".{self.parquet_path.name}.tmp.{new_ulid()}"
            df.to_parquet(tmp, index=False)
            os.replace(tmp, self.parquet_path)
        except Exception:
            pass

    # =========================================================================
    # Prompt Registry & Audit Runs Read-Only Loader
    # =========================================================================
    def load_prompt_registry_payload(self) -> dict[str, Any]:
        """Read fixed prompt templates from configs/prompts/local_llm_prompts.yaml (with *.yaml fallback) + prompt_runs."""
        self.ensure_tables()
        prompts_dir = self.store.config.configs_dir / "prompts"
        unified_yaml = prompts_dir / "local_llm_prompts.yaml"

        prompts: list[dict[str, Any]] = []
        source_mode = "empty"
        registry_file = ""
        registry_version = ""
        registry_default_model = ""
        classification_boundary: dict[str, Any] = {}

        if unified_yaml.is_file():
            source_mode = "unified_registry"
            registry_file = "configs/prompts/local_llm_prompts.yaml"
            loaded = yaml.safe_load(unified_yaml.read_text(encoding="utf-8")) or {}
            registry_version = str(loaded.get("version") or loaded.get("registry_version") or "")
            registry_default_model = str(loaded.get("default_model") or "")
            if isinstance(loaded.get("classification_boundary"), dict):
                classification_boundary = loaded["classification_boundary"]
            if isinstance(loaded.get("prompts"), dict):
                for key, cfg in loaded["prompts"].items():
                    if not isinstance(cfg, dict):
                        continue
                    sys_p = str(cfg.get("system_prompt") or cfg.get("stage_a_system_prompt") or "").strip()
                    usr_p = str(cfg.get("user_prompt_template") or cfg.get("user_prompt") or "").strip()
                    prompts.append(
                        {
                            "prompt_key": str(key),
                            "title": str(cfg.get("title") or cfg.get("name") or key),
                            "stage": str(cfg.get("stage") or ""),
                            "version": str(cfg.get("version") or registry_version),
                            "default_model": str(cfg.get("default_model") or registry_default_model),
                            "description": str(cfg.get("description") or cfg.get("purpose") or ""),
                            "file_name": unified_yaml.name,
                            "system_prompt": sys_p,
                            "user_prompt_template": usr_p,
                            "temperature": cfg.get("temperature"),
                            "max_tokens": cfg.get("max_tokens"),
                            "rules": cfg.get("hard_constraints") or cfg.get("rules") or [],
                            "template": cfg,
                        }
                    )
            elif isinstance(loaded.get("prompts"), list):
                for idx, cfg in enumerate(loaded["prompts"]):
                    if not isinstance(cfg, dict):
                        continue
                    prompts.append(
                        {
                            "prompt_key": str(cfg.get("prompt_key") or cfg.get("key") or f"prompt_{idx + 1}"),
                            "version": str(cfg.get("version") or loaded.get("version") or ""),
                            "default_model": str(cfg.get("default_model") or loaded.get("default_model") or ""),
                            "description": str(cfg.get("description") or ""),
                            "file_name": unified_yaml.name,
                            "system_prompt": str(cfg.get("system_prompt") or ""),
                            "template": cfg,
                        }
                    )
            elif isinstance(loaded, dict) and loaded:
                prompts.append(
                    {
                        "prompt_key": "local_llm_prompts",
                        "version": str(loaded.get("version") or ""),
                        "default_model": str(loaded.get("default_model") or ""),
                        "description": str(loaded.get("description") or ""),
                        "file_name": unified_yaml.name,
                        "system_prompt": str(loaded.get("system_prompt") or ""),
                        "template": loaded,
                    }
                )
        elif prompts_dir.is_dir():
            source_mode = "directory_fallback"
            registry_file = "configs/prompts/*.yaml"
            for ypath in sorted(prompts_dir.glob("*.yaml")):
                try:
                    loaded = yaml.safe_load(ypath.read_text(encoding="utf-8")) or {}
                except Exception:
                    continue
                if not isinstance(loaded, dict):
                    continue
                prompts.append(
                    {
                        "prompt_key": ypath.stem,
                        "version": str(loaded.get("version") or ypath.stem),
                        "default_model": str(loaded.get("default_model") or ""),
                        "description": str(loaded.get("description") or ""),
                        "file_name": ypath.name,
                        "system_prompt": str(
                            loaded.get("system_prompt")
                            or loaded.get("stage_a_system_prompt")
                            or ""
                        ),
                        "template": loaded,
                    }
                )

        with self.store.catalog.connect() as conn:
            run_rows = conn.execute(
                "SELECT * FROM prompt_runs ORDER BY started_at DESC, run_id DESC LIMIT 50"
            ).fetchall()
            prompt_runs = [
                {
                    "run_id": r["run_id"],
                    "prompt_key": r["prompt_key"],
                    "prompt_version": r["prompt_version"],
                    "model_name": r["model_name"],
                    "docs_processed": int(r["docs_processed"] or 0),
                    "factors_created": int(r["factors_created"] or 0),
                    "methodologies_created": int(r["methodologies_created"] or 0),
                    "rejected_count": int(r["rejected_count"] or 0),
                    "dedup_merged_count": int(r["dedup_merged_count"] or 0),
                    "started_at": r["started_at"],
                    "finished_at": r["finished_at"],
                    "summary": _json_loads(r["summary_json"], {}),
                }
                for r in run_rows
            ]

        return {
            "source": source_mode,
            "registry_file": registry_file,
            "version": registry_version,
            "default_model": registry_default_model,
            "classification_boundary": classification_boundary,
            "prompt_count": len(prompts),
            "prompts": prompts,
            "prompt_runs": prompt_runs,
        }

    # =========================================================================
    # Health & Telemetry
    # =========================================================================
    def db_stats(self) -> dict[str, Any]:
        self.ensure_synced()
        with self.store.catalog.connect() as conn:
            counts: dict[str, int] = {}
            for table in (
                "raw_items",
                "curated_documents",
                "research_assets",
                "asset_sources",
                "prompt_runs",
            ):
                row = conn.execute(f"SELECT COUNT(*) AS cnt FROM {table}").fetchone()
                counts[table] = int(row["cnt"]) if row else 0
            cat_rows = conn.execute(
                "SELECT asset_category, COUNT(*) AS cnt FROM research_assets WHERE audit_status NOT IN ('archived', 'audit_queue', 'review_queue', 'rejected') GROUP BY asset_category"
            ).fetchall()
            cat_map = {r["asset_category"]: int(r["cnt"]) for r in cat_rows}
        return {
            "db_path": str(self.store.config.catalog_db_path.name),
            "tables": counts,
            "active_factors": cat_map.get("factor", 0),
            "active_methodologies": cat_map.get("methodology", 0),
        }
