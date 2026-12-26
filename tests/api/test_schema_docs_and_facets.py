"""Tests for standardized asset_class/freq filtering, category-scoped facets, and localhost self-describing API docs."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "raw_store"))
from _helpers import make_valid_pdf_bytes  # noqa: E402

from research_hub.api.app import create_app
from research_hub.common.contracts import RawEnvelope
from research_hub.raw_store.store import RawStore
from research_hub.raw_store.unified_db import classify_asset_classes, classify_freq_bucket


def _seed_diverse_assets(tmp_path: Path) -> RawStore:
    store = RawStore(data_root=tmp_path / "data")
    pdf_res = store.ingest(
        RawEnvelope(
            source_type="report",
            source_id="fxbaogao_legacy",
            source_name="发现报告存量研报",
            title="高频微观结构与多资产因子研究",
            author_or_org="开源证券",
            payload=make_valid_pdf_bytes(),
            mime_type="application/pdf",
            file_ext="pdf",
            publish_date="2026-02-01",
            publish_precision="day",
        )
    )
    assert pdf_res.raw_id is not None

    assets_dir = store.config.curated_dir / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)
    rows = [
        # 1. A-share 5m factor (with formula_latex)
        {
            "asset_id": "ast_f_ashare_5m",
            "asset_category": "factor",
            "asset_type": "factor",
            "factor_subtype": "high_freq_volume_price",
            "domain": "equity",
            "horizon_and_freq": "5m",
            "title": "A股尾盘量价背离因子",
            "summary": "基于全A股票5分钟K线构造尾盘量价背离信号。",
            "core_hypothesis": "尾盘缩量拉升个股次日易回落。",
            "formula_latex": r"F_t = \text{corr}(V_{t,i}, r_{t,i})",
            "empirical_universe": "万得全A / 沪深300",
            "is_asset_agnostic": False,
            "target_assets": ["CSI_All_Share"],
            "verification_status": "ready_for_test",
            "data_readiness_score": 0.9,
        },
        # 2. A-share 15m factor (also falls into freq=minute bucket)
        {
            "asset_id": "ast_f_ashare_15m",
            "asset_category": "factor",
            "asset_type": "factor",
            "factor_subtype": "high_freq_volume_price",
            "domain": "equity",
            "horizon_and_freq": "15m",
            "title": "中证1000十五分钟成交集中度因子",
            "summary": "刻画中证1000成分股日内15分钟成交集中度。",
            "core_hypothesis": "成交过度集中预示筹码松动。",
            "is_asset_agnostic": False,
            "target_assets": ["中证1000"],
            "verification_status": "untested",
            "data_readiness_score": 0.7,
        },
        # 3. Commodity futures daily factor
        {
            "asset_id": "ast_f_cta_daily",
            "asset_category": "factor",
            "asset_type": "factor",
            "factor_subtype": "cross_asset",
            "domain": "futures",
            "horizon_and_freq": "daily",
            "title": "商品期货展期收益率CTA动量因子",
            "summary": "利用原油、螺纹等商品期货近远月展期收益构建CTA信号。",
            "core_hypothesis": "贴水结构下的多头动量更持久。",
            "is_asset_agnostic": False,
            "target_assets": ["商品期货", "螺纹"],
            "verification_status": "verified",
            "data_readiness_score": 0.95,
        },
        # 4. Tick methodology (legacy daily freq upgraded via reproduction_data_spec!)
        {
            "asset_id": "ast_m_tick_lob",
            "asset_category": "methodology",
            "asset_type": "methodology",
            "methodology_subtype": "ml_modeling",
            "domain": "high_freq",
            "horizon_and_freq": "daily",
            "title": "深度限价订单簿深度学习建模框架",
            "summary": "利用 Level2 逐笔订单簿快照训练 CNN-LSTM 预测短期价格。",
            "core_hypothesis": "多档盘口不对称特征具备显著微秒级预测能力。",
            "formula_latex": r"\hat{y}_t = f_\theta(\text{LOB}_{t-L:t})",
            "is_asset_agnostic": True,
            "target_assets": [],
            "reproduction_data_spec": [
                {
                    "data_name": "逐笔 Level2 订单簿行情",
                    "category": "microstructure",
                    "frequency": "tick",
                    "required_fields": ["bid1", "ask1", "bid_vol1", "ask_vol1"],
                    "local_availability": "need_external",
                }
            ],
            "verification_status": "ready_for_test",
            "data_readiness_score": 0.6,
        },
        # 5. Minute methodology (overseas equity)
        {
            "asset_id": "ast_m_minute_us",
            "asset_category": "methodology",
            "asset_type": "methodology",
            "methodology_subtype": "backtest_eval",
            "domain": "quant_methodology",
            "horizon_and_freq": "1m",
            "title": "美股高频执行滑点与冲击成本评估框架",
            "summary": "基于 NASDAQ / AAPL 1分钟行情估计市场冲击函数。",
            "core_hypothesis": "平方根冲击模型在美股高频回测中更贴合实盘。",
            "is_asset_agnostic": False,
            "target_assets": ["AAPL", "NASDAQ"],
            "verification_status": "verified",
            "data_readiness_score": 0.85,
        },
    ]
    (assets_dir / "research_assets.jsonl").write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n",
        encoding="utf-8",
    )
    return store


def test_classifiers_and_category_scoped_asset_class_and_freq_filtering(tmp_path: Path) -> None:
    # Unit-level classifier checks
    assert "rates_bond" in classify_asset_classes({"title": "10Y国债期限利差因子", "domain": "rates_bond"})
    assert "index_derivatives" in classify_asset_classes({"title": "50ETF期权隐含波动率VIX曲面", "domain": "other"})
    assert "etf" in classify_asset_classes({"title": "行业ETF轮动因子", "domain": "equity"})
    assert "hk_equity" in classify_asset_classes({"title": "港股通南向资金因子", "target_assets": ["HK_Connect"]})
    assert classify_freq_bucket("1M") == "monthly"
    assert classify_freq_bucket("1m") == "minute"
    assert classify_freq_bucket("1h") == "hourly"
    assert classify_freq_bucket("quarterly") == "other"

    store = _seed_diverse_assets(tmp_path)
    client = TestClient(create_app(store, serve_frontend=False))

    # 1. Factor tab filtered by asset_class=a_share
    f_ashare = client.get("/api/v1/assets", params={"category": "factor", "asset_class": "a_share"}).json()
    assert f_ashare["total"] == 2
    assert {it["asset_id"] for it in f_ashare["items"]} == {"ast_f_ashare_5m", "ast_f_ashare_15m"}
    for it in f_ashare["items"]:
        assert "a_share" in it["asset_classes"]
        assert it["freq_bucket"] == "minute"

    # Global top tab counts remain accurate, while facets are scoped to category=factor
    kpi_f = f_ashare["kpi"]
    assert kpi_f["factor_count"] == 3
    assert kpi_f["methodology_count"] == 2
    f_ac_map = {x["asset_class"]: x["count"] for x in kpi_f["by_asset_class"]}
    assert f_ac_map == {"a_share": 2, "commodity_futures": 1}
    f_freq_map = {x["freq"]: x["count"] for x in kpi_f["by_freq_bucket"]}
    assert f_freq_map == {"minute": 2, "daily": 1}

    # 2. Exact freq filter (5m) still works alongside bucket filter (minute)
    f_5m = client.get("/api/v1/assets", params={"category": "factor", "freq": "5m"}).json()
    assert [it["asset_id"] for it in f_5m["items"]] == ["ast_f_ashare_5m"]

    f_min = client.get("/api/v1/assets", params={"category": "factor", "freq": "minute"}).json()
    assert f_min["total"] == 2

    # 3. Methodology tab filtered by freq=tick (reproduction_data_spec fallback!) and freq=minute
    m_tick = client.get("/api/v1/assets", params={"category": "methodology", "freq": "tick"}).json()
    assert [it["asset_id"] for it in m_tick["items"]] == ["ast_m_tick_lob"]
    assert m_tick["items"][0]["freq_bucket"] == "tick"
    assert "agnostic" in m_tick["items"][0]["asset_classes"]

    # Methodology facets are scoped strictly to methodologies (tick=1, minute=1; agnostic=1, overseas_equity=1)
    kpi_m = m_tick["kpi"]
    assert kpi_m["factor_count"] == 3
    assert kpi_m["methodology_count"] == 2
    m_freq_map = {x["freq"]: x["count"] for x in kpi_m["by_freq_bucket"]}
    assert m_freq_map == {"tick": 1, "minute": 1}
    m_ac_map = {x["asset_class"]: x["count"] for x in kpi_m["by_asset_class"]}
    assert m_ac_map == {"overseas_equity": 1, "agnostic": 1}

    m_min = client.get("/api/v1/assets", params={"category": "methodology", "freq": "minute"}).json()
    assert [it["asset_id"] for it in m_min["items"]] == ["ast_m_minute_us"]


def test_self_describing_schema_llms_txt_markdown_and_openapi(tmp_path: Path) -> None:
    store = _seed_diverse_assets(tmp_path)

    # Test both api_only and fullstack_static modes to verify /llms.txt & /api-docs.md are never shadowed by StaticFiles
    for serve_fe in (False, True):
        client = TestClient(create_app(store, serve_frontend=serve_fe))

        # 1. GET /api/v1/schema (and /api/schema alias)
        schema_resp = client.get("/api/v1/schema")
        assert schema_resp.status_code == 200
        schema = schema_resp.json()
        assert client.get("/api/schema").status_code == 200

        base_url = schema["service"]["base_url"]
        assert base_url.startswith("http://")
        assert schema["service"]["discovery_urls"]["llms_txt"] == f"{base_url}/llms.txt"
        assert schema["service"]["discovery_urls"]["markdown_docs"] == f"{base_url}/api-docs.md"

        # Database tables & live row counts
        table_names = {t["name"] for t in schema["database"]["tables"]}
        for required_tbl in (
            "research_assets",
            "asset_sources",
            "research_assets_fts",
            "curated_documents",
            "prompt_runs",
            "raw_items",
            "attachments",
            "quarantine_log",
        ):
            assert required_tbl in table_names
        assert schema["database"]["table_counts"]["research_assets"] == 5
        assert schema["database"]["table_counts"]["raw_items"] == 1

        # Enums & live summary
        for enum_key in (
            "category",
            "asset_class",
            "freq",
            "verification_status",
            "factor_subtype",
            "methodology_subtype",
        ):
            assert len(schema["enums"][enum_key]) >= 3

        live = schema["live_summary"]
        assert live["factor_count"] == 3
        assert live["methodology_count"] == 2
        assert live["formula_coverage"]["factor_with_latex"] == 1
        assert live["formula_coverage"]["methodology_with_latex"] == 1
        assert len(live["sample_assets"]) == 5
        assert len(schema["endpoints"]) >= 15
        assert base_url in schema["quickstart"]["curl"]
        assert base_url in schema["quickstart"]["python_requests"]

        # 2. GET /llms.txt & GET /api-docs.md return text/markdown with live schema details
        for doc_path in ("/llms.txt", "/api-docs.md"):
            resp = client.get(doc_path)
            assert resp.status_code == 200
            assert "text/markdown" in resp.headers.get("content-type", "")
            body = resp.text
            assert base_url in body
            assert "research_assets" in body
            assert "raw_items" in body
            assert "/api/v1/assets" in body
            assert "a_share" in body
            assert "commodity_futures" in body
            assert "tick" in body
            assert "minute" in body

        # 3. GET /openapi.json returns HTTP 200 with enriched routes
        oa = client.get("/openapi.json")
        assert oa.status_code == 200
        oa_json = oa.json()
        assert "/api/v1/schema" in oa_json["paths"]
        assert "/api/v1/assets" in oa_json["paths"]
        asset_params = {p["name"] for p in oa_json["paths"]["/api/v1/assets"]["get"]["parameters"]}
        assert "asset_class" in asset_params
        assert "freq" in asset_params
