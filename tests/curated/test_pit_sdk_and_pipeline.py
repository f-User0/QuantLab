"""Integration tests for PIT anti-lookahead alignment, CuratedPipeline, ResearchHub SDK, and CLI."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterable, Iterator

import duckdb
import numpy as np
import pandas as pd
from typer.testing import CliRunner

from research_hub.cli import app as root_cli_app
from research_hub.common.config import load_config
from research_hub.common.contracts import AttachmentRecord, RawRecord, SourceType
from research_hub.common.utils import sha256_bytes
from research_hub.curated.features.indicator_catalog import (
    IndicatorCatalogManager,
    build_builtin_policy_indicators,
)
from research_hub.curated.features.pit_builder import (
    PitFeatureStore,
    align_pit_panel,
    refresh_duckdb_views,
)
from research_hub.curated.pipeline import CuratedPipeline
from research_hub.curated.schemas import HighFreqRow, IndicatorMeta, PitFeatureRow
from research_hub.curated.sdk import ResearchHub


class _MockRawStore:
    """Minimal in-memory RawStorePort implementation to verify Pillar 2 <-> Pillar 3 contract."""

    def __init__(self, root: Path, records: list[tuple[RawRecord, bytes]]) -> None:
        self.root = root
        self._records = {r.raw_id: (r, b) for r, b in records}
        self.etl_callbacks: list[dict[str, Any]] = []

    def iter_pending_for_etl(
        self,
        consumer_name: str,
        consumer_version: str,
        source_types: list[SourceType] | None = None,
        source_ids: list[str] | None = None,
        since_ingested_at: str | None = None,
        only_latest: bool = True,
        limit: int | None = None,
    ) -> Iterator[RawRecord]:
        done_ids = {c["raw_id"] for c in self.etl_callbacks if c["status"] == "done"}
        count = 0
        for raw_id, (rec, _) in self._records.items():
            if raw_id in done_ids:
                continue
            if source_types and rec.source_type not in source_types:
                continue
            if source_ids and rec.source_id not in source_ids:
                continue
            yield rec
            count += 1
            if limit and count >= limit:
                break

    def get_record(self, raw_id: str) -> RawRecord | None:
        item = self._records.get(raw_id)
        return item[0] if item else None

    def read_raw_bytes(self, raw_id: str) -> bytes:
        return self._records[raw_id][1]

    def resolve_abs_path(self, rel_path: str) -> Path:
        return self.root / rel_path

    def list_attachments(self, raw_id: str) -> list[AttachmentRecord]:
        return self._records[raw_id][0].attachments

    def mark_etl_status(
        self,
        raw_id: str,
        consumer_name: str,
        consumer_version: str,
        status: str,
        curated_rel_path: str | None = None,
        extracted_search_text: str | None = None,
        error_message: str = "",
    ) -> None:
        self.etl_callbacks.append(
            {
                "raw_id": raw_id,
                "consumer_name": consumer_name,
                "consumer_version": consumer_version,
                "status": status,
                "curated_rel_path": curated_rel_path,
                "extracted_search_text": extracted_search_text,
                "error_message": error_message,
            }
        )


def test_pit_merge_asof_prevents_lookahead_and_shifts_foreign() -> None:
    rows = [
        # Daily domestic 10Y and 1Y yields
        PitFeatureRow(series_id="TB0YWI0C", obs_date="2025-02-13", available_datetime="2025-02-13", value=1.70, frequency="daily"),
        PitFeatureRow(series_id="TB0YWI0C", obs_date="2025-02-14", available_datetime="2025-02-14", value=1.72, frequency="daily"),
        PitFeatureRow(series_id="TB0YWI0C", obs_date="2025-02-17", available_datetime="2025-02-17", value=1.75, frequency="daily"),
        PitFeatureRow(series_id="TB1YWI0C", obs_date="2025-02-13", available_datetime="2025-02-13", value=1.30, frequency="daily"),
        PitFeatureRow(series_id="TB1YWI0C", obs_date="2025-02-14", available_datetime="2025-02-14", value=1.32, frequency="daily"),
        PitFeatureRow(series_id="TB1YWI0C", obs_date="2025-02-17", available_datetime="2025-02-17", value=1.35, frequency="daily"),
        # Monthly macro indicator observed Jan 31, NOT published until Feb 15!
        PitFeatureRow(series_id="M_CPI", obs_date="2025-01-31", available_datetime="2025-02-15", value=0.8, frequency="monthly"),
        # Foreign US 10Y yield with timezone_shift_bdays=1
        PitFeatureRow(series_id="D10Y_US", obs_date="2025-02-13", available_datetime="2025-02-13", value=4.50, frequency="daily"),
        PitFeatureRow(series_id="D10Y_US", obs_date="2025-02-14", available_datetime="2025-02-14", value=4.60, frequency="daily"),
    ]
    long_df = pd.DataFrame([r.model_dump() for r in rows])
    catalog = {
        "D10Y_US": IndicatorMeta(
            series_id="D10Y_US", canonical_name="US 10Y", frequency="daily", timezone_shift_bdays=1
        )
    }
    panel = align_pit_panel(
        long_df,
        start="2025-02-13",
        end="2025-02-17",
        freq="daily",
        catalog_by_id=catalog,
        include_curve_features=True,
    )

    # CRITICAL ANTI-LOOKAHEAD CHECK: M_CPI released 2025-02-15 must be NaN on Feb 13 & Feb 14, visible on Feb 17!
    assert pd.isna(panel.loc[pd.Timestamp("2025-02-13"), "M_CPI"])
    assert pd.isna(panel.loc[pd.Timestamp("2025-02-14"), "M_CPI"])
    assert panel.loc[pd.Timestamp("2025-02-17"), "M_CPI"] == 0.8

    # CRITICAL FOREIGN TIMEZONE SHIFT CHECK: Feb 13 US close becomes visible on Feb 14!
    assert pd.isna(panel.loc[pd.Timestamp("2025-02-13"), "D10Y_US"])
    assert panel.loc[pd.Timestamp("2025-02-14"), "D10Y_US"] == 4.50
    assert panel.loc[pd.Timestamp("2025-02-17"), "D10Y_US"] == 4.60

    # Curve feature check
    assert np.isclose(panel.loc[pd.Timestamp("2025-02-17"), "CURVE__slope_10y_1y"], 0.40)


def test_end_to_end_pipeline_sdk_exports_and_closed_loop_verification(tmp_path: Path) -> None:
    cfg = load_config(data_root=tmp_path / "data")
    cfg.ensure_dirs()

    # 1. Mock Pillar 2 records (1 policy HTML + 1 technical/rates research markdown)
    pol_html = (
        "<html><body><div id='zoom'>"
        "<p>2025年中央经济工作会议强调，要实施更加积极的财政政策和适度宽松的货币政策，保持流动性充裕。</p>"
        "</div></body></html>"
    ).encode("utf-8")
    tech_md = (
        "# 国债高频与技术择时方法论\n\n"
        "当10Y国债收益率下穿MA5均线且1年期国债收益率同步下行时，做多国债期货具备较高胜率。\n\n"
        "期限利差 = 10Y国债收益率 - 1年期国债收益率，反映收益率曲线斜率。\n"
    ).encode("utf-8")

    rec_pol = RawRecord(
        raw_id="raw_pol_01",
        source_type="policy",
        source_id="cewc",
        source_name="中央经济工作会议",
        title="2025年中央经济工作会议",
        publish_datetime="2025-12-11",
        publish_date="2025-12-11",
        publish_precision="day",
        available_datetime="2025-12-11",
        content_sha256=sha256_bytes(pol_html),
        raw_rel_path="raw/policy/cewc/2025/pol.html",
        mime_type="text/html",
        file_ext="html",
    )
    rec_tech = RawRecord(
        raw_id="raw_tech_01",
        source_type="report",
        source_id="tech_report",
        source_name="技术分析研报",
        title="国债高频与技术择时方法论",
        publish_datetime="2025-12-12",
        publish_date="2025-12-12",
        publish_precision="day",
        available_datetime="2025-12-12",
        content_sha256=sha256_bytes(tech_md),
        raw_rel_path="raw/report/tech_report/2025/tech.md",
        mime_type="text/markdown",
        file_ext="md",
    )

    mock_store = _MockRawStore(cfg.data_root, [(rec_pol, pol_html), (rec_tech, tech_md)])
    pipe = CuratedPipeline(cfg)
    try:
        # L1 + L2 incremental clean from Pillar 2
        clean_stats = pipe.run_clean_from_raw_store(mock_store)  # type: ignore[arg-type]
        assert clean_stats["cleaned"] == 2
        assert clean_stats["failed"] == 0
        assert len(mock_store.etl_callbacks) == 2
        assert all(cb["curated_rel_path"].startswith("curated/docs/md/") for cb in mock_store.etl_callbacks)

        # Second run MUST be a no-op (idempotent incremental state)
        clean_stats2 = pipe.run_clean_from_raw_store(mock_store)  # type: ignore[arg-type]
        assert clean_stats2["seen"] == 0

        # L4 policy signals + sample daily yields + high-freq rows
        pol_stats = pipe.run_build_policy_features()
        assert pol_stats["policy_docs"] == 1
        assert pol_stats["feature_rows"] > 0

        pipe.pit_store.write_low_freq_rows(
            [
                PitFeatureRow(series_id="TB0YWI0C", obs_date="2025-12-11", available_datetime="2025-12-11", value=1.80, frequency="daily"),
                PitFeatureRow(series_id="TB0YWI0C", obs_date="2025-12-12", available_datetime="2025-12-12", value=1.78, frequency="daily"),
                PitFeatureRow(series_id="TB1YWI0C", obs_date="2025-12-11", available_datetime="2025-12-11", value=1.35, frequency="daily"),
                PitFeatureRow(series_id="TB1YWI0C", obs_date="2025-12-12", available_datetime="2025-12-12", value=1.33, frequency="daily"),
            ]
        )
        pipe.pit_store.write_high_freq_rows(
            [
                HighFreqRow(
                    dataset="dm_bsforce_5m",
                    symbol="10Y_CGB",
                    event_ts="2025-12-12T09:35:00+08:00",
                    available_ts="2025-12-12T09:35:00+08:00",
                    close=1.785,
                    volume=120.0,
                )
            ]
        )

        # L3 rule-mode extraction
        ext_stats = pipe.run_extract_assets(prompt_name="technical_highfreq_v1", mode="rule")
        assert ext_stats["main"] >= 1
    finally:
        pipe.close()

    # 2. Verify DuckDB views exist & queryable
    db_path = refresh_duckdb_views(cfg.curated_dir)
    con = duckdb.connect(str(db_path), read_only=True)
    try:
        assert con.execute("SELECT COUNT(*) FROM v_documents").fetchone()[0] == 2
        assert con.execute("SELECT COUNT(*) FROM v_research_assets").fetchone()[0] >= 1
        assert con.execute("SELECT COUNT(*) FROM v_features_low_freq").fetchone()[0] > 0
        assert con.execute("SELECT COUNT(*) FROM v_features_high_freq").fetchone()[0] == 1
    finally:
        con.close()

    # 3. Verify ResearchHub cross-project SDK
    hub = ResearchHub.open(cfg.curated_dir)
    stats = hub.stats()
    assert stats["documents"] == 2
    assert stats["assets_main"] >= 1

    assets = hub.query_assets(domain="technical_analysis")
    assert isinstance(assets, list) and len(assets) >= 1
    first_asset = assets[0]

    # Search chunks
    hits = hub.search_chunks("国债收益率 均线", top_k=5)
    assert len(hits) >= 1

    # Load PIT panel + enriched manifest (economic_group & description MUST be populated!)
    panel, manifest = hub.load_pit_panel(
        ["TB0YWI0C", "TB1YWI0C", "POLICY__mon_stance"],
        start="2025-12-11",
        end="2025-12-12",
        include_curve_features=True,
        return_manifest=True,
    )
    assert not panel.empty
    assert panel.loc[pd.Timestamp("2025-12-12"), "POLICY__mon_stance"] == -3.0
    assert (manifest["economic_group"].astype(str).str.len() > 0).all()
    assert (manifest["description"].astype(str).str.len() > 0).all()

    # Load high-frequency data
    hf = hub.load_high_freq("dm_bsforce_5m", symbols=["10Y_CGB"])
    assert len(hf) == 1

    # Export verifiable hypothesis experiment pack
    pack = hub.export_hypothesis_pack(
        [first_asset.asset_id],
        tmp_path / "exp_pack",
        date_range=("2025-12-11", "2025-12-12"),
    )
    assert pack["hypothesis_json"].is_file()
    assert pack["evidence_card_md"].is_file()
    assert pack["feature_manifest_csv"].is_file()
    hyp_data = json.loads(pack["hypothesis_json"].read_text(encoding="utf-8"))
    assert hyp_data["asset_count"] == 1

    # Export multi-sheet Excel review & bond-strategy CSV
    xlsx_path = hub.export_excel_review(tmp_path / "review.xlsx")
    assert xlsx_path.is_file()
    bs_out = hub.export_bond_strategy_csv(
        tmp_path / "bs_csv",
        series_ids=["TB0YWI0C", "TB1YWI0C", "POLICY__mon_stance"],
        start="2025-12-11",
        end="2025-12-12",
    )
    assert bs_out["daily_output_csv"].is_file()
    assert bs_out["feature_manifest_csv"].is_file()

    # Closed-loop verification writeback
    updated = hub.record_verification(
        first_asset.asset_id,
        "verified",
        metrics={"oos_ic": 0.071, "sharpe": 1.35},
        project="bond-strategy",
        run_id="exp_2025_10y",
        report_ref="artifacts/10y/results.json",
    )
    assert updated.verification_status == "verified"
    reloaded = hub.get_asset(first_asset.asset_id)
    assert reloaded is not None
    assert reloaded.verification_status == "verified"
    assert reloaded.backtest_refs[0].metrics["sharpe"] == 1.35


def test_cli_curated_mounted_on_root_rhub() -> None:
    runner = CliRunner()
    res = runner.invoke(root_cli_app, ["curated", "--help"])
    assert res.exit_code == 0
    for cmd in ("clean", "extract", "build-features", "export", "query-assets", "benchmark-pdfs"):
        assert cmd in res.output
