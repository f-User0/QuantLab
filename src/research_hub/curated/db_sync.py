"""Unified SQLite WAL + FTS5 relational database synchronization for Pillar 3 curated data.

Syncs `curated/docs/documents.parquet`, `curated/assets/research_assets.jsonl`, and
`curated/assets/audit_queue.jsonl` transactionally into `data/catalog/catalog.db`
(`curated_documents`, `research_assets`, `asset_sources`, `research_assets_fts`, `prompt_runs`),
keeping the authoritative relational DB 100% consistent with Parquet/DuckDB/JSONL exports.
"""

from __future__ import annotations

import json
import sqlite3
import uuid
from pathlib import Path
from typing import Any

import pandas as pd

from research_hub.common.config import HubConfig
from research_hub.common.db_schema import ensure_unified_curated_tables
from research_hub.common.utils import now_iso
from research_hub.curated.quality_gates import compute_quality_tier
from research_hub.curated.schemas import ResearchAsset


def _safe_str(val: Any) -> str:
    if val is None:
        return ""
    if isinstance(val, float) and pd.isna(val):
        return ""
    return str(val)


def _safe_int(val: Any, default: int = 0) -> int:
    if val is None:
        return default
    if isinstance(val, float) and pd.isna(val):
        return default
    try:
        return int(val)
    except (TypeError, ValueError):
        return default


def _load_all_curated_assets(curated_dir: Path) -> list[ResearchAsset]:
    """Load all ResearchAssets from JSONL (main + audit_queue), falling back to Parquet."""
    assets_dir = curated_dir / "assets"
    by_id: dict[str, ResearchAsset] = {}

    jsonl_found = False
    for fname in ("research_assets.jsonl", "audit_queue.jsonl"):
        p = assets_dir / fname
        if p.is_file():
            jsonl_found = True
            for line in p.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                asset = ResearchAsset(**json.loads(line))
                by_id[asset.asset_id] = asset

    if not jsonl_found:
        pq = assets_dir / "research_assets.parquet"
        if pq.is_file():
            from research_hub.curated.sdk import _deserialize_asset_row

            df = pd.read_parquet(pq)
            for row in df.to_dict(orient="records"):
                asset = _deserialize_asset_row(row)
                by_id[asset.asset_id] = asset

    return list(by_id.values())


def _build_indicators_fts_text(asset: ResearchAsset) -> str:
    parts: list[str] = []
    for ie in asset.indicator_explanations:
        seg = " ".join(x for x in (ie.symbol, ie.name, ie.formula_or_desc) if x)
        if seg:
            parts.append(seg)
    for inp in asset.inputs_required:
        seg = " ".join(x for x in (inp.raw_name, inp.canonical_name, inp.indicator_code) if x)
        if seg:
            parts.append(seg)
    if asset.tags:
        parts.extend(asset.tags)
    if asset.formula_latex:
        parts.append(asset.formula_latex)
    return " | ".join(parts)


