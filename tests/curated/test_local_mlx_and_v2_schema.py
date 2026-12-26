"""Unit tests for Iteration v2: 5-part ResearchAsset schema, ReproductionDataReq availability, LocalMlxClient & exports."""

from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from research_hub.cli import app as root_cli_app
from research_hub.common.config import load_config
from research_hub.curated.exporters import export_excel_review, export_hypothesis_pack, render_asset_card_md
from research_hub.curated.extractors.asset_extractor import ResearchAssetExtractor, load_prompt_spec
from research_hub.curated.extractors.local_mlx import (
    LocalMlxClient,
    clean_noisy_chunk_with_local_llm,
)
from research_hub.curated.extractors.variable_normalizer import (
    CatalogLookup,
    build_reproduction_data_spec,
    normalize_inputs,
)
from research_hub.curated.features.indicator_catalog import build_builtin_policy_indicators
from research_hub.curated.pipeline import CuratedPipeline
from research_hub.curated.schemas import CleanedDocument, DocumentChunk
from research_hub.curated.sdk import ResearchHub


def test_reproduction_data_spec_local_availability_tagging() -> None:
    lookup = CatalogLookup(build_builtin_policy_indicators())
    inputs = normalize_inputs(["10Y国债收益率", "1年期国债收益率"], lookup)
    specs = build_reproduction_data_spec(
        raw_specs=[
            {
                "data_name": "中国10年期国债收益率日频序列",
                "category": "rates_yield",
                "frequency": "daily",
                "required_fields": ["TB0YWI0C"],
                "min_history": "5年",
            },
            {
                "data_name": "高频逐笔L2盘口买卖力量",
                "category": "high_freq_tick",
                "frequency": "5m",
                "required_fields": ["bid1", "ask1", "net_buy"],
                "min_history": "6个月",
            },
            {
                "data_name": "某冷门海外私募情绪调查指数",
                "category": "fundamental",
                "frequency": "monthly",
                "required_fields": ["mystery_sentiment_idx"],
                "min_history": "3年",
            },
        ],
        normalized_inputs=inputs,
        domain="rates_bond",
        default_freq="daily",
        catalog=lookup,
        available_hf_datasets={"dm_bsforce_5m"},
    )
    assert len(specs) == 3
    assert specs[0].local_availability == "available_in_hub"
    assert specs[1].local_availability == "partial"
    assert specs[2].local_availability == "need_external"


def test_local_mlx_client_cache_think_strip_json_repair_and_clean(tmp_path: Path) -> None:
    calls = {"n": 0}

    def fake_gen(system: str, user: str, max_tokens: int) -> tuple[str, int, int]:
        calls["n"] += 1
        if "JSON 修复器" in system:
            return '{"assets": [{"title": "修复后的因子"}]}', 40, 20
        if "文本精洗助手" in system:
            return '```json\n{"cleaned_text": "整理后的干净研报段落：10Y国债收益率与PMI呈显著正相关，样本区间2018-2025年。"}\n```', 60, 35
        if calls["n"] == 1:
            # First call returns reasoning + broken JSON to test 1-shot repair
            return "<think>thinking...</think>\n```json\n{\"assets\": [broken}\n```", 100, 30
        return "<think>ok</think>\n```json\n{\"ok\": true}\n```", 50, 15

    client = LocalMlxClient(
        model="mlx-community/Qwen2.5-7B-Instruct-4bit",
        prompt_version="v2-test",
        cache_path=tmp_path / "llm_cache.sqlite",
        generate_fn=fake_gen,
    )
    try:
        # 1. Broken JSON triggers 1-shot repair and caches repaired dict
        res1, key1 = client.call_json("extract_test", "sys", "user_1")
        assert res1 == {"assets": [{"title": "修复后的因子"}]}
        assert calls["n"] == 2
        assert client.perf.gen_tokens == 50

        # 2. Second identical call hits SQLite cache with 0 generation calls
        res2, key2 = client.call_json("extract_test", "sys", "user_1")
        assert res2 == res1
        assert key2 == key1
        assert calls["n"] == 2
        assert client.perf.cache_hits == 1

        # 3. Local deep cleaner preserves content within length guard
        noisy = "整理后的 干净\n研报段落：10Y国债 收益率与 PMI呈显著正相关，样本区间2018-2025年。"
        cleaned, changed = clean_noisy_chunk_with_local_llm(client, noisy)
        assert changed is True
        assert "10Y国债收益率与PMI呈显著正相关" in cleaned
    finally:
        client.close()


