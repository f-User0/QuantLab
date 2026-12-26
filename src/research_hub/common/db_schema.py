"""Unified SQLite WAL + FTS5 schema for curated assets, documents, source links, and prompt audit.

Coexists cleanly inside `data/catalog/catalog.db` alongside Pillar 2 raw tables (`raw_items`,
`attachments`, `ingestion_runs`, `quarantine_log`, `etl_checkpoints`, `raw_items_fts`) so
raw data and structured factor/methodology tables live in ONE authoritative relational database.
"""

from __future__ import annotations

import sqlite3

UNIFIED_CURATED_DDL = """
-- 1. Curated documents table (1:1 or N:1 linked to raw_items)
CREATE TABLE IF NOT EXISTS curated_documents (
    doc_id              TEXT PRIMARY KEY,
    raw_id              TEXT NOT NULL DEFAULT '',
    source_type         TEXT NOT NULL DEFAULT 'report',
    source_id           TEXT NOT NULL DEFAULT '',
    title               TEXT NOT NULL DEFAULT '',
    author_or_org       TEXT NOT NULL DEFAULT '',
    publish_datetime    TEXT NOT NULL DEFAULT '',
    publish_date        TEXT NOT NULL DEFAULT '',
    page_count          INTEGER NOT NULL DEFAULT 0,
    char_count          INTEGER NOT NULL DEFAULT 0,
    md_rel_path         TEXT NOT NULL DEFAULT '',
    content_sha256      TEXT NOT NULL DEFAULT '',
    dedup_group_id      TEXT NOT NULL DEFAULT '',
    cleaned_at          TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_curated_docs_raw_id    ON curated_documents(raw_id);
CREATE INDEX IF NOT EXISTS idx_curated_docs_source_id ON curated_documents(source_id, publish_date DESC);

-- 2. Unified Research Assets table (strictly partitioned by asset_category: 'factor' | 'methodology')
CREATE TABLE IF NOT EXISTS research_assets (
    asset_id                    TEXT PRIMARY KEY,
    canonical_asset_id          TEXT NOT NULL DEFAULT '',
    asset_category              TEXT NOT NULL CHECK (asset_category IN ('factor', 'methodology')),
    asset_type                  TEXT NOT NULL DEFAULT 'factor',
    factor_subtype              TEXT NOT NULL DEFAULT '',
    methodology_subtype         TEXT NOT NULL DEFAULT '',
    granularity                 TEXT NOT NULL DEFAULT 'single_factor',
    domain                      TEXT NOT NULL DEFAULT 'rates_bond',
    horizon_and_freq            TEXT NOT NULL DEFAULT 'daily',
    title                       TEXT NOT NULL,
    subtitle                    TEXT NOT NULL DEFAULT '',
    summary                     TEXT NOT NULL DEFAULT '',
    phenomenon_or_factor        TEXT NOT NULL DEFAULT '',
    core_hypothesis             TEXT NOT NULL DEFAULT '',
    hypothesis_rationale        TEXT NOT NULL DEFAULT '',
    method_overview             TEXT NOT NULL DEFAULT '',
    formula_latex               TEXT NOT NULL DEFAULT '',
    formula_or_logic            TEXT NOT NULL DEFAULT '',
    indicator_explanations_json TEXT NOT NULL DEFAULT '[]',
    construction_steps_json     TEXT NOT NULL DEFAULT '[]',
    empirical_summary           TEXT NOT NULL DEFAULT '',
    empirical_sample_period     TEXT NOT NULL DEFAULT '',
    empirical_universe          TEXT NOT NULL DEFAULT '',
    empirical_metrics_json      TEXT NOT NULL DEFAULT '[]',
    empirical_figures_json      TEXT NOT NULL DEFAULT '[]',
    applicable_markets_and_regimes TEXT NOT NULL DEFAULT '',
    is_asset_agnostic           INTEGER NOT NULL DEFAULT 0 CHECK (is_asset_agnostic IN (0, 1)),
    asset_applicability_note    TEXT NOT NULL DEFAULT '',
    target_assets_json          TEXT NOT NULL DEFAULT '[]',
    inputs_required_json        TEXT NOT NULL DEFAULT '[]',
    reproduction_data_spec_json TEXT NOT NULL DEFAULT '[]',
    missing_params_json         TEXT NOT NULL DEFAULT '[]',
    expected_direction          TEXT NOT NULL DEFAULT 'unknown',
    applicable_regime           TEXT NOT NULL DEFAULT '',
    failure_conditions          TEXT NOT NULL DEFAULT '',
    evidence_quotes_json        TEXT NOT NULL DEFAULT '[]',
    publish_datetime            TEXT NOT NULL DEFAULT '',
    faithfulness_status         TEXT NOT NULL DEFAULT 'pending_human',
    audit_status                TEXT NOT NULL DEFAULT 'main',
    reject_reason               TEXT NOT NULL DEFAULT '',
    confidence                  REAL NOT NULL DEFAULT 0.0,
    extractor_meta_json         TEXT NOT NULL DEFAULT '{}',
    prompt_version              TEXT NOT NULL DEFAULT '',
    model_name                  TEXT NOT NULL DEFAULT '',
    verification_status         TEXT NOT NULL DEFAULT 'untested',
    verification_note           TEXT NOT NULL DEFAULT '',
    data_readiness_score        REAL NOT NULL DEFAULT 0.0,
    merged_from_ids_json        TEXT NOT NULL DEFAULT '[]',
    member_titles_json          TEXT NOT NULL DEFAULT '[]',
    source_report_count         INTEGER NOT NULL DEFAULT 1,
    tags_json                   TEXT NOT NULL DEFAULT '[]',
    backtest_refs_json          TEXT NOT NULL DEFAULT '[]',
    created_at                  TEXT NOT NULL DEFAULT '',
    updated_at                  TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_assets_cat_audit     ON research_assets(asset_category, audit_status);
CREATE INDEX IF NOT EXISTS idx_assets_domain        ON research_assets(domain, asset_category);
CREATE INDEX IF NOT EXISTS idx_assets_ver_status    ON research_assets(verification_status);
CREATE INDEX IF NOT EXISTS idx_assets_updated       ON research_assets(updated_at DESC);

-- 3. Normalized Asset <-> Raw Source join table (supports multi-report lossless dedup lineage)
CREATE TABLE IF NOT EXISTS asset_sources (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    asset_id            TEXT NOT NULL REFERENCES research_assets(asset_id) ON DELETE CASCADE,
    raw_id              TEXT NOT NULL DEFAULT '',
    doc_id              TEXT NOT NULL DEFAULT '',
    source_id           TEXT NOT NULL DEFAULT '',
    report_title        TEXT NOT NULL DEFAULT '',
    publish_datetime    TEXT NOT NULL DEFAULT '',
    pdf_page            INTEGER NOT NULL DEFAULT 1,
    report_page         TEXT NOT NULL DEFAULT '',
    quote               TEXT NOT NULL DEFAULT '',
    is_primary          INTEGER NOT NULL DEFAULT 0 CHECK (is_primary IN (0, 1))
);
CREATE INDEX IF NOT EXISTS idx_asset_sources_asset ON asset_sources(asset_id);
CREATE INDEX IF NOT EXISTS idx_asset_sources_raw   ON asset_sources(raw_id);

-- 4. FTS5 full-text search index over research_assets (trigram for CJK + Latin)
CREATE VIRTUAL TABLE IF NOT EXISTS research_assets_fts USING fts5(
    asset_id UNINDEXED,
    title,
    subtitle,
    core_hypothesis,
    method_overview,
    empirical_summary,
    indicators_text,
    tokenize = 'trigram'
);

-- 5. Prompt & synthesis batch run audit log
CREATE TABLE IF NOT EXISTS prompt_runs (
    run_id              TEXT PRIMARY KEY,
    prompt_key          TEXT NOT NULL,
    prompt_version      TEXT NOT NULL,
    model_name          TEXT NOT NULL DEFAULT '',
    docs_processed      INTEGER NOT NULL DEFAULT 0,
    factors_created     INTEGER NOT NULL DEFAULT 0,
    methodologies_created INTEGER NOT NULL DEFAULT 0,
    rejected_count      INTEGER NOT NULL DEFAULT 0,
    dedup_merged_count  INTEGER NOT NULL DEFAULT 0,
    started_at          TEXT NOT NULL DEFAULT '',
    finished_at         TEXT NOT NULL DEFAULT '',
    summary_json        TEXT NOT NULL DEFAULT '{}'
);
"""


def ensure_unified_curated_tables(conn: sqlite3.Connection) -> None:
    """Idempotently create unified curated tables & indexes on any catalog.db connection."""
    conn.executescript(UNIFIED_CURATED_DDL)