def sync_curated_to_unified_db(
    cfg: HubConfig,
    *,
    prompt_run_meta: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Transactionally synchronize curated documents & research assets into `cfg.catalog_db_path`.

    Idempotent: repeated calls produce identical table contents without duplicate rows.
    """
    db_path = cfg.catalog_db_path
    db_path.parent.mkdir(parents=True, exist_ok=True)

    docs_pq = cfg.curated_dir / "docs" / "documents.parquet"
    doc_rows: list[tuple[Any, ...]] = []
    if docs_pq.is_file():
        df_docs = pd.read_parquet(docs_pq)
        for row in df_docs.to_dict(orient="records"):
            body_md = _safe_str(row.get("body_markdown"))
            doc_rows.append(
                (
                    _safe_str(row.get("doc_id")),
                    _safe_str(row.get("raw_id")),
                    _safe_str(row.get("source_type")) or "report",
                    _safe_str(row.get("source_id")),
                    _safe_str(row.get("title")),
                    _safe_str(row.get("author_or_org")),
                    _safe_str(row.get("publish_datetime")),
                    _safe_str(row.get("publish_date")),
                    _safe_int(row.get("page_count"), 0),
                    len(body_md),
                    _safe_str(row.get("curated_md_rel_path") or row.get("md_rel_path")),
                    _safe_str(row.get("content_sha256")),
                    _safe_str(row.get("dedup_group_id")),
                    _safe_str(row.get("cleaned_at")),
                )
            )

    assets = _load_all_curated_assets(cfg.curated_dir)
    asset_rows: list[tuple[Any, ...]] = []
    source_rows: list[tuple[Any, ...]] = []
    fts_rows: list[tuple[Any, ...]] = []

    for a in assets:
        d = a.model_dump()
        ver_note = a.backtest_refs[-1].notes if a.backtest_refs else ""
        asset_rows.append(
            (
                a.asset_id,
                a.canonical_asset_id or a.asset_id,
                a.asset_category,
                a.asset_type,
                a.factor_subtype,
                a.methodology_subtype,
                a.granularity,
                a.domain,
                a.horizon_and_freq,
                a.title,
                a.subtitle,
                a.summary,
                a.phenomenon_or_factor,
                a.core_hypothesis,
                a.hypothesis_rationale,
                a.method_overview,
                a.formula_latex,
                a.formula_or_logic,
                json.dumps(d["indicator_explanations"], ensure_ascii=False),
                json.dumps(d["construction_steps"], ensure_ascii=False),
                a.empirical_summary,
                a.empirical_sample_period,
                a.empirical_universe,
                json.dumps(d["empirical_metrics"], ensure_ascii=False),
                json.dumps(d["empirical_figures"], ensure_ascii=False),
                a.applicable_markets_and_regimes,
                1 if a.is_asset_agnostic else 0,
                a.asset_applicability_note,
                json.dumps(d["target_assets"], ensure_ascii=False),
                json.dumps(d["inputs_required"], ensure_ascii=False),
                json.dumps(d["reproduction_data_spec"], ensure_ascii=False),
                json.dumps(d["missing_params"], ensure_ascii=False),
                a.expected_direction,
                a.applicable_regime,
                a.failure_conditions,
                json.dumps(d["evidence_quotes"], ensure_ascii=False),
                a.publish_datetime,
                a.faithfulness_status,
                a.audit_status,
                a.reject_reason,
                float(a.confidence),
                json.dumps(d["extractor_meta"], ensure_ascii=False),
                a.extractor_meta.prompt_version,
                a.extractor_meta.model,
                a.verification_status,
                ver_note,
                float(a.data_readiness_score),
                json.dumps(d["merged_from_ids"], ensure_ascii=False),
                json.dumps(d["member_titles"], ensure_ascii=False),
                int(a.source_report_count or 1),
                json.dumps(d["tags"], ensure_ascii=False),
                json.dumps(d["backtest_refs"], ensure_ascii=False),
                a.created_at,
                a.updated_at,
                *(lambda qt: (
                    str(qt.get("quality_tier") or ""),
                    float(qt.get("symbol_alignment_score") or 0.0),
                    1 if qt.get("has_empirical_metrics") else 0,
                ))(compute_quality_tier(d, katex_valid=(a.audit_status == "main"))),
            )
        )

        for idx, ev in enumerate(a.evidence_quotes):
            source_rows.append(
                (
                    a.asset_id,
                    ev.raw_id,
                    ev.doc_id,
                    ev.source_id,
                    ev.title,
                    ev.publish_datetime,
                    int(ev.pdf_page or 1),
                    ev.report_page,
                    ev.quote,
                    1 if idx == 0 else 0,
                )
            )

        fts_rows.append(
            (
                a.asset_id,
                a.title,
                a.subtitle,
                a.core_hypothesis,
                a.method_overview,
                a.empirical_summary,
                _build_indicators_fts_text(a),
            )
        )

    conn = sqlite3.connect(str(db_path), timeout=30.0)
    try:
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        ensure_unified_curated_tables(conn)
        existing_cols = {str(r[1]) for r in conn.execute("PRAGMA table_info(research_assets)").fetchall()}
        for col_name, col_ddl in (
            ("quality_tier", "TEXT NOT NULL DEFAULT ''"),
            ("symbol_alignment_score", "REAL NOT NULL DEFAULT 0.0"),
            ("has_empirical_metrics", "INTEGER NOT NULL DEFAULT 0"),
        ):
            if col_name not in existing_cols:
                conn.execute(f"ALTER TABLE research_assets ADD COLUMN {col_name} {col_ddl}")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_assets_quality_tier ON research_assets(quality_tier)")

        with conn:
            if doc_rows:
                conn.executemany(
                    """
                    INSERT OR REPLACE INTO curated_documents (
                        doc_id, raw_id, source_type, source_id, title, author_or_org,
                        publish_datetime, publish_date, page_count, char_count,
                        md_rel_path, content_sha256, dedup_group_id, cleaned_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    doc_rows,
                )

            # Full transactional refresh of research_assets + asset_sources + FTS5
            # so catalog.db stays 100% consistent with Parquet/JSONL and idempotent.
            conn.execute("DELETE FROM asset_sources;")
            conn.execute("DELETE FROM research_assets_fts;")
            conn.execute("DELETE FROM research_assets;")

            if asset_rows:
                conn.executemany(
                    """
                    INSERT OR REPLACE INTO research_assets (
                        asset_id, canonical_asset_id, asset_category, asset_type,
                        factor_subtype, methodology_subtype, granularity, domain,
                        horizon_and_freq, title, subtitle, summary,
                        phenomenon_or_factor, core_hypothesis, hypothesis_rationale,
                        method_overview, formula_latex, formula_or_logic,
                        indicator_explanations_json, construction_steps_json,
                        empirical_summary, empirical_sample_period, empirical_universe,
                        empirical_metrics_json, empirical_figures_json,
                        applicable_markets_and_regimes, is_asset_agnostic,
                        asset_applicability_note, target_assets_json, inputs_required_json,
                        reproduction_data_spec_json, missing_params_json,
                        expected_direction, applicable_regime, failure_conditions,
                        evidence_quotes_json, publish_datetime, faithfulness_status,
                        audit_status, reject_reason, confidence, extractor_meta_json,
                        prompt_version, model_name, verification_status, verification_note,
                        data_readiness_score, merged_from_ids_json, member_titles_json,
                        source_report_count, tags_json, backtest_refs_json,
                        created_at, updated_at,
                        quality_tier, symbol_alignment_score, has_empirical_metrics
                    ) VALUES (
                        ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                        ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                        ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?
                    )
                    """,
                    asset_rows,
                )

            if source_rows:
                conn.executemany(
                    """
                    INSERT INTO asset_sources (
                        asset_id, raw_id, doc_id, source_id, report_title,
                        publish_datetime, pdf_page, report_page, quote, is_primary
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    source_rows,
                )

            if fts_rows:
                conn.executemany(
                    """
                    INSERT INTO research_assets_fts (
                        asset_id, title, subtitle, core_hypothesis,
                        method_overview, empirical_summary, indicators_text
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    fts_rows,
                )

            prompt_run_id = ""
            if prompt_run_meta:
                ts = now_iso()
                prompt_run_id = str(prompt_run_meta.get("run_id") or f"run_{uuid.uuid4().hex[:12]}")
                conn.execute(
                    """
                    INSERT OR REPLACE INTO prompt_runs (
                        run_id, prompt_key, prompt_version, model_name,
                        docs_processed, factors_created, methodologies_created,
                        rejected_count, dedup_merged_count, started_at, finished_at,
                        summary_json
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        prompt_run_id,
                        str(prompt_run_meta.get("prompt_key") or "local_llm_prompts"),
                        str(prompt_run_meta.get("prompt_version") or "v6.0"),
                        str(prompt_run_meta.get("model_name") or ""),
                        int(prompt_run_meta.get("docs_processed") or 0),
                        int(prompt_run_meta.get("factors_created") or 0),
                        int(prompt_run_meta.get("methodologies_created") or 0),
                        int(prompt_run_meta.get("rejected_count") or 0),
                        int(prompt_run_meta.get("dedup_merged_count") or 0),
                        str(prompt_run_meta.get("started_at") or ts),
                        str(prompt_run_meta.get("finished_at") or ts),
                        json.dumps(prompt_run_meta.get("summary") or {}, ensure_ascii=False),
                    ),
                )
    finally:
        conn.close()

    return {
        "db_path": str(db_path),
        "curated_documents_synced": len(doc_rows),
        "research_assets_synced": len(asset_rows),
        "asset_sources_synced": len(source_rows),
        "fts_rows_synced": len(fts_rows),
        "prompt_run_id": prompt_run_id,
    }
