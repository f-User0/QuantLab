"""Comprehensive unit & integration tests for Iteration v4:
  - Publication-grade v4 ResearchAsset schema + Parquet/SDK roundtrip & backward compat
  - Hard anti-fluff quality gate (precisely blocks screenshot watery factors)
  - Whole-report two-stage synthesis (mock MLX) + PDF empirical figure extraction & decorative filter
  - Two-tier cross-report deduplication (document pre-dedup + multi-signal lossless asset merging + dedup_report.json)
  - CLI `synthesize` & `dedup` mounting
"""

from __future__ import annotations

import io
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pymupdf
from PIL import Image, ImageDraw
from typer.testing import CliRunner

from research_hub.cli import app as root_cli_app
from research_hub.common.config import load_config
from research_hub.curated.cleaners.pdf_parser import PdfParserConfig, TieredPdfParser
from research_hub.curated.exporters import export_hypothesis_pack, render_asset_card_md
from research_hub.curated.extractors.deduplicator import (
    deduplicate_research_assets,
    deduplicate_source_documents,
)
from research_hub.curated.extractors.local_mlx import LocalMlxClient
from research_hub.curated.extractors.report_synthesizer import (
    build_stage_a_digest,
    evaluate_memo_quality,
    extract_empirical_figures_from_pdf,
)
from research_hub.curated.pipeline import CuratedPipeline
from research_hub.curated.schemas import (
    CleanedDocument,
    EmpiricalFigure,
    EmpiricalMetric,
    EvidenceQuote,
    IndicatorExplanation,
    ReproductionDataReq,
    RequiredInput,
    ResearchAsset,
)
from research_hub.curated.sdk import ResearchHub, _deserialize_asset_row


