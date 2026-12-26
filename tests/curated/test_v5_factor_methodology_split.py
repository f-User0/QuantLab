"""Comprehensive unit & integration tests for Iteration v5:
  1. Strict top-level split: `asset_category` ("factor" vs "methodology") + subtypes + backward compat
  2. Stage A split discovery (multiple atomic factors + methodology from one report, and empty for low-quality reports)
  3. Category-aware anti-fluff quality gate:
     - Blocks bundled non-atomic pseudo-factors & unquantified directional views
     - Accepts quantified directional factors (e.g. Stock-Bond Seesaw ERP ratio factor)
     - Accepts concrete methodologies (feature selection / GRU modeling / backtest eval) & blocks generic advice
  4. Category-bucketed cross-report deduplication (never cross-merging factor with methodology) + `by_category` stats
  5. SDK `query_assets(asset_category=...)`, `stats()` split counts, and CLI v5 options
"""

from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from research_hub.cli import app as root_cli_app
from research_hub.common.config import load_config
from research_hub.curated.exporters import export_hypothesis_pack, render_asset_card_md
from research_hub.curated.extractors.deduplicator import deduplicate_research_assets
from research_hub.curated.extractors.local_mlx import LocalMlxClient
from research_hub.curated.extractors.report_synthesizer import (
    ReportSynthesizer,
    evaluate_memo_quality,
    load_synthesis_prompt,
)
from research_hub.curated.pipeline import CuratedPipeline
from research_hub.curated.schemas import (
    CleanedDocument,
    EmpiricalMetric,
    EvidenceQuote,
    IndicatorExplanation,
    PageMapEntry,
    ResearchAsset,
)
from research_hub.curated.sdk import ResearchHub, _deserialize_asset_row


def test_v5_schema_category_serialization_and_backward_compat() -> None:
    # 1. Explicit factor & methodology serialization
    fac = ResearchAsset(
        asset_id="ast_fac_1",
        asset_category="factor",
        factor_subtype="high_freq_volume_price",
        asset_type="factor",
        title="尾盘成交额占比因子",
    )
    meth = ResearchAsset(
        asset_id="ast_meth_1",
        asset_category="methodology",
        methodology_subtype="ml_modeling",
        asset_type="methodology",
        title="时序GRU量价融合建模框架",
    )
    assert fac.asset_category == "factor"
    assert fac.factor_subtype == "high_freq_volume_price"
    assert meth.asset_category == "methodology"
    assert meth.methodology_subtype == "ml_modeling"

    # 2. Backward compatibility: legacy pre-v5 rows without `asset_category`
    legacy_factor_row = {
        "asset_id": "ast_old_fac",
        "asset_type": "factor",
        "title": "旧版单因子",
    }
    legacy_method_row = {
        "asset_id": "ast_old_meth",
        "asset_type": "methodology",
        "title": "旧版缠论框架",
    }
    loaded_fac = _deserialize_asset_row(legacy_factor_row)
    loaded_meth = _deserialize_asset_row(legacy_method_row)
    assert loaded_fac.asset_category == "factor"
    assert loaded_fac.factor_subtype == ""
    assert loaded_meth.asset_category == "methodology"
    assert loaded_meth.methodology_subtype == ""

    # Markdown cards clearly display category badges
    assert "[具体因子 / FACTOR]" in render_asset_card_md(fac)
    assert "[方法论 / METHODOLOGY]" in render_asset_card_md(meth)


