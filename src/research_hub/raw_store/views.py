"""Static Markdown catalog view generator (Finder / Obsidian / VSCode friendly).

All links are strictly relative POSIX paths (zero absolute paths).
"""

from __future__ import annotations

import collections
import os
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import quote

from research_hub.common.utils import now_iso
from research_hub.raw_store.assets import AssetRepository
from research_hub.raw_store.naming import slugify
from research_hub.raw_store.store import RawStore

SOURCE_TYPE_LABELS = {
    "report": "券商研报 (report)",
    "policy": "政策文件 (policy)",
    "wechat": "微信公众号 (wechat)",
    "news": "财经快讯 (news)",
    "media": "音视频字幕 (media)",
    "market_data": "市场/宏观数值 (market_data)",
}


def _human_bytes(n: int) -> str:
    val = float(n)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if val < 1024 or unit == "TB":
            return f"{val:.1f} {unit}" if unit != "B" else f"{int(val)} B"
        val /= 1024
    return f"{val:.1f} TB"


def _escape_md_cell(text: str) -> str:
    return (text or "").replace("|", "\\|").replace("\n", " ").strip()


def _rel_link(from_md_file: Path, data_root: Path, target_rel_posix: str) -> str:
    """Compute URL-encoded relative POSIX link from a Markdown view file to a DATA_ROOT target."""
    target_abs = data_root / target_rel_posix
    rel = os.path.relpath(target_abs, start=from_md_file.parent)
    posix = Path(rel).as_posix()
    return quote(posix, safe="/-_.~")


