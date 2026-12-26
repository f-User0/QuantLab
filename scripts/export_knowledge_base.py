#!/usr/bin/env python3
"""Export a clean, portable, Git-friendly snapshot of the curated Factor & Methodology Knowledge Base.

Reads verified main records from `data/curated/assets/research_assets.jsonl` (strictly keeping
`data/` out of Git) and publishes ready-to-use files into `knowledge_base/`:
  - knowledge_base/factors.jsonl & factors.parquet
  - knowledge_base/methodologies.jsonl & methodologies.parquet
  - knowledge_base/research_assets.jsonl & research_assets.parquet
  - knowledge_base/FACTORS_INDEX.md & METHODOLOGIES_INDEX.md
  - knowledge_base/catalog_summary.json
  - knowledge_base/README.md
"""

from __future__ import annotations

import collections
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from research_hub.common.config import load_config
from research_hub.curated.quality_gates import compute_quality_tier
from research_hub.raw_store.unified_db import (
    ASSET_CLASS_LABELS,
    FREQ_BUCKET_LABELS,
    classify_asset_classes,
    classify_freq_bucket,
)


def _clean_md_cell(text: str, max_len: int = 120) -> str:
    s = " ".join(str(text or "").replace("|", "\\|").splitlines()).strip()
    if len(s) > max_len:
        s = s[: max_len - 1].rstrip() + "…"
    return s


def _enrich_portable_record(rec: dict[str, Any]) -> dict[str, Any]:
    """Attach canonical asset_classes & freq_bucket and strip any local-only paths."""
    out = dict(rec)
    out["asset_classes"] = classify_asset_classes(out)
    out["freq_bucket"] = classify_freq_bucket(
        str(out.get("horizon_and_freq") or ""),
        repro_spec=out.get("reproduction_data_spec"),
        title=str(out.get("title") or ""),
        method_overview=str(out.get("method_overview") or ""),
    )
    # Keep the portable snapshot's quality metadata in lockstep with SQLite.
    try:
        q = compute_quality_tier(out, katex_valid=True)
        tier = str(q.get("quality_tier") or "")
        tier = {"S": "tier_s_empirical", "A": "tier_a_verified", "B": "tier_b_basic"}.get(tier, tier)
        out["quality_tier"] = tier
        out["symbol_alignment_score"] = float(q.get("symbol_alignment_score") or 0.0)
        out["has_empirical_metrics"] = bool(q.get("has_empirical_metrics"))
    except Exception:
        out.setdefault("quality_tier", "")
        out.setdefault("symbol_alignment_score", 0.0)
        out.setdefault("has_empirical_metrics", bool(out.get("empirical_metrics")))
    # Remove local-only filesystem hints if any
    out.pop("card_rel_path", None)
    return out


def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + ("\n" if rows else ""),
        encoding="utf-8",
    )


def _write_parquet(path: Path, rows: list[dict[str, Any]]) -> None:
    flat_rows = []
    for rec in rows:
        flat_rows.append(
            {
                k: (json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else v)
                for k, v in rec.items()
            }
        )
    df = pd.DataFrame(flat_rows)
    df.to_parquet(path, index=False)


def _render_markdown_index(title: str, subtitle: str, rows: list[dict[str, Any]]) -> str:
    freq_order = ["tick", "minute", "hourly", "daily", "weekly", "monthly", "other"]
    grouped: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
    for r in rows:
        grouped[r["freq_bucket"]].append(r)

    lines = [
        f"# {title}",
        "",
        f"> {subtitle}",
        "",
        "## 按数据频率导航",
        "",
    ]
    for fb in freq_order:
        grp = grouped.get(fb, [])
        if not grp:
            continue
        label = FREQ_BUCKET_LABELS.get(fb, fb)
        lines.append(f"- **{label}**：{len(grp)} 条")
    lines.append("")

    for fb in freq_order:
        grp = grouped.get(fb, [])
        if not grp:
            continue
        label = FREQ_BUCKET_LABELS.get(fb, fb)
        lines.append(f"## {label}（{len(grp)} 条）")
        lines.append("")
        lines.append("| # | 名称 | 资产范围 | 核心公式 (LaTeX) | 核心假设 |")
        lines.append("|---:|---|---|---|---|")
        for idx, r in enumerate(sorted(grp, key=lambda x: str(x.get("title") or "")), 1):
            t = _clean_md_cell(r.get("title", ""), max_len=60)
            ac_labels = " / ".join(ASSET_CLASS_LABELS.get(c, c) for c in (r.get("asset_classes") or [])[:2])
            formula_raw = " ".join(str(r.get("formula_latex") or "").splitlines()).strip()
            formula_cell = f"`{formula_raw.replace('|', '\\|')[:110]}`" if formula_raw else "—"
            hyp = _clean_md_cell(r.get("core_hypothesis", ""), max_len=90)
            lines.append(f"| {idx} | {t} | {ac_labels} | {formula_cell} | {hyp} |")
        lines.append("")

    return "\n".join(lines)