def _make_colorful_chart_png(width: int = 480, height: int = 300) -> bytes:
    """Create a synthetic multi-color chart PNG that passes realistic chart entropy checks."""
    img = Image.new("RGB", (width, height), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)
    # Axes + grid
    draw.line([(40, 260), (450, 260)], fill=(30, 30, 30), width=2)
    draw.line([(40, 20), (40, 260)], fill=(30, 30, 30), width=2)
    # Multi-color curves + bars
    pts_a = [(50 + i * 18, 220 - int(60 * np.sin(i / 3.0) + i * 4)) for i in range(20)]
    pts_b = [(50 + i * 18, 230 - int(35 * np.cos(i / 2.5) + i * 2)) for i in range(20)]
    draw.line(pts_a, fill=(210, 40, 40), width=3)
    draw.line(pts_b, fill=(30, 90, 200), width=3)
    for i in range(10):
        draw.rectangle([(60 + i * 36, 180 - i * 8), (78 + i * 36, 258)], fill=(45, 160, 110))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _make_solid_png(width: int, height: int, color: tuple[int, int, int] = (20, 40, 120)) -> bytes:
    img = Image.new("RGB", (width, height), color=color)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_anti_fluff_quality_gate_blocks_watery_factor_and_accepts_publication_memo() -> None:
    source_ctx = (
        "筛选的因子中包含平时关注度不高的指标，而这些关注度不高的指标可能更能解释国债收益率的波动。"
        "此外，东方证券基于DFQ利率曲线计算到期收益率溢价幅度 Premium = YTM_market - YTM_curve，"
        "设定10bps阈值构建久期中性多空组合，2012-2021年年化超额收益达到185bps，夏普比率1.42。"
    )

    # 1. Replicate the exact watery factor from user's screenshot -> MUST be rejected!
    watery = ResearchAsset(
        asset_id="ast_watery",
        asset_type="factor",
        title="国债收益率波动因子",
        phenomenon_or_factor="一些平时关注度不高的指标",
        core_hypothesis="一些平时关注度不高的指标会影响国债收益率的波动",
        formula_latex=r"Y = \beta_1 \times 因子1 + \beta_2 \times 因子2",
        formula_or_logic="β1 * 因子1 + β2 * 因子2",
        failure_conditions="因子失效时",
        missing_params=["因子的具体定义"],
        evidence_quotes=[
            EvidenceQuote(
                doc_id="doc_1",
                quote="筛选的因子中包含平时关注度不高的指标，而这些关注度不高的指标可能更能解释国债收益率的波动",
            )
        ],
    )
    ok_w, reasons_w = evaluate_memo_quality(watery, source_ctx)
    assert ok_w is False
    assert "pseudo_formula_placeholder" in reasons_w
    assert "circular_failure_condition" in reasons_w
    assert "circular_missing_param" in reasons_w
    assert "hollow_slogan_hypothesis" in reasons_w
    assert "insufficient_method_or_indicator_substance" in reasons_w

    # 2. Real publication-grade memo -> MUST pass!
    good = ResearchAsset(
        asset_id="ast_good",
        asset_type="factor",
        title="DFQ利率曲线到期收益率溢价因子",
        subtitle="基于市场成交价格定价偏差的久期中性相对价值策略",
        phenomenon_or_factor="国开债市场成交到期收益率相对DFQ市场化拟合曲线的定价溢价偏差",
        core_hypothesis="当国开债到期收益率溢价超过10bps阈值时，做多高估券并做空低估券的久期中性组合可获取显著溢价收敛收益",
        hypothesis_rationale="银行间债券市场流动性分层导致部分个券成交价格短期偏离无套利曲线，做市与配置资金介入后偏差快速均值回归。",
        method_overview="利用核平滑方法仅基于市场真实成交价格拟合DFQ无风险国债与国开曲线，计算逐券市场YTM与曲线理论YTM之差作为相对价值定价溢价信号。",
        formula_latex=r"\text{Premium}_i = \text{YTM}_{i,\text{market}} - \text{YTM}_{i,\text{curve}}",
        indicator_explanations=[
            IndicatorExplanation(symbol="YTM_market", name="市场成交到期收益率", formula_or_desc="银行间现券实际成交价格隐含到期收益率", unit_or_freq="% / 日频"),
            IndicatorExplanation(symbol="YTM_curve", name="DFQ曲线理论收益率", formula_or_desc="基于核回归构建的DFQ市场化利率曲线给定收益率", unit_or_freq="% / 日频"),
        ],
        construction_steps=[
            "1. 使用国债与国开债日度市场成交价格核平滑构建DFQ利率曲线。",
            "2. 逐券计算到期收益率溢价幅度 Premium = YTM_market - YTM_curve。",
            "3. 以±10bps为阈值做多高溢价券、做空低溢价券，并按修正久期配平实现久期中性。",
        ],
        empirical_summary="在2012-2021年银行间国开债样本中，10bps阈值久期中性多空组合实现年化超额收益185bps，夏普比率1.42。",
        empirical_metrics=[
            EmpiricalMetric(metric_name="年化超额收益", value="185bps", benchmark_or_group="10bps阈值久期中性多空"),
            EmpiricalMetric(metric_name="夏普比率", value="1.42", benchmark_or_group="全样本"),
        ],
        evidence_quotes=[
            EvidenceQuote(
                doc_id="doc_1",
                quote="设定10bps阈值构建久期中性多空组合，2012-2021年年化超额收益达到185bps，夏普比率1.42。",
            )
        ],
    )
    ok_g, reasons_g = evaluate_memo_quality(good, source_ctx)
    assert ok_g is True, f"Expected pass, got reasons={reasons_g}"


def test_v4_schema_roundtrip_and_pre_v4_backward_compat(tmp_path: Path) -> None:
    # 1. Pre-v4 legacy dict missing all 14 v4 fields MUST deserialize cleanly
    legacy_row = {
        "asset_id": "ast_legacy_01",
        "canonical_asset_id": "ast_legacy_01",
        "asset_type": "factor",
        "granularity": "single_factor",
        "domain": "rates_bond",
        "horizon_and_freq": "daily",
        "target_assets": '["10Y_CGB"]',
        "title": "旧版因子",
        "summary": "旧版摘要",
        "core_hypothesis": "旧版假设",
        "inputs_required": "[]",
        "formula_or_logic": "X - Y",
        "missing_params": "[]",
        "expected_direction": "positive",
        "applicable_regime": "",
        "failure_conditions": "",
        "evidence_quotes": "[]",
        "publish_datetime": "2025-01-01",
        "faithfulness_status": "code_verified",
        "audit_status": "main",
        "reject_reason": "",
        "confidence": 0.8,
        "extractor_meta": '{"extractor_type":"rule","model":"","prompt_version":"","cache_key":""}',
        "verification_status": "untested",
        "data_readiness_score": 0.0,
        "member_titles": '["旧版因子"]',
        "tags": "[]",
        "backtest_refs": "[]",
        "created_at": "2025-01-01",
        "updated_at": "2025-01-01",
    }
    loaded_legacy = _deserialize_asset_row(legacy_row)
    assert loaded_legacy.subtitle == ""
    assert loaded_legacy.formula_latex == ""
    assert loaded_legacy.empirical_metrics == []
    assert loaded_legacy.empirical_figures == []
    assert loaded_legacy.source_report_count == 1


