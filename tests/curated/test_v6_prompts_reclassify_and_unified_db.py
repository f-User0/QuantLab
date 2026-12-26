"""Tests for Iteration v6: unified local LLM prompt registry, deterministic reclassification
& template-leak guards, and unified SQLite WAL + FTS5 database synchronization.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from typer.testing import CliRunner

from research_hub.cli import app as root_cli_app
from research_hub.common.config import load_config
from research_hub.curated.db_sync import sync_curated_to_unified_db
from research_hub.curated.extractors.formula_enricher import (
    enrich_missing_formulas,
    sanitize_formula_latex,
    validate_formula_latex,
)
from research_hub.curated.extractors.local_mlx import LocalMlxClient, clean_noisy_chunk_with_local_llm
from research_hub.curated.extractors.report_synthesizer import (
    enforce_category_and_cleanliness,
    evaluate_memo_quality,
    load_synthesis_prompt,
    reclassify_and_clean_asset,
)
from research_hub.curated.pipeline import CuratedPipeline
from research_hub.curated.prompts import (
    REQUIRED_PROMPT_KEYS,
    default_registry_path,
    export_registry_for_api,
    get_prompt,
    load_prompt_registry,
)
from research_hub.curated.schemas import (
    CleanedDocument,
    EmpiricalMetric,
    EvidenceQuote,
    ExtractorMeta,
    IndicatorExplanation,
    ResearchAsset,
)


def test_v6_prompt_registry_completeness_and_zero_ellipsis_placeholders() -> None:
    reg_path = default_registry_path()
    assert reg_path.is_file()

    reg = load_prompt_registry(reg_path)
    assert reg.registry_version == "v6.1"
    assert reg.default_model == "mlx-community/Qwen2.5-14B-Instruct-4bit"
    assert len(REQUIRED_PROMPT_KEYS) == 5
    assert "formula_formalize" in REQUIRED_PROMPT_KEYS

    for key in REQUIRED_PROMPT_KEYS:
        entry = get_prompt(key, reg_path)
        assert entry.key == key
        assert entry.version == "v6.1"
        assert entry.system_prompt
        # Zero ellipsis placeholders allowed anywhere in local LLM system prompts!
        assert "..." not in entry.system_prompt, f"Ellipsis '...' leaked in prompt {key}"
        assert "…" not in entry.system_prompt, f"Chinese ellipsis '…' leaked in prompt {key}"

    # Verify mandatory formula standard: escape hatches removed from Stage B prompts
    assert "无显式公式时填空字符串" not in get_prompt("stage_b_concrete_factor", reg_path).system_prompt
    assert "无则填空字符串" not in get_prompt("stage_b_methodology", reg_path).system_prompt

    # Verify API export structure for /api/v1/prompts
    api_payload = export_registry_for_api(reg_path)
    assert api_payload["registry_version"] == "v6.1"
    assert api_payload["prompt_count"] == 5
    assert set(api_payload["prompts_by_key"].keys()) == set(REQUIRED_PROMPT_KEYS)

    # Verify load_synthesis_prompt seamlessly loads unified registry
    spec = load_synthesis_prompt(reg_path)
    assert spec.version == "local-llm-prompts-v6.1"
    assert spec.stage_a_system_prompt == get_prompt("stage_a_split_discover").system_prompt
    assert spec.stage_b_factor_system_prompt == get_prompt("stage_b_concrete_factor").system_prompt
    assert spec.stage_b_methodology_system_prompt == get_prompt("stage_b_methodology").system_prompt

    # Verify local_mlx chunk cleaner reads directly from unified registry
    captured_systems: list[str] = []

    def _fake_gen(system: str, user: str, max_tokens: int) -> tuple[str, int, int]:
        captured_systems.append(system)
        return json.dumps({"cleaned_text": user.replace("\n", "")}, ensure_ascii=False), 50, 40

    client = LocalMlxClient(model="fake-14b", generate_fn=_fake_gen)
    noisy = "高频量价因子在港股通标的中的\n实证检验表明，WMA 加权移动平均线在样本区间内具备稳定的单调分层收益特征。"
    cleaned, changed = clean_noisy_chunk_with_local_llm(client, noisy)
    assert changed is True
    assert "\n" not in cleaned
    assert captured_systems[0] == get_prompt("chunk_text_clean").system_prompt


def test_screenshot1_umbrella_generic_factor_and_template_leak_rejected() -> None:
    """Reproduce Screenshot 1 (`高频量价因子` + leaked `...` steps + mechanical hypothesis): 100% rejected."""
    source_ctx = "本文系统测试了高频量价因子在A股市场的表现，涵盖动量反转、波动跳跃、收益分布等不同类型的时序特征。"
    bad_asset = ResearchAsset(
        asset_id="ast_shot1",
        asset_category="factor",
        asset_type="factor",
        factor_subtype="high_freq_volume_price",
        granularity="single_factor",
        domain="high_freq",
        title="高频量价因子",
        subtitle="涵盖动量反转、波动跳跃、收益分布等不同类型的时序特征",
        phenomenon_or_factor="涵盖动量反转、波动跳跃、收益分布等不同类型的时序特征",
        core_hypothesis="当高频量价因子条件发生时，预期标的在日度周期呈正向收益特征。",
        method_overview="对高频量价因子进行日度聚合与截面标准化，检验其选股能力。",
        construction_steps=[
            "1. 原始数据获取与清洗（防前视对齐）...",
            "2. 核心单因子公式计算与窗口设定...",
            "3. 截面标准化/行业市值中性化与信号生成...",
        ],
        evidence_quotes=[EvidenceQuote(doc_id="doc_1", quote="涵盖动量反转、波动跳跃、收益分布等不同类型的时序特征")],
        audit_status="main",
    )

    updated, flags = enforce_category_and_cleanliness(bad_asset)
    assert "umbrella_generic_factor" in flags
    assert "prompt_template_leak" in flags

    passed, reasons = evaluate_memo_quality(updated, source_ctx)
    assert passed is False
    assert "umbrella_generic_factor" in reasons
    assert "prompt_template_leak" in reasons

    # Also verify standalone reclassify_and_clean_asset demotes it into review_queue
    demoted, info = reclassify_and_clean_asset(bad_asset)
    assert demoted.audit_status == "review_queue"
    assert info["demoted_to_review"] is True
    assert "umbrella_generic_factor" in demoted.reject_reason
    assert "prompt_template_leak" in demoted.reject_reason


def test_screenshot2_ml_mining_models_reclassified_to_methodology() -> None:
    """Reproduce Screenshot 2 (`可学习Value+GRUWeight挖掘因子`, `GRU因子`, etc.): 100% reclassified to methodology."""
    cases = [
        ("可学习Value+GRUWeight挖掘因子", "基于日内量价结构的神经网络因子挖掘框架"),
        ("固定Value+TransformerWeight挖掘因子", "基于注意力权重的深度学习因子挖掘模型"),
        ("固定Value+GRUWeight挖掘因子", "日内量价序列GRU加权挖掘框架"),
        ("GRU因子", "基于门控循环单元的端到端选股预测"),
        ("基于日内量价结构的神经网络因子挖掘", "端到端神经网络因子挖掘体系"),
        ("LightGBM选股因子", "基于梯度提升决策树的非线性多因子合成"),
    ]
    for title, subtitle in cases:
        asset = ResearchAsset(
            asset_id=f"ast_{abs(hash(title)) % 100000}",
            asset_category="factor",
            asset_type="factor",
            factor_subtype="high_freq_volume_price",
            granularity="single_factor",
            domain="high_freq",
            title=title,
            subtitle=subtitle,
            method_overview="使用日内分钟频量价张量输入神经网络，经权重聚合输出截面预测得分。",
            construction_steps=[
                "构造日内48根5分钟K线的开高低收与成交量标准化张量",
                "输入门控循环或注意力网络学习各时点权重并聚合为日频隐状态",
                "以IC损失函数滚动训练并输出样本外截面预测得分",
            ],
            evidence_quotes=[EvidenceQuote(doc_id="doc_ml", quote="基于日内量价结构的神经网络因子挖掘框架在样本外表现稳健")],
            audit_status="main",
        )
        updated, flags = enforce_category_and_cleanliness(asset)
        assert "reclassified_to_methodology" in flags, f"Failed to reclassify {title}"
        assert updated.asset_category == "methodology"
        assert updated.asset_type == "methodology"
        assert updated.methodology_subtype == "ml_modeling"
        assert updated.factor_subtype == ""
        assert updated.granularity == "composite_model"


def test_atomic_concrete_factors_preserved_in_factor_main_bucket() -> None:
    """True atomic closed-form factors must stay in `factor` main bucket with zero false positives."""
    atomic_cases = [
        (
            "WMA 加权移动平均线",
            "线性递增权重平滑收盘价捕捉中短期趋势，历史回测夏普表现稳健",
            r"\text{WMA}_t(N) = \frac{\sum_{i=0}^{N-1} (N - i) P_{t-i}}{\sum_{i=0}^{N-1} (N - i)}",
            "收盘价线性加权移动平均对近期价格变化赋予更高权重，有效降低传统均线滞后性",
        ),
        (
            "SIGN 高频资金流净流入",
            "按分钟涨跌方向加权成交额衡量主动资金净流入强度",
            r"\text{SIGN}_t = \frac{\sum_{k} \text{sign}(r_{t,k}) \cdot \text{Amt}_{t,k}}{\sum_{k} \text{Amt}_{t,k}}",
            "日内上涨分钟的成交额占比显著高于下跌分钟时，反映买方主动吸筹力量占优",
        ),
        (
            "撤单率因子",
            "衡量日内委托撤单量占总申报量比例以刻画盘口虚假流动性",
            r"\text{CancelRate}_t = \frac{\sum_k V^{\text{cancel}}_{t,k}}{\sum_k V^{\text{order}}_{t,k}}",
            "盘口撤单比例异常抬升往往预示短期知情交易者撤离与流动性承压",
        ),
        (
            "固定窗口订单聚集度",
            "测度固定时间窗内成交笔数与委托分布的聚集程度",
            r"\text{Cluster}_t = \frac{\text{Var}(N^{\text{trade}}_{t,w})}{\text{Mean}(N^{\text{trade}}_{t,w})}",
            "订单在短窗口内高度聚集反映机构拆单或信息冲击集中释放",
        ),
        (
            "股债收益率比价(ERP)因子",
            "以沪深300盈利收益率减10年期国债到期收益率衡量股债相对估值",
            r"\text{ERP}_t = \frac{1}{\text{PE}_{\text{TTM}, t}} - Y^{\text{10Y CGB}}_t",
            "当权益盈利收益率相对无风险国债利率溢价处于历史高位时，权益资产具备中长期均值回归配置价值",
        ),
    ]

    for idx, (title, subtitle, latex, hyp) in enumerate(atomic_cases):
        quote = f"{title}在全样本区间内呈现显著单调分层特征，多空年化收益稳定。"
        asset = ResearchAsset(
            asset_id=f"ast_atom_{idx}",
            asset_category="factor",
            asset_type="factor",
            factor_subtype="high_freq_volume_price",
            granularity="single_factor",
            domain="high_freq",
            title=title,
            subtitle=subtitle,
            core_hypothesis=hyp,
            method_overview=f"基于逐笔或日频行情计算{title}，并对截面做去极值与行业市值中性化处理。",
            formula_latex=latex,
            indicator_explanations=[
                IndicatorExplanation(symbol="X", name=title, formula_or_desc="按公式逐日计算的原子因子值", unit_or_freq="日频")
            ],
            construction_steps=[
                f"提取计算{title}所需的原始行情与盘口字段并按交易日对齐",
                f"依据{title}显式数学公式在指定回溯窗口内逐标的求值",
                "对日频截面因子值执行MAD去极值、Z-Score标准化与行业市值正交化",
            ],
            evidence_quotes=[EvidenceQuote(doc_id=f"doc_atom_{idx}", quote=quote)],
            audit_status="main",
        )
        updated, flags = enforce_category_and_cleanliness(asset)
        assert flags == [], f"Unexpected flags {flags} for atomic factor {title}"
        assert updated.asset_category == "factor"
        passed, reasons = evaluate_memo_quality(updated, quote)
        assert passed is True, f"Atomic factor {title} unexpectedly rejected: {reasons}"


def test_unified_db_sync_idempotent_and_pipeline_reclassify_cli(tmp_path: Path) -> None:
    """Verify `sync_curated_to_unified_db` populates all 5 unified tables idempotently + CLI commands."""
    cfg = load_config(data_root=tmp_path / "data_v6_db")
    cfg.ensure_dirs()
    pipe = CuratedPipeline(cfg)

    try:
        # 1. Ingest a CleanedDocument -> should auto-sync curated_documents
        doc = CleanedDocument(
            doc_id="doc_v6_001",
            raw_id="raw_v6_001",
            source_type="report",
            source_id="broker_quant",
            title="高频量价与神经网络挖掘实证研究",
            author_or_org="某券商金工",
            publish_datetime="2026-03-01T09:00:00+08:00",
            publish_date="2026-03-01",
            content_sha256="sha_v6_001",
            body_markdown="WMA 加权移动平均线在样本区间内 RankIC 为 0.068。可学习Value+GRUWeight挖掘框架显著提升预测能力。",
            page_count=12,
        )
        pipe.ingest_cleaned_documents([doc])

        # 2. Seed 3 assets: 1 true atomic factor, 1 misclassified GRU mining model, 1 screenshot-1 umbrella leak
        good_factor = ResearchAsset(
            asset_id="ast_v6_wma",
            asset_category="factor",
            asset_type="factor",
            factor_subtype="technical_pattern",
            granularity="single_factor",
            domain="technical_analysis",
            title="WMA 加权移动平均线",
            subtitle="线性递增权重趋势平滑单因子",
            core_hypothesis="近期收盘价赋予更高权重可更及时捕捉趋势拐点",
            method_overview="对近N日收盘价按线性递增权重加权求平均并构造均线偏离度。",
            formula_latex=r"\text{WMA}_t = \frac{\sum_{i=0}^{N-1}(N-i)P_{t-i}}{N(N+1)/2}",
            indicator_explanations=[
                IndicatorExplanation(symbol="P_t", name="收盘价", formula_or_desc="复权日收盘价", unit_or_freq="元/日频")
            ],
            construction_steps=[
                "提取标的复权日收盘价序列并剔除停牌样本",
                "在20日滚动窗口上按线性递减权重计算加权移动平均线",
                "计算收盘价相对WMA的偏离度并做行业市值中性化",
            ],
            empirical_summary="样本区间内 RankIC 均值 0.068，多空年化收益 18.4%。",
            empirical_metrics=[EmpiricalMetric(metric_name="RankIC", value="0.068")],
            evidence_quotes=[
                EvidenceQuote(
                    doc_id="doc_v6_001",
                    raw_id="raw_v6_001",
                    title=doc.title,
                    source_id="broker_quant",
                    publish_datetime=doc.publish_datetime,
                    pdf_page=4,
                    report_page="4",
                    quote="WMA 加权移动平均线在样本区间内 RankIC 为 0.068。",
                ),
                EvidenceQuote(
                    doc_id="doc_v6_001",
                    raw_id="raw_v6_001",
                    title=doc.title,
                    source_id="broker_quant",
                    publish_datetime=doc.publish_datetime,
                    pdf_page=8,
                    report_page="8",
                    quote="WMA 在中证500成分股中呈现单调十分组收益。",
                ),
            ],
            extractor_meta=ExtractorMeta(
                extractor_type="v6_synthesizer",
                model="mlx-community/Qwen2.5-14B-Instruct-4bit",
                prompt_version="local-llm-prompts-v6.0",
            ),
            audit_status="main",
            faithfulness_status="code_verified",
        )

        misclassified_ml = ResearchAsset(
            asset_id="ast_v6_gru",
            asset_category="factor",
            asset_type="factor",
            factor_subtype="high_freq_volume_price",
            granularity="single_factor",
            domain="high_freq",
            title="可学习Value+GRUWeight挖掘因子",
            subtitle="基于日内量价结构的神经网络因子挖掘框架",
            core_hypothesis="利用GRU门控机制自适应学习日内各时点权重可提升截面选股能力",
            method_overview="将日内分钟频量价特征输入GRU权重网络与可学习Value映射模块。",
            construction_steps=[
                "构建日内分钟频量价标准化特征矩阵",
                "通过GRU网络生成时序注意力权重并对可学习Value进行加权汇聚",
                "采用滚动样本外窗口训练并输出截面预测得分",
            ],
            evidence_quotes=[
                EvidenceQuote(
                    doc_id="doc_v6_001",
                    raw_id="raw_v6_001",
                    title=doc.title,
                    source_id="broker_quant",
                    pdf_page=6,
                    report_page="6",
                    quote="可学习Value+GRUWeight挖掘框架显著提升预测能力。",
                )
            ],
            extractor_meta=ExtractorMeta(
                extractor_type="v5_synthesizer",
                model="mlx-community/Qwen2.5-14B-Instruct-4bit",
                prompt_version="factor-memo-synthesis-v5",
            ),
            audit_status="main",
            faithfulness_status="code_verified",
        )

        umbrella_bad = ResearchAsset(
            asset_id="ast_v6_umbrella",
            asset_category="factor",
            asset_type="factor",
            factor_subtype="high_freq_volume_price",
            granularity="single_factor",
            domain="high_freq",
            title="高频量价因子",
            subtitle="涵盖动量反转、波动跳跃、收益分布等不同类型的时序特征",
            core_hypothesis="当高频量价因子条件发生时，预期标的在日度周期呈正向收益特征。",
            construction_steps=[
                "1. 原始数据获取与清洗（防前视对齐）...",
                "2. 核心单因子公式计算与窗口设定...",
            ],
            evidence_quotes=[EvidenceQuote(doc_id="doc_v6_001", quote="高频量价因子测试")],
            audit_status="main",
        )

        pipe._upsert_assets_store([good_factor, misclassified_ml, umbrella_bad], replace_existing=True)

        # 3. Run batch reclassify-and-clean -> reclassifies GRU, demotes umbrella, syncs unified DB
        rc_res = pipe.run_reclassify_and_clean()
        assert rc_res["reclassified_count"] == 1
        assert rc_res["demoted_to_review_count"] == 1
        assert rc_res["factors_main"] == 1
        assert rc_res["methodologies_main"] == 1
        assert rc_res["audit_queue"] == 1

        # 4. Run sync_curated_to_unified_db again to verify strict idempotency
        sync_res = sync_curated_to_unified_db(
            cfg,
            prompt_run_meta={
                "run_id": "run_v6_test_001",
                "prompt_key": "local_llm_prompts",
                "prompt_version": "v6.0",
                "model_name": "mlx-community/Qwen2.5-14B-Instruct-4bit",
                "docs_processed": 1,
                "factors_created": 1,
                "methodologies_created": 1,
                "rejected_count": 1,
            },
        )
        assert sync_res["curated_documents_synced"] == 1
        assert sync_res["research_assets_synced"] == 3
        assert sync_res["asset_sources_synced"] == 4
        assert sync_res["fts_rows_synced"] == 3
        assert sync_res["prompt_run_id"] == "run_v6_test_001"

        # Repeat sync -> counts remain identical (zero duplicates)
        sync_res_2 = sync_curated_to_unified_db(cfg)
        assert sync_res_2["research_assets_synced"] == 3
        assert sync_res_2["asset_sources_synced"] == 4

        # Inspect unified SQLite catalog.db tables directly
        conn = sqlite3.connect(str(cfg.catalog_db_path))
        try:
            doc_cnt = conn.execute("SELECT COUNT(*) FROM curated_documents").fetchone()[0]
            assert doc_cnt == 1

            rows = conn.execute(
                "SELECT asset_id, asset_category, methodology_subtype, audit_status FROM research_assets ORDER BY asset_id"
            ).fetchall()
            by_id = {r[0]: r[1:] for r in rows}
            assert by_id["ast_v6_wma"] == ("factor", "", "main")
            assert by_id["ast_v6_gru"] == ("methodology", "ml_modeling", "main")
            assert by_id["ast_v6_umbrella"][2] == "review_queue"

            # Verify normalized asset_sources & is_primary flag
            wma_sources = conn.execute(
                "SELECT pdf_page, is_primary FROM asset_sources WHERE asset_id='ast_v6_wma' ORDER BY id"
            ).fetchall()
            assert wma_sources == [(4, 1), (8, 0)]

            # Verify FTS5 trigram search works for CJK & Latin
            fts_hits = conn.execute(
                "SELECT asset_id FROM research_assets_fts WHERE research_assets_fts MATCH '加权移动平均'"
            ).fetchall()
            assert [h[0] for h in fts_hits] == ["ast_v6_wma"]

            # Verify prompt_runs audit log
            run_row = conn.execute(
                "SELECT prompt_version, factors_created, methodologies_created FROM prompt_runs WHERE run_id='run_v6_test_001'"
            ).fetchone()
            assert run_row == ("v6.0", 1, 1)
        finally:
            conn.close()

        # 5. Verify new CLI subcommands (`rhub curated sync-db` & `rhub curated reclassify-and-clean`)
        runner = CliRunner()
        r_sync = runner.invoke(root_cli_app, ["curated", "sync-db", "--data-root", str(cfg.data_root)])
        assert r_sync.exit_code == 0, r_sync.output
        assert json.loads(r_sync.output)["research_assets_synced"] == 3

        r_rc = runner.invoke(root_cli_app, ["curated", "reclassify-and-clean", "--data-root", str(cfg.data_root)])
        assert r_rc.exit_code == 0, r_rc.output
        rc_out = json.loads(r_rc.output)
        assert rc_out["factors_main"] == 1
        assert rc_out["methodologies_main"] == 1
    finally:
        pipe.close()


def test_long_wechat_text_pseudo_pages_and_synthesis() -> None:
    """Verify long text-only WeChat articles split cleanly into pseudo-pages for Stage A & B,
    skip PDF figure cropping gracefully, preserve raw_id provenance, and pass v6 quality gate."""
    from research_hub.curated.extractors.report_synthesizer import (
        ReportSynthesizer,
        _slice_doc_pages,
        build_stage_a_digest,
        gather_cross_page_evidence,
        load_synthesis_prompt,
    )

    sec1 = "一、研究背景与日内分钟级特征定义。\n" + ("日内高频分钟成交量与收益率的微观结构特征在A股具有显著可解释性。" * 70)
    sec2 = (
        "二、因子构建：日内量价相关性修正因子（CorrPV_Intraday）定义为每日分钟收盘价与分钟成交量的相关系数并做20日指数加权平均，"
        "公式为 CorrPV = EMA_20(corr(P_t, V_t))。"
        + ("该因子刻画日内放量上涨与缩量下跌的非对称结构。" * 60)
    )
    sec3 = (
        "三、实证回测结果：2016年至2025年中证全指样本内，日内量价相关性修正因子RankIC均值为-0.068，ICIR为-3.42，多空年化收益19.6%，最大回撤6.8%。"
        + ("分年度检验均保持稳定超额收益，且在市值与行业中性化后依然显著。" * 60)
    )
    body = f"{sec1}\n\n{sec2}\n\n{sec3}"
    assert len(body) > 5000

    doc = CleanedDocument(
        doc_id="doc_wechat_hf_001",
        raw_id="raw_wechat_hf_001",
        source_type="wechat",
        source_id="wechat_华泰证券金融工程",
        title="华泰金工 | 高频特征参数化：分钟级可解释因子挖掘框架",
        publish_datetime="2026-04-01T08:00:00+08:00",
        publish_date="2026-04-01",
        content_sha256="sha_wechat_hf_001",
        body_markdown=body,
        page_count=1,
        page_map=[],
        raw_rel_path="raw/wechat/2026/04/raw_wechat_hf_001.txt",
    )

    pages = _slice_doc_pages(doc)
    assert len(pages) >= 3
    digest = build_stage_a_digest(doc)
    assert "CorrPV_Intraday" in digest
    assert "RankIC均值为-0.068" in digest

    # Gather definition & empirical pseudo-pages
    def_pg = [pg for pg, txt in pages.items() if "CorrPV_Intraday" in txt]
    emp_pg = [pg for pg, txt in pages.items() if "RankIC均值为-0.068" in txt]
    assert def_pg and emp_pg
    ev_text, gathered = gather_cross_page_evidence(doc, def_pg, emp_pg)
    assert "CorrPV_Intraday" in ev_text and "19.6%" in ev_text
    assert set(def_pg).issubset(set(gathered))

    class _FakeWeChatLLM:
        model = "fake-mlx-14b"

        def call_json(self, ns: str, sys_p: str, usr_p: str, max_tokens: int = 2000):
            if "stage_a" in ns:
                return (
                    {
                        "methodologies": [],
                        "factors": [
                            {
                                "title": "日内量价相关性修正因子(CorrPV_Intraday)",
                                "asset_type": "factor",
                                "factor_subtype": "high_frequency",
                                "domain": "equity_tech",
                                "horizon_and_freq": "intraday",
                                "definition_pages": def_pg,
                                "empirical_pages": emp_pg,
                                "key_terms": ["CorrPV_Intraday", "RankIC"],
                                "brief_reason": "明确定义分钟级收盘价与成交量相关系数20日EMA",
                            }
                        ],
                    },
                    "k_a",
                )
            return (
                {
                    "title": "日内量价相关性修正因子(CorrPV_Intraday)",
                    "subtitle": "分钟级收盘价与成交量相关系数的20日指数加权",
                    "asset_category": "factor",
                    "asset_type": "factor",
                    "factor_subtype": "high_frequency",
                    "granularity": "single_factor",
                    "domain": "equity_tech",
                    "horizon_and_freq": "intraday",
                    "phenomenon_or_factor": "日内分钟价量相关性负向反转效应",
                    "summary": "每日分钟收盘价与分钟成交量相关系数经20日EMA平滑后在中证全指呈显著负向Alpha。",
                    "core_hypothesis": "日内放量上涨导致短期筹码松动与过度反应，价量相关系数越高的标的未来收益越低。",
                    "hypothesis_rationale": "微观结构下日内量价同向放大往往伴随情绪追高与知情交易获利了结。",
                    "method_overview": "基于1分钟收盘价与成交量计算日度皮尔逊相关系数，再取20日指数加权移动平均。",
                    "formula_latex": r"\text{CorrPV} = \text{EMA}_{20}(\text{corr}(P_t, V_t))",
                    "indicator_explanations": [
                        {
                            "symbol": "P_t",
                            "name": "分钟收盘价",
                            "formula_or_desc": "个股1分钟K线收盘价序列",
                            "unit_or_freq": "1min",
                        }
                    ],
                    "construction_steps": [
                        "提取中证全指成分股每日1分钟收盘价与成交量序列，剔除集合竞价异常值。",
                        "逐日计算分钟收盘价与分钟成交量的皮尔逊相关系数。",
                        "对日度相关系数序列计算20日指数加权移动平均并做行业市值中性化。",
                    ],
                    "empirical_summary": "2016-2025年中证全指样本内RankIC均值-0.068，ICIR为-3.42，多空年化收益19.6%。",
                    "empirical_sample_period": "2016-2025",
                    "empirical_universe": "中证全指",
                    "empirical_metrics": [
                        {"metric_name": "RankIC", "value": "-0.068", "benchmark_or_group": "中证全指", "note": ""},
                        {"metric_name": "多空年化收益", "value": "19.6%", "benchmark_or_group": "十分组", "note": ""},
                    ],
                    "applicable_markets_and_regimes": "A股全市场流动性充足个股",
                    "target_assets": ["中证全指"],
                    "inputs_required": ["分钟收盘价", "分钟成交量"],
                    "expected_direction": "negative",
                    "applicable_regime": "震荡与高换手市场",
                    "failure_conditions": "极端单边趋势行情下量价齐升动量持续时因子易回撤",
                    "evidence_quotes": [
                        {
                            "quote": "日内量价相关性修正因子RankIC均值为-0.068，ICIR为-3.42，多空年化收益19.6%",
                            "pdf_page": emp_pg[0],
                        }
                    ],
                    "confidence": 0.92,
                },
                "k_b",
            )

    spec = load_synthesis_prompt()
    synth = ReportSynthesizer(spec, _FakeWeChatLLM(), max_factors_per_doc=5)
    assets, _ = synth.synthesize_documents([doc], pdf_path_resolver=lambda _: None, extract_figures=True)
    assert len(assets) == 1
    a = assets[0]
    assert a.audit_status == "main", f"unexpected reject: {a.reject_reason}"
    assert a.asset_category == "factor"
    assert a.empirical_figures == []
    assert a.evidence_quotes and a.evidence_quotes[0].raw_id == "raw_wechat_hf_001"
    assert a.evidence_quotes[0].doc_id == "doc_wechat_hf_001"


def test_katex_hygiene_and_frequency_normalizer() -> None:
    """Verify deterministic KaTeX sanitization, frequency inference, list-metric & junk target cleanup."""
    from research_hub.curated.extractors.report_synthesizer import (
        clean_structured_asset_hygiene,
        normalize_data_frequency,
        sanitize_katex_formula,
        wrap_inline_latex_in_desc,
    )
    from research_hub.curated.schemas import EmpiricalMetric, IndicatorExplanation

    assert sanitize_katex_formula(r"\HHI_i,t = \sum_f \pi_i,f,t^2") == r"\text{HHI}_{i,t} = \sum_f \pi_{i,f,t}^2"
    assert sanitize_katex_formula("\\sigma\u0303_{60} + B\u0303") == r"\tilde{\sigma}_{60} + \tilde{B}"
    assert sanitize_katex_formula(r"\text{Euc_Dist} = 1\n") == r"\text{Euc\_Dist} = 1"
    assert sanitize_katex_formula(r"\sigma_{\theta_{i,x}_j}") == r"\sigma_{\theta_{i,x,j}}"
    assert wrap_inline_latex_in_desc(r"\text{PLUS} = \frac{2C}{C}") == r"$\text{PLUS} = \frac{2C}{C}$"
    assert wrap_inline_latex_in_desc(r"当日90\%分位数") == "当日90%分位数"

    asset = ResearchAsset(
        asset_id="ast_hygiene_test",
        asset_category="factor",
        asset_type="factor",
        domain="high_freq",
        horizon_and_freq="daily",
        title="Level-2 撤单率因子",
        method_overview="基于高频Level2逐笔委托撤单数据计算每日撤单占比。",
        formula_latex=r"\HHI_i,t = \sum_f \pi_i,f,t^2",
        target_assets=["未给出", "中证1000", "适用标的列表"],
        empirical_metrics=[EmpiricalMetric(metric_name="年化收益", value="[14.29, 6.71, 1.06]")],
        indicator_explanations=[
            IndicatorExplanation(symbol="C", name="撤单量", formula_or_desc=r"\Delta V_b 表示买方委托量变化")
        ],
    )
    changes = clean_structured_asset_hygiene(asset)
    assert asset.horizon_and_freq == "tick"
    assert normalize_data_frequency(asset) == "tick"
    assert asset.target_assets == ["中证1000"]
    assert asset.empirical_metrics[0].value == "14.29 / 6.71 / 1.06"
    assert "$" in asset.indicator_explanations[0].formula_or_desc
    assert "sanitized_formula_latex" in changes


def test_deduplicator_protects_distinct_siblings_while_merging_true_duplicates() -> None:
    """Ensure cross-report dedup never over-merges sibling variants (PC1/PC2, SMA/WMA, 短端/长端, DPIN_big/small)
    while losslessly merging true cross-report duplicates and preserving raw_id provenance."""
    from research_hub.curated.extractors.deduplicator import deduplicate_research_assets

    def _mk(aid: str, title: str, doc_id: str, raw_id: str, formula: str, hyp: str = "量价因子") -> ResearchAsset:
        return ResearchAsset(
            asset_id=aid,
            asset_category="factor",
            asset_type="factor",
            domain="high_freq",
            horizon_and_freq="tick",
            title=title,
            phenomenon_or_factor=hyp,
            core_hypothesis=hyp,
            formula_latex=formula,
            evidence_quotes=[EvidenceQuote(doc_id=doc_id, raw_id=raw_id, pdf_page=3, quote=f"{title} 实证显著")],
            audit_status="main",
        )

    assets = [
        # Distinct siblings that must stay separate
        _mk("a_pc1", "美债主成分因子PC1", "d1", "r1", r"PC_1 = w_1^T y", "利率主成分"),
        _mk("a_pc2", "美债主成分因子PC2", "d1", "r1", r"PC_2 = w_2^T y", "利率主成分"),
        _mk("a_dar_s", "短端DAR（Short DAR）", "d2", "r2", r"DAR_{short} = \Delta AR_{5d}", "吸收率变化"),
        _mk("a_dar_l", "长端DAR（Long DAR）", "d2", "r2", r"DAR_{long} = \Delta AR_{60d}", "吸收率变化"),
        _mk("a_dpin_b", "DPIN_big_am_std因子", "d3", "r3", r"DPIN_{big} = std(I_{big})", "知情交易"),
        _mk("a_dpin_s", "DPIN_small_am_mean因子", "d3", "r3", r"DPIN_{small} = mean(I_{small})", "知情交易"),
        # True cross-report duplicate that MUST merge losslessly
        _mk("a_cancel_1", "撤单率因子", "d4", "r4", r"F = \frac{U}{D}", "高频撤单识别机构交易"),
        _mk("a_cancel_2", "撤单率因子", "d5", "r5", r"F_{i,t} = \frac{\sum U}{\sum D}", "高频撤单识别机构交易"),
    ]
    merged, rep = deduplicate_research_assets(assets)
    assert rep["clusters_merged"] == 1
    assert len(merged) == 7
    titles = {a.title for a in merged}
    assert {"美债主成分因子PC1", "美债主成分因子PC2", "短端DAR（Short DAR）", "长端DAR（Long DAR）", "DPIN_big_am_std因子", "DPIN_small_am_mean因子", "撤单率因子"} == titles
    cancel = [a for a in merged if a.title == "撤单率因子"][0]
    assert cancel.source_report_count == 2
    assert {ev.raw_id for ev in cancel.evidence_quotes} == {"r4", "r5"}



def test_v61_formula_sanitize_and_validation_rules() -> None:
    """Verify outer `$$`/code-fence stripping, balanced-brace checking, and placeholder rejection."""
    raw = "```latex\n$$\\text{OBImb}_t = \\frac{V^{\\text{bid}}_t - V^{\\text{ask}}_t}{V^{\\text{bid}}_t + V^{\\text{ask}}_t}$$\n```"
    sanitized = sanitize_formula_latex(raw)
    assert sanitized == r"\text{OBImb}_t = \frac{V^{\text{bid}}_t - V^{\text{ask}}_t}{V^{\text{bid}}_t + V^{\text{ask}}_t}"
    ok, reason = validate_formula_latex(sanitized)
    assert ok is True and reason == ""

    # Piecewise KaTeX formula passes
    piecewise = r"S_t = \begin{cases} 1, & r_t > \theta \\ -1, & r_t < -\theta \\ 0, & \text{otherwise} \end{cases}"
    assert validate_formula_latex(piecewise)[0] is True

    # Reject fake placeholders, ellipsis, unbalanced braces, and plain prose
    assert validate_formula_latex("y = f(x)") == (False, "pseudo_formula_placeholder")
    assert validate_formula_latex("Y = aX + b") == (False, "pseudo_formula_placeholder")
    assert validate_formula_latex(r"\beta_1 \cdot 因子1 + \beta_2 \cdot 因子2") == (False, "pseudo_formula_placeholder")
    assert validate_formula_latex(r"x_t = \sum_{i=1}^{N} r_i + ...") == (False, "ellipsis_placeholder_leak")
    assert validate_formula_latex(r"\frac{A + B}{C") == (False, "unbalanced_braces")
    assert validate_formula_latex("纯文字描述没有任何数学符号") == (False, "no_mathematical_notation")


def test_v61_enrich_missing_formulas_factor_methodology_and_db_sync(tmp_path: Path) -> None:
    """Offline test: enrich_missing_formulas fills missing formulas for factor & methodology,
    rejects placeholder output, strips outer $$, updates JSONL/Parquet/cards, and syncs catalog.db."""
    cfg = load_config(data_root=tmp_path / "data_v61_enrich")
    cfg.ensure_dirs()
    pipe = CuratedPipeline(cfg)

    try:
        doc = CleanedDocument(
            doc_id="doc_v61_src",
            raw_id="raw_v61_src",
            source_type="report",
            source_id="broker_quant",
            title="高频微观结构因子与风险平价组合方法论",
            publish_datetime="2026-04-01T09:00:00+08:00",
            publish_date="2026-04-01",
            content_sha256="sha_v61_src",
            body_markdown=(
                "撤单失衡因子定义为日内买单撤单量减卖单撤单量除以总委托申报量。\n"
                "风险平价组合构建方法要求每个资产对组合总波动率的边际风险贡献相等，"
                "即权重乘以协方差矩阵与权重之积等于总方差的N分之一。"
            ),
            page_count=2,
        )
        pipe.ingest_cleaned_documents([doc])

        # 1. Missing-formula concrete factor
        fac_missing = ResearchAsset(
            asset_id="ast_v61_fac_missing",
            asset_category="factor",
            asset_type="factor",
            factor_subtype="microstructure",
            granularity="single_factor",
            domain="high_freq",
            title="盘口撤单失衡因子",
            subtitle="买单撤单量减卖单撤单量占总申报量比值",
            method_overview="计算日内买单撤单量与卖单撤单量之差，并除以当日总委托申报量。",
            formula_latex="",
            formula_or_logic="买单撤单量减卖单撤单量除以总委托申报量",
            indicator_explanations=[
                IndicatorExplanation(
                    symbol="V^{\\text{order}}_t",
                    name="总委托申报量",
                    formula_or_desc="当日逐笔委托总量",
                    unit_or_freq="股/日频",
                )
            ],
            construction_steps=[
                "按交易日汇总个股逐笔委托中的买单撤单量、卖单撤单量与总申报量",
                "计算买单撤单量减卖单撤单量再除以总申报量",
            ],
            evidence_quotes=[
                EvidenceQuote(
                    doc_id="doc_v61_src",
                    raw_id="raw_v61_src",
                    title=doc.title,
                    pdf_page=1,
                    quote="撤单失衡因子定义为日内买单撤单量减卖单撤单量除以总委托申报量。",
                )
            ],
            audit_status="main",
            faithfulness_status="code_verified",
        )

        # 2. Missing-formula methodology
        meth_missing = ResearchAsset(
            asset_id="ast_v61_meth_missing",
            asset_category="methodology",
            asset_type="methodology",
            methodology_subtype="portfolio_construction",
            granularity="composite_model",
            domain="multi_asset",
            title="风险平价边际风险均衡配置框架",
            subtitle="使各资产对组合总方差的边际风险贡献完全相等",
            method_overview="通过凸优化求解资产权重向量，使得每个资产的风险贡献等于组合总风险的N分之一。",
            formula_latex="",
            formula_or_logic="各资产边际风险贡献相等",
            construction_steps=[
                "估计N类资产滚动252日收益率样本协方差矩阵",
                "在权重非负且和为1的约束下最小化各资产风险贡献之差的平方和",
            ],
            evidence_quotes=[
                EvidenceQuote(
                    doc_id="doc_v61_src",
                    raw_id="raw_v61_src",
                    title=doc.title,
                    pdf_page=1,
                    quote="风险平价组合构建方法要求每个资产对组合总波动率的边际风险贡献相等",
                )
            ],
            audit_status="main",
            faithfulness_status="code_verified",
        )

        # 3. Missing-formula factor whose LLM output is a fake placeholder -> must be rejected
        fac_fake_llm = ResearchAsset(
            asset_id="ast_v61_fac_fake",
            asset_category="factor",
            asset_type="factor",
            factor_subtype="high_freq_volume_price",
            granularity="single_factor",
            domain="high_freq",
            title="异常占位测试因子",
            method_overview="用于验证伪公式占位输出被严格拦截而不覆写原资产。",
            formula_latex="",
            evidence_quotes=[EvidenceQuote(doc_id="doc_v61_src", raw_id="raw_v61_src", quote="撤单失衡因子定义")],
            audit_status="main",
        )

        pipe._upsert_assets_store([fac_missing, meth_missing, fac_fake_llm], replace_existing=True)

        class _MockFormulaLLM:
            model = "mock-qwen2.5-14b-v61"

            def call_json(self, task: str, system: str, user: str, *, max_tokens: int = 1800):
                assert task == "v6_formula_formalize"
                assert system == get_prompt("formula_formalize").system_prompt
                if "盘口撤单失衡因子" in user:
                    return (
                        {
                            "formula_latex": r"$$\text{CancelImb}_t = \frac{V^{\text{cancel,bid}}_t - V^{\text{cancel,ask}}_t}{V^{\text{order}}_t}$$",
                            "indicator_explanations": [
                                {
                                    "symbol": r"V^{\text{cancel,bid}}_t",
                                    "name": "买单撤单量",
                                    "formula_or_desc": "交易日t内全部买方向撤单委托总量",
                                    "unit_or_freq": "股/日频",
                                },
                                {
                                    "symbol": r"V^{\text{cancel,ask}}_t",
                                    "name": "卖单撤单量",
                                    "formula_or_desc": "交易日t内全部卖方向撤单委托总量",
                                    "unit_or_freq": "股/日频",
                                },
                            ],
                        },
                        "k_fac",
                    )
                if "风险平价边际风险均衡配置框架" in user:
                    return (
                        {
                            "formula_latex": r"w_i (\Sigma \mathbf{w})_i = \frac{1}{N} \mathbf{w}^\top \Sigma \mathbf{w}, \quad \sum_{i=1}^{N} w_i = 1, \quad w_i \ge 0",
                            "indicator_explanations": [
                                {
                                    "symbol": r"\mathbf{w}",
                                    "name": "资产权重向量",
                                    "formula_or_desc": "组合中N类资产的配置权重列向量",
                                    "unit_or_freq": "无量纲",
                                },
                                {
                                    "symbol": r"\Sigma",
                                    "name": "收益协方差矩阵",
                                    "formula_or_desc": "滚动252日资产收益率样本协方差矩阵",
                                    "unit_or_freq": "N×N矩阵",
                                },
                            ],
                        },
                        "k_meth",
                    )
                # Return a fake placeholder formula for the 3rd asset
                return ({"formula_latex": "y = f(x)", "indicator_explanations": []}, "k_fake")

        res = enrich_missing_formulas(cfg, only_missing=True, llm_client=_MockFormulaLLM())
        assert res["prompt_key"] == "formula_formalize"
        assert res["prompt_version"] == "v6.1"
        assert res["candidates"] == 3
        assert res["enriched"] == 2
        assert res["skipped_invalid"] == 1
        assert set(res["updated_asset_ids"]) == {"ast_v61_fac_missing", "ast_v61_meth_missing"}
        assert res["invalid_details"] == [{"asset_id": "ast_v61_fac_fake", "reason": "pseudo_formula_placeholder"}]

        # Verify JSONL updated atomically (outer $$ stripped, existing indicator preserved & merged)
        stored = {
            a["asset_id"]: a
            for a in (
                json.loads(line)
                for line in (cfg.curated_dir / "assets" / "research_assets.jsonl").read_text(encoding="utf-8").splitlines()
                if line.strip()
            )
        }
        assert stored["ast_v61_fac_missing"]["formula_latex"] == r"\text{CancelImb}_t = \frac{V^{\text{cancel,bid}}_t - V^{\text{cancel,ask}}_t}{V^{\text{order}}_t}"
        assert not stored["ast_v61_fac_missing"]["formula_latex"].startswith("$$")
        assert len(stored["ast_v61_fac_missing"]["indicator_explanations"]) == 3  # 1 existing + 2 new merged
        assert r"\Sigma \mathbf{w}" in stored["ast_v61_meth_missing"]["formula_latex"]
        assert stored["ast_v61_fac_fake"]["formula_latex"] == ""  # rejected fake formula untouched

        # Verify Markdown card regenerated with formula
        card_md = (cfg.curated_dir / "assets" / "cards" / "ast_v61_fac_missing.md").read_text(encoding="utf-8")
        assert r"\text{CancelImb}_t" in card_md

        # Verify catalog.db research_assets & prompt_runs synced
        conn = sqlite3.connect(str(cfg.catalog_db_path))
        try:
            db_rows = dict(
                conn.execute("SELECT asset_id, formula_latex FROM research_assets").fetchall()
            )
            assert db_rows["ast_v61_fac_missing"] == stored["ast_v61_fac_missing"]["formula_latex"]
            assert db_rows["ast_v61_meth_missing"] == stored["ast_v61_meth_missing"]["formula_latex"]
            assert db_rows["ast_v61_fac_fake"] == ""

            pr = conn.execute(
                "SELECT prompt_key, prompt_version, factors_created, methodologies_created, rejected_count "
                "FROM prompt_runs WHERE prompt_key='formula_formalize' ORDER BY started_at DESC LIMIT 1"
            ).fetchone()
            assert pr == ("formula_formalize", "v6.1", 1, 1, 1)
        finally:
            conn.close()

        # Verify CLI `rhub curated enrich-formulas --help` mounted cleanly
        runner = CliRunner()
        r_help = runner.invoke(root_cli_app, ["curated", "enrich-formulas", "--help"])
        assert r_help.exit_code == 0
        assert "--only-missing" in r_help.output
        assert "--category" in r_help.output
        assert "--asset-ids" in r_help.output
    finally:
        pipe.close()