def test_v5_anti_fluff_gate_factor_vs_methodology_rules() -> None:
    source_ctx = (
        "本文筛选国债收益率影响因子，发现多类高频量价因子在港股通中均有一定表现。"
        "市场普遍存在股债跷跷板现象，当权益走弱时债市往往走强。"
        "定量刻画股债跷跷板可使用股债收益率比价因子 ERP = 1/PE_沪深300 - YTM_10Y国债，历史分位数超过80%时权益胜率显著提升。"
        "在模型层面，采用两层GRU网络结合RankIC损失函数对日内分钟频量价序列进行端到端建模，滚动5年训练并做样本外消融对比。"
        "此外建议投资者均衡配置股债资产，关注后市机会。"
    )

    # 1. Bundled non-atomic pseudo-factor MUST be rejected
    bundled = ResearchAsset(
        asset_id="ast_bundled",
        asset_category="factor",
        asset_type="factor",
        granularity="composite_model",
        title="国债收益率影响因子筛选",
        method_overview="本文从宏观、流动性和资金面等多个维度对国债收益率影响因子进行了全面筛选和梳理。",
        evidence_quotes=[EvidenceQuote(doc_id="d1", quote="本文筛选国债收益率影响因子，发现多类高频量价因子在港股通中均有一定表现。")],
    )
    ok_b, reasons_b = evaluate_memo_quality(bundled, source_ctx)
    assert ok_b is False
    assert "bundled_non_atomic_factor" in reasons_b

    bundled_hk = ResearchAsset(
        asset_id="ast_bundled_hk",
        asset_category="factor",
        asset_type="factor",
        title="高频量价因子在港股通中的应用",
        method_overview="探讨多种高频量价因子在港股通股票池中的应用效果与组合表现。",
        evidence_quotes=[EvidenceQuote(doc_id="d1", quote="本文筛选国债收益率影响因子，发现多类高频量价因子在港股通中均有一定表现。")],
    )
    ok_hk, reasons_hk = evaluate_memo_quality(bundled_hk, source_ctx)
    assert ok_hk is False
    assert "bundled_non_atomic_factor" in reasons_hk

    # 2. Pure unquantified directional view ("股债跷跷板" without concrete formula/metrics) MUST be rejected
    pure_dir = ResearchAsset(
        asset_id="ast_pure_dir",
        asset_category="factor",
        asset_type="hypothesis",
        title="股债跷跷板行情方向判断",
        phenomenon_or_factor="股市下跌时债市往往上涨的股债跷跷板现象",
        core_hypothesis="当权益市场走弱时，预期债券市场走强",
        method_overview="通过观察股市与债市的整体走势方向变化，在股市承压阶段倾向于看多利率债资产表现。",
        evidence_quotes=[EvidenceQuote(doc_id="d1", quote="市场普遍存在股债跷跷板现象，当权益走弱时债市往往走强。")],
    )
    ok_dir, reasons_dir = evaluate_memo_quality(pure_dir, source_ctx)
    assert ok_dir is False
    assert "unquantified_directional_view" in reasons_dir

    # 3. Quantified directional factor ("股债跷跷板收益率比价因子" with concrete ERP formula) MUST pass!
    quant_seesaw = ResearchAsset(
        asset_id="ast_seesaw_erp",
        asset_category="factor",
        factor_subtype="cross_asset",
        asset_type="factor",
        granularity="single_factor",
        title="股债跷跷板收益率比价因子",
        phenomenon_or_factor="沪深300盈利收益率与10年期国债到期收益率之差（ERP）衡量的跨资产相对估值",
        core_hypothesis="当股债收益率比价因子ERP突破历史80%分位数时，权益相对债券配置性价比凸显，未来权益胜率提升",
        method_overview="以沪深300市盈率倒数减去10年期国债到期收益率构造日频ERP因子，并计算滚动3年历史分位数作为跨资产择时信号。",
        formula_latex=r"\text{ERP}_t = \frac{1}{\text{PE}_{\text{CSI300},t}} - \text{YTM}_{10\text{Y},t}",
        indicator_explanations=[
            IndicatorExplanation(symbol="PE_CSI300", name="沪深300市盈率", formula_or_desc="沪深300指数滚动市盈率TTM", unit_or_freq="倍 / 日频"),
            IndicatorExplanation(symbol="YTM_10Y", name="10年期国债收益率", formula_or_desc="中债10年期国债到期收益率", unit_or_freq="% / 日频"),
        ],
        construction_steps=[
            "1. 获取日频沪深300市盈率TTM与10年期国债到期收益率并严格按交易日对齐。",
            "2. 计算股债收益率差 ERP = 1/PE - YTM_10Y 及滚动3年历史分位数。",
        ],
        evidence_quotes=[EvidenceQuote(doc_id="d1", quote="定量刻画股债跷跷板可使用股债收益率比价因子 ERP = 1/PE_沪深300 - YTM_10Y国债，历史分位数超过80%时权益胜率显著提升。")],
    )
    ok_s, reasons_s = evaluate_memo_quality(quant_seesaw, source_ctx)
    assert ok_s is True, f"Expected quantified seesaw factor to pass, got {reasons_s}"

    # 4. Concrete ML modeling methodology (GRU + RankIC loss) MUST pass!
    gru_meth = ResearchAsset(
        asset_id="ast_gru_meth",
        asset_category="methodology",
        methodology_subtype="ml_modeling",
        asset_type="methodology",
        granularity="composite_model",
        title="双层GRU与RankIC损失端到端建模框架",
        core_hypothesis="使用RankIC直接作为神经网络损失函数训练双层GRU，相比MSE损失更能捕捉截面排序Alpha",
        method_overview="输入过去20日分钟频量价特征张量，经由两层GRU提取时序隐状态，输出截面预期收益并以负RankIC作为端到端优化目标。",
        formula_latex=r"\mathcal{L}_{\text{IC}} = -\frac{\text{Cov}(\hat{y}, y)}{\sigma_{\hat{y}}\sigma_y}",
        construction_steps=[
            "1. 构建滚动5年训练集与防前视验证集，输入标准化分钟频量价张量。",
            "2. 使用两层GRU网络与负RankIC损失函数训练模型并做样本外消融对比。",
        ],
        evidence_quotes=[EvidenceQuote(doc_id="d1", quote="在模型层面，采用两层GRU网络结合RankIC损失函数对日内分钟频量价序列进行端到端建模，滚动5年训练并做样本外消融对比。")],
    )
    ok_m, reasons_m = evaluate_memo_quality(gru_meth, source_ctx)
    assert ok_m is True, f"Expected GRU methodology to pass, got {reasons_m}"

    # 5. Generic advice disguised as methodology MUST be rejected
    generic_meth = ResearchAsset(
        asset_id="ast_generic_meth",
        asset_category="methodology",
        asset_type="methodology",
        title="建议均衡配置股债投资建议",
        core_hypothesis="建议投资者均衡配置股债资产，关注后市机会",
        method_overview="在当前市场环境下，建议采取均衡配置思路，逢低关注优质资产，控制仓位波动风险。",
        evidence_quotes=[EvidenceQuote(doc_id="d1", quote="此外建议投资者均衡配置股债资产，关注后市机会。")],
    )
    ok_gm, reasons_gm = evaluate_memo_quality(generic_meth, source_ctx)
    assert ok_gm is False
    assert "insufficient_methodology_definition" in reasons_gm


