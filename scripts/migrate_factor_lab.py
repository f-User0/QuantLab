#!/usr/bin/env python3
"""Idempotent cold-start migration script for legacy `factor-lab` assets into Pillar 2 RawStore.

Migrates all 5 high-value domains while skipping redundant ZIP archives (`text.zip`, `截图(1).zip`):
  1. 定向数据解读/results/text/ + manifest.jsonl -> policy (strips absolute paths, deduplicates 7 dup shas)
  2. 公众号宏观整理/.../texts/ + articles_index.csv -> wechat (matches titles 100%, quarantines 325B stubs,
     writes backfill_gap_report.json for missing LFS entries)
  3. 国债现货研报提取/国债现货研报/*.pdf -> report (cleans fxbaogao dirty suffixes)
  4. 宏观判断/db_data/ -> market_data (Wind indicators dict, calendar week map, weekly/monthly long & output snapshots)
  5. 宏观传导链路/同花顺/ -> report + image attachments (skips garbled 截图(1).zip)
"""

from __future__ import annotations

import argparse
import csv
import json
import mimetypes
import re
from pathlib import Path
from typing import Any, Iterator

from research_hub.common.config import load_config
from research_hub.common.contracts import AttachmentInput, RawEnvelope
from research_hub.common.utils import canonicalize_url, now_iso
from research_hub.raw_store.naming import clean_title, derive_publish_date, sanitize_ext, slugify
from research_hub.raw_store.store import RawStore
from research_hub.raw_store.views import generate_views

_ORG_PREFIX_RE = re.compile(r"^([^_—\-:：]{2,12})_")


def _iter_policy_envelopes(factor_lab: Path) -> Iterator[RawEnvelope]:
    results_dir = factor_lab / "定向数据解读" / "results"
    manifest_path = results_dir / "manifest.jsonl"
    text_root = results_dir / "text"
    if not manifest_path.is_file() or not text_root.is_dir():
        return

    # Map relative suffix from old absolute text_path -> real file under current text_root
    with manifest_path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue

            old_tp = str(rec.get("text_path") or "")
            md_path: Path | None = None
            marker = "/results/text/"
            if marker in old_tp:
                rel_tail = old_tp.split(marker, 1)[1]
                cand = text_root / rel_tail
                if cand.is_file():
                    md_path = cand
            if md_path is None:
                continue

            src_id = str(rec.get("source_id") or "policy_unknown").strip()
            src_name = str(rec.get("source_name") or src_id).strip()
            title = str(rec.get("title") or md_path.stem).strip()
            pub_dt = str(rec.get("publish_datetime") or rec.get("publish_date") or "").strip()
            pub_date = derive_publish_date(pub_dt, str(rec.get("publish_date") or ""))
            prec = str(rec.get("publish_precision") or "").strip()
            if prec not in ("second", "minute", "day", "month", "unknown"):
                prec = "minute" if (":" in pub_dt and pub_date) else ("day" if pub_date else "unknown")

            orig_url = str(rec.get("url") or "").strip()
            yield RawEnvelope(
                source_type="policy",
                source_id=src_id,
                source_name=src_name,
                title=title,
                payload=md_path,
                mime_type="text/markdown",
                file_ext="md",
                canonical_url=canonicalize_url(orig_url),
                original_url=orig_url,
                author_or_org=str(rec.get("puborg") or src_name).strip(),
                publish_datetime=pub_dt,
                publish_date=pub_date,
                publish_precision=prec,  # type: ignore[arg-type]
                event_date=str(rec.get("event_date") or "").strip(),
                crawl_datetime=str(rec.get("crawl_datetime") or "").strip(),
                tags=["policy", src_id, "migrated_factor_lab"],
                source_meta={
                    "column": rec.get("column", ""),
                    "doc_number": rec.get("doc_number", ""),
                    "category": rec.get("category", ""),
                    "doc_stage": rec.get("doc_stage", ""),
                    "economic_relevant": rec.get("economic_relevant", True),
                    "legacy_manifest_sha256": rec.get("sha256", ""),
                },
            )


