"""Unit tests for PolicySignalEngine (incl. Traditional Chinese & A5 guard) and ResearchAssetExtractor."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from research_hub.common.config import load_config
from research_hub.curated.extractors.asset_extractor import (
    ResearchAssetExtractor,
    deduplicate_assets,
    load_prompt_spec,
    verify_quote_in_text,
)
from research_hub.curated.extractors.llm_client import LLMClient
from research_hub.curated.extractors.variable_normalizer import (
    CatalogLookup,
    compute_data_readiness,
    normalize_inputs,
    to_edb_query_variable,
)
from research_hub.curated.features.indicator_catalog import build_builtin_policy_indicators
from research_hub.curated.features.policy_signals import PolicySignalEngine
from research_hub.curated.schemas import CleanedDocument, DocumentChunk


def test_policy_engine_traditional_chinese_and_a5_guard() -> None:
    cfg = load_config()
    engine = PolicySignalEngine.from_config_dir(cfg.configs_dir / "policy_lexicons")

    # 1. Traditional Chinese historical policy text MUST NOT score 0.0 anymore!
    trad_doc = (
        "1955年中華人民共和國國務院政府工作報告：實施積極的財政政策和適度寬鬆的貨幣政策，"
        "擴大內需，降低融資成本，並已下達專項資金100億元於年底前完成。"
    )
    sc_trad = engine.score_text(
        trad_doc,
        doc_id="doc_1955",
        raw_id="raw_1955",
        source_id="gov_work_report_full",
        publish_datetime="1955-07-05",
    )
    assert sc_trad.trad_converted is True
    assert sc_trad.mon_stance == -3.0
    assert sc_trad.fis_stance == 1.0
    assert sc_trad.tone != 0.0
    assert sc_trad.evidence_grade == "A"

    # 2. A5 guard MUST reject foreign central bank & retrospective stance pollution
    foreign_text = "海外方面，美联储与欧洲央行此前曾一度实施适度宽松的货币政策，但我国仍保持稳健的货币政策。"
    sc_a5 = engine.score_text(foreign_text, source_id="pboc_mpr", publish_datetime="2023-05-15")
    assert sc_a5.mon_stance == 0.0  # Ignored foreign "适度宽松", matched domestic "稳健的货币政策"

    # 3. PIT lineage export via score_documents
    docs = [
        CleanedDocument(
            doc_id="doc_p1",
            raw_id="raw_p1",
            source_type="policy",
            source_id="cewc",
            title="2024中央经济工作会议",
            publish_datetime="2024-12-12",
            publish_date="2024-12-12",
            available_datetime="2024-12-12",
            content_sha256="h1",
            body_markdown="会议强调，要实施更加积极的财政政策和适度宽松的货币政策，保持流动性充裕，增强紧迫感，超常规逆周期调节。" * 6,
        ),
        CleanedDocument(
            doc_id="doc_p2",
            raw_id="raw_p2",
            source_type="policy",
            source_id="cewc",
            title="2025中央经济工作会议",
            publish_datetime="2025-12-11",
            publish_date="2025-12-11",
            available_datetime="2025-12-11",
            content_sha256="h2",
            body_markdown="会议指出，继续实施更加积极的财政政策和适度宽松的货币政策，着力扩大内需，防范化解重点领域风险，推动高质量发展。" * 6,
        ),
    ]
    scores, pit_rows = engine.score_documents(docs)
    assert len(scores) == 2
    assert scores[0].mon_stance == -3.0
    assert scores[0].fis_stance == 3.0
    assert scores[0].urgency > 0
    assert scores[1].novelty is not None and 0.0 < scores[1].novelty <= 1.0
    assert all(r.doc_id in {"doc_p1", "doc_p2"} and r.raw_id in {"raw_p1", "raw_p2"} for r in pit_rows)


def test_variable_normalizer_and_data_readiness() -> None:
    assert to_edb_query_variable("10Y国债收益率") == "中国10年期国债收益率"
    assert to_edb_query_variable("DR007利率") == "中国DR007"
    assert to_edb_query_variable("净基差") == "净基差"

    lookup = CatalogLookup(build_builtin_policy_indicators())
    inputs = normalize_inputs(["10Y国债收益率", "1年期国债收益率", "不存在的神秘变量XYZ"], lookup)
    assert len(inputs) == 3
    assert inputs[0].indicator_code == "TB0YWI0C"
    assert inputs[0].matched_in_catalog is True
    assert inputs[1].indicator_code == "TB1YWI0C"
    assert inputs[2].matched_in_catalog is False
    assert compute_data_readiness(inputs) == round(2 / 3, 4)


class _StubLLMClient(LLMClient):
    """Offline stub testing JSON output + SQLite cache + quote verification."""

    def __init__(self, cache_path: Path, payload: dict[str, Any]) -> None:
        super().__init__(prompt_version="test-v1", cache_path=cache_path, offline=True)
        self._payload = payload
        self.network_calls = 0

    def call_json(self, task: str, system: str, user: str, *, max_tokens: int = 1200) -> tuple[dict[str, Any], str]:
        msgs = [{"role": "system", "content": system}, {"role": "user", "content": user}]
        params = {"temperature": self.temperature, "max_tokens": max_tokens, "response_format": "json_object"}
        key = self.make_cache_key(task, msgs, params)
        cached = self._cache_get(key)
        if cached is not None:
            self.usage.calls += 1
            self.usage.cache_hits += 1
            return cached, key
        self.network_calls += 1
        self.usage.calls += 1
        self._cache_put(key, self._payload, {"prompt_tokens": 100, "completion_tokens": 50})
        return self._payload, key


def test_asset_extractor_rule_and_llm_quote_faithfulness_and_dedup(tmp_path: Path) -> None:
    cfg = load_config()
    spec = load_prompt_spec(cfg.configs_dir / "prompts" / "technical_highfreq_v1.yaml")
    lookup = CatalogLookup(build_builtin_policy_indicators())

    chunk_text = (
        "技术分析研究发现：当10Y国债收益率下穿5日均线MA5且DR007低于政策利率时，做多国债期货具有显著胜率。"
        "此外，期限利差 = 10Y国债收益率 - 1Y国债收益率，用于刻画收益率曲线陡峭度。"
    )
    chunk = DocumentChunk(
        chunk_id="chk_001",
        doc_id="doc_001",
        raw_id="raw_001",
        source_type="report",
        source_id="tech_pdf",
        title="短端与技术择时研报",
        publish_datetime="2026-07-01",
        chunk_index=0,
        section_path="二、技术信号",
        pdf_page=3,
        report_page="3",
        char_start=0,
        char_end=len(chunk_text),
        text=chunk_text,
    )

    # 1. Zero-API rule extractor
    rule_ext = ResearchAssetExtractor(spec, catalog=lookup)
    rule_assets = rule_ext.extract_chunks([chunk], mode="rule")
    assert len(rule_assets) >= 2
    assert all(a.audit_status == "main" for a in rule_assets)
    assert all(verify_quote_in_text(a.evidence_quotes[0].quote, chunk.text) for a in rule_assets)

    # 2. LLM extractor: 1 verified verbatim quote (ready_for_test) + 1 hallucinated quote (pending_human)
    stub_payload = {
        "assets": [
            {
                "asset_type": "signal_rule",
                "granularity": "micro_heuristic",
                "domain": "technical_analysis",
                "horizon_and_freq": "daily",
                "target_assets": ["10Y_CGB", "T_futures"],
                "title": "10Y国债MA5下穿叠加资金宽松做多信号",
                "summary": "均线破位叠加资金宽松触发期债做多",
                "core_hypothesis": "当10Y国债收益率下穿MA5且DR007低于政策利率时，做多国债期货胜率高",
                "inputs_required": ["10Y国债收益率", "1年期国债收益率"],
                "formula_or_logic": "Signal = (YTM_10Y < MA5(YTM_10Y)) & (DR007 < OMO_7D)",
                "missing_params": ["止损阈值"],
                "expected_direction": "momentum",
                "quote": "当10Y国债收益率下穿5日均线MA5且DR007低于政策利率时，做多国债期货具有显著胜率。",
                "confidence": 0.91,
            },
            {
                "asset_type": "hypothesis",
                "granularity": "micro_heuristic",
                "domain": "technical_analysis",
                "horizon_and_freq": "daily",
                "title": "编造的幻觉因子",
                "summary": "测试拦截幻觉引用",
                "core_hypothesis": "这是一句原文根本不存在的幻觉假设",
                "inputs_required": ["10Y国债收益率"],
                "formula_or_logic": "X = Y",
                "quote": "这段原文在文档中完全不存在将被忠实性校验拦截",
                "confidence": 0.85,
            },
        ]
    }
    cache_db = tmp_path / "llm_cache.sqlite"
    stub_llm = _StubLLMClient(cache_db, stub_payload)
    llm_ext = ResearchAssetExtractor(spec, catalog=lookup, llm_client=stub_llm)

    assets_run1 = llm_ext.extract_chunks([chunk], mode="llm")
    assets_run2 = llm_ext.extract_chunks([chunk], mode="llm")
    assert stub_llm.network_calls == 1  # Second run hit SQLite cache!
    assert stub_llm.usage.cache_hits == 1

    main_items = [a for a in assets_run1 if a.audit_status == "main"]
    pending_items = [a for a in assets_run1 if a.audit_status == "pending_human"]
    assert len(main_items) == 1
    assert main_items[0].faithfulness_status == "code_verified"
    assert main_items[0].data_readiness_score == 1.0
    assert main_items[0].verification_status == "ready_for_test"
    assert len(pending_items) == 1
    assert pending_items[0].faithfulness_status == "pending_human"
    assert pending_items[0].reject_reason == "quote_not_substring"

    # 3. Conservative dedup keeps distinct tenor pairs separate
    a_30_10 = main_items[0].model_copy(deep=True)
    a_30_10.asset_id = "ast_30_10"
    a_30_10.title = "30Y-10Y国债期限利差"
    a_10_2 = main_items[0].model_copy(deep=True)
    a_10_2.asset_id = "ast_10_2"
    a_10_2.title = "10Y-2Y国债期限利差"
    deduped = deduplicate_assets([a_30_10, a_10_2])
    assert len(deduped) == 2