def test_v5_stage_a_split_discovery_atomic_factors_and_empty_low_quality_report(tmp_path: Path) -> None:
    cfg = load_config(data_root=tmp_path / "data")
    cfg.ensure_dirs()

    # Report 1: High-quality quant report with 1 methodology + 2 atomic high-freq factors
    p1_text = (
        "第一节：高频量价特征与GRU建模框架\n"
        "本文提出两层GRU时序建模方法，以负IC为损失函数对分钟级量价矩阵进行端到端训练，样本外多空夏普由1.45提升至2.18。\n"
        "第二节：原子高频量价因子构造\n"
        "1. 尾盘成交额占比因子 LateVolRatio = sum(Vol_last30m) / sum(Vol_day)，2018-2025年全A月度RankIC为-0.068，ICIR为-3.12。\n"
        "2. 日内振幅修正动量因子 AdjMom = Ret_day / (High/Low - 1)，2018-2025年全A月度RankIC为0.054，年化多空收益16.2%。\n"
    )
    doc_hq = CleanedDocument(
        doc_id="doc_hq_v5",
        raw_id="raw_hq_1",
        source_type="report",
        source_id="quant_broker",
        title="高频量价原子因子与GRU端到端建模研究",
        content_sha256="sha_hq",
        body_markdown=p1_text,
        page_count=1,
        page_map=[PageMapEntry(pdf_page=1, report_page="1", char_start=0, char_end=len(p1_text))],
    )

    # Report 2: Low-quality macro commentary -> Stage A returns empty lists
    low_q_text = "本周市场震荡整理，宏观经济数据符合预期，建议投资者保持耐心、均衡配置、关注后续政策动向。" * 6
    doc_lq = CleanedDocument(
        doc_id="doc_lq_v5",
        raw_id="raw_lq_1",
        source_type="report",
        source_id="macro_news",
        title="每周市场回顾与后市展望",
        content_sha256="sha_lq",
        body_markdown=low_q_text,
        page_count=1,
        page_map=[PageMapEntry(pdf_page=1, report_page="1", char_start=0, char_end=len(low_q_text))],
    )

    def fake_v5_gen(system: str, user: str, max_tokens: int) -> tuple[str, int, int]:
        if "Stage A" in system:
            if "每周市场回顾" in user:
                return json.dumps({"methodologies": [], "factors": []}, ensure_ascii=False), 200, 40
            return (
                json.dumps(
                    {
                        "methodologies": [
                            {
                                "title": "双层GRU负IC损失时序建模框架",
                                "methodology_subtype": "ml_modeling",
                                "domain": "high_freq",
                                "horizon_and_freq": "5m",
                                "brief_reason": "使用两层GRU和负IC损失对分钟级量价矩阵端到端建模",
                                "definition_pages": [1],
                                "empirical_pages": [1],
                                "key_terms": ["GRU", "负IC"],
                            }
                        ],
                        "factors": [
                            {
                                "title": "尾盘30分钟成交额占比因子",
                                "factor_subtype": "high_freq_volume_price",
                                "asset_type": "factor",
                                "domain": "high_freq",
                                "horizon_and_freq": "1m",
                                "brief_reason": "单一微观结构因子：尾盘30分钟成交额占全天成交额比例",
                                "definition_pages": [1],
                                "empirical_pages": [1],
                                "key_terms": ["尾盘成交额占比", "LateVolRatio"],
                            },
                            {
                                "title": "日内振幅修正动量因子",
                                "factor_subtype": "high_freq_volume_price",
                                "asset_type": "factor",
                                "domain": "high_freq",
                                "horizon_and_freq": "daily",
                                "brief_reason": "单一量价因子：日收益率除以日内振幅",
                                "definition_pages": [1],
                                "empirical_pages": [1],
                                "key_terms": ["日内振幅修正动量", "AdjMom"],
                            },
                        ],
                    },
                    ensure_ascii=False,
                ),
                300,
                260,
            )

        # Stage B category-specific responses
        if "方法论专属合成" in system:
            return (
                json.dumps(
                    {
                        "asset_category": "methodology",
                        "methodology_subtype": "ml_modeling",
                        "asset_type": "methodology",
                        "granularity": "composite_model",
                        "domain": "high_freq",
                        "horizon_and_freq": "5m",
                        "title": "双层GRU负IC损失时序建模框架",
                        "method_overview": "将分钟频量价特征输入两层GRU网络，以负截面IC为损失函数进行端到端优化训练。",
                        "core_hypothesis": "两层GRU结合负IC损失比传统线性模型更能提取非线性高频量价信号",
                        "formula_latex": r"\mathcal{L} = -\text{IC}(\hat{r}, r)",
                        "construction_steps": [
                            "1. 构建日内分钟频量价特征矩阵并按截面标准化。",
                            "2. 使用两层GRU与负IC损失函数进行端到端滚动训练与样本外预测。",
                        ],
                        "empirical_metrics": [
                            {"metric_name": "多空夏普", "value": "2.18", "benchmark_or_group": "GRU vs 基线1.45"},
                            {"metric_name": "编造指标", "value": "99.99%", "benchmark_or_group": "hallucinated"},
                        ],
                        "evidence_quotes": [
                            {"pdf_page": 1, "quote": "本文提出两层GRU时序建模方法，以负IC为损失函数对分钟级量价矩阵进行端到端训练，样本外多空夏普由1.45提升至2.18。"}
                        ],
                    },
                    ensure_ascii=False,
                ),
                400,
                320,
            )
        if "尾盘30分钟成交额占比因子" in user:
            return (
                json.dumps(
                    {
                        "asset_category": "factor",
                        "factor_subtype": "high_freq_volume_price",
                        "asset_type": "factor",
                        "granularity": "single_factor",
                        "domain": "high_freq",
                        "horizon_and_freq": "1m",
                        "title": "尾盘30分钟成交额占比因子",
                        "method_overview": "计算个股每日最后30分钟成交额占全天总成交额的比值，捕捉尾盘非知情交易与情绪博弈反转效应。",
                        "core_hypothesis": "尾盘30分钟成交额占比越高的股票，未来月度收益越低",
                        "formula_latex": r"\text{LateVolRatio} = \frac{\sum \text{Vol}_{\text{last30m}}}{\sum \text{Vol}_{\text{day}}}",
                        "indicator_explanations": [
                            {"symbol": "Vol_last30m", "name": "尾盘30分钟成交额", "formula_or_desc": "14:30至15:00分钟成交额之和", "unit_or_freq": "元 / 分钟"}
                        ],
                        "construction_steps": [
                            "1. 聚合每日14:30-15:00成交额与全天总成交额。",
                            "2. 计算比值 LateVolRatio 并做行业市值中性化。",
                        ],
                        "empirical_metrics": [
                            {"metric_name": "月度RankIC", "value": "-0.068", "benchmark_or_group": "全A"},
                            {"metric_name": "ICIR", "value": "-3.12", "benchmark_or_group": "全A"},
                        ],
                        "evidence_quotes": [
                            {"pdf_page": 1, "quote": "1. 尾盘成交额占比因子 LateVolRatio = sum(Vol_last30m) / sum(Vol_day)，2018-2025年全A月度RankIC为-0.068，ICIR为-3.12。"}
                        ],
                    },
                    ensure_ascii=False,
                ),
                400,
                320,
            )
        return (
            json.dumps(
                {
                    "asset_category": "factor",
                    "factor_subtype": "high_freq_volume_price",
                    "asset_type": "factor",
                    "granularity": "single_factor",
                    "domain": "high_freq",
                    "horizon_and_freq": "daily",
                    "title": "日内振幅修正动量因子",
                    "method_overview": "用当日收益率除以日内高低价振幅，过滤高波动噪音以提纯真实价格趋势动量。",
                    "core_hypothesis": "经日内振幅修正后的动量因子越高，未来收益表现越好",
                    "formula_latex": r"\text{AdjMom} = \frac{\text{Ret}_{\text{day}}}{\text{High}/\text{Low} - 1}",
                    "indicator_explanations": [
                        {"symbol": "Ret_day", "name": "日收益率", "formula_or_desc": "当日收盘价相对前收盘价涨跌幅", "unit_or_freq": "% / 日频"}
                    ],
                    "construction_steps": [
                        "1. 计算个股日收益率与日内高低价振幅 High/Low - 1。",
                        "2. 取比值得到 AdjMom 并做截面标准化。",
                    ],
                    "empirical_metrics": [
                        {"metric_name": "月度RankIC", "value": "0.054", "benchmark_or_group": "全A"},
                        {"metric_name": "年化多空收益", "value": "16.2%", "benchmark_or_group": "全A"},
                    ],
                    "evidence_quotes": [
                        {"pdf_page": 1, "quote": "2. 日内振幅修正动量因子 AdjMom = Ret_day / (High/Low - 1)，2018-2025年全A月度RankIC为0.054，年化多空收益16.2%。"}
                    ],
                },
                ensure_ascii=False,
            ),
            400,
            320,
        )

    mock_mlx = LocalMlxClient(
        model="mlx-community/Qwen2.5-14B-Instruct-4bit",
        prompt_version="v5-test",
        cache_path=tmp_path / "v5_cache.sqlite",
        generate_fn=fake_v5_gen,
    )

    pipe = CuratedPipeline(cfg)
    try:
        pipe.ingest_cleaned_documents([doc_hq, doc_lq])
        res = pipe.run_synthesize_reports(
            doc_ids=[doc_hq.doc_id, doc_lq.doc_id],
            prompt_name="factor_memo_synthesis_v5",
            llm_client=mock_mlx,
            replace_existing=True,
            extract_figures=False,
        )
        assert res["prompt"] == "factor-memo-synthesis-v5"
        assert res["main"] == 3
        assert res["factors_main"] == 2
        assert res["methodologies_main"] == 1
        assert res["audit_queue"] == 0
    finally:
        mock_mlx.close()
        pipe.close()

    # Verify SDK category filtering, stats, grounded empirical metric filter, and hypothesis pack
    hub = ResearchHub.open(cfg.curated_dir)
    factors = hub.query_assets(asset_category="factor")
    methods = hub.query_assets(asset_category="methodology")
    assert isinstance(factors, list) and len(factors) == 2
    assert isinstance(methods, list) and len(methods) == 1
    assert all(a.asset_category == "factor" and a.factor_subtype == "high_freq_volume_price" for a in factors)
    assert methods[0].asset_category == "methodology"
    assert methods[0].methodology_subtype == "ml_modeling"
    # Hallucinated metric "99.99%" MUST have been stripped by filter_grounded_empirical_metrics!
    assert [m.value for m in methods[0].empirical_metrics] == ["2.18"]

    st = hub.stats()
    assert st["assets_main"] == 3
    assert st["assets_factors"] == 2
    assert st["assets_methodologies"] == 1

    df_fac = hub.query_assets(asset_category="factor", as_dataframe=True)
    assert list(df_fac["asset_category"].unique()) == ["factor"]

    pack = export_hypothesis_pack(factors + methods, tmp_path / "pack_v5")
    hyp_data = json.loads(pack["hypothesis_json"].read_text(encoding="utf-8"))
    cats = {x["asset_category"] for x in hyp_data["transfer_summary"]}
    assert cats == {"factor", "methodology"}


