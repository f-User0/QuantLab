"""End-to-end integration test verifying Pillar 1 -> Pillar 2 -> Pillar 3 working together."""

from __future__ import annotations

from pathlib import Path

import pymupdf
from fastapi.testclient import TestClient

from research_hub import RawStore, ResearchHub
from research_hub.collectors.connectors.reports import LocalInboxConnector
from research_hub.common.config import load_config
from research_hub.curated.pipeline import CuratedPipeline
from research_hub.raw_store.views import generate_views
from research_hub.raw_store.web.app import create_app


def _make_sample_report_pdf(path: Path) -> None:
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text(
        (50, 72),
        "固定收益技术分析专题报告",
        fontname="china-s",
        fontsize=14,
    )
    page.insert_text(
        (50, 120),
        "当10Y国债收益率跌破5日均线且DR007低于1.8%时，做多国债期货具有显著正收益。",
        fontname="china-s",
        fontsize=11,
    )
    page.insert_text(
        (50, 155),
        "期限利差因子 Slope_10Y_2Y = 10Y国债收益率 - 2Y国债收益率，反映曲线陡峭化程度。",
        fontname="china-s",
        fontsize=11,
    )
    doc.save(path)
    doc.close()


def test_full_three_pillar_pipeline(tmp_path: Path) -> None:
    cfg = load_config(data_root=tmp_path / "data")
    cfg.ensure_dirs()

    # 1. Pillar 1: Drop a dirty-named brokerage PDF into inbox and ingest via LocalInboxConnector
    inbox_pdf = cfg.inbox_dir / "东方证券_20260715_国债技术分析方法论_【发现报告 fxbaogao.com】_副本.pdf"
    _make_sample_report_pdf(inbox_pdf)

    store = RawStore(cfg)
    connector = LocalInboxConnector(
        source_id="local_inbox",
        source_cfg={"name": "本地研报收件箱"},
        hub_cfg=cfg,
    )
    summary = connector.run(store)
    assert summary.created == 1
    assert summary.errors == 0

    # Idempotency check: re-running skips already-ingested PDF
    summary2 = connector.run(store)
    assert summary2.created == 0
    assert summary2.deduplicated >= 1 or summary2.skipped_seen >= 1

    # 2. Pillar 2: Confirm RawStore catalog, views, and Web UI
    stats = store.stats()
    assert stats["total_items"] == 1
    assert stats["by_type"][0]["source_type"] == "report"

    # 3. Pillar 3: Consume read-only from Pillar 2, clean PDF, chunk, extract, backfill FTS5
    pipe = CuratedPipeline(cfg)
    try:
        clean_res = pipe.run_clean_from_raw_store(store, source_types=["report"])
        assert clean_res["cleaned"] == 1
        assert clean_res["failed"] == 0

        extract_res = pipe.run_extract_assets(prompt_name="technical_highfreq_v1", mode="rule")
        assert extract_res["assets_total"] >= 1
    finally:
        pipe.close()

    # Pillar 2 FTS5 should now find text inside the PDF thanks to Pillar 3 backfill!
    hits = store.search(q="Slope_10Y_2Y")
    assert hits["total"] == 1

    # Regenerate static Markdown catalog and verify dual links
    views = generate_views(store)
    assert len(views) >= 3
    index_md = (cfg.catalog_views_dir / "INDEX.md").read_text(encoding="utf-8")
    assert "INDEX" in index_md or "Research Hub" in index_md

    # Verify FastAPI Web UI serves real search results
    client = TestClient(create_app(store))
    resp = client.get("/api/search", params={"q": "Slope_10Y_2Y"})
    assert resp.status_code == 200
    assert len(resp.json()["items"]) == 1

    # 4. Cross-project SDK verification
    hub = ResearchHub.open(cfg.curated_dir)
    hub_stats = hub.stats()
    assert hub_stats["documents"] == 1
    assert hub_stats["chunks"] >= 1
    assert hub_stats["assets_total"] >= 1

    assets = hub.query_assets()
    assert len(assets) >= 1
    pack_dir = tmp_path / "exported_pack"
    pack = hub.export_hypothesis_pack([assets[0].asset_id], pack_dir)
    assert any(Path(p).is_file() for p in pack.values())