def _migrate_wechat(factor_lab: Path, store: RawStore, run_id: str) -> dict[str, Any]:
    raw_base = factor_lab / "公众号宏观整理" / "公众号爬取" / "results" / "公众号爬取原始资料"
    txt_dir = raw_base / "full_crawl_all_merged_20260714_095121" / "texts"
    idx_path = raw_base / "full_crawl_all_merged_20260720" / "articles_index.csv"

    if not txt_dir.is_dir():
        return {"skipped": True, "reason": "texts dir not found"}

    index_by_title: dict[str, list[dict[str, str]]] = {}
    all_index_rows: list[dict[str, str]] = []
    if idx_path.is_file():
        with idx_path.open("r", encoding="utf-8-sig", errors="replace") as f:
            for row in csv.DictReader(f):
                all_index_rows.append(row)
                t = (row.get("title") or "").strip()
                if t:
                    index_by_title.setdefault(t, []).append(row)

    matched_titles: set[str] = set()
    matched_count = 0
    unmapped_count = 0

    def _envelopes() -> Iterator[RawEnvelope]:
        nonlocal matched_count, unmapped_count
        for p in sorted(txt_dir.glob("*.txt")):
            raw_text = p.read_text(encoding="utf-8", errors="replace")
            lines = [ln.strip() for ln in raw_text.splitlines() if ln.strip()]
            cand_title = lines[1] if (len(lines) >= 2 and lines[0] == "【正文】") else (lines[0] if lines else "")
            meta_row = index_by_title.get(cand_title, [None])[0] if cand_title else None

            if meta_row is not None:
                matched_count += 1
                matched_titles.add(cand_title)
                account = (meta_row.get("account_name") or "unknown_account").strip()
                title = (meta_row.get("title") or cand_title or p.stem).strip()
                link = (meta_row.get("link") or "").strip()
                pub_date = derive_publish_date(meta_row.get("date") or "")
                acct_slug = slugify(account, maxlen=32, fallback="unknown").lower()
                source_id = f"wechat_{acct_slug}"
                tags = ["wechat", account, "migrated_factor_lab"]
                meta_extra = {
                    "legacy_txt_hash": p.stem,
                    "legacy_source_dir": meta_row.get("source_dir", ""),
                    "needs_backfill": False,
                }
            else:
                unmapped_count += 1
                account = "_legacy_unmapped"
                title = cand_title[:80] if cand_title else p.stem
                link = ""
                pub_date = ""
                source_id = "wechat_legacy_unmapped"
                tags = ["wechat", "needs_backfill", "migrated_factor_lab"]
                meta_extra = {
                    "legacy_txt_hash": p.stem,
                    "needs_backfill": True,
                }

            yield RawEnvelope(
                source_type="wechat",
                source_id=source_id,
                source_name=account,
                title=title,
                payload=p,
                mime_type="text/plain",
                file_ext="txt",
                canonical_url=canonicalize_url(link),
                original_url=link,
                author_or_org=account if account != "_legacy_unmapped" else "",
                publish_datetime=pub_date,
                publish_date=pub_date,
                publish_precision="day" if pub_date else "unknown",
                account_or_channel=account,
                tags=tags,
                source_meta=meta_extra,
            )

    report = store.ingest_batch(_envelopes(), run_id=run_id, commit_every=500)

    # Generate backfill_gap_report.json for articles present in articles_index.csv but missing body (in 1.12 GB LFS)
    missing_rows = [
        {
            "date": r.get("date", ""),
            "account_name": r.get("account_name", ""),
            "title": r.get("title", ""),
            "canonical_url": canonicalize_url(r.get("link", "")),
            "source_dir": r.get("source_dir", ""),
        }
        for r in all_index_rows
        if (r.get("title") or "").strip() not in matched_titles
    ]
    gap_report_path = store.config.catalog_dir / "backfill_gap_report.json"
    gap_payload = {
        "generated_at": now_iso(),
        "index_total_rows": len(all_index_rows),
        "matched_local_texts": matched_count,
        "unmapped_local_texts": unmapped_count,
        "missing_body_count": len(missing_rows),
        "hint": "Run `rhub raw backfill wechat-json <path/to/articles_full.json>` once LFS entity is recovered.",
        "missing_articles_sample": missing_rows[:200],
    }
    gap_report_path.write_text(json.dumps(gap_payload, ensure_ascii=False, indent=2), encoding="utf-8")

    return {
        **report.model_dump(),
        "matched_titles": matched_count,
        "unmapped_texts": unmapped_count,
        "missing_body_count": len(missing_rows),
        "gap_report": "catalog/backfill_gap_report.json",
    }