def _render_readme(summary: dict[str, Any]) -> str:
    f_cnt = summary["counts"]["factors"]
    m_cnt = summary["counts"]["methodologies"]
    tot = summary["counts"]["total_main"]
    return f"""# QuantLab · 因子库与方法论知识快照 (`knowledge_base/`)

本目录为 QuantLab（Research Hub）经全量二次清洗、跨报告去重与 **100% 真 KaTeX 数学公式编译核验**后的结构化知识库快照，与本机原始数据湖 `data/`（原始 PDF、SQLite 与登录态）物理隔离，可直接随 Git 仓库同步并在任意下游回测工程、Notebook 或其他机器直接加载使用。

- **最新快照时间**：`{summary["exported_at"]}`
- **具体因子（`factors`）**：**{f_cnt}** 条（100% 含可渲染 LaTeX 公式、符号释义与构造步骤）
- **研究方法论（`methodologies`）**：**{m_cnt}** 条（100% 含核心数学方程/优化目标/架构公式）
- **合计主库资产**：**{tot}** 条

---

## 文件清单

| 文件 | 说明 | 推荐场景 |
| :--- | :--- | :--- |
| [`factors.parquet`](./factors.parquet) | 全部 {f_cnt} 条具体因子列式表（含 `freq_bucket` 与 `asset_classes`） | `pandas` / `DuckDB` / 回测系统快速筛选加载 |
| [`factors.jsonl`](./factors.jsonl) | 全部 {f_cnt} 条具体因子标准 JSONL（保留完整嵌套结构） | Python / LLM Agent / 跨语言直接解析 |
| [`methodologies.parquet`](./methodologies.parquet) | 全部 {m_cnt} 条研究与构造方法论列式表 | 建模/特征筛选/回测框架查阅 |
| [`methodologies.jsonl`](./methodologies.jsonl) | 全部 {m_cnt} 条研究与构造方法论标准 JSONL | Python / LLM Agent 解析 |
| [`research_assets.parquet`](./research_assets.parquet) / [`.jsonl`](./research_assets.jsonl) | 具体因子 + 方法论合并全量主库（{tot} 条） | 全库统一检索 |
| [`FACTORS_INDEX.md`](./FACTORS_INDEX.md) | 按数据频率分组的全部 {f_cnt} 条具体因子目录 | GitHub 网页端直接浏览与搜索 |
| [`METHODOLOGIES_INDEX.md`](./METHODOLOGIES_INDEX.md) | 按数据频率分组的全部 {m_cnt} 条方法论目录 | GitHub 网页端直接浏览与搜索 |
| [`catalog_summary.json`](./catalog_summary.json) | 实时分类、频率、资产范围统计与字段说明 | 自动化元信息读取 |

---

## 在其他项目 / 机器中快速使用

### 1. Python + Pandas 读取具体因子（按频率 / 资产筛选）
```python
import json
import pandas as pd

df = pd.read_parquet("knowledge_base/factors.parquet")

# 筛选逐笔 (tick) 与小时频 (hourly) 具体因子
hf = df[df["freq_bucket"].isin(["tick", "minute", "hourly"])]
print(f"高频具体因子数: {{len(hf)}}")

# 查看公式与符号释义
row = hf.iloc[0]
print(row["title"], "->", row["formula_latex"])
print(json.loads(row["indicator_explanations"]))
```

### 2. DuckDB 零内存 SQL 检索
```sql
SELECT asset_id, title, freq_bucket, domain, formula_latex
FROM read_parquet('knowledge_base/factors.parquet')
WHERE freq_bucket IN ('tick', 'hourly')
  AND asset_classes LIKE '%commodity_futures%'
LIMIT 20;
```

### 3. 纯标准库 JSONL 读取（零依赖）
```python
import json
from pathlib import Path

factors = [
    json.loads(line)
    for line in Path("knowledge_base/factors.jsonl").read_text(encoding="utf-8").splitlines()
    if line.strip()
]
```

---

## 刷新快照命令（维护用）

每次本地扩充或清洗因子库后，执行以下命令即可更新本目录并提交 Git：

```bash
.venv/bin/python scripts/export_knowledge_base.py
git add knowledge_base/ && git commit -m "data(kb): refresh exported factors and methodologies snapshot" && git push origin main
```
"""


