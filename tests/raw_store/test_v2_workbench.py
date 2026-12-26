"""Tests for Iteration v2 Unified Workbench: /api/assets, /verify, /export-batch, /api/sources/matrix, HYPOTHESES.md."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).parent))
from _helpers import make_valid_pdf_bytes  # noqa: E402

from research_hub.common.contracts import RawEnvelope
from research_hub.raw_store.assets import AssetRepository
from research_hub.raw_store.store import RawStore
from research_hub.raw_store.views import generate_views
from research_hub.raw_store.web.app import create_app


def _seed_store_and_assets(tmp_path: Path) -> tuple[RawStore, str]:
    store = RawStore(data_root=tmp_path / "data")
    pdf_res = store.ingest(
        RawEnvelope(
            source_type="report",
            source_id="fxbaogao_legacy",
            source_name="发现报告存量研报",
            title="基本面量化之一：国债的重要因子",
            author_or_org="东证期货",
            payload=make_valid_pdf_bytes(),
            mime_type="application/pdf",
            file_ext="pdf",
            publish_date="2025-12-05",
            publish_precision="day",
        )
    )
    assert pdf_res.raw_id is not None

    assets_dir = store.config.curated_dir / "assets"
    cards_dir = assets_dir / "cards"
    cards_dir.mkdir(parents=True, exist_ok=True)
    (cards_dir / "ast_v2_agnostic.md").write_text("# 通用方法论卡片\n", encoding="utf-8")
    (cards_dir / "ast_v2_specific.md").write_text("# 10Y国债因子卡片\n", encoding="utf-8")

    rows = [
        # 1. Full v2 asset-agnostic methodology
        {
            "asset_id": "ast_v2_agnostic",
            "asset_type": "methodology",
            "granularity": "framework",
            "domain": "quant_methodology",
            "horizon_and_freq": "daily",
            "title": "弹性网回归多因子筛选框架",
            "summary": "结合 L1/L2 正则化在高共线性宏观变量中筛选稳健预测因子。",
            "phenomenon_or_factor": "宏观时间序列高度共线性导致 OLS 过拟合现象",
            "core_hypothesis": "通过 Alpha=0.5 的弹性网回归可在任意大类资产预测中提升样本外稳定性",
            "validation_method": "滚动窗口划分训练/验证集，比较弹性网与 OLS 的样本外 ICIR 与方向胜率",
            "is_asset_agnostic": True,
            "asset_applicability_note": "无特定资产限制，可迁移至债券、股票与商品宏观测算",
            "target_assets": [],
            "reproduction_data_spec": [
                {
                    "data_name": "宏观先行指标宽表",
                    "category": "macro",
                    "frequency": "monthly",
                    "required_fields": ["PMI", "M2_YoY", "TSF_YoY"],
                    "min_history": "5Y",
                    "local_availability": "available_in_hub",
                    "notes": "本地 Wind/东财宏观库已有",
                }
            ],
            "inputs_required": [
                {"raw_name": "官方制造业PMI", "canonical_name": "PMI", "indicator_code": "M0017126", "matched_in_catalog": True}
            ],
            "formula_or_logic": "min ||y - Xw||^2 + lambda*(0.5*||w||_1 + 0.5*||w||_2^2)",
            "missing_params": ["lambda交叉验证网格"],
            "expected_direction": "neutral",
            "applicable_regime": "高共线性多指标建模场景",
            "failure_conditions": "样本量过少或结构性政策断点",
            "evidence_quotes": [
                {
                    "doc_id": "doc_001",
                    "raw_id": pdf_res.raw_id,
                    "title": "基本面量化之一：国债的重要因子",
                    "source_id": "fxbaogao_legacy",
                    "publish_datetime": "2025-12-05",
                    "pdf_page": 15,
                    "report_page": "15",
                    "quote": "弹性网回归在 Alpha=0.5 时兼具变量选择与组效应保留能力。",
                }
            ],
            "faithfulness_status": "verified",
            "audit_status": "approved",
            "verification_status": "ready_for_test",
            "data_readiness_score": 1.0,
            "backtest_refs": [],
        },
        # 2. Full v2 asset-specific factor
        {
            "asset_id": "ast_v2_specific",
            "asset_type": "factor",
            "granularity": "single_factor",
            "domain": "rates_bond",
            "horizon_and_freq": "daily",
            "title": "10Y-1Y期限利差动量因子",
            "summary": "国债期限利差陡峭化领先十年期国债收益率下行。",
            "phenomenon_or_factor": "资金面宽松驱动短端下行快于长端的牛陡传导现象",
            "core_hypothesis": "当 10Y-1Y 国债期限利差处于历史高位且 DR007 回落时，未来 20 个交易日 10Y 收益率倾向于下行",
            "validation_method": "计算 10Y-1Y 20日变化并按分位数分组检验 T+20 收益率变化",
            "is_asset_agnostic": False,
            "asset_applicability_note": "专用于中国利率债（10Y 国债及国债期货 T 合约）",
            "target_assets": ["10Y_CGB", "T_FUTURES"],
            "reproduction_data_spec": [
                {
                    "data_name": "中债国债收益率曲线",
                    "category": "rates",
                    "frequency": "daily",
                    "required_fields": ["TB1YWI0C", "TB0YWI0C"],
                    "min_history": "10Y",
                    "local_availability": "available_in_hub",
                    "notes": "daily_output.csv 已覆盖",
                },
                {
                    "data_name": "银行间DR007",
                    "category": "liquidity",
                    "frequency": "daily",
                    "required_fields": ["DR007"],
                    "min_history": "5Y",
                    "local_availability": "partial",
                    "notes": "需补齐近期CFETS定盘",
                },
            ],
            "inputs_required": [],
            "formula_or_logic": "spread_10_1 = Y10 - Y1; signal = zscore(spread_10_1, 60)",
            "missing_params": [],
            "expected_direction": "negative_yield",
            "applicable_regime": "货币宽松周期",
            "failure_conditions": "突发通胀上行或政府债天量供给冲击",
            "evidence_quotes": [
                {
                    "doc_id": "doc_001",
                    "raw_id": pdf_res.raw_id,
                    "title": "基本面量化之一：国债的重要因子",
                    "source_id": "fxbaogao_legacy",
                    "publish_datetime": "2025-12-05",
                    "pdf_page": 22,
                    "report_page": "22",
                    "quote": "期限利差走阔后，配置盘拉长久期推动长端收益率回落。",
                }
            ],
            "faithfulness_status": "verified",
            "audit_status": "approved",
            "verification_status": "untested",
            "data_readiness_score": 0.75,
            "backtest_refs": [],
        },
        # 3. Legacy v1 asset missing v2 fields (tests backward-compatible normalization)
        {
            "asset_id": "ast_legacy_v1",
            "asset_type": "hypothesis",
            "domain": "macro",
            "horizon_and_freq": "monthly",
            "target_assets": ["CGB_curve"],
            "title": "社融增速领先国债收益率",
            "summary": "社融存量同比拐点领先利率顶部约 1-2 个季度。",
            "core_hypothesis": "社融同比拐头向下预示实体融资需求趋弱，利多长端利率债。",
            "inputs_required": [
                {"raw_name": "社融存量同比", "canonical_name": "TSF_YoY", "indicator_code": "M5525763", "frequency": "monthly", "matched_in_catalog": False, "source_hint": "宏观"}
            ],
            "formula_or_logic": "diff(TSF_YoY, 3) < 0",
            "evidence_quotes": [],
            "verification_status": "untested",
            "data_readiness_score": 0.2,
        },
    ]
    (assets_dir / "research_assets.jsonl").write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n",
        encoding="utf-8",
    )
    return store, pdf_res.raw_id


def test_v2_assets_api_filters_verify_and_exports(tmp_path: Path) -> None:
    store, pdf_raw_id = _seed_store_and_assets(tmp_path)
    app = create_app(store=store)
    client = TestClient(app)

    # 1. Home page renders minimalist v5 editorial workbench with zero external CDN links
    home = client.get("/")
    assert home.status_code == 200
    assert "因子与方法" in home.text
    assert "原始资料" in home.text
    assert "图表与脉络" in home.text
    assert "https://cdn" not in home.text
    assert "unpkg.com" not in home.text

    # 2. List all assets & verify KPI summary + backward-compatible normalization
    all_res = client.get("/api/assets").json()
    assert all_res["total"] == 3
    assert all_res["summary"]["agnostic_count"] == 1
    assert all_res["summary"]["specific_count"] == 2
    assert all_res["summary"]["explicit_ready_for_test"] == 1

    # Verify legacy v1 item got synthesized reproduction_data_spec & phenomenon_or_factor
    leg = client.get("/api/assets/ast_legacy_v1").json()
    assert leg["is_asset_agnostic"] is False
    assert leg["phenomenon_or_factor"]
    assert len(leg["reproduction_data_spec"]) == 1
    assert leg["reproduction_data_spec"][0]["local_availability"] == "need_external"

    # 3. Filter asset_scope=agnostic vs specific
    agn = client.get("/api/assets", params={"asset_scope": "agnostic"}).json()
    assert [it["asset_id"] for it in agn["items"]] == ["ast_v2_agnostic"]

    spec = client.get("/api/assets", params={"asset_scope": "specific", "target_asset": "10Y_CGB"}).json()
    assert [it["asset_id"] for it in spec["items"]] == ["ast_v2_specific"]

    # 4. Keyword + min_readiness filtering
    q_res = client.get("/api/assets", params={"q": "DR007", "min_readiness": 0.5}).json()
    assert [it["asset_id"] for it in q_res["items"]] == ["ast_v2_specific"]

    # 5. Detail endpoint enriches raw_rel_path & pdf_page for citation jump
    detail = client.get("/api/assets/ast_v2_agnostic").json()
    assert detail["evidence_quotes"][0]["raw_id"] == pdf_raw_id
    assert detail["evidence_quotes"][0]["pdf_page"] == 15
    assert detail["evidence_quotes"][0]["raw_rel_path"].startswith("raw/report/")
    assert detail["card_rel_path"] == "curated/assets/cards/ast_v2_agnostic.md"

    # 6. Verify status persistence & reload check
    bad_v = client.post("/api/assets/ast_v2_specific/verify", json={"status": "invalid_state"})
    assert bad_v.status_code == 400

    ok_v = client.post(
        "/api/assets/ast_v2_specific/verify",
        json={"status": "verified", "note": "2023-2025样本外IC=0.14，方向胜率58%", "metrics": {"ic": 0.14}},
    )
    assert ok_v.status_code == 200
    assert ok_v.json()["asset"]["verification_status"] == "verified"

    # Reload fresh repository from disk to prove atomic persistence
    fresh_repo = AssetRepository(store)
    reloaded = fresh_repo.get("ast_v2_specific")
    assert reloaded is not None
    assert reloaded["verification_status"] == "verified"
    assert "样本外IC=0.14" in reloaded["verification_note"]
    assert len(reloaded["backtest_refs"]) == 1

    # 7. Single & batch JSON migration exports
    single_exp = client.get("/api/assets/ast_v2_agnostic/export")
    assert single_exp.status_code == 200
    single_pkg = single_exp.json()
    assert single_pkg["count"] == 1
    assert single_pkg["assets"][0]["is_asset_agnostic"] is True

    batch_exp = client.post(
        "/api/assets/export-batch",
        json={"asset_ids": ["ast_v2_agnostic", "ast_v2_specific"]},
    )
    assert batch_exp.status_code == 200
    batch_pkg = batch_exp.json()
    assert batch_pkg["count"] == 2
    assert {a["asset_id"] for a in batch_pkg["assets"]} == {"ast_v2_agnostic", "ast_v2_specific"}

    # 8. PDF file endpoint returns Accept-Ranges for #page=N jumping
    pdf_resp = client.get(f"/api/raw/{pdf_raw_id}/file")
    assert pdf_resp.status_code == 200
    assert pdf_resp.headers.get("accept-ranges") == "bytes"


def test_v2_sources_matrix_and_hypotheses_markdown_view(tmp_path: Path) -> None:
    store, _ = _seed_store_and_assets(tmp_path)
    app = create_app(store=store)
    client = TestClient(app)

    # 1. Sources matrix combines real configs/sources.yaml with temp catalog.db
    matrix = client.get("/api/sources/matrix").json()
    assert matrix["summary"]["total_configured"] > 0
    statuses = {s["launch_status"] for s in matrix["sources"]}
    assert "needs_auth_or_tool" in statuses  # fxbaogao / wechat_weread / dm_market
    assert "blocked" in statuses  # imf_rss / nbs_numeric_api / cfets_yield_json
    assert any(s["source_id"] == "fxbaogao_legacy" for s in matrix["catalog_only_sources"])

    # 2. generate_views creates HYPOTHESES.md with zero absolute paths and relative links
    outputs = generate_views(store)
    assert "HYPOTHESES.md" in outputs
    hyp_md = outputs["HYPOTHESES.md"].read_text(encoding="utf-8")
    idx_md = outputs["INDEX.md"].read_text(encoding="utf-8")

    assert str(tmp_path) not in hyp_md
    assert "/Users/" not in hyp_md
    assert "无特定资产限制 / 通用方法论" in hyp_md
    assert "弹性网回归多因子筛选框架" in hyp_md
    assert "../../curated/assets/cards/ast_v2_agnostic.md" in hyp_md
    assert "../../raw/report/fxbaogao_legacy/" in hyp_md
    assert "HYPOTHESES.md" in idx_md


def test_v3_charts_api_real_curves_and_empty_fallback(tmp_path: Path) -> None:
    # 1. Empty store degrades gracefully without errors
    empty_store = RawStore(data_root=tmp_path / "empty_data")
    empty_client = TestClient(create_app(store=empty_store))
    c_empty = empty_client.get("/api/charts/market-curves")
    assert c_empty.status_code == 200
    c_data = c_empty.json()
    assert c_data["futures_5m"]["available"] is False
    assert c_data["cn_us_yield"]["available"] is False
    assert c_data["policy_tone"]["available"] is False

    ov_empty = empty_client.get("/api/charts/overview")
    assert ov_empty.status_code == 200
    assert ov_empty.json()["headline"]["total_raw_items"] == 0

    # 2. Populated store with all 3 real curve formats (including a 10000x outlier in 5m futures!)
    store, _ = _seed_store_and_assets(tmp_path)

    # Seed kline_5m CSV where historical scaling glitches outnumber normal rows (6 glitches + 4 normal rows)
    k5_dir = store.config.raw_dir / "market_data" / "eastmoney_kline" / "kline_5m" / "2026"
    k5_dir.mkdir(parents=True, exist_ok=True)
    glitch_lines = "\n".join(
        f"2026-12-11 10:{10 + i:02d},1121786.9,1121785.6,1121787.5,1121784.9,1634,1800000000"
        for i in range(6)
    )
    (k5_dir / "20261225_T_MAIN_5m_test.csv").write_text(
        "datetime,open,close,high,low,volume,amount\n"
        + glitch_lines
        + "\n"
        "2026-12-25 14:50,110.420,110.440,110.450,110.415,1200,1300000000\n"
        "2026-12-25 14:55,110.440,110.455,110.460,110.435,1366,1508736100\n"
        "2026-12-25 15:00,110.455,110.450,110.455,110.440,1964,2169204900\n"
        "2026-12-25 15:05,110.450,110.465,110.470,110.445,808,890000000\n",
        encoding="utf-8",
    )

    # Seed eastmoney_macro CN/US treasury yield JSON
    y_dir = store.config.raw_dir / "market_data" / "eastmoney_macro" / "treasury_yield_cn_us" / "2026"
    y_dir.mkdir(parents=True, exist_ok=True)
    (y_dir / "20261224_cn_us_yield.json").write_text(
        json.dumps(
            [
                {"SOLAR_DATE": "2026-12-24 00:00:00", "EMM00166466": 1.54, "EMG00001310": 5.04, "EMM00588704": 1.12, "EMG00001306": 4.85},
                {"SOLAR_DATE": "2026-12-23 00:00:00", "EMM00166466": 1.52, "EMG00001310": 5.01, "EMM00588704": 1.11, "EMG00001306": 4.82},
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    # Seed curated/features/low_freq/freq=event/year=2025/part.parquet for POLICY__tone
    import pandas as pd

    pq_dir = store.config.curated_dir / "features" / "low_freq" / "freq=event" / "year=2025"
    pq_dir.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(
        [
            {"series_id": "POLICY__tone", "obs_date": "2025-04-25", "value": 1.25},
            {"series_id": "POLICY__tone", "obs_date": "2025-07-22", "value": 0.85},
            {"series_id": "POLICY__tone", "obs_date": "2025-12-11", "value": 2.10},
        ]
    ).to_parquet(pq_dir / "part.parquet", index=False)

    client = TestClient(create_app(store=store))
    curves = client.get("/api/charts/market-curves").json()

    # Futures 5m outlier filtered cleanly (4 normal points remain, latest=110.465)
    assert curves["futures_5m"]["available"] is True
    assert len(curves["futures_5m"]["points"]) == 4
    assert curves["futures_5m"]["latest"] == 110.465

    # CN/US yield curve sorted ascending & spread calculated in bp
    assert curves["cn_us_yield"]["available"] is True
    assert curves["cn_us_yield"]["points"][0]["t"] == "2026-12-23"
    assert curves["cn_us_yield"]["latest_cn10y"] == 1.54
    assert curves["cn_us_yield"]["latest_us10y"] == 5.04
    assert curves["cn_us_yield"]["latest_spread_bp"] == -350.0

    # Policy tone curve aggregated by month
    assert curves["policy_tone"]["available"] is True
    assert len(curves["policy_tone"]["points"]) == 3
    assert curves["policy_tone"]["latest"] == 2.1

    # Charts overview returns monthly ingestion + domain readiness
    ov = client.get("/api/charts/overview").json()
    assert ov["headline"]["total_assets"] == 3
    assert len(ov["monthly_ingestion"]) >= 1
    assert len(ov["domain_readiness"]) == 3


def test_v4_offline_katex_curated_file_security_and_academic_fields(tmp_path: Path) -> None:
    store, pdf_raw_id = _seed_store_and_assets(tmp_path)

    # Create a cropped empirical figure PNG under curated/assets/figures/
    fig_dir = store.config.curated_dir / "assets" / "figures"
    fig_dir.mkdir(parents=True, exist_ok=True)
    png_bytes = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDRfake_empirical_chart_png"
    (fig_dir / "ic_decay.png").write_bytes(png_bytes)

    # Append a full v4 academic asset with all 14 new fields
    v4_asset = {
        "asset_id": "ast_v4_academic",
        "asset_type": "factor",
        "domain": "rates_bond",
        "horizon_and_freq": "daily",
        "title": "高频成交量加权久期溢价因子",
        "subtitle": "基于日内微观结构刻画机构配置盘与交易盘的分歧",
        "summary": "通过日内成交量加权偏离刻画利率债超涨超跌。",
        "core_hypothesis": "当日内成交量向尾盘集中且收益率偏离均值时，次日存在显著均值回复效应。",
        "hypothesis_rationale": "配置盘通常在早盘和午盘初段均匀建仓，而尾盘急拉往往由交易盘情绪驱动。",
        "method_overview": "利用5分钟高频行情计算成交量加权平均收益率与收盘收益率之差。",
        "formula_latex": r"\text{VWD}_t = \frac{\sum_{i=1}^{N} V_{t,i} y_{t,i}}{\sum_{i=1}^{N} V_{t,i}} - y_{t,\text{close}}",
        "indicator_explanations": [
            {"symbol": "V_{t,i}", "name": "区间成交量", "explanation": "第 t 日第 i 个 5 分钟区间成交手数"},
            {"symbol": "y_{t,i}", "name": "区间收益率", "explanation": "第 t 日第 i 个区间末活跃券到期收益率"},
        ],
        "construction_steps": [
            "剔除集合竞价与异常错价成交记录",
            "按日计算成交量加权收益率并与收盘收益率作差",
            "进行 20 日滚动标准化得到日度因子值",
        ],
        "empirical_summary": "样本内多空分组年化收益显著，胜率稳定超过 58%。",
        "empirical_sample_period": "2018-01 至 2025-06",
        "empirical_universe": "10年期国债活跃券及T主连合约",
        "empirical_metrics": [
            {"metric": "RankIC 均值", "value": "0.082", "benchmark": "0.031", "period": "2018-2025", "note": "日度T+1"},
            {"metric": "年化 ICIR", "value": "2.45", "benchmark": "0.95", "period": "2018-2025", "note": "全样本"},
        ],
        "empirical_figures": [
            {
                "rel_path": "curated/assets/figures/ic_decay.png",
                "caption": "图12：因子在不同持有期下的IC衰减曲线",
                "pdf_page": 18,
                "raw_id": pdf_raw_id,
            }
        ],
        "applicable_markets_and_regimes": "适用于高流动性利率债与国债期货市场，在震荡市与宽货币初期效果最佳。",
        "target_assets": ["10Y_CGB", "T_futures"],
        "is_asset_agnostic": False,
        "merged_from_ids": ["ast_raw_a", "ast_raw_b"],
        "source_report_count": 2,
        "evidence_quotes": [
            {
                "doc_id": "doc_001",
                "raw_id": pdf_raw_id,
                "title": "基本面量化之一：国债的重要因子",
                "source_id": "fxbaogao_legacy",
                "publish_datetime": "2025-12-05",
                "pdf_page": 18,
                "quote": "尾盘放量拉升后次日均值回复概率显著高于基准。",
            }
        ],
        "verification_status": "ready_for_test",
        "data_readiness_score": 0.9,
    }
    assets_jsonl = store.config.curated_dir / "assets" / "research_assets.jsonl"
    with assets_jsonl.open("a", encoding="utf-8") as f:
        f.write(json.dumps(v4_asset, ensure_ascii=False) + "\n")

    client = TestClient(create_app(store=store))

    # 1. Offline KaTeX static bundle served locally
    assert client.get("/static/katex/katex.min.js").status_code == 200
    assert client.get("/static/katex/katex.min.css").status_code == 200
    assert client.get("/static/katex/auto-render.min.js").status_code == 200

    # 2. Frontend bundle contains offline KaTeX, Times New Roman unicode-range & 4 academic sections
    html = client.get("/").text
    css_resp = client.get("/assets/styles.css")
    js_resp = client.get("/src/views/assetsView.js")
    bundle = html + (css_resp.text if css_resp.status_code == 200 else "") + (js_resp.text if js_resp.status_code == 200 else "")
    assert "katex.min.js" in html
    assert "Times New Roman" in bundle
    assert "一、核心假设" in bundle
    assert "二、方法与指标定义" in bundle
    assert "三、原文实证分析与证明材料" in bundle
    assert "四、适用市场与结构" in bundle
    assert "https://cdn" not in html

    # 3. /api/curated/file serves cropped figure PNG & blocks path traversal
    ok_png = client.get("/api/curated/file/assets/figures/ic_decay.png")
    assert ok_png.status_code == 200
    assert ok_png.content == png_bytes
    assert "max-age" in ok_png.headers.get("cache-control", "")

    ok_png_prefixed = client.get("/api/curated/file/curated/assets/figures/ic_decay.png")
    assert ok_png_prefixed.status_code == 200
    assert ok_png_prefixed.content == png_bytes

    # Path traversal must be rejected (400/403/404, never 200!)
    assert client.get("/api/curated/file/..%2Fcatalog%2Fcatalog.db").status_code in (400, 403, 404)
    assert client.get("/api/curated/file/assets/../../catalog/catalog.db").status_code in (400, 403, 404)

    # 4. v4 asset detail preserves all 14 fields & ranks first due to rich academic content
    listing = client.get("/api/assets").json()
    assert listing["items"][0]["asset_id"] == "ast_v4_academic"

    detail = client.get("/api/assets/ast_v4_academic").json()
    assert detail["subtitle"] == v4_asset["subtitle"]
    assert detail["hypothesis_rationale"] == v4_asset["hypothesis_rationale"]
    assert detail["method_overview"] == v4_asset["method_overview"]
    assert detail["formula_latex"] == v4_asset["formula_latex"]
    assert len(detail["indicator_explanations"]) == 2
    assert len(detail["construction_steps"]) == 3
    assert detail["empirical_sample_period"] == "2018-01 至 2025-06"
    assert detail["empirical_universe"] == "10年期国债活跃券及T主连合约"
    assert len(detail["empirical_metrics"]) == 2
    assert detail["empirical_figures"][0]["rel_path"] == "assets/figures/ic_decay.png"
    assert detail["source_report_count"] == 2
    assert detail["merged_from_ids"] == ["ast_raw_a", "ast_raw_b"]


def test_v5_category_split_open_original_and_markdown_chapters(tmp_path: Path) -> None:
    store, pdf_raw_id = _seed_store_and_assets(tmp_path)

    # Append explicit v5 records (with factor_subtype / methodology_subtype) + legacy strategy record
    assets_jsonl = store.config.curated_dir / "assets" / "research_assets.jsonl"
    extra_rows = [
        {
            "asset_id": "ast_v5_factor_explicit",
            "asset_type": "factor",
            "asset_category": "factor",
            "factor_subtype": "高频量价",
            "domain": "technical_analysis",
            "horizon_and_freq": "intraday",
            "title": "订单簿失衡度高频因子",
            "summary": "刻画买卖五档挂单量不对称对短期价格冲击的预测能力。",
            "core_hypothesis": "买盘挂单深度显著高于卖盘时，未来5分钟国债期货倾向于上行。",
            "target_assets": ["T_futures"],
            "is_asset_agnostic": False,
            "evidence_quotes": [
                {
                    "doc_id": "doc_001",
                    "raw_id": pdf_raw_id,
                    "title": "基本面量化之一：国债的重要因子",
                    "pdf_page": 9,
                    "quote": "高频订单簿不平衡度在日内具有显著动量效应。",
                }
            ],
            "verification_status": "untested",
            "data_readiness_score": 0.6,
        },
        {
            "asset_id": "ast_v5_method_explicit",
            "asset_type": "methodology",
            "asset_category": "methodology",
            "methodology_subtype": "机器学习建模",
            "domain": "quant_methodology",
            "horizon_and_freq": "daily",
            "title": "LightGBM 时序滚动防泄漏训练框架",
            "summary": "采用带隔离带（Purged K-Fold）的时序交叉验证降低过拟合风险。",
            "core_hypothesis": "引入样本隔离带可有效消除宏观因子标签重叠引发的样本内虚高。",
            "is_asset_agnostic": True,
            "target_assets": [],
            "evidence_quotes": [],
            "verification_status": "ready_for_test",
            "data_readiness_score": 0.95,
        },
        # Legacy record with asset_type="strategy" and no asset_category -> auto-inferred as "methodology"
        {
            "asset_id": "ast_legacy_strategy",
            "asset_type": "strategy",
            "domain": "technical_analysis",
            "horizon_and_freq": "daily",
            "title": "缠论中枢背驰判定框架",
            "summary": "通过笔、线段与中枢结构判定趋势背驰买点。",
            "core_hypothesis": "离开段力度弱于进入段时形成一类反转信号。",
            "is_asset_agnostic": True,
            "target_assets": [],
            "evidence_quotes": [],
            "verification_status": "untested",
            "data_readiness_score": 0.5,
        },
    ]
    with assets_jsonl.open("a", encoding="utf-8") as f:
        for r in extra_rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    client = TestClient(create_app(store=store))

    # 1. Verify backward-compatible inference & explicit subtype pass-through
    # Seeded: ast_v2_agnostic (methodology), ast_v2_specific (factor), ast_legacy_v1 (hypothesis -> factor)
    # Extra: ast_v5_factor_explicit (factor), ast_v5_method_explicit (methodology), ast_legacy_strategy (strategy -> methodology)
    all_res = client.get("/api/assets").json()
    assert all_res["total"] == 6
    assert all_res["kpi"]["factor_count"] == 3
    assert all_res["kpi"]["methodology_count"] == 3
    assert all_res["summary"]["factor_count"] == 3
    assert all_res["summary"]["methodology_count"] == 3

    f_detail = client.get("/api/assets/ast_v5_factor_explicit").json()
    assert f_detail["asset_category"] == "factor"
    assert f_detail["factor_subtype"] == "高频量价"

    m_detail = client.get("/api/assets/ast_v5_method_explicit").json()
    assert m_detail["asset_category"] == "methodology"
    assert m_detail["methodology_subtype"] == "机器学习建模"

    s_detail = client.get("/api/assets/ast_legacy_strategy").json()
    assert s_detail["asset_category"] == "methodology"

    l_detail = client.get("/api/assets/ast_legacy_v1").json()
    assert l_detail["asset_category"] == "factor"

    # 2. Verify /api/assets?category=factor|methodology|all filtering
    only_factors = client.get("/api/assets", params={"category": "factor"}).json()
    assert only_factors["total"] == 3
    assert {it["asset_id"] for it in only_factors["items"]} == {
        "ast_v2_specific",
        "ast_legacy_v1",
        "ast_v5_factor_explicit",
    }
    assert only_factors["kpi"]["factor_count"] == 3
    assert only_factors["kpi"]["methodology_count"] == 3

    only_methods = client.get("/api/assets", params={"category": "methodology"}).json()
    assert only_methods["total"] == 3
    assert {it["asset_id"] for it in only_methods["items"]} == {
        "ast_v2_agnostic",
        "ast_v5_method_explicit",
        "ast_legacy_strategy",
    }

    all_explicit = client.get("/api/assets", params={"category": "all"}).json()
    assert all_explicit["total"] == 6

    # Invalid category rejected cleanly by FastAPI query validation
    assert client.get("/api/assets", params={"category": "invalid_cat"}).status_code == 422

    # 3. Verify frontend bundle contains v5 split tabs & "查看原文" top action button
    html = client.get("/").text
    js_resp = client.get("/src/views/assetsView.js")
    bundle = html + (js_resp.text if js_resp.status_code == 200 else "")
    assert "因子与方法" in html
    assert "具体因子" in html
    assert "方法论" in html
    assert "查看原文" in bundle
    assert "研究方法论" in bundle

    # 4. Verify HYPOTHESES.md splits cleanly into two major chapters
    outputs = generate_views(store)
    hyp_md = outputs["HYPOTHESES.md"].read_text(encoding="utf-8")
    assert "## 一、具体因子库" in hyp_md
    assert "## 二、研究与建模方法论库" in hyp_md

    idx_factor_chap = hyp_md.index("## 一、具体因子库")
    idx_method_chap = hyp_md.index("## 二、研究与建模方法论库")
    assert idx_factor_chap < idx_method_chap

    factor_section = hyp_md[idx_factor_chap:idx_method_chap]
    method_section = hyp_md[idx_method_chap:]

    assert "订单簿失衡度高频因子" in factor_section
    assert "高频量价" in factor_section
    assert "10Y-1Y期限利差动量因子" in factor_section
    assert "LightGBM 时序滚动防泄漏训练框架" not in factor_section

    assert "LightGBM 时序滚动防泄漏训练框架" in method_section
    assert "机器学习建模" in method_section
    assert "缠论中枢背驰判定框架" in method_section
    assert "弹性网回归多因子筛选框架" in method_section
    assert "订单簿失衡度高频因子" not in method_section
    assert "/Users/" not in hyp_md


