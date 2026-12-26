"""Multi-format exporters: Hypothesis Pack, Excel Review Workbook, Bond-Strategy CSV, and Markdown Cards."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any

import pandas as pd

from research_hub.curated.schemas import ResearchAsset

_AVAIL_BADGE = {
    "available_in_hub": "✅ 本地已有",
    "partial": "🟡 部分就绪",
    "need_external": "🔴 需外部准备",
}


def render_asset_card_md(asset: ResearchAsset) -> str:
    """Render a single ResearchAsset highlighting the 5 core research transfer pillars."""
    agnostic_label = "🌐 资产无关（通用方法论）" if asset.is_asset_agnostic else "🎯 特定资产适用"
    cat_badge = "方法论 / METHODOLOGY" if asset.asset_category == "methodology" else "具体因子 / FACTOR"
    subtype_val = asset.methodology_subtype if asset.asset_category == "methodology" else asset.factor_subtype
    lines = [
        f"# [{cat_badge}] {asset.title}",
        *(["", f"> {asset.subtitle}"] if asset.subtitle else []),
        "",
        f"- **Asset ID**: `{asset.asset_id}` | **大类**: `{asset.asset_category}`"
        + (f" (`{subtype_val}`)" if subtype_val else "")
        + f" | **来源研报数**: `{asset.source_report_count}`"
        + (f" (归并自 `{', '.join(asset.merged_from_ids)}`)" if asset.merged_from_ids else ""),
        f"- **Asset Type**: `{asset.asset_type}` | **Domain**: `{asset.domain}` | **Granularity**: `{asset.granularity}` | **Freq/Horizon**: `{asset.horizon_and_freq}`",
        f"- **Expected Direction**: `{asset.expected_direction}` | **Verification**: `{asset.verification_status}` | **Data Readiness**: `{asset.data_readiness_score:.0%}`",
        f"- **Audit / Faithfulness**: `{asset.audit_status}` / `{asset.faithfulness_status}` (confidence={asset.confidence:.2f}, extractor=`{asset.extractor_meta.extractor_type}:{asset.extractor_meta.model or 'rule'}`)",
        f"- **Publish Datetime (PIT)**: `{asset.publish_datetime or 'N/A'}`",
        "",
        "## ① 是什么现象或因子 (Phenomenon / Method Overview)",
        asset.method_overview or asset.phenomenon_or_factor or asset.summary or "(未填写)",
        "",
    ]
    if asset.formula_latex:
        lines.extend(["### 数学公式 (LaTeX)", "$$", asset.formula_latex, "$$", ""])
    if asset.indicator_explanations:
        lines.extend(
            [
                "### 核心指标与符号释义",
                "| 符号 | 名称 | 口径/公式说明 | 单位/频率 |",
                "|---|---|---|---|",
                *[
                    f"| `{ie.symbol or '-'}` | {ie.name} | {ie.formula_or_desc} | {ie.unit_or_freq or '-'} |"
                    for ie in asset.indicator_explanations
                ],
                "",
            ]
        )
    if asset.construction_steps:
        lines.extend(["### 构造与实现步骤", *[f"- {st}" for st in asset.construction_steps], ""])

    lines.extend(
        [
            "## ② 可验证假设与验证方法 (Hypothesis & Validation)",
            f"- **核心假设**：{asset.core_hypothesis or asset.summary or '(未填写)'}",
            *([f"- **经济学/微结构机制**：{asset.hypothesis_rationale}"] if asset.hypothesis_rationale else []),
            f"- **验证方法**：{asset.validation_method or '(未填写)'}",
            "",
        ]
    )
    if asset.empirical_summary or asset.empirical_metrics or asset.empirical_figures:
        lines.append("## 原文实证分析与回测表现 (Empirical Evidence)")
        if asset.empirical_sample_period or asset.empirical_universe:
            lines.append(
                f"- **样本区间**：{asset.empirical_sample_period or '未披露'} | **测试标的**：{asset.empirical_universe or '未披露'}"
            )
        if asset.empirical_summary:
            lines.extend(["", asset.empirical_summary, ""])
        if asset.empirical_metrics:
            lines.extend(
                [
                    "| 实证指标 | 数值 | 组别/基准 | 备注 |",
                    "|---|---|---|---|",
                    *[
                        f"| {m.metric_name} | **{m.value}** | {m.benchmark_or_group or '-'} | {m.note or '-'} |"
                        for m in asset.empirical_metrics
                    ],
                    "",
                ]
            )
        if asset.empirical_figures:
            lines.append("### 原研报实证图表")
            for fig in asset.empirical_figures:
                lines.append(
                    f"- `{fig.rel_path}` — {fig.caption} (PDF p.{fig.pdf_page} / 报告 p.{fig.report_page}, {fig.width}×{fig.height})"
                )
            lines.append("")

    if asset.applicable_markets_and_regimes:
        lines.extend(["- **适用市场结构与原文局限**：" + asset.applicable_markets_and_regimes, ""])
    if asset.formula_or_logic and not asset.formula_latex:
        lines.extend(["### 公式 / 逻辑规则 (Formula / Logic)", "```text", asset.formula_or_logic, "```", ""])
    if asset.missing_params:
        lines.extend(["- **待补充回测参数**：" + "；".join(asset.missing_params), ""])

    if asset.applicable_regime or asset.failure_conditions:
        lines.extend(
            [
                f"- **适用环境**：{asset.applicable_regime or '未提及'}",
                f"- **失效边界**：{asset.failure_conditions or '未提及'}",
                "",
            ]
        )

    lines.extend(
        [
            "## ③ 原研报出处与原文核验 (Provenance & Verified Quotes)",
        ]
    )
    for i, ev in enumerate(asset.evidence_quotes, start=1):
        loc = f"PDF p.{ev.pdf_page}" + (f" / 报告 p.{ev.report_page}" if ev.report_page else "")
        lines.extend(
            [
                f"- **出处 {i}**：`{ev.title or ev.doc_id}` · 信源=`{ev.source_id or '-'}` · 日期=`{ev.publish_datetime or '-'}` · {loc} · `doc_id={ev.doc_id}` · `raw_id={ev.raw_id}` · offset `{ev.char_start}:{ev.char_end}`",
                f"  > {ev.quote}",
                "",
            ]
        )

    lines.extend(
        [
            "## ④ 适用资产与跨品种通用性 (Asset Applicability)",
            f"- **通用性判定**：{agnostic_label}",
            f"- **原研报目标资产**：{', '.join(asset.target_assets) or '未指定'}",
            f"- **适用边界说明**：{asset.asset_applicability_note or '未填写'}",
            "",
            "## ⑤ 复现所需数据清单 (Reproduction Data Spec)",
        ]
    )
    if asset.reproduction_data_spec:
        lines.extend(
            [
                "| 数据名称 | 类别 | 频率 | 必备字段 | 最短历史 | 本枢纽可用性 | 说明 |",
                "|---|---|---|---|---|---|---|",
            ]
        )
        for req in asset.reproduction_data_spec:
            badge = _AVAIL_BADGE.get(req.local_availability, req.local_availability)
            lines.append(
                f"| {req.data_name} | `{req.category}` | `{req.frequency}` | "
                f"{', '.join(req.required_fields)} | {req.min_history or '-'} | {badge} | {req.notes or '-'} |"
            )
    else:
        lines.append("- (无显式复现数据清单)")
    lines.append("")

    if asset.inputs_required:
        lines.extend(
            [
                "### 规范化输入变量与指标库映射 (Normalized Inputs)",
                "| 原始表述 | 规范指标名 | 指标代码 | 频率 | 字典命中 |",
                "|---|---|---|---|---|",
            ]
        )
        for inp in asset.inputs_required:
            lines.append(
                f"| {inp.raw_name} | {inp.canonical_name} | `{inp.indicator_code or '-'}` | "
                f"{inp.frequency or '-'} | {'✅' if inp.matched_in_catalog else '❌'} |"
            )
        lines.append("")

    if asset.backtest_refs:
        lines.append("## 下游验证记录 (Verification & Backtest Refs)")
        for ref in asset.backtest_refs:
            lines.append(
                f"- **{ref.project}** (`{ref.run_id}`, {ref.recorded_at}) → `{ref.status}` | "
                f"metrics=`{json.dumps(ref.metrics, ensure_ascii=False)}` | ref=`{ref.report_ref}`"
            )
        lines.append("")

    return "\n".join(lines)


def export_hypothesis_pack(
    assets: list[ResearchAsset],
    out_dir: Path | str,
    *,
    pit_panel: pd.DataFrame | None = None,
    manifest_df: pd.DataFrame | None = None,
) -> dict[str, Path]:
    """Export a self-contained verifiable hypothesis experiment pack for external backtest projects."""
    target = Path(out_dir)
    target.mkdir(parents=True, exist_ok=True)
    artifacts: dict[str, Path] = {}

    hyp_json = target / "hypothesis.json"
    repro_summary = [
        {
            "asset_id": a.asset_id,
            "asset_category": a.asset_category,
            "factor_subtype": a.factor_subtype,
            "methodology_subtype": a.methodology_subtype,
            "title": a.title,
            "subtitle": a.subtitle,
            "phenomenon_or_factor": a.phenomenon_or_factor,
            "core_hypothesis": a.core_hypothesis,
            "hypothesis_rationale": a.hypothesis_rationale,
            "method_overview": a.method_overview,
            "formula_latex": a.formula_latex,
            "indicator_explanations": [ie.model_dump() for ie in a.indicator_explanations],
            "construction_steps": a.construction_steps,
            "validation_method": a.validation_method,
            "empirical_summary": a.empirical_summary,
            "empirical_sample_period": a.empirical_sample_period,
            "empirical_universe": a.empirical_universe,
            "empirical_metrics": [m.model_dump() for m in a.empirical_metrics],
            "empirical_figures": [f.model_dump() for f in a.empirical_figures],
            "applicable_markets_and_regimes": a.applicable_markets_and_regimes,
            "is_asset_agnostic": a.is_asset_agnostic,
            "target_assets": a.target_assets,
            "asset_applicability_note": a.asset_applicability_note,
            "reproduction_data_spec": [r.model_dump() for r in a.reproduction_data_spec],
            "merged_from_ids": a.merged_from_ids,
            "source_report_count": a.source_report_count,
        }
        for a in assets
    ]
    payload = {
        "asset_count": len(assets),
        "required_series_ids": sorted(
            {inp.indicator_code for a in assets for inp in a.inputs_required if inp.indicator_code}
        ),
        "transfer_summary": repro_summary,
        "assets": [a.model_dump() for a in assets],
    }
    hyp_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    artifacts["hypothesis_json"] = hyp_json

    card_md = target / "evidence_card.md"
    cards_text = "\n\n---\n\n".join(render_asset_card_md(a) for a in assets)
    card_md.write_text(cards_text, encoding="utf-8")
    artifacts["evidence_card_md"] = card_md

    if pit_panel is not None and not pit_panel.empty:
        pq_path = target / "required_features_pit.parquet"
        pit_panel.reset_index().to_parquet(pq_path, index=False)
        artifacts["required_features_pit"] = pq_path

    if manifest_df is not None:
        man_path = target / "feature_manifest.csv"
        manifest_df.to_csv(man_path, index=False, encoding="utf-8-sig")
        artifacts["feature_manifest_csv"] = man_path

    return artifacts


def export_excel_review(
    assets: list[ResearchAsset],
    out_xlsx: Path | str,
    *,
    catalog_df: pd.DataFrame | None = None,
) -> Path:
    """Export multi-sheet human review Excel workbook with all 5 structured transfer columns."""
    import openpyxl
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    out_path = Path(out_xlsx)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    wb = openpyxl.Workbook()
    header_font = Font(color="FFFFFF", bold=True)

    def _style_sheet(ws: Any, color: str, widths: list[int]) -> None:
        fill = PatternFill("solid", fgColor=color)
        for cell in ws[1]:
            cell.fill = fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = ws.dimensions
        for idx, w in enumerate(widths, start=1):
            ws.column_dimensions[get_column_letter(idx)].width = w
        for row in ws.iter_rows(min_row=2):
            for cell in row:
                cell.alignment = Alignment(vertical="top", wrap_text=True)

    main_assets = [a for a in assets if a.audit_status == "main"]
    audit_assets = [a for a in assets if a.audit_status != "main"]

    ws0 = wb.active
    ws0.title = "总览"
    ws0.append(["统计项", "数值"])
    type_cnt = Counter(a.asset_type for a in main_assets)
    ver_cnt = Counter(a.verification_status for a in main_assets)
    agnostic_cnt = sum(1 for a in main_assets if a.is_asset_agnostic)
    summary_rows = [
        ("研究资产总数（含审计队列）", len(assets)),
        ("主表通过忠实性核验数 (main)", len(main_assets)),
        ("主表具体因子数 (factor)", sum(1 for a in main_assets if a.asset_category == "factor")),
        ("主表方法论数 (methodology)", sum(1 for a in main_assets if a.asset_category == "methodology")),
        ("待复核/剔除数 (review/pending)", len(audit_assets)),
        ("资产无关通用方法论数 (is_asset_agnostic=True)", agnostic_cnt),
        ("可直接开测资产数 (ready_for_test)", ver_cnt.get("ready_for_test", 0)),
        ("已验证通过数 (verified)", ver_cnt.get("verified", 0)),
        ("按资产类型分布", json.dumps(dict(type_cnt), ensure_ascii=False)),
    ]
    for k, v in summary_rows:
        ws0.append([k, v])
    _style_sheet(ws0, "305496", [40, 70])

    ws1 = wb.create_sheet("研究资产主表")
    cols = [
        "asset_id",
        "asset_category",
        "subtype",
        "asset_type",
        "domain",
        "horizon_and_freq",
        "title",
        "①现象或因子",
        "②核心假设",
        "②验证方法",
        "④是否资产无关",
        "④目标资产",
        "④适用性说明",
        "⑤复现所需数据清单",
        "公式或规则",
        "verification_status",
        "data_readiness_score",
        "③原研报出处",
        "③原文核验Quote",
    ]
    ws1.append(cols)
    for a in main_assets:
        ev0 = a.evidence_quotes[0] if a.evidence_quotes else None
        loc = f"{ev0.title} ({ev0.publish_datetime} · PDF p.{ev0.pdf_page}/报告 p.{ev0.report_page})" if ev0 else ""
        repro_str = "\n".join(
            f"[{r.local_availability}] {r.data_name}({r.category}/{r.frequency}): {','.join(r.required_fields)}"
            for r in a.reproduction_data_spec
        )
        ws1.append(
            [
                a.asset_id,
                a.asset_category,
                a.methodology_subtype if a.asset_category == "methodology" else a.factor_subtype,
                a.asset_type,
                a.domain,
                a.horizon_and_freq,
                a.title,
                a.phenomenon_or_factor,
                a.core_hypothesis,
                a.validation_method,
                "通用(资产无关)" if a.is_asset_agnostic else "特定资产",
                ", ".join(a.target_assets),
                a.asset_applicability_note,
                repro_str,
                a.formula_or_logic,
                a.verification_status,
                a.data_readiness_score,
                loc,
                ev0.quote if ev0 else "",
            ]
        )
    _style_sheet(ws1, "1F4E78", [15, 14, 18, 13, 15, 10, 24, 30, 40, 38, 14, 18, 32, 42, 36, 14, 10, 34, 46])

    ws2 = wb.create_sheet("审计复核队列")
    ws2.append(["asset_id", "audit_status", "faithfulness_status", "reject_reason", "title", "quote"])
    for a in audit_assets:
        q = a.evidence_quotes[0].quote if a.evidence_quotes else ""
        ws2.append([a.asset_id, a.audit_status, a.faithfulness_status, a.reject_reason, a.title, q])
    _style_sheet(ws2, "7E5109", [16, 16, 16, 26, 28, 60])

    if catalog_df is not None and not catalog_df.empty:
        ws3 = wb.create_sheet("指标字典")
        cat_cols = [
            c
            for c in ("series_id", "canonical_name", "frequency", "economic_group", "availability_lag_bdays", "unit", "description")
            if c in catalog_df.columns
        ]
        ws3.append(cat_cols)
        for row in catalog_df[cat_cols].head(2000).itertuples(index=False):
            ws3.append(["" if pd.isna(v) else str(v) for v in row])
        _style_sheet(ws3, "5B2C6F", [18, 34, 12, 20, 14, 12, 48][: len(cat_cols)])

    wb.save(out_path)
    return out_path


def export_bond_strategy_csv(
    panel_df: pd.DataFrame,
    manifest_df: pd.DataFrame,
    out_dir: Path | str,
) -> dict[str, Path]:
    """Export PIT-aligned wide CSV + complete feature_manifest.csv compatible with `bond-strategy`."""
    target = Path(out_dir)
    target.mkdir(parents=True, exist_ok=True)
    daily_csv = target / "daily_output.csv"
    manifest_csv = target / "feature_manifest.csv"

    out_panel = panel_df.copy()
    if out_panel.index.name != "date":
        out_panel.index.name = "date"
    out_panel.index = pd.to_datetime(out_panel.index).strftime("%Y-%m-%d")
    out_panel.reset_index().to_csv(daily_csv, index=False)

    manifest_df.to_csv(manifest_csv, index=False, encoding="utf-8-sig")
    return {"daily_output_csv": daily_csv, "feature_manifest_csv": manifest_csv}