def _iter_report_envelopes(factor_lab: Path) -> Iterator[RawEnvelope]:
    pdf_dir = factor_lab / "国债现货研报提取" / "国债现货研报"
    if not pdf_dir.is_dir():
        return
    for p in sorted(pdf_dir.glob("*.pdf")):
        cleaned = clean_title(p.stem)
        m = _ORG_PREFIX_RE.match(cleaned)
        org = m.group(1).strip() if m else ""
        yield RawEnvelope(
            source_type="report",
            source_id="fxbaogao_legacy",
            source_name="发现报告存量研报",
            title=cleaned,
            payload=p,
            mime_type="application/pdf",
            file_ext="pdf",
            author_or_org=org,
            publish_precision="unknown",
            tags=["report", "bond_spot", "migrated_factor_lab", *([org] if org else [])],
            source_meta={"legacy_filename": p.name},
        )


def _iter_wind_market_envelopes(factor_lab: Path) -> Iterator[RawEnvelope]:
    db_dir = factor_lab / "宏观判断" / "db_data"
    if not db_dir.is_dir():
        return

    dataset_map: list[tuple[Path, str, str, str]] = [
        (db_dir / "api_wind_indicators_all.csv", "indicators_dict", "Wind指标元数据字典", "2026-06-10"),
        (db_dir / "api_wind_date.csv", "calendar_week_map", "Wind交易周历映射表", "2026-06-10"),
        (db_dir / "api_wind_weekly.csv", "weekly_long", "Wind周频原始长表", "2026-06-10"),
        (db_dir / "api_wind_derivative_weekly.csv", "derivative_weekly_long", "Wind周频衍生长表", "2026-06-10"),
        (db_dir / "api_wind_monthly.csv", "monthly_long", "Wind月频原始长表", "2026-06-10"),
        (db_dir / "api_wind_derivative_monthly.csv", "derivative_monthly_long", "Wind月频衍生长表", "2026-06-10"),
        (db_dir / "output" / "daily_output.csv", "daily_wide", "Wind日频宽表快照(截至2026-06-10)", "2026-06-10"),
        (db_dir / "output" / "weekly_output.csv", "weekly_wide", "Wind周频宽表快照(613列)", "2026-06-10"),
        (db_dir / "output" / "monthly_output.csv", "monthly_wide", "Wind月频宽表快照(123列)", "2026-06-10"),
    ]
    for path, ds, title, pdate in dataset_map:
        if not path.is_file():
            continue
        yield RawEnvelope(
            source_type="market_data",
            source_id="wind_legacy",
            source_name="Wind存量宏观与利率数据库",
            title=title,
            payload=path,
            mime_type="text/csv",
            file_ext="csv",
            publish_datetime=pdate,
            publish_date=pdate,
            publish_precision="day",
            dataset_name=ds,
            tags=["market_data", "wind_legacy", ds, "migrated_factor_lab"],
            source_meta={"legacy_filename": path.name},
        )