def test_document_pre_deduplication_cross_broker_and_channel() -> None:
    body_hk = (
        "港股通量价因子组合构建研究指出，在港股通成分股中，基于日内分钟级成交额分布与尾盘反转特征构造的高频量价合成因子"
        "在2018年至2025年样本区间内实现了显著的多空超额收益，月度RankIC达到0.072，多空信息比率2.15。"
    ) * 12
    body_chan = (
        "缠论技术分析框架量化解析：通过严格定义K线包含关系处理、顶底分型、笔、线段与中枢区间，结合MACD柱状体面积衡量背驰强度，"
        "在沪深300与中证500指数及股指期货上实现了一买、二买、三买结构信号的自动化回测。"
    ) * 12

    docs = [
        CleanedDocument(
            doc_id="doc_guolian",
            raw_id="raw_1",
            source_type="report",
            source_id="em_quant",
            title="国联民生证券_金融工程专题：港股通量价组合构建",
            content_sha256="sha1",
            body_markdown=body_hk,
            page_count=28,
        ),
        CleanedDocument(
            doc_id="doc_minsheng",
            raw_id="raw_2",
            source_type="report",
            source_id="fxbaogao",
            title="民生证券_港股通量价组合构建_【发现报告】",
            content_sha256="sha2",
            body_markdown=body_hk + "\n补充免责声明行。",
            page_count=28,
        ),
        CleanedDocument(
            doc_id="doc_zhongtai_1",
            raw_id="raw_3",
            source_type="report",
            source_id="em_quant",
            title="中泰证券_缠论技术分析框架解析",
            content_sha256="sha3",
            body_markdown=body_chan,
            page_count=35,
        ),
        CleanedDocument(
            doc_id="doc_zhongtai_2",
            raw_id="raw_4",
            source_type="report",
            source_id="fxbaogao",
            title="中泰证券_缠论技术分析框架解析_副本",
            content_sha256="sha4",
            body_markdown=body_chan[: len(body_chan) - 50],
            page_count=34,
        ),
    ]

    unique, report = deduplicate_source_documents(docs)
    assert report["input_docs"] == 4
    assert report["unique_docs"] == 2
    assert report["duplicates_skipped"] == 2
    assert len(unique) == 2
    assert len(report["clusters"]) == 2


