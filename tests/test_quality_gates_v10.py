"""v10 quality gates, shard merge, and temporary unified-database contracts.

These tests intentionally use small synthetic assets.  No model, network, login
state, or checked-in catalog is needed to exercise the deterministic boundary.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest

from research_hub.curated.extractors.shard_merger import (
    merge_asset_shards,
    validate_and_normalize_shard_asset,
)
from research_hub.curated.quality_gates import (
    check_chinese_prose_gate,
    check_symbol_alignment_gate,
    compute_quality_tier,
    compute_symbol_alignment,
    detect_templated_overview_prefixes,
    has_empirical_metrics,
)
from research_hub.raw_store.store import RawStore
from research_hub.raw_store.unified_db import UnifiedResearchDB


def _indicators() -> list[dict[str, str]]:
    return [
        {"symbol": r"\alpha", "name": "成交量冲击系数", "formula_or_desc": "单位时间成交量冲击"},
        {"symbol": r"\beta", "name": "盘口深度系数", "formula_or_desc": "买卖盘深度变化"},
        {"symbol": "r_t", "name": "收益率", "formula_or_desc": "时点收益率"},
        {"symbol": "v_t", "name": "成交量", "formula_or_desc": "时点成交量"},
    ]


def _asset(
    asset_id: str = "v10_a1",
    *,
    title: str = "尾盘量价冲击因子",
    formula: str = r"x_t = \alpha r_t + \beta v_t",
    indicators: list[dict[str, str]] | None = None,
    metrics: list[dict[str, str]] | None = None,
    quotes: list[dict[str, str]] | None = None,
    audit_status: str = "main",
) -> dict:
    return {
        "asset_id": asset_id,
        "asset_category": "factor",
        "asset_type": "factor",
        "factor_subtype": "high_freq_volume_price",
        "domain": "rates_bond",
        "horizon_and_freq": "5m",
        "title": title,
        "subtitle": "刻画尾盘成交量与价格冲击",
        "summary": "尾盘成交量冲击反映交易盘与配置盘的短期分歧。",
        "phenomenon_or_factor": "尾盘量价冲击",
        "core_hypothesis": "量价冲击扩大后，下一交易时点存在可检验的短期反应。",
        "hypothesis_rationale": "成交量和收益率的同步变化反映边际交易压力。",
        "method_overview": "先计算时点收益率和成交量，再构造量价冲击并按交易时点标准化，最后在横截面上检验下一时点的收益反应。",
        "formula_latex": formula,
        "formula_or_logic": formula,
        "indicator_explanations": indicators if indicators is not None else _indicators(),
        "construction_steps": ["计算时点收益率与成交量", "构造量价冲击并进行横截面标准化"],
        "empirical_metrics": metrics if metrics is not None else [{"metric_name": "样本外 IC", "value": "0.09"}],
        "empirical_summary": "样本外检验显示该指标具有稳定的短期预测能力。",
        "target_assets": ["10Y_CGB", "T_FUTURES"],
        "inputs_required": [],
        "reproduction_data_spec": [{"data_name": "5分钟行情", "frequency": "5m", "required_fields": ["close", "volume"]}],
        "evidence_quotes": quotes if quotes is not None else [{"doc_id": "doc_v10", "raw_id": "raw_v10", "quote": "报告显示尾盘量价冲击在样本外具有稳定的预测能力。"}],
        "is_asset_agnostic": False,
        "verification_status": "ready_for_test",
        "data_readiness_score": 0.92,
        "audit_status": audit_status,
    }


def test_symbol_alignment_x_t_triad_and_authentic_greek_symbols() -> None:
    score, unmatched, placeholder = compute_symbol_alignment(
        r"x_t = \alpha r_t + \beta v_t", _indicators()
    )
    assert placeholder is False
    assert score == pytest.approx(1.0)
    assert unmatched == []
    passed, reason, gate_score = check_symbol_alignment_gate(
        r"x_t = \alpha r_t + \beta v_t", _indicators()
    )
    assert passed is True
    assert reason == ""
    assert gate_score == pytest.approx(score)

    # Unicode Greek variables are normalized to the same canonical aliases as
    # their authentic LaTeX forms.
    greek_score, greek_unmatched, greek_placeholder = compute_symbol_alignment(
        "z_t = α·r_t + β·v_t",
        [{"symbol": "α", "name": "冲击系数"}, {"symbol": "β", "name": "深度系数"}, {"symbol": "r_t", "name": "收益率"}, {"symbol": "v_t", "name": "成交量"}],
    )
    assert greek_placeholder is False
    assert greek_score == pytest.approx(1.0)
    assert greek_unmatched == []


def test_symbol_alignment_fails_closed_for_low_alignment_and_placeholder() -> None:
    score, unmatched, placeholder = compute_symbol_alignment(
        r"x_t = y_t", [{"symbol": "成交量", "name": "成交量"}, {"symbol": "盘口", "name": "盘口深度"}]
    )
    assert score == 0.0
    assert unmatched
    assert placeholder is False
    passed, reason, _ = check_symbol_alignment_gate(
        r"x_t = y_t", [{"symbol": "成交量", "name": "成交量"}, {"symbol": "盘口", "name": "盘口深度"}]
    )
    assert passed is False
    assert reason.startswith("symbol_alignment_below_threshold:")

    empty_passed, empty_reason, empty_score = check_symbol_alignment_gate(
        "...", [{"symbol": "x_t", "name": "结果"}]
    )
    assert empty_passed is False
    assert empty_reason == "formula_placeholder"
    assert empty_score == 0.0


def test_chinese_prose_gate_and_template_prefix_detection() -> None:
    prefixes = detect_templated_overview_prefixes("来源文本将该变量作为独立信号。先计算收益率，再做标准化。")
    assert "来源文本将该变量作为" in prefixes
    passed, reason = check_chinese_prose_gate(
        "来源文本将该变量作为独立信号。先计算收益率，再做标准化。", "中文假设摘要。"
    )
    assert passed is False
    assert reason.startswith("templated_overview_prefix:")

    english_passed, english_reason = check_chinese_prose_gate(
        "This variable measures intraday liquidity pressure.", "中文摘要"
    )
    assert english_passed is False
    assert english_reason == "english_only_method_overview"

    ok, ok_reason = check_chinese_prose_gate(
        "先计算成交量冲击，再按交易时点标准化并检验下一时点收益。", "该假设具有可复现的经济含义。"
    )
    assert ok is True
    assert ok_reason == ""


def test_quality_tiers_s_a_b_are_deterministic() -> None:
    s = compute_quality_tier(_asset(), katex_valid=True)
    assert s["quality_tier"] == "tier_s_empirical"
    assert s["symbol_alignment_score"] >= 0.70
    assert s["has_empirical_metrics"] is True

    a_payload = _asset(metrics=[], quotes=[])
    a = compute_quality_tier(a_payload, katex_valid=True)
    assert a["quality_tier"] == "tier_a_verified"
    assert a["has_empirical_metrics"] is False

    b_payload = _asset(indicators=[{"symbol": "完全不同", "name": "未定义变量", "formula_or_desc": "缺少映射"}])
    b = compute_quality_tier(b_payload, katex_valid=True)
    assert b["quality_tier"] == "tier_b_basic"
    assert b["symbol_alignment_score"] < 0.60

    assert compute_quality_tier(_asset(), katex_valid=False)["quality_tier"] == "tier_b_basic"
    assert has_empirical_metrics(_asset()) is True
    assert has_empirical_metrics([{"metric_name": "IC", "value": "..."}]) is False


def test_validate_shard_asset_applies_v10_gates_and_preserves_review() -> None:
    good, good_reason = validate_and_normalize_shard_asset(_asset(), katex_check=False)
    assert good is not None
    assert good_reason == ""
    assert good.audit_status == "main"

    bad = _asset(
        asset_id="v10_bad",
        indicators=[
            {"symbol": "未定义", "name": "无关指标", "formula_or_desc": "无关"},
            {"symbol": "另一个未定义", "name": "另一个无关指标", "formula_or_desc": "无关"},
        ],
    )
    normalized, reason = validate_and_normalize_shard_asset(bad, katex_check=False)
    assert normalized is not None
    assert normalized.audit_status == "review_queue"
    assert "symbol_alignment_below_threshold" in reason
    assert normalized.verification_status == "untested"


def test_shard_merge_blocks_formula_clones_archives_and_is_idempotent(tmp_path: Path) -> None:
    curated = tmp_path / "curated"
    shards = curated / "assets" / "shards"
    shards.mkdir(parents=True)
    records = [
        _asset("v10_c1", title="尾盘量价冲击甲因子"),
        _asset("v10_c2", title="尾盘量价冲击乙因子"),
        _asset("v10_c3", title="尾盘量价冲击丙因子"),
    ]
    (shards / "worker.jsonl").write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in records), encoding="utf-8"
    )
    result = merge_asset_shards(curated, tmp_path / "catalog.db", shards, run_katex_check=False)
    assert result["shards_processed"] == 1
    assert result["final_main_factors"] == 0
    assert result["demoted_to_review"] >= 3
    assert (shards / "merged" / "worker.jsonl").is_file()
    queued = [json.loads(line) for line in (curated / "assets" / "audit_queue.jsonl").read_text().splitlines()]
    assert len(queued) == 3
    assert all("template_cloned_formula" in row["reject_reason"] for row in queued)

    again = merge_asset_shards(curated, tmp_path / "catalog.db", shards, run_katex_check=False)
    assert again["shards_processed"] == 0
    assert again["final_main_factors"] == 0


def test_unified_db_migrates_quality_columns_and_filters_by_asset_class_and_freq(tmp_path: Path) -> None:
    store = RawStore(data_root=tmp_path / "data")
    assets_dir = store.config.curated_dir / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)
    (assets_dir / "research_assets.jsonl").write_text(
        json.dumps(_asset(), ensure_ascii=False) + "\n", encoding="utf-8"
    )

    # Simulate a pre-v10 catalog by removing the additive quality columns.  The
    # UnifiedResearchDB constructor must upgrade it in place without data loss.
    with store.catalog.connect() as conn:
        columns = {str(row["name"]) for row in conn.execute("PRAGMA table_info(research_assets)").fetchall()}
        for column in ("quality_tier", "symbol_alignment_score", "has_empirical_metrics"):
            if column in columns:
                conn.execute(f"ALTER TABLE research_assets DROP COLUMN {column}")

    db = UnifiedResearchDB(store)
    with store.catalog.connect() as conn:
        migrated = {str(row["name"]) for row in conn.execute("PRAGMA table_info(research_assets)").fetchall()}
    assert {"quality_tier", "symbol_alignment_score", "has_empirical_metrics"} <= migrated

    sync = db.sync_from_curated()
    assert sync["ok"] is True
    assert sync["assets_synced"] == 1
    item = db.get_asset("v10_a1")
    assert item is not None
    assert item["quality_tier"] == "tier_s_empirical"
    assert item["symbol_alignment_score"] >= 0.70
    assert item["has_empirical_metrics"] is True

    by_class = db.query_assets(category="factor", asset_class="rates_bond", freq="minute")
    assert by_class["total"] == 1
    assert by_class["items"][0]["asset_id"] == "v10_a1"
    assert by_class["items"][0]["freq_bucket"] == "minute"
    assert by_class["kpi"]["quality_tier_counts"]["tier_s_empirical"] == 1

    # The same row is excluded by a non-matching category and frequency.
    assert db.query_assets(category="methodology")["total"] == 0
    assert db.query_assets(freq="daily")["total"] == 0

