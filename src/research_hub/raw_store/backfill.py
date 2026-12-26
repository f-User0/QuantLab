"""Idempotent streaming backfill engines for large historical data recovery.

Supports:
  1. backfill_wechat_json: ijson streaming ingestion of huge articles_full.json (e.g., 623 MB LFS file)
  2. backfill_policy_raw:  associating recovered raw HTML/PDF policy snapshots as immutable attachments/records
  3. backfill_market_file: streaming validation & archival of large CSV/Parquet/XLSX market snapshots
"""

from __future__ import annotations

import mimetypes
import re
from pathlib import Path
from typing import Any, Iterator

import ijson

from research_hub.common.contracts import AttachmentInput, BatchIngestReport, IngestResult, RawEnvelope
from research_hub.common.utils import canonicalize_url, now_iso
from research_hub.raw_store.naming import clean_title, derive_publish_date, sanitize_ext, slugify
from research_hub.raw_store.store import RawStore

_DATE_PREFIX_RE = re.compile(r"^(\d{4})(\d{2})(\d{2})(?:-(\d{2})(\d{2}))?_(.+?)(?:_([0-9a-f]{8}))?$")


def _detect_json_array_prefix(json_path: Path) -> str:
    """Inspect leading bytes to decide whether root is JSON array or object containing articles."""
    with json_path.open("rb") as f:
        head = f.read(512).lstrip()
    if head.startswith(b"["):
        return "item"
    if b'"articles"' in head:
        return "articles.item"
    if b'"data"' in head:
        return "data.item"
    if b'"items"' in head:
        return "items.item"
    return "item"


def _iter_wechat_json_envelopes(json_path: Path) -> Iterator[RawEnvelope]:
    """Stream-parse huge WeChat articles JSON with constant memory via ijson."""
    prefix = _detect_json_array_prefix(json_path)
    with json_path.open("rb") as f:
        for obj in ijson.items(f, prefix):
            if not isinstance(obj, dict):
                continue
            account = str(
                obj.get("account_name")
                or obj.get("account")
                or obj.get("biz_name")
                or obj.get("author")
                or "unknown_account"
            ).strip()
            title = str(obj.get("title") or obj.get("article_title") or "").strip() or "untitled"
            link = str(obj.get("link") or obj.get("url") or obj.get("article_url") or "").strip()
            date_raw = str(
                obj.get("publish_datetime")
                or obj.get("publish_date")
                or obj.get("date")
                or obj.get("create_time")
                or ""
            ).strip()
            pub_date = derive_publish_date(date_raw)
            precision = "minute" if (":" in date_raw and pub_date) else ("day" if pub_date else "unknown")

            html_body = obj.get("html") or obj.get("raw_html") or ""
            text_body = obj.get("content") or obj.get("text") or obj.get("body") or ""
            if isinstance(html_body, str) and html_body.strip():
                payload_str = html_body
                file_ext = "html"
                mime_type = "text/html"
                search_text = str(text_body or "").strip()
            else:
                payload_str = str(text_body or "")
                file_ext = "txt"
                mime_type = "text/plain"
                search_text = payload_str

            acct_slug = slugify(account, maxlen=32, fallback="unknown").lower()
            source_id = f"wechat_{acct_slug}"
            canon = canonicalize_url(link)
            ext_id = str(obj.get("id") or obj.get("article_id") or "").strip()

            yield RawEnvelope(
                source_type="wechat",
                source_id=source_id,
                source_name=account,
                title=title,
                payload=payload_str,
                mime_type=mime_type,
                file_ext=file_ext,
                external_id=ext_id,
                canonical_url=canon,
                original_url=link,
                author_or_org=account,
                publish_datetime=date_raw if pub_date else "",
                publish_date=pub_date,
                publish_precision=precision,
                account_or_channel=account,
                search_text=search_text,
                tags=["wechat", account],
                source_meta={
                    "backfill_source": json_path.name,
                    "source_dir": obj.get("source_dir", ""),
                },
            )


def backfill_wechat_json(
    store: RawStore,
    json_path: Path | str,
    commit_every: int = 500,
) -> BatchIngestReport:
    """Idempotently stream-ingest a large WeChat articles_full.json into RawStore."""
    path = Path(json_path).resolve()
    if not path.is_file():
        raise FileNotFoundError(f"WeChat JSON not found: {path}")

    run_id = store.start_run(
        run_type="backfill",
        source_type="wechat",
        source_id="wechat_json_backfill",
        params={"json_path": path.name, "byte_size": path.stat().st_size},
    )
    try:
        report = store.ingest_batch(
            _iter_wechat_json_envelopes(path),
            run_id=run_id,
            commit_every=commit_every,
        )
        status = "success" if report.errors == 0 else "partial"
        store.finish_run(run_id, status=status, summary=report.model_dump())
        return report
    except Exception:
        store.finish_run(run_id, status="failed")
        raise