def generate_views(store: RawStore) -> dict[str, Path]:
    """Deterministically regenerate all static Markdown index views under data/catalog/views/."""
    views_dir = store.config.catalog_views_dir
    by_source_dir = views_dir / "by_source"
    by_month_dir = views_dir / "by_month"
    by_source_dir.mkdir(parents=True, exist_ok=True)
    by_month_dir.mkdir(parents=True, exist_ok=True)

    # Remove stale source/month md files before writing fresh ones
    for sub in (by_source_dir, by_month_dir):
        for old_md in sub.glob("*.md"):
            old_md.unlink(missing_ok=True)

    stats = store.stats()
    items = store.catalog.list_all_latest_items()
    quarantine_rows = store.catalog.list_quarantine(limit=200)
    generated_at = now_iso()

    outputs: dict[str, Path] = {}

    # Group items by (source_type, source_id) and by YYYY-MM
    grouped_source: dict[tuple[str, str], list[dict[str, Any]]] = collections.defaultdict(list)
    grouped_month: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
    for it in items:
        grouped_source[(it["source_type"], it["source_id"])].append(it)
        ym = it["publish_date"][:7] if it["publish_date"] else "unknown"
        grouped_month[ym].append(it)

    # 1. Per-source views
    source_files: dict[tuple[str, str], Path] = {}
    for (stype, sid), src_items in sorted(grouped_source.items()):
        fname = f"{slugify(stype, 20)}__{slugify(sid, 48)}.md"
        out_path = by_source_dir / fname
        source_files[(stype, sid)] = out_path
        src_name = src_items[0]["source_name"] if src_items else sid
        lines = [
            f"# {src_name} (`{stype} / {sid}`)",
            "",
            f"> 生成时间：{generated_at} ｜ 总计：**{len(src_items)}** 条 ｜ [返回总目录](../INDEX.md)",
            "",
        ]
        if stype == "news":
            # Aggregate news by day to prevent giant Markdown files
            by_day: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
            for it in src_items:
                by_day[it["publish_date"] or "unknown"].append(it)
            lines.extend([
                "| 日期 | 快讯条数 | 当日原始 JSONL | 代表标题示例 |",
                "|---|---:|---|---|",
            ])
            for day in sorted(by_day.keys(), reverse=True):
                day_items = by_day[day]
                rel_href = _rel_link(out_path, store.data_root, day_items[0]["raw_rel_path"])
                sample_title = _escape_md_cell(day_items[0]["title"][:60])
                lines.append(f"| {day} | {len(day_items)} | [`{Path(day_items[0]['raw_rel_path']).name}`]({rel_href}) | {sample_title} |")
        else:
            by_year: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
            for it in src_items:
                yr = it["publish_date"][:4] if it["publish_date"] else "unknown"
                by_year[yr].append(it)
            for yr in sorted(by_year.keys(), reverse=True):
                yr_items = by_year[yr]
                lines.extend([
                    f"## {yr}（{len(yr_items)} 条）",
                    "",
                    "| 发布时间 | 标题（点击打开原件） | 机构/作者 | 格式 / 大小 | 清洗可读版 |",
                    "|---|---|---|---|---|",
                ])
                for it in yr_items:
                    dt_disp = it["publish_datetime"] or it["publish_date"] or "—"
                    raw_href = _rel_link(out_path, store.data_root, it["raw_rel_path"])
                    title_cell = f"[{_escape_md_cell(it['title'])}]({raw_href})"
                    author_cell = _escape_md_cell(it["author_or_org"] or "—")
                    size_cell = f"`{it['file_ext']}` / {_human_bytes(it['byte_length'])}"
                    curated_rel = it.get("curated_rel_path") or ""
                    if curated_rel:
                        cur_href = _rel_link(out_path, store.data_root, curated_rel)
                        curated_cell = f"[可读版]({cur_href})"
                    else:
                        curated_cell = it["parse_status"]
                    lines.append(f"| {dt_disp} | {title_cell} | {author_cell} | {size_cell} | {curated_cell} |")
                lines.append("")

        out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        outputs[f"by_source/{fname}"] = out_path

    # 2. Per-month views
    month_files: dict[str, Path] = {}
    for ym, m_items in sorted(grouped_month.items(), reverse=True):
        fname = f"{slugify(ym, 16)}.md"
        out_path = by_month_dir / fname
        month_files[ym] = out_path
        lines = [
            f"# {ym} 跨信源资料编年史",
            "",
            f"> 生成时间：{generated_at} ｜ 当月总计：**{len(m_items)}** 条 ｜ [返回总目录](../INDEX.md)",
            "",
            "| 日期 | 类型 | 信源 | 标题（原件） | 机构/作者 | 清洗版 |",
            "|---|---|---|---|---|---|",
        ]
        # Cap news rows in monthly chronicle while showing all non-news docs
        news_day_seen: set[tuple[str, str]] = set()
        for it in m_items:
            if it["source_type"] == "news":
                key = (it["source_id"], it["publish_date"])
                if key in news_day_seen:
                    continue
                news_day_seen.add(key)
                raw_href = _rel_link(out_path, store.data_root, it["raw_rel_path"])
                cnt = sum(1 for x in m_items if x["source_type"] == "news" and x["source_id"] == it["source_id"] and x["publish_date"] == it["publish_date"])
                title_cell = f"[{_escape_md_cell(it['source_name'])} 当日快讯汇总 ({cnt} 条)]({raw_href})"
                lines.append(f"| {it['publish_date'] or '—'} | `news` | {_escape_md_cell(it['source_name'])} | {title_cell} | — | {it['parse_status']} |")
                continue
            raw_href = _rel_link(out_path, store.data_root, it["raw_rel_path"])
            title_cell = f"[{_escape_md_cell(it['title'])}]({raw_href})"
            curated_rel = it.get("curated_rel_path") or ""
            cur_cell = f"[可读版]({_rel_link(out_path, store.data_root, curated_rel)})" if curated_rel else it["parse_status"]
            lines.append(
                f"| {it['publish_date'] or '—'} | `{it['source_type']}` | {_escape_md_cell(it['source_name'])} | "
                f"{title_cell} | {_escape_md_cell(it['author_or_org'] or '—')} | {cur_cell} |"
            )
        out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        outputs[f"by_month/{fname}"] = out_path

    # 3. recent_30d.md
    recent_path = views_dir / "recent_30d.md"
    cutoff = (datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d")
    recent_items = [it for it in items if (it["ingested_at"][:10] >= cutoff or (it["publish_date"] and it["publish_date"] >= cutoff))][:300]
    r_lines = [
        "# 近 30 天新增与更新速览",
        "",
        f"> 生成时间：{generated_at} ｜ 展示最新 **{len(recent_items)}** 条 ｜ [返回总目录](INDEX.md)",
        "",
        "| 发布日期 | 类型 | 信源 | 标题（原件） | 清洗版 | 入库时间 |",
        "|---|---|---|---|---|---|",
    ]
    for it in recent_items:
        raw_href = _rel_link(recent_path, store.data_root, it["raw_rel_path"])
        cur_rel = it.get("curated_rel_path") or ""
        cur_cell = f"[可读版]({_rel_link(recent_path, store.data_root, cur_rel)})" if cur_rel else it["parse_status"]
        r_lines.append(
            f"| {it['publish_date'] or '—'} | `{it['source_type']}` | {_escape_md_cell(it['source_name'])} | "
            f"[{_escape_md_cell(it['title'])}]({raw_href}) | {cur_cell} | {it['ingested_at'][:16]} |"
        )
    recent_path.write_text("\n".join(r_lines) + "\n", encoding="utf-8")
    outputs["recent_30d.md"] = recent_path

    # 4. quality_report.md
    qr_path = views_dir / "quality_report.md"
    q_lines = [
        "# 原始数据质量与隔离区审计报告",
        "",
        f"> 生成时间：{generated_at} ｜ 待处理隔离：**{stats['quarantine_open']}** 条 ｜ 历史总隔离：**{stats['quarantine_total']}** 条 ｜ 软告警入库：**{stats['warn_items']}** 条 ｜ [返回总目录](INDEX.md)",
        "",
        "## 隔离原因分布",
        "",
        "| 原因码 (`reason_code`) | 拦截数量 |",
        "|---|---:|",
    ]
    if stats["quarantine_by_reason"]:
        for row in stats["quarantine_by_reason"]:
            q_lines.append(f"| `{row['reason_code']}` | {row['count']} |")
    else:
        q_lines.append("| *(暂无隔离记录)* | 0 |")

    q_lines.extend([
        "",
        "## 最新隔离样本（Top 100）",
        "",
        "| 检测时间 | 来源 | 原因码 | 详情 | 大小 | 隔离原件 | 状态 |",
        "|---|---|---|---|---:|---|---|",
    ])
    for qr in quarantine_rows[:100]:
        q_href = _rel_link(qr_path, store.data_root, qr["quarantine_rel_path"])
        q_lines.append(
            f"| {qr['detected_at'][:16]} | `{qr['source_type']}/{qr['source_id']}` | `{qr['reason_code']}` | "
            f"{_escape_md_cell(qr['reason_detail'][:80])} | {_human_bytes(qr['byte_size'])} | "
            f"[查看]({q_href}) | `{qr['resolved_status']}` |"
        )
    qr_path.write_text("\n".join(q_lines) + "\n", encoding="utf-8")
    outputs["quality_report.md"] = qr_path

    # 4.5 HYPOTHESES.md (Curated Factors & Methodologies catalog with dual relative links)
    hyp_path = views_dir / "HYPOTHESES.md"
    asset_repo = AssetRepository(store)
    assets_res = asset_repo.query(limit=5000, offset=0)
    asset_summary = assets_res["summary"]
    all_assets = assets_res["items"]

    factor_assets = [a for a in all_assets if a.get("asset_category") == "factor"]
    method_assets = [a for a in all_assets if a.get("asset_category") == "methodology"]

    h_lines = [
        "# Research Hub · 因子与方法论库总览（Factors & Methodologies）",
        "",
        f"> 生成时间：{generated_at} ｜ 全部采用相对路径链接（兼容 Finder / Obsidian / VSCode） ｜ [返回总目录](INDEX.md)",
        "",
        "## 总览指标",
        "",
        f"- **结构化条目总数**：**{asset_summary['total_assets']:,}** 条（**具体因子 {asset_summary['factor_count']:,}** 条 ｜ **研究方法论 {asset_summary['methodology_count']:,}** 条）",
        f"- **可直接开测 (`ready_for_test` / 高数据就绪)**：**{asset_summary['ready_for_test']:,}** 条",
        f"- **🌐 无特定资产限制 / 通用方法论**：**{asset_summary['agnostic_count']:,}** 条 ｜ **🎯 特定资产**：**{asset_summary['specific_count']:,}** 条",
        f"- **验证状态**：已验证 **{asset_summary['verified_count']}** ｜ 已证伪 **{asset_summary['falsified_count']}** ｜ 未测试 **{asset_summary['untested_count']}**",
        "",
    ]

    def _render_asset_row(a: dict[str, Any], *, is_method: bool = False) -> str:
        title_txt = _escape_md_cell(a["title"] or a["asset_id"])
        card_rel = a.get("card_rel_path") or ""
        title_cell = f"[{title_txt}]({_rel_link(hyp_path, store.data_root, card_rel)})" if card_rel else title_txt
        subtype = (a.get("methodology_subtype") if is_method else a.get("factor_subtype")) or ""
        subtype_cell = _escape_md_cell(subtype) if subtype else f"`{a['domain']}`"
        scope_cell = "🌐 通用（无特定资产）" if a["is_asset_agnostic"] else _escape_md_cell(", ".join(a["target_assets"]) or "—")
        phen_cell = _escape_md_cell((a.get("phenomenon_or_factor") or a.get("core_hypothesis") or "")[:90])
        readiness_pct = f"{int(round(float(a.get('data_readiness_score') or 0) * 100))}%"
        # Primary source citation link to raw PDF/doc
        eqs = a.get("evidence_quotes") or []
        if eqs:
            eq0 = eqs[0]
            src_label = _escape_md_cell((eq0.get("title") or eq0.get("source_id") or "原研报")[:36])
            pg = eq0.get("pdf_page") or eq0.get("report_page")
            pg_suffix = f" P.{pg}" if pg else ""
            raw_rel = eq0.get("raw_rel_path") or ""
            if raw_rel:
                raw_href = _rel_link(hyp_path, store.data_root, raw_rel)
                src_cell = f"[{src_label}{pg_suffix}]({raw_href})"
            else:
                src_cell = f"{src_label}{pg_suffix}"
        else:
            src_cell = "—"
        return (
            f"| {title_cell} | {subtype_cell} | {scope_cell} | {phen_cell} | "
            f"{readiness_pct} | {src_cell} | `{a['verification_status']}` |"
        )

    h_lines.extend([
        f"## 一、具体因子库（{len(factor_assets)} 条）",
        "",
    ])
    if factor_assets:
        h_lines.extend([
            "| 具体因子（点击看卡片） | 因子细类 / 领域 | 适用资产 | 现象 / 核心假设摘要 | 数据就绪 | 原研报出处 | 验证状态 |",
            "|---|---|---|---|---:|---|---|",
        ])
        for a in factor_assets:
            h_lines.append(_render_asset_row(a, is_method=False))
    else:
        h_lines.append("*(当前暂无已抽取的具体因子，请运行模块三提取流水线后刷新目录)*")

    h_lines.extend([
        "",
        f"## 二、研究与建模方法论库（{len(method_assets)} 条）",
        "",
    ])
    if method_assets:
        h_lines.extend([
            "| 研究方法论（点击看卡片） | 方法细类 / 领域 | 适用资产 | 核心框架 / 假设摘要 | 数据就绪 | 原研报出处 | 验证状态 |",
            "|---|---|---|---|---:|---|---|",
        ])
        for a in method_assets:
            h_lines.append(_render_asset_row(a, is_method=True))
    else:
        h_lines.append("*(当前暂无已抽取的研究与建模方法论)*")

    hyp_path.write_text("\n".join(h_lines) + "\n", encoding="utf-8")
    outputs["HYPOTHESES.md"] = hyp_path

    # 5. INDEX.md (Master Dashboard)
    index_path = views_dir / "INDEX.md"
    idx_lines = [
        "# Research Hub · 原始数据总目录（Raw Zone Catalog）",
        "",
        f"> 自动生成：{generated_at} ｜ 全部采用相对路径链接（兼容 Finder / Obsidian / VSCode）",
        "",
        "## 1. 全库总览",
        "",
        f"- **原始资料总数**：**{stats['total_items']:,}** 条（总计 **{_human_bytes(stats['total_bytes'])}**）",
        f"- **结构化因子与方法论库**：**{asset_summary['total_assets']:,}** 条（具体因子 **{asset_summary['factor_count']}** 条 / 方法论 **{asset_summary['methodology_count']}** 条 / 可开测 **{asset_summary['ready_for_test']}** 条）→ [**进入因子与方法论总览 (HYPOTHESES.md)**](HYPOTHESES.md)",
        f"- **附属文件（配图/表格/附件）**：**{stats['attachments_count']:,}** 个（{_human_bytes(stats['attachments_bytes'])}）",
        f"- **已完成清洗（模块三）**：**{stats['parsed_items']:,}** 条 ｜ **软告警**：{stats['warn_items']:,} 条",
        f"- **日期跨度**：`{stats['min_date'] or '—'}` → `{stats['max_date'] or '—'}`",
        f"- **隔离区待审**：**{stats['quarantine_open']:,}** 条（[查看质量审计报告](quality_report.md)） ｜ [近 30 天新增速览](recent_30d.md)",
        "",
        "## 2. 六大源形态分布",
        "",
        "| 类型 (`source_type`) | 条数 | 占用空间 | 已清洗 | 时间跨度 |",
        "|---|---:|---:|---:|---|",
    ]
    for row in stats["by_type"]:
        label = SOURCE_TYPE_LABELS.get(row["source_type"], row["source_type"])
        span = f"`{row['min_date'] or '—'}` → `{row['max_date'] or '—'}`"
        idx_lines.append(
            f"| {label} | {row['count']:,} | {_human_bytes(row['bytes'])} | {row['parsed']:,} | {span} |"
        )

    idx_lines.extend([
        "",
        "## 3. 按信源浏览（点击进入各信源清单）",
        "",
        "| 类型 | 信源 | 条数 | 大小 | 已清洗 | 日期跨度 | 目录链接 |",
        "|---|---|---:|---:|---:|---|---|",
    ])
    for row in stats["by_source"]:
        sf = source_files.get((row["source_type"], row["source_id"]))
        link = f"[打开清单](by_source/{quote(sf.name)})" if sf else "—"
        span = f"{row['min_date'] or '—'} → {row['max_date'] or '—'}"
        idx_lines.append(
            f"| `{row['source_type']}` | {_escape_md_cell(row['source_name'])} (`{row['source_id']}`) | "
            f"{row['count']:,} | {_human_bytes(row['bytes'])} | {row['parsed']:,} | {span} | {link} |"
        )

    idx_lines.extend([
        "",
        "## 4. 按月份浏览（跨信源编年史）",
        "",
        "| 月份 | 条数 | 大小 | 月度视图 |",
        "|---|---:|---:|---|",
    ])
    for row in stats["by_month"][:48]:
        mf = month_files.get(row["month"])
        link = f"[查看月报](by_month/{quote(mf.name)})" if mf else "—"
        idx_lines.append(f"| `{row['month']}` | {row['count']:,} | {_human_bytes(row['bytes'])} | {link} |")

    index_path.write_text("\n".join(idx_lines) + "\n", encoding="utf-8")
    outputs["INDEX.md"] = index_path
    return outputs