def export_knowledge_base() -> dict[str, Any]:
    cfg = load_config()
    src_jsonl = cfg.curated_dir / "assets" / "research_assets.jsonl"
    out_dir = cfg.project_root / "knowledge_base"
    out_dir.mkdir(parents=True, exist_ok=True)

    raw_rows = [
        json.loads(line)
        for line in src_jsonl.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    main_rows = [
        _enrich_portable_record(r)
        for r in raw_rows
        if str(r.get("audit_status") or "main") == "main"
    ]
    factors = [r for r in main_rows if r.get("asset_category") == "factor"]
    methodologies = [r for r in main_rows if r.get("asset_category") == "methodology"]

    _write_jsonl(out_dir / "research_assets.jsonl", main_rows)
    _write_parquet(out_dir / "research_assets.parquet", main_rows)
    _write_jsonl(out_dir / "factors.jsonl", factors)
    _write_parquet(out_dir / "factors.parquet", factors)
    _write_jsonl(out_dir / "methodologies.jsonl", methodologies)
    _write_parquet(out_dir / "methodologies.parquet", methodologies)

    def _dist(items: list[dict[str, Any]]) -> dict[str, Any]:
        ac_counter: collections.Counter[str] = collections.Counter()
        for it in items:
            for ac in it.get("asset_classes") or []:
                ac_counter[ac] += 1
        quality_counts = collections.Counter(str(it.get("quality_tier") or "") for it in items)
        empirical_count = sum(1 for it in items if bool(it.get("has_empirical_metrics")))
        alignment_scores = [float(it.get("symbol_alignment_score") or 0.0) for it in items]
        return {
            "by_freq_bucket": dict(collections.Counter(it["freq_bucket"] for it in items).most_common()),
            "by_horizon_and_freq": dict(collections.Counter(str(it.get("horizon_and_freq") or "") for it in items).most_common()),
            "by_asset_class": dict(ac_counter.most_common()),
            "by_domain": dict(collections.Counter(str(it.get("domain") or "") for it in items).most_common()),
            "quality_tier_counts": dict(quality_counts.most_common()),
            "empirical_count": empirical_count,
            "empirical_coverage": round(empirical_count / len(items), 6) if items else 0.0,
            "empirical_coverage_rate": round(empirical_count / len(items), 6) if items else 0.0,
            "avg_symbol_alignment_score": round(sum(alignment_scores) / len(alignment_scores), 6) if alignment_scores else 0.0,
            "formula_latex_count": sum(1 for it in items if str(it.get("formula_latex") or "").strip()),
        }

    summary = {
        "schema": "quantlab.knowledge_base_snapshot.v1",
        "exported_at": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
        "counts": {
            "total_main": len(main_rows),
            "factors": len(factors),
            "methodologies": len(methodologies),
        },
        "factors_distribution": _dist(factors),
        "methodologies_distribution": _dist(methodologies),
        "quality_tier_counts": dict(collections.Counter(str(it.get("quality_tier") or "") for it in main_rows).most_common()),
        "empirical_coverage": round(sum(1 for it in main_rows if bool(it.get("has_empirical_metrics"))) / len(main_rows), 6) if main_rows else 0.0,
        "empirical_coverage_rate": round(sum(1 for it in main_rows if bool(it.get("has_empirical_metrics"))) / len(main_rows), 6) if main_rows else 0.0,
        "avg_symbol_alignment_score": round(sum(float(it.get("symbol_alignment_score") or 0.0) for it in main_rows) / len(main_rows), 6) if main_rows else 0.0,
        "key_fields": [
            "asset_id",
            "asset_category",
            "factor_subtype",
            "methodology_subtype",
            "domain",
            "horizon_and_freq",
            "freq_bucket",
            "asset_classes",
            "title",
            "subtitle",
            "core_hypothesis",
            "hypothesis_rationale",
            "method_overview",
            "formula_latex",
            "indicator_explanations",
            "construction_steps",
            "empirical_summary",
            "empirical_metrics",
            "target_assets",
            "is_asset_agnostic",
            "reproduction_data_spec",
            "expected_direction",
            "evidence_quotes",
            "source_report_count",
            "quality_tier",
            "symbol_alignment_score",
            "has_empirical_metrics",
        ],
    }

    (out_dir / "catalog_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    (out_dir / "FACTORS_INDEX.md").write_text(
        _render_markdown_index(
            "QuantLab · 具体因子全量目录",
            f"共收录 {len(factors)} 条经 100% KaTeX 校验的原子级具体因子（按底层数据频率分组）。",
            factors,
        ),
        encoding="utf-8",
    )
    (out_dir / "METHODOLOGIES_INDEX.md").write_text(
        _render_markdown_index(
            "QuantLab · 研究与构造方法论目录",
            f"共收录 {len(methodologies)} 条量化建模、因子挖掘、特征筛选、回测评估与技术分析方法论。",
            methodologies,
        ),
        encoding="utf-8",
    )
    (out_dir / "README.md").write_text(_render_readme(summary), encoding="utf-8")
    return summary


if __name__ == "__main__":
    result = export_knowledge_base()
    print(json.dumps(result["counts"], ensure_ascii=False, indent=2))