def test_local_mlx_and_rule_extraction_5_pillars_roundtrip_and_exports(tmp_path: Path) -> None:
    cfg = load_config(data_root=tmp_path / "data")
    cfg.ensure_dirs()
    spec = load_prompt_spec(cfg.configs_dir / "prompts" / "technical_highfreq_v1.yaml")
    lookup = CatalogLookup(build_builtin_policy_indicators())

    chan_text = (
        "高频技术形态与缠论结构研究指出：当5分钟级别价格跌破缠论中枢下沿后出现MACD底背驰并形成一买信号时，"
        "预期标的在未来20根5分钟K线内发生向上反转。该形态不绑定特定品种，可跨股指期货、国债期货及高流动性股票迁移。"
    )
    chunk = DocumentChunk(
        chunk_id="chk_chan_01",
        doc_id="doc_chan_01",
        raw_id="raw_chan_01",
        source_type="report",
        source_id="tech_pdf",
        title="高频量价与缠论背驰形态量化研究",
        publish_datetime="2026-07-15",
        chunk_index=0,
        section_path="三、缠论背驰与买卖点",
        pdf_page=8,
        report_page="8",
        char_start=0,
        char_end=len(chan_text),
        text=chan_text,
    )

    # 1. Verify RULE mode populates all 5 structured transfer fields (never blank!)
    rule_ext = ResearchAssetExtractor(spec, catalog=lookup)
    rule_assets = rule_ext.extract_chunks([chunk], mode="rule")
    assert len(rule_assets) >= 1
    ra = rule_assets[0]
    assert ra.phenomenon_or_factor
    assert ra.core_hypothesis
    assert ra.validation_method
    assert ra.is_asset_agnostic is True
    assert ra.asset_applicability_note
    assert len(ra.reproduction_data_spec) >= 1

    # 2. Verify LOCAL_MLX mode extracts full 5-part structured JSON + persists through Parquet/SDK/Exports
    mock_mlx_json = {
        "assets": [
            {
                "asset_type": "signal_rule",
                "granularity": "micro_heuristic",
                "domain": "technical_analysis",
                "horizon_and_freq": "5m",
                "title": "5分钟缠论中枢跌破底背驰一买反转信号",
                "phenomenon_or_factor": "5分钟级别跌破缠论中枢后的MACD底背驰（一买）结构现象",
                "summary": "价格跌破中枢下沿叠加MACD底背驰触发短线向上反转",
                "core_hypothesis": "当5分钟级别价格跌破缠论中枢下沿并出现MACD底背驰一买时，预期标的在未来20根5分钟K线内向上反转",
                "validation_method": "采用2023-2025年5分钟连续主力合约OHLCV数据，识别中枢与MACD面积背驰事件，统计未来20根K线收益率均值、胜率、盈亏比及扣费后夏普",
                "target_assets": ["T_futures", "CSI300", "ALL_LIQUID_ASSETS"],
                "is_asset_agnostic": True,
                "asset_applicability_note": "缠论中枢与背驰为纯量价结构方法论，不绑定特定品种，可跨国债期货、股指期货与高流动性A股迁移",
                "inputs_required": ["5分钟K线收盘价", "MACD"],
                "reproduction_data_spec": [
                    {
                        "data_name": "5分钟级OHLCV行情序列",
                        "category": "market_ohlcv",
                        "frequency": "5m",
                        "required_fields": ["open", "high", "low", "close", "volume"],
                        "min_history": "2年",
                        "notes": "需复权或主力连续合约拼接消除换月跳空",
                    }
                ],
                "formula_or_logic": "1.识别5m笔/线段与中枢[ZD,ZG]; 2.检测Close<ZD且MACD绿柱面积缩小; 3.确认底分型一买后做多持有20根bar",
                "missing_params": ["止损幅度", "最小中枢K线数"],
                "expected_direction": "mean_reverting",
                "applicable_regime": "高流动性震荡或趋势末端",
                "failure_conditions": "单边突发利空导致中枢下移无背驰",
                "evidence_quote": "当5分钟级别价格跌破缠论中枢下沿后出现MACD底背驰并形成一买信号时，预期标的在未来20根5分钟K线内发生向上反转。",
                "confidence": 0.92,
            }
        ]
    }
    mlx_client = LocalMlxClient(
        model="mlx-community/Qwen2.5-7B-Instruct-4bit",
        prompt_version=spec.version,
        cache_path=tmp_path / "mlx_cache.sqlite",
        generate_fn=lambda s, u, m: (json.dumps(mock_mlx_json, ensure_ascii=False), 200, 180),
    )

    pipe = CuratedPipeline(cfg)
    try:
        doc = CleanedDocument(
            doc_id="doc_chan_01",
            raw_id="raw_chan_01",
            source_type="report",
            source_id="tech_pdf",
            title="高频量价与缠论背驰形态量化研究",
            publish_datetime="2026-07-15",
            publish_date="2026-07-15",
            content_sha256="sha_chan_01",
            body_markdown=chan_text,
        )
        pipe.ingest_cleaned_documents([doc])
        ext_stats = pipe.run_extract_assets(
            prompt_name="technical_highfreq_v1",
            mode="local_mlx",
            llm_client=mlx_client,
            max_chunks=5,
        )
        assert ext_stats["main"] == 1
        assert ext_stats["local_perf"]["gen_tokens"] == 180
    finally:
        mlx_client.close()
        pipe.close()

    # 3. Round-trip read through ResearchHub SDK & verify all 5 fields survived Parquet/JSONL
    hub = ResearchHub.open(cfg.curated_dir)
    loaded = hub.query_assets(keyword="缠论")
    assert isinstance(loaded, list) and len(loaded) == 1
    asset = loaded[0]
    assert asset.extractor_meta.extractor_type == "local_mlx"
    assert asset.phenomenon_or_factor.startswith("5分钟级别")
    assert "MACD面积背驰" in asset.validation_method
    assert asset.is_asset_agnostic is True
    assert "不绑定特定品种" in asset.asset_applicability_note
    assert len(asset.reproduction_data_spec) == 1
    assert asset.reproduction_data_spec[0].local_availability == "available_in_hub"

    # 4. Verify upgraded Card Markdown, Hypothesis Pack & Excel Review
    card_md = render_asset_card_md(asset)
    for section in ("① 是什么现象或因子", "② 可验证假设与验证方法", "③ 原研报出处与原文核验", "④ 适用资产与跨品种通用性", "⑤ 复现所需数据清单"):
        assert section in card_md

    pack = export_hypothesis_pack([asset], tmp_path / "pack_v2")
    hyp_obj = json.loads(pack["hypothesis_json"].read_text(encoding="utf-8"))
    assert hyp_obj["transfer_summary"][0]["is_asset_agnostic"] is True
    assert len(hyp_obj["transfer_summary"][0]["reproduction_data_spec"]) == 1

    xlsx = export_excel_review([asset], tmp_path / "review_v2.xlsx")
    assert xlsx.is_file()


def test_cli_local_llm_subcommands_mounted() -> None:
    runner = CliRunner()
    res = runner.invoke(root_cli_app, ["curated", "local-llm", "--help"])
    assert res.exit_code == 0
    assert "status" in res.output
    assert "warmup" in res.output
