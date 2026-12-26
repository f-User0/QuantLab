from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from typer.testing import CliRunner

from research_hub.cli import app as root_cli_app
from research_hub.curated.extractors.shard_merger import (
    merge_asset_shards,
    rank_high_frequency_document_queue,
    validate_and_normalize_shard_asset,
)


def _asset(asset_id: str, *, title: str = "订单簿撤单率因子", formula: str = r"\frac{cancel}{orders}=x_i") -> dict:
    return {
        "asset_id": asset_id,
        "asset_category": "factor",
        "asset_type": "factor",
        "domain": "high_freq",
        "title": title,
        "formula_latex": formula,
        "method_overview": "先计算订单簿撤单率，再按交易时点聚合并进行横截面标准化，最后用于比较不同标的的流动性差异。",
        "construction_steps": ["计算撤单量与总委托量的比值", "在每个交易时点进行横截面标准化"],
        "indicator_explanations": [
            {"name": "撤单量", "formula_or_desc": "单位时间撤单的委托数量"},
            {"name": "总委托量", "formula_or_desc": "单位时间全部委托数量"},
        ],
        "evidence_quotes": [{"doc_id": "doc_hf", "raw_id": "raw_hf", "quote": "订单簿撤单率定义"}],
    }


def test_shard_validation_normalizes_reclassifies_and_preserves_review() -> None:
    item = _asset("a1", title="神经网络挖掘订单簿高频因子")
    asset, reason = validate_and_normalize_shard_asset(item, katex_check=False)
    assert asset is not None and asset.asset_category == "methodology"
    assert asset.horizon_and_freq == "tick"
    assert not reason

    bad, reason = validate_and_normalize_shard_asset(_asset("a2", formula="..."), katex_check=False)
    assert bad is not None and bad.audit_status == "review_queue"
    assert "formula_empty_or_terse" in reason
    assert bad.evidence_quotes[0].raw_id == "raw_hf"


def test_shard_validation_rejects_boilerplate_copy() -> None:
    item = _asset("boilerplate", title="撤单率与流动性因子")
    item["hypothesis_rationale"] = "来源文本将该变量作为独立信号或构造要素。"
    asset, reason = validate_and_normalize_shard_asset(item, katex_check=False)
    assert asset is not None and asset.audit_status == "review_queue"
    assert "boilerplate_copy" in reason


def test_shard_validation_rejects_english_only_title() -> None:
    item = _asset("english", title="Order Book Cancellation Rate Factor")
    asset, reason = validate_and_normalize_shard_asset(item, katex_check=False)
    assert asset is not None and asset.audit_status == "review_queue"
    assert "generic_or_invalid_title" in reason


def test_shard_validation_rejects_insufficient_steps_or_symbols() -> None:
    item = _asset("weak", title="弱内容因子")
    item["method_overview"] = "过短"
    item["construction_steps"] = ["只做一步"]
    item["indicator_explanations"] = [{"name": "单一指标", "formula_or_desc": "描述"}]
    asset, reason = validate_and_normalize_shard_asset(item, katex_check=False)
    assert asset is not None and asset.audit_status == "review_queue"
    assert "insufficient_steps_or_symbols" in reason


def test_merge_rejects_three_distinct_titles_with_cloned_formula(tmp_path: Path) -> None:
    curated = tmp_path / "curated"
    shards = curated / "assets" / "shards"
    shards.mkdir(parents=True)
    records = [
        _asset("clone1", title="撤单率克隆因子"),
        _asset("clone2", title="流动性克隆因子"),
        _asset("clone3", title="盘口克隆因子"),
    ]
    (shards / "worker.jsonl").write_text(
        "".join(json.dumps(item, ensure_ascii=False) + "\n" for item in records), encoding="utf-8"
    )
    result = merge_asset_shards(curated, tmp_path / "catalog.db", shards, run_katex_check=False)
    assert result["final_main_factors"] == 0
    queued = [json.loads(line) for line in (curated / "assets" / "audit_queue.jsonl").read_text().splitlines()]
    assert len(queued) == 3
    assert all("template_cloned_formula" in row["reject_reason"] for row in queued)


def test_merge_is_idempotent_deduplicates_archives_and_syncs_sqlite(tmp_path: Path) -> None:
    curated = tmp_path / "curated"
    shards = curated / "assets" / "shards"
    shards.mkdir(parents=True)
    (shards / "worker.jsonl").write_text(json.dumps(_asset("a1"), ensure_ascii=False) + "\n", encoding="utf-8")
    result = merge_asset_shards(curated, tmp_path / "catalog.db", shards, run_katex_check=False)
    assert result["shards_processed"] == 1
    assert (shards / "merged" / "worker.jsonl").is_file()
    assert result["final_main_factors"] == 1
    with sqlite3.connect(tmp_path / "catalog.db") as con:
        assert con.execute("select count(*) from research_assets").fetchone()[0] == 1
    again = merge_asset_shards(curated, tmp_path / "catalog.db", shards, run_katex_check=False)
    assert again["shards_processed"] == 0
    assert again["final_main_factors"] == 1


def test_hf_queue_excludes_synthesized_and_industry_noise(tmp_path: Path) -> None:
    docs = tmp_path / "curated" / "docs"
    docs.mkdir(parents=True)
    import pandas as pd

    pd.DataFrame([
        {"doc_id": "d1", "raw_id": "r1", "source_type": "report", "source_id": "s", "title": "高频订单簿微观结构因子", "body_markdown": "高频 订单簿 微观结构" * 30, "page_count": 12, "tags": []},
        {"doc_id": "d2", "raw_id": "r2", "source_type": "report", "source_id": "s", "title": "医药行业深度", "body_markdown": "行业研究", "page_count": 8, "tags": []},
    ]).to_parquet(docs / "documents.parquet", index=False)
    assert [x["doc_id"] for x in rank_high_frequency_document_queue(tmp_path / "curated")] == ["d1"]


def test_new_cli_help_surfaces() -> None:
    runner = CliRunner()
    for command, needle in ((["curated", "merge-shards", "--help"], "--shards-dir"), (["curated", "hf-queue", "--help"], "--format"), (["curated", "synthesize", "--help"], "--output-shard")):
        result = runner.invoke(root_cli_app, command)
        assert result.exit_code == 0
        assert needle in result.output