def test_v5_bucketed_cross_report_dedup_never_merges_factor_with_methodology(tmp_path: Path) -> None:
    # Intentionally give a `factor` and a `methodology` nearly identical titles & descriptions
    # to prove category bucketing NEVER cross-merges them!
    fac_1 = ResearchAsset(
        asset_id="ast_f1",
        asset_category="factor",
        factor_subtype="technical_pattern",
        asset_type="factor",
        title="缠论中枢背驰因子",
        phenomenon_or_factor="基于MACD柱状体面积比较的缠论中枢背驰强弱指标",
        core_hypothesis="出现缠论中枢底背驰信号后未来20日收益显著为正",
        formula_latex=r"\text{Div} = \frac{S_{\text{MACD},2}}{S_{\text{MACD},1}} - 1",
        empirical_metrics=[EmpiricalMetric(metric_name="胜率", value="62.5%")],
        evidence_quotes=[EvidenceQuote(doc_id="doc_a", quote="中泰证券：缠论中枢背驰因子胜率62.5%")],
        audit_status="main",
        faithfulness_status="code_verified",
    )
    fac_2 = ResearchAsset(
        asset_id="ast_f2",
        asset_category="factor",
        factor_subtype="technical_pattern",
        asset_type="factor",
        title="缠论中枢背驰信号",
        phenomenon_or_factor="基于MACD柱状体面积比较的缠论中枢背驰强弱指标",
        core_hypothesis="出现缠论中枢底背驰信号后未来20日收益显著为正",
        formula_latex=r"\text{Div} = \frac{S_{\text{MACD},2}}{S_{\text{MACD},1}} - 1",
        empirical_metrics=[EmpiricalMetric(metric_name="年化收益", value="14.8%")],
        evidence_quotes=[EvidenceQuote(doc_id="doc_b", quote="国信证券：缠论中枢背驰信号年化收益14.8%")],
        audit_status="main",
        faithfulness_status="code_verified",
    )
    meth_1 = ResearchAsset(
        asset_id="ast_m1",
        asset_category="methodology",
        methodology_subtype="technical_framework",
        asset_type="methodology",
        title="缠论中枢背驰判定框架",
        phenomenon_or_factor="基于MACD柱状体面积比较的缠论中枢背驰强弱判定方法论",
        core_hypothesis="通过严格定义分型、笔、线段与中枢可实现技术分析的系统化量化",
        formula_latex=r"\text{Div} = \frac{S_{\text{MACD},2}}{S_{\text{MACD},1}} - 1",
        evidence_quotes=[EvidenceQuote(doc_id="doc_a", quote="中泰证券：缠论中枢背驰框架定义分型、笔、线段与中枢")],
        audit_status="main",
        faithfulness_status="code_verified",
    )

    deduped, report = deduplicate_research_assets([fac_1, fac_2, meth_1])
    assert report["input_main"] == 3
    assert report["output_main"] == 2
    assert report["by_category"]["factors"] == {
        "input_main": 2,
        "output_main": 1,
        "clusters_merged": 1,
        "total_merged_assets": 1,
    }
    assert report["by_category"]["methodologies"] == {
        "input_main": 1,
        "output_main": 1,
        "clusters_merged": 0,
        "total_merged_assets": 0,
    }
    # Factor merged with factor, methodology stayed completely separate!
    out_factors = [a for a in deduped if a.asset_category == "factor"]
    out_methods = [a for a in deduped if a.asset_category == "methodology"]
    assert len(out_factors) == 1
    assert len(out_methods) == 1
    assert out_factors[0].source_report_count == 2
    assert len(out_factors[0].empirical_metrics) == 2
    assert out_methods[0].asset_id == "ast_m1"
    assert out_methods[0].merged_from_ids == []

    # Persist via pipeline & verify dedup_report.json contains `by_category`
    cfg = load_config(data_root=tmp_path / "data_dedup_v5")
    cfg.ensure_dirs()
    pipe = CuratedPipeline(cfg)
    try:
        pipe._upsert_assets_store([fac_1, fac_2, meth_1], replace_existing=True, write_dedup_report=True)
        rep_json = json.loads((cfg.curated_dir / "assets" / "dedup_report.json").read_text(encoding="utf-8"))
        assert rep_json["by_category"]["factors"]["output_main"] == 1
        assert rep_json["by_category"]["methodologies"]["output_main"] == 1
    finally:
        pipe.close()


def test_v5_cli_options_and_prompt_yaml_valid() -> None:
    prompt_path = Path(__file__).resolve().parents[2] / "configs" / "prompts" / "factor_memo_synthesis_v5.yaml"
    spec = load_synthesis_prompt(prompt_path)
    assert spec.version == "factor-memo-synthesis-v5"
    assert "methodologies" in spec.stage_a_system_prompt and "factors" in spec.stage_a_system_prompt
    assert "具体因子" in spec.stage_b_factor_system_prompt
    assert "方法论" in spec.stage_b_methodology_system_prompt

    runner = CliRunner()
    r = runner.invoke(root_cli_app, ["curated", "synthesize", "--help"])
    assert r.exit_code == 0
    assert "--prompt" in r.output
    assert "--max-factors-per-doc" in r.output

    r_q = runner.invoke(root_cli_app, ["curated", "query-assets", "--help"])
    assert r_q.exit_code == 0
    assert "--category" in r_q.output