def backfill_policy_raw(
    store: RawStore,
    raw_dir: Path | str,
) -> dict[str, Any]:
    """Attach recovered as-reported policy HTML/PDF snapshots to existing policy records, or ingest new ones."""
    root = Path(raw_dir).resolve()
    if not root.is_dir():
        raise FileNotFoundError(f"Policy raw directory not found: {root}")

    run_id = store.start_run(
        run_type="backfill",
        source_type="policy",
        source_id="policy_raw_backfill",
        params={"raw_dir": root.name},
    )
    attached = 0
    created = 0
    deduplicated = 0
    quarantined = 0
    total_seen = 0

    try:
        # Index existing policy items by (source_id, publish_date, slug_prefix) for fast matching
        existing_items = store.catalog.list_all_latest_items()
        lookup: dict[tuple[str, str, str], str] = {}
        for it in existing_items:
            if it["source_type"] == "policy":
                key = (it["source_id"], it["publish_date"], slugify(it["title"], maxlen=24))
                lookup[key] = it["raw_id"]

        for p in sorted(root.rglob("*")):
            if not p.is_file() or p.name.startswith(".") or "__MACOSX" in p.parts:
                continue
            ext = sanitize_ext(p.suffix)
            if ext not in ("html", "htm", "pdf", "md", "txt"):
                continue
            total_seen += 1
            rel = p.relative_to(root)
            source_id = rel.parts[0] if len(rel.parts) >= 2 else "policy_unknown"

            m = _DATE_PREFIX_RE.match(p.stem)
            if m:
                pub_date = f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
                if m.group(4) and m.group(5):
                    pub_dt = f"{pub_date}T{m.group(4)}:{m.group(5)}:00+08:00"
                    precision = "minute"
                else:
                    pub_dt = pub_date
                    precision = "day"
                title = clean_title(m.group(6).replace("_", " "))
            else:
                pub_date = ""
                pub_dt = ""
                precision = "unknown"
                title = clean_title(p.stem)

            mime_type = mimetypes.guess_type(p.name)[0] or ("application/pdf" if ext == "pdf" else "text/html")
            match_key = (source_id, pub_date, slugify(title, maxlen=24))
            matched_raw_id = lookup.get(match_key)

            if matched_raw_id:
                rec = store.get_record(matched_raw_id)
                if rec is not None:
                    before_cnt = len(store.list_attachments(matched_raw_id))
                    att_kind = "pdf" if ext == "pdf" else "supplement"
                    store._save_attachments(
                        raw_id=matched_raw_id,
                        parent_raw_rel_path=rec.raw_rel_path,
                        attachments=[
                            AttachmentInput(
                                kind=att_kind,
                                filename=p.name,
                                mime_type=mime_type,
                                payload=p,
                                caption=f"Recovered as-reported original ({ext})",
                            )
                        ],
                        ingested_at=now_iso(),
                        conn=None,
                        skip_existing_sha=True,
                    )
                    after_cnt = len(store.list_attachments(matched_raw_id))
                    if after_cnt > before_cnt:
                        attached += 1
                        store.catalog.bump_run_counter(run_id, "updated_count", 1)
                    else:
                        deduplicated += 1
                        store.catalog.bump_run_counter(run_id, "deduplicated_count", 1)
                    continue

            env = RawEnvelope(
                source_type="policy",
                source_id=source_id,
                source_name=source_id,
                title=title,
                payload=p,
                mime_type=mime_type,
                file_ext=ext,
                publish_datetime=pub_dt,
                publish_date=pub_date,
                publish_precision=precision,
                tags=["policy", "raw_backfill", source_id],
                source_meta={"backfill_origin": rel.as_posix()},
            )
            res = store.ingest(env, run_id=run_id)
            if res.status == "created":
                created += 1
            elif res.status == "deduplicated":
                deduplicated += 1
            elif res.status == "quarantined":
                quarantined += 1

        summary = {
            "run_id": run_id,
            "total_seen": total_seen,
            "attached": attached,
            "created": created,
            "deduplicated": deduplicated,
            "quarantined": quarantined,
        }
        store.finish_run(run_id, status="success", summary=summary)
        return summary
    except Exception:
        store.finish_run(run_id, status="failed")
        raise


def backfill_market_file(
    store: RawStore,
    file_path: Path | str,
    source_id: str,
    dataset_name: str,
    source_name: str = "",
    publish_date: str = "",
    title: str = "",
    tags: list[str] | None = None,
) -> IngestResult:
    """Validate and archive a large CSV/Parquet/XLSX/JSON market data file idempotently."""
    path = Path(file_path).resolve()
    if not path.is_file():
        raise FileNotFoundError(f"Market data file not found: {path}")

    ext = sanitize_ext(path.suffix)
    mime_map = {
        "csv": "text/csv",
        "parquet": "application/octet-stream",
        "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "json": "application/json",
        "jsonl": "application/x-ndjson",
    }
    mime_type = mime_map.get(ext, mimetypes.guess_type(path.name)[0] or "application/octet-stream")
    p_date = derive_publish_date(publish_date)
    run_id = store.start_run(
        run_type="backfill",
        source_type="market_data",
        source_id=source_id,
        params={"file": path.name, "dataset_name": dataset_name},
    )
    try:
        env = RawEnvelope(
            source_type="market_data",
            source_id=source_id,
            source_name=source_name or source_id,
            title=title or path.stem,
            payload=path,
            mime_type=mime_type,
            file_ext=ext,
            publish_datetime=p_date,
            publish_date=p_date,
            publish_precision="day" if p_date else "unknown",
            dataset_name=dataset_name,
            tags=list(dict.fromkeys(["market_data", source_id, dataset_name, *(tags or [])])),
            source_meta={"original_filename": path.name},
        )
        res = store.ingest(env, run_id=run_id)
        store.finish_run(run_id, status="success", summary=res.model_dump())
        return res
    except Exception:
        store.finish_run(run_id, status="failed")
        raise