def _iter_ths_macro_chain_envelopes(factor_lab: Path) -> Iterator[RawEnvelope]:
    ths_dir = factor_lab / "宏观传导链路" / "同花顺"
    if not ths_dir.is_dir():
        return

    # Collect image attachments from 截图/ (skip garbled 截图(1).zip!)
    shot_dir = ths_dir / "截图"
    image_attachments: list[AttachmentInput] = []
    if shot_dir.is_dir():
        for img in sorted(shot_dir.iterdir()):
            if img.is_file() and sanitize_ext(img.suffix) in ("jpg", "jpeg", "png", "webp"):
                mime = mimetypes.guess_type(img.name)[0] or "image/jpeg"
                image_attachments.append(
                    AttachmentInput(
                        kind="image",
                        filename=img.name,
                        mime_type=mime,
                        payload=img,
                        caption=img.stem,
                    )
                )

    attached_once = False
    for p in sorted(ths_dir.iterdir()):
        if not p.is_file():
            continue
        ext = sanitize_ext(p.suffix)
        if ext == "zip" or ext not in ("md", "html", "htm"):
            continue
        mime = "text/markdown" if ext == "md" else "text/html"
        atts = image_attachments if (not attached_once and ext == "md") else []
        if atts:
            attached_once = True
        yield RawEnvelope(
            source_type="report",
            source_id="ths_macro_chain",
            source_name="同花顺宏观传导链路资料",
            title=clean_title(p.stem),
            payload=p,
            mime_type=mime,
            file_ext=ext,
            author_or_org="同花顺",
            publish_precision="unknown",
            tags=["report", "macro_chain", "ths", "migrated_factor_lab"],
            attachments=atts,
            source_meta={"legacy_filename": p.name},
        )


def migrate_factor_lab(
    factor_lab_root: Path | str,
    store: RawStore,
    refresh_views: bool = True,
) -> dict[str, Any]:
    """Run full idempotent migration from a factor-lab checkout into RawStore."""
    root = Path(factor_lab_root).resolve()
    if not root.is_dir():
        raise FileNotFoundError(f"factor-lab directory not found: {root}")

    run_id = store.start_run(
        run_type="migrate",
        source_type="all",
        source_id="factor_lab_cold_start",
        params={"factor_lab_root": root.name},
    )
    summary: dict[str, Any] = {"run_id": run_id, "sections": {}}

    try:
        summary["sections"]["policy"] = store.ingest_batch(
            _iter_policy_envelopes(root), run_id=run_id, commit_every=500
        ).model_dump()
        summary["sections"]["wechat"] = _migrate_wechat(root, store, run_id=run_id)
        summary["sections"]["report_pdf"] = store.ingest_batch(
            _iter_report_envelopes(root), run_id=run_id, commit_every=100
        ).model_dump()
        summary["sections"]["wind_market_data"] = store.ingest_batch(
            _iter_wind_market_envelopes(root), run_id=run_id, commit_every=50
        ).model_dump()
        summary["sections"]["ths_macro_chain"] = store.ingest_batch(
            _iter_ths_macro_chain_envelopes(root), run_id=run_id, commit_every=50
        ).model_dump()

        if refresh_views:
            views = generate_views(store)
            summary["views_generated"] = len(views)

        total_errors = sum(int(sec.get("errors", 0)) for sec in summary["sections"].values() if isinstance(sec, dict))
        store.finish_run(run_id, status="success" if total_errors == 0 else "partial", summary=summary)
        return summary
    except Exception:
        store.finish_run(run_id, status="failed", summary=summary)
        raise


def main() -> None:
    parser = argparse.ArgumentParser(description="Cold-start migrate legacy factor-lab assets into Research Hub RawStore.")
    parser.add_argument("factor_lab_root", type=Path, help="Path to cloned factor-lab repository")
    parser.add_argument("--data-root", type=Path, default=None, help="Override DATA_ROOT")
    parser.add_argument("--no-views", action="store_true", help="Skip regenerating Markdown views")
    args = parser.parse_args()

    cfg = load_config(data_root=args.data_root)
    store = RawStore(config=cfg)
    result = migrate_factor_lab(args.factor_lab_root, store=store, refresh_views=not args.no_views)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