def test_whole_report_two_stage_synthesis_and_empirical_figure_extraction(tmp_path: Path) -> None:
    cfg = load_config(data_root=tmp_path / "data")
    cfg.ensure_dirs()

    # Build a synthetic multi-page broker PDF with cover/logo, TOC page, definition page,
    # raster chart page, and vector chart page.
    pdf_rel = "raw/report/broker_a/2026/sample_dfq.pdf"
    pdf_abs = cfg.data_root / pdf_rel
    pdf_abs.parent.mkdir(parents=True, exist_ok=True)

    pdf = pymupdf.open()
    # Page 1: Cover + small logo + solid banner (both MUST be filtered out!)
    p1 = pdf.new_page(width=595, height=842)
    p1.insert_text((60, 120), "Quantitative Fixed Income Research Report\nDFQ Market Yield Curve", fontsize=16)
    p1.insert_image(pymupdf.Rect(50, 30, 130, 110), stream=_make_solid_png(80, 80, (10, 30, 90)))
    p1.insert_image(pymupdf.Rect(0, 740, 595, 810), stream=_make_solid_png(600, 70, (20, 40, 100)))

    # Page 2: TOC dot-leader page (MUST be skipped by Stage A digest!)
    p2 = pdf.new_page(width=595, height=842)
    p2.insert_text(
        (50, 80),
        "Table of Contents\n1. Curve Method ........................................ 3\n"
        "2. Empirical Backtest .................................. 4\n"
        "3. Vector Chart ........................................ 5",
        fontsize=11,
    )

    # Page 3: Definition & formula page
    p3 = pdf.new_page(width=595, height=842)
    p3.insert_text(
        (50, 80),
        "Section 2: DFQ Yield Curve & Pricing Premium\n"
        "We construct the DFQ yield curve using market transaction prices only.\n"
        "Pricing premium is defined as Premium = YTM_market - YTM_curve.\n"
        "When Premium > 10bps we go long undervalued bonds and short overvalued bonds duration-neutrally.",
        fontsize=11,
    )
    p3.insert_text((290, 810), "3", fontsize=10)

    # Page 4: Empirical page with real colorful raster chart PNG
    p4 = pdf.new_page(width=595, height=842)
    p4.insert_text(
        (50, 70),
        "Section 3: Empirical Backtest (2012-2021)\n"
        "Chart 12: Cumulative Return of 10bps Long-Short Portfolio\n"
        "The 10bps duration-neutral long-short portfolio delivers 185bps annual return with Sharpe 1.42.",
        fontsize=11,
    )
    p4.insert_image(pymupdf.Rect(60, 150, 520, 440), stream=_make_colorful_chart_png(480, 300))
    p4.insert_text((290, 810), "4", fontsize=10)

    # Page 5: Empirical page with pure vector chart (no embedded raster image -> triggers vector crop!)
    p5 = pdf.new_page(width=595, height=842)
    p5.insert_text((50, 70), "图表 15：分组回测超额收益走势", fontsize=11)
    for i in range(65):
        p5.draw_line((60 + i * 7, 360 - (i % 40) * 3), (65 + i * 7, 360 - ((i + 5) % 40) * 3), color=(0.1, 0.3, 0.8), width=1.5)
        if i % 5 == 0:
            p5.draw_rect(pymupdf.Rect(60 + i * 7, 250, 64 + i * 7, 360), color=(0.8, 0.2, 0.2), fill=(0.8, 0.2, 0.2))
    p5.insert_text((290, 810), "5", fontsize=10)

    pdf.save(pdf_abs)
    pdf.close()

    # Parse via TieredPdfParser into CleanedDocument
    parser = TieredPdfParser(PdfParserConfig(enable_tables=False, enable_ocr=False))
    doc = parser.parse(pdf_abs, raw_id="raw_dfq_01", source_id="broker_a", title="东方证券_DFQ市场化利率曲线", raw_rel_path=pdf_rel)
    parser.close()

    # Verify Stage A digest skips TOC dot-leader page 2
    digest = build_stage_a_digest(doc)
    assert "PDF第2页" not in digest
    assert "PDF第3页" in digest and "PDF第4页" in digest

    # Direct empirical figure extraction check (both Page 4 raster AND Page 5 vector crop!)
    figs = extract_empirical_figures_from_pdf(
        pdf_abs,
        doc=doc,
        empirical_pages=[1, 4, 5],  # Even if page 1 is passed, tiny logo & solid banner MUST be filtered!
        data_root=cfg.data_root,
        asset_id="ast_fig_test",
        max_figures=4,
    )
    assert len(figs) == 2
    assert all(f.pdf_page in (4, 5) for f in figs)
    assert all(f.rel_path.startswith("curated/assets/figures/ast_fig_test/") for f in figs)
    assert all((cfg.data_root / f.rel_path).is_file() for f in figs)

    # Full two-stage synthesis via CuratedPipeline with Mock MLX client
    stage_a_resp = {
        "candidates": [
            {
                "title": "DFQ市场化利率曲线溢价因子",
                "asset_type": "factor",
                "domain": "rates_bond",
                "horizon_and_freq": "daily",
                "brief_reason": "基于市场成交价格构建DFQ曲线并以10bps定价溢价构建久期中性组合",
                "definition_pages": [3],
                "empirical_pages": [4, 5],
                "key_terms": ["DFQ", "Premium", "10bps"],
            }
        ]
    }
    stage_b_resp = {
        "title": "DFQ市场化利率曲线溢价因子",
        "subtitle": "利用成交价拟合偏差捕捉银行间利率债相对价值回归",
        "asset_type": "factor",
        "granularity": "composite_model",
        "domain": "rates_bond",
        "horizon_and_freq": "daily",
        "phenomenon_or_factor": "市场成交到期收益率相对DFQ市场化拟合曲线的定价溢价偏差",
        "summary": "基于真实成交价拟合DFQ曲线，做多高溢价券并做空低溢价券构建久期中性相对价值组合。",
        "core_hypothesis": "当债券市场成交收益率相对DFQ曲线溢价超过10bps时，预期未来溢价向曲线收敛并产生久期中性正收益",
        "hypothesis_rationale": "银行间市场报价分散与短期流动性冲击造成个券定价偏离公允曲线，配置盘与套利盘随后推动利差收敛。",
        "validation_method": "以2012-2021年日频银行间现券成交数据每日拟合DFQ曲线，构建±10bps阈值久期中性多空组合检验年化收益与夏普。",
        "method_overview": "该方法完全摒弃估值平滑干扰，仅以国债与国开债真实市场成交价构建DFQ无风险曲线，并以市场成交YTM减去曲线理论YTM作为逐券定价溢价因子。",
        "formula_latex": r"\text{Premium}_i = \text{YTM}_{i,\text{market}} - \text{YTM}_{i,\text{curve}}",
        "indicator_explanations": [
            {"symbol": "YTM_market", "name": "市场成交到期收益率", "formula_or_desc": "现券真实成交价隐含到期收益率", "unit_or_freq": "% / 日频"},
            {"symbol": "YTM_curve", "name": "DFQ曲线理论收益率", "formula_or_desc": "基于市场成交价拟合的DFQ曲线给定收益率", "unit_or_freq": "% / 日频"},
        ],
        "construction_steps": [
            "1. 每日收集银行间国债与国开债真实市场成交价数据并拟合DFQ市场化利率曲线。",
            "2. 计算每只样本券的定价溢价 Premium = YTM_market - YTM_curve。",
            "3. 选取溢价>10bps的券做多、溢价<-10bps的券做空，按修正久期中性配权。",
        ],
        "empirical_summary": "2012-2021年全样本回测显示，10bps阈值久期中性多空组合实现年化收益185bps，夏普比率达到1.42。",
        "empirical_sample_period": "2012-2021",
        "empirical_universe": "银行间国债与国开债活跃券",
        "empirical_metrics": [
            {"metric_name": "年化收益", "value": "185bps", "benchmark_or_group": "10bps久期中性多空", "note": "全样本"},
            {"metric_name": "夏普比率", "value": "1.42", "benchmark_or_group": "10bps久期中性多空", "note": ""},
        ],
        "applicable_markets_and_regimes": "适用于银行间现券做市与相对价值交易，需具备双向借券/做空工具与较低成交滑点。",
        "target_assets": ["10Y_CGB", "CDB_bond"],
        "is_asset_agnostic": False,
        "asset_applicability_note": "强依赖固定收益收益率曲线与修正久期中性框架，适用于国债、国开债等高流动性利率债。",
        "inputs_required": ["10Y国债收益率", "1年期国债收益率"],
        "reproduction_data_spec": [
            {
                "data_name": "银行间现券逐日成交价与到期收益率",
                "category": "rates_yield",
                "frequency": "daily",
                "required_fields": ["bond_code", "ytm_market", "modified_duration"],
                "min_history": "5年",
                "notes": "需剔除异常偏离成交",
            }
        ],
        "missing_params": ["单券流动性成交额过滤阈值"],
        "expected_direction": "mean_reverting",
        "applicable_regime": "利率债做市流动性正常期",
        "failure_conditions": "债市极端流动性枯竭导致做空借券成本超过10bps阈值",
        "evidence_quotes": [
            {"pdf_page": 3, "quote": "Pricing premium is defined as Premium = YTM_market - YTM_curve."},
            {"pdf_page": 4, "quote": "The 10bps duration-neutral long-short portfolio delivers 185bps annual return with Sharpe 1.42."},
        ],
        "confidence": 0.94,
    }

    def fake_v4_gen(system: str, user: str, max_tokens: int) -> tuple[str, int, int]:
        if "Stage A" in system or "candidates" in system:
            return json.dumps(stage_a_resp, ensure_ascii=False), 300, 120
        return json.dumps(stage_b_resp, ensure_ascii=False), 600, 420

    mock_mlx = LocalMlxClient(
        model="mlx-community/Qwen2.5-14B-Instruct-4bit",
        prompt_version="v4-test",
        cache_path=tmp_path / "v4_cache.sqlite",
        generate_fn=fake_v4_gen,
    )

    pipe = CuratedPipeline(cfg)
    try:
        pipe.ingest_cleaned_documents([doc])
        res = pipe.run_synthesize_reports(
            doc_ids=[doc.doc_id],
            llm_client=mock_mlx,
            replace_existing=True,
            extract_figures=True,
        )
        assert res["main"] == 1
        assert res["audit_queue"] == 0
        assert res["empirical_figures_extracted"] == 2
        assert (cfg.curated_dir / "assets" / "dedup_report.json").is_file()
    finally:
        mock_mlx.close()
        pipe.close()

    # Roundtrip verification via ResearchHub SDK + Markdown card + Hypothesis pack
    hub = ResearchHub.open(cfg.curated_dir)
    loaded = hub.query_assets(keyword="DFQ")
    assert isinstance(loaded, list) and len(loaded) == 1
    a = loaded[0]
    assert a.subtitle.startswith("利用成交价")
    assert r"\text{Premium}_i" in a.formula_latex
    assert len(a.indicator_explanations) == 2
    assert len(a.empirical_metrics) == 2
    assert len(a.empirical_figures) == 2
    assert a.empirical_sample_period == "2012-2021"
    assert a.verification_status == "ready_for_test"

    card = render_asset_card_md(a)
    assert "### 数学公式 (LaTeX)" in card
    assert "### 核心指标与符号释义" in card
    assert "## 原文实证分析与回测表现" in card
    assert "### 原研报实证图表" in card

    pack = export_hypothesis_pack([a], tmp_path / "pack_v4")
    hyp_data = json.loads(pack["hypothesis_json"].read_text(encoding="utf-8"))
    assert hyp_data["transfer_summary"][0]["formula_latex"] == a.formula_latex
    assert len(hyp_data["transfer_summary"][0]["empirical_figures"]) == 2


def test_cross_report_multi_signal_dedup_lossless_merge_and_tenor_guard(tmp_path: Path) -> None:
    # Two different broker reports describe the same factor with complementary metrics/figures/quotes
    a1 = ResearchAsset(
        asset_id="ast_rep_1",
        asset_type="factor",
        domain="rates_bond",
        title="DFQ国开债到期收益率溢价因子",
        phenomenon_or_factor="国开债市场成交收益率相对DFQ曲线的定价溢价偏差",
        core_hypothesis="当国开债到期收益率溢价超过10bps时做多高估券可获得溢价收敛收益",
        method_overview="仅用市场真实成交价格拟合DFQ无风险利率曲线并计算逐券YTM市场价与曲线理论价之差。",
        formula_latex=r"\text{Premium}_i = \text{YTM}_{i,\text{market}} - \text{YTM}_{i,\text{curve}}",
        indicator_explanations=[
            IndicatorExplanation(symbol="YTM_market", name="市场成交到期收益率", formula_or_desc="成交价隐含YTM"),
            IndicatorExplanation(symbol="YTM_curve", name="DFQ曲线理论收益率", formula_or_desc="曲线拟合YTM"),
        ],
        empirical_summary="2012-2021年年化收益185bps，夏普1.42。",
        empirical_metrics=[EmpiricalMetric(metric_name="年化收益", value="185bps")],
        empirical_figures=[EmpiricalFigure(rel_path="curated/assets/figures/ast_rep_1/fig_p14_1.png", caption="图14", pdf_page=14)],
        reproduction_data_spec=[ReproductionDataReq(data_name="银行间成交YTM", category="rates_yield", frequency="daily", local_availability="partial")],
        inputs_required=[RequiredInput(raw_name="10Y国债收益率", canonical_name="中国10年期国债收益率", indicator_code="TB0YWI0C", matched_in_catalog=True)],
        evidence_quotes=[EvidenceQuote(doc_id="doc_orient", quote="东方证券：设定10bps阈值构建久期中性多空组合")],
        target_assets=["CDB_bond"],
        audit_status="main",
        faithfulness_status="code_verified",
    )
    a2 = ResearchAsset(
        asset_id="ast_rep_2",
        asset_type="factor",
        domain="rates_bond",
        title="基于DFQ曲线的国开债溢价择时策略",
        phenomenon_or_factor="国开债市场成交收益率相对DFQ曲线的定价溢价偏差",
        core_hypothesis="当国开债到期收益率溢价超过10bps时做多高估券可获得溢价收敛收益",
        method_overview="使用DFQ曲线定价溢价指标筛选被低估与高估个券。",
        formula_latex=r"\text{Premium}_i = \text{YTM}_{i,\text{market}} - \text{YTM}_{i,\text{curve}}",
        indicator_explanations=[
            IndicatorExplanation(symbol="YTM_market", name="市场成交到期收益率", formula_or_desc="成交价隐含YTM"),
            IndicatorExplanation(symbol="Duration", name="修正久期", formula_or_desc="用于久期中性配权"),
        ],
        empirical_metrics=[EmpiricalMetric(metric_name="次日溢价衰减", value="14bps->4bps")],
        empirical_figures=[EmpiricalFigure(rel_path="curated/assets/figures/ast_rep_2/fig_p17_1.png", caption="图17", pdf_page=17)],
        reproduction_data_spec=[ReproductionDataReq(data_name="银行间成交YTM", category="rates_yield", frequency="daily", local_availability="available_in_hub")],
        evidence_quotes=[EvidenceQuote(doc_id="doc_guosheng", quote="国盛复现验证：高溢价国开债次日溢价由14bps快速收敛至4bps")],
        target_assets=["10Y_CGB"],
        audit_status="main",
        faithfulness_status="code_verified",
    )

    # Distinct tenor pair assets MUST NOT be merged!
    t_30_10 = ResearchAsset(
        asset_id="ast_30_10",
        asset_type="factor",
        domain="rates_bond",
        title="30Y-10Y国债期限利差",
        phenomenon_or_factor="超长端30Y与10Y国债收益率利差",
        core_hypothesis="30Y-10Y期限利差高位回落时做平曲线",
        evidence_quotes=[EvidenceQuote(doc_id="doc_curve", quote="30Y-10Y国债期限利差均值回归")],
        audit_status="main",
        faithfulness_status="code_verified",
    )
    t_10_2 = ResearchAsset(
        asset_id="ast_10_2",
        asset_type="factor",
        domain="rates_bond",
        title="10Y-2Y国债期限利差",
        phenomenon_or_factor="10Y与2Y国债收益率利差",
        core_hypothesis="10Y-2Y期限利差高位回落时做平曲线",
        evidence_quotes=[EvidenceQuote(doc_id="doc_curve", quote="10Y-2Y国债期限利差均值回归")],
        audit_status="main",
        faithfulness_status="code_verified",
    )

    deduped, report = deduplicate_research_assets([a1, a2, t_30_10, t_10_2])
    assert report["input_main"] == 4
    assert report["output_main"] == 3
    assert report["clusters_merged"] == 1
    assert report["total_merged_assets"] == 1

    canon = next(x for x in deduped if x.asset_id == "ast_rep_1")
    assert canon.merged_from_ids == ["ast_rep_2"]
    assert canon.source_report_count == 2
    assert len(canon.evidence_quotes) == 2
    assert len(canon.empirical_metrics) == 2
    assert len(canon.empirical_figures) == 2
    assert len(canon.indicator_explanations) == 3
    assert set(canon.target_assets) == {"CDB_bond", "10Y_CGB"}
    # Higher availability ('available_in_hub') must win during lossless merge!
    assert canon.reproduction_data_spec[0].local_availability == "available_in_hub"

    # Persist & run standalone pipeline `run_dedup_assets` to verify `dedup_report.json`
    cfg = load_config(data_root=tmp_path / "data_dedup")
    cfg.ensure_dirs()
    pipe = CuratedPipeline(cfg)
    try:
        pipe._upsert_assets_store([a1, a2, t_30_10, t_10_2], replace_existing=True, write_dedup_report=True)
        standalone_rep = pipe.run_dedup_assets()
        assert standalone_rep["output_main"] == 3
        rep_file = cfg.curated_dir / "assets" / "dedup_report.json"
        assert rep_file.is_file()
        assert json.loads(rep_file.read_text(encoding="utf-8"))["output_main"] == 3
    finally:
        pipe.close()


def test_cli_v4_synthesize_and_dedup_commands_mounted() -> None:
    runner = CliRunner()
    r1 = runner.invoke(root_cli_app, ["curated", "synthesize", "--help"])
    assert r1.exit_code == 0
    assert "--replace-existing" in r1.output
    assert "--model" in r1.output

    r2 = runner.invoke(root_cli_app, ["curated", "dedup", "--help"])
    assert r2.exit_code == 0
