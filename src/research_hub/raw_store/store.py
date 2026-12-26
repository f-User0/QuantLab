"""RawStore: concrete implementation of RawStorePort (Pillar 2)."""

from __future__ import annotations

import json
import os
import re
import shutil
import sqlite3
from pathlib import Path
from typing import Any, Iterable, Iterator, Literal

from research_hub.common.config import HubConfig, load_config
from research_hub.common.contracts import (
    AttachmentInput,
    AttachmentRecord,
    BatchIngestReport,
    EtlStatus,
    IngestResult,
    RawEnvelope,
    RawRecord,
    SourceType,
)
from research_hub.common.utils import (
    canonicalize_url,
    ensure_relative_posix,
    new_ulid,
    now_iso,
    sha256_bytes,
    sha256_file,
)
from research_hub.raw_store.catalog import CatalogDB
from research_hub.raw_store.naming import (
    build_attachment_rel_path,
    build_quarantine_rel_path,
    build_raw_rel_path,
    clean_title,
    derive_publish_date,
    sanitize_ext,
)
from research_hub.raw_store.quality import QualityGate


def _atomic_write_bytes(dest: Path, data: bytes) -> None:
    """Write bytes to a sibling temporary file, fsync, and atomically replace."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.parent / f".{dest.name}.tmp.{new_ulid()}"
    try:
        with tmp.open("wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, dest)
    except Exception:
        if tmp.exists():
            tmp.unlink(missing_ok=True)
        raise


def _atomic_copy_file(src: Path, dest: Path) -> None:
    """Copy a large file via staging tmp file + fsync + atomic replace."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.parent / f".{dest.name}.tmp.{new_ulid()}"
    try:
        with src.open("rb") as fin, tmp.open("wb") as fout:
            shutil.copyfileobj(fin, fout, length=1024 * 1024)
            fout.flush()
            os.fsync(fout.fileno())
        os.replace(tmp, dest)
    except Exception:
        if tmp.exists():
            tmp.unlink(missing_ok=True)
        raise


def _count_existing_lines(path: Path) -> int:
    if not path.is_file():
        return 0
    count = 0
    with path.open("rb") as f:
        for _ in f:
            count += 1
    return count


class RawStore:
    """Pillar 2 clean immutable Raw Zone, Quality Gate, SQLite WAL+FTS5 catalog, and ETL boundary."""

    def __init__(
        self,
        config: HubConfig | None = None,
        data_root: Path | str | None = None,
        quality_rules_path: Path | None = None,
    ) -> None:
        self.config = config or load_config(data_root=data_root)
        self.config.ensure_dirs()
        self.data_root = self.config.data_root
        self.catalog = CatalogDB(self.config.catalog_db_path)
        self.quality = QualityGate(config=self.config, rules_path=quality_rules_path)

    # --- Run lifecycle ---
    def start_run(
        self,
        run_type: Literal["crawl", "migrate", "backfill", "manual_import"],
        source_type: str | None = None,
        source_id: str | None = None,
        params: dict[str, Any] | None = None,
    ) -> str:
        run_id = new_ulid("run")
        self.catalog.create_run(run_id, run_type, source_type, source_id, params)
        return run_id

    def finish_run(
        self,
        run_id: str,
        status: Literal["success", "partial", "failed"] = "success",
        summary: dict[str, Any] | None = None,
    ) -> None:
        self.catalog.finish_run(run_id, status=status, summary=summary)

    # --- Dedup & watermark probes ---
    def exists_dedup_key(self, dedup_key: str) -> bool:
        return self.catalog.exists_dedup_key(dedup_key)

    def exists_url(self, source_id: str, canonical_url: str) -> bool:
        return self.catalog.exists_url(source_id, canonicalize_url(canonical_url))

    def get_watermark(self, source_id: str) -> str | None:
        return self.catalog.get_watermark(source_id)

    # --- Core ingestion ---
    def ingest(self, envelope: RawEnvelope, run_id: str | None = None) -> IngestResult:
        return self._ingest_one(envelope, run_id=run_id, conn=None, jsonl_line_counts=None)

    def ingest_batch(
        self,
        envelopes: Iterable[RawEnvelope],
        run_id: str | None = None,
        commit_every: int = 500,
    ) -> BatchIngestReport:
        owns_run = run_id is None
        active_run_id = run_id or self.start_run("crawl")
        report = BatchIngestReport(run_id=active_run_id)
        jsonl_line_counts: dict[str, int] = {}

        conn = self.catalog._open_connection()
        pending_ops = 0
        try:
            for env in envelopes:
                report.total_seen += 1
                try:
                    res = self._ingest_one(
                        env,
                        run_id=active_run_id,
                        conn=conn,
                        jsonl_line_counts=jsonl_line_counts,
                    )
                    if res.status == "created":
                        report.created += 1
                    elif res.status == "deduplicated":
                        report.deduplicated += 1
                    elif res.status == "updated_version":
                        report.updated_version += 1
                    elif res.status == "quarantined":
                        report.quarantined += 1
                except Exception as exc:
                    report.errors += 1
                    self.catalog.bump_run_counter(active_run_id, "error_count", 1, conn=conn)
                    if len(report.error_samples) < 20:
                        report.error_samples.append(f"{env.source_id}/{env.title[:40]}: {exc}")

                pending_ops += 1
                if pending_ops >= max(1, commit_every):
                    conn.commit()
                    pending_ops = 0
            conn.commit()
        except Exception:
            conn.rollback()
            if owns_run:
                self.finish_run(active_run_id, status="failed", summary=report.model_dump())
            raise
        finally:
            conn.close()

        if owns_run:
            status: Literal["success", "partial", "failed"] = "success" if report.errors == 0 else "partial"
            self.finish_run(active_run_id, status=status, summary=report.model_dump())
        return report

    def _resolve_payload(self, payload: bytes | str | Path) -> tuple[bytes | None, Path | None]:
        if isinstance(payload, bytes):
            return payload, None
        if isinstance(payload, str):
            return payload.encode("utf-8"), None
        if isinstance(payload, Path):
            if not payload.is_file():
                raise FileNotFoundError(f"Payload file does not exist: {payload}")
            return None, payload
        raise TypeError(f"Unsupported payload type: {type(payload)}")

    def _ingest_one(
        self,
        envelope: RawEnvelope,
        run_id: str | None,
        conn: sqlite3.Connection | None,
        jsonl_line_counts: dict[str, int] | None,
    ) -> IngestResult:
        ingested_at = now_iso()
        raw_bytes, src_path = self._resolve_payload(envelope.payload)

        # Clean title for display/filename while preserving original in extra if changed
        cleaned_title = clean_title(envelope.title)
        orig_url = (envelope.original_url or envelope.canonical_url or "").strip()
        canon_url = canonicalize_url(envelope.canonical_url or orig_url)
        dedup_key = (envelope.dedup_key or "").strip()
        if not dedup_key and envelope.external_id:
            dedup_key = f"{envelope.source_id}:{envelope.external_id}"

        # Step 1: Quality Gate
        qres = self.quality.check(envelope, raw_bytes=raw_bytes, file_path=src_path)
        if not qres.passed:
            return self._quarantine_envelope(
                envelope=envelope,
                cleaned_title=cleaned_title,
                canon_url=canon_url,
                raw_bytes=raw_bytes,
                src_path=src_path,
                reason_code=qres.reason_code,
                reason_detail=qres.reason_detail,
                ingested_at=ingested_at,
                run_id=run_id,
                conn=conn,
            )

        # Finalize bytes/path and compute content_sha256
        final_bytes = qres.normalized_bytes if qres.normalized_bytes is not None else raw_bytes
        if final_bytes is not None:
            content_sha = sha256_bytes(final_bytes)
            byte_length = len(final_bytes)
        else:
            assert src_path is not None
            content_sha = sha256_file(src_path)
            byte_length = src_path.stat().st_size

        text_sha = qres.text_sha256
        pub_date = derive_publish_date(envelope.publish_datetime, envelope.publish_date)
        pub_dt = (envelope.publish_datetime or pub_date).strip()
        avail_dt = (envelope.available_datetime or pub_dt or ingested_at).strip()
        ext = sanitize_ext(envelope.file_ext)

        # Step 2: Dual-key deduplication & version chain detection
        # 2a. Exact content match within same source_type
        dup_row = self.catalog.find_by_content_hash(envelope.source_type, content_sha, conn=conn)
        dup_reason = "content_sha256"
        if dup_row is None and text_sha:
            dup_row = self.catalog.find_by_text_hash(envelope.source_id, text_sha, conn=conn)
            dup_reason = "text_sha256"

        if dup_row is not None:
            self._enrich_existing(dup_row, envelope, canon_url, orig_url, dedup_key, pub_date, pub_dt, avail_dt, conn)
            if envelope.attachments:
                self._save_attachments(
                    raw_id=dup_row["raw_id"],
                    parent_raw_rel_path=dup_row["raw_rel_path"],
                    attachments=envelope.attachments,
                    ingested_at=ingested_at,
                    conn=conn,
                    skip_existing_sha=True,
                )
            self.catalog.bump_run_counter(run_id, "deduplicated_count", 1, conn=conn)
            return IngestResult(
                status="deduplicated",
                raw_id=dup_row["raw_id"],
                raw_rel_path=dup_row["raw_rel_path"],
                content_sha256=dup_row["content_sha256"],
                version_no=dup_row["version_no"],
                reason=f"Matched existing {dup_reason}",
            )

        # 2b. Same identity (dedup_key or (source_id, canonical_url)) with changed content -> updated_version
        prev_row = self.catalog.find_latest_by_identity(envelope.source_id, dedup_key, canon_url, conn=conn)
        is_update = prev_row is not None
        version_no = (prev_row["version_no"] + 1) if prev_row is not None else 1
        prev_raw_id = prev_row["raw_id"] if prev_row is not None else None

        # Step 3: Immutable storage write (file or jsonl_line for news)
        raw_id = new_ulid("raw")
        working_env = envelope.model_copy(update={"title": cleaned_title, "publish_date": pub_date})
        raw_rel_path = build_raw_rel_path(working_env, content_sha256=content_sha, ingested_at=ingested_at)
        abs_dest = self.resolve_abs_path(raw_rel_path)

        storage_mode: Literal["file", "jsonl_line"] = "file"
        byte_offset = 0
        line_no: int | None = None

        if envelope.source_type == "news":
            storage_mode = "jsonl_line"
            raw_payload_obj: Any
            raw_text = (final_bytes if final_bytes is not None else src_path.read_bytes()).decode("utf-8", errors="replace")  # type: ignore[union-attr]
            if ext == "json":
                try:
                    raw_payload_obj = json.loads(raw_text)
                except Exception:
                    raw_payload_obj = raw_text
            else:
                raw_payload_obj = raw_text

            line_record = {
                "raw_id": raw_id,
                "source_id": envelope.source_id,
                "source_name": envelope.source_name,
                "title": cleaned_title,
                "author_or_org": envelope.author_or_org,
                "publish_datetime": pub_dt,
                "publish_date": pub_date,
                "publish_precision": envelope.publish_precision,
                "available_datetime": avail_dt,
                "ingested_at": ingested_at,
                "canonical_url": canon_url,
                "original_url": orig_url,
                "dedup_key": dedup_key,
                "content_sha256": content_sha,
                "tags": envelope.tags,
                "payload": raw_payload_obj,
                "source_meta": envelope.source_meta,
            }
            encoded_line = (json.dumps(line_record, ensure_ascii=False) + "\n").encode("utf-8")
            abs_dest.parent.mkdir(parents=True, exist_ok=True)
            if jsonl_line_counts is not None:
                cur_lines = jsonl_line_counts.get(raw_rel_path)
                if cur_lines is None:
                    cur_lines = _count_existing_lines(abs_dest)
            else:
                cur_lines = _count_existing_lines(abs_dest)

            with abs_dest.open("ab") as f:
                byte_offset = f.tell()
                f.write(encoded_line)
                f.flush()
            byte_length = len(encoded_line)
            line_no = cur_lines + 1
            if jsonl_line_counts is not None:
                jsonl_line_counts[raw_rel_path] = line_no
        else:
            if not abs_dest.exists():
                if final_bytes is not None:
                    _atomic_write_bytes(abs_dest, final_bytes)
                else:
                    assert src_path is not None
                    _atomic_copy_file(src_path, abs_dest)

        # Step 4: Register in catalog.db + attachments + FTS5
        extra_dict = dict(envelope.source_meta or {})
        if cleaned_title != (envelope.title or "").strip():
            extra_dict.setdefault("original_title", envelope.title)
        if envelope.connector_id:
            extra_dict["connector_id"] = envelope.connector_id
        if envelope.fetch_route:
            extra_dict["fetch_route"] = envelope.fetch_route
        if envelope.http_status is not None:
            extra_dict["http_status"] = envelope.http_status
        if envelope.warnings:
            extra_dict["collector_warnings"] = envelope.warnings
        if envelope.dataset_name:
            extra_dict["dataset_name"] = envelope.dataset_name
        if envelope.account_or_channel:
            extra_dict["account_or_channel"] = envelope.account_or_channel
        if envelope.write_mode == "snapshot_replace":
            extra_dict["write_mode"] = "snapshot_replace"

        search_body = (qres.extracted_text or envelope.search_text or "").strip()
        preview = re.sub(r"\s+", " ", search_body)[:400]
        tags_list = list(dict.fromkeys(str(t).strip() for t in envelope.tags if str(t).strip()))

        if is_update and prev_raw_id:
            self.catalog.mark_not_latest(prev_raw_id, conn=conn)

        self.catalog.insert_raw_item(
            {
                "raw_id": raw_id,
                "source_type": envelope.source_type,
                "source_id": envelope.source_id,
                "source_name": envelope.source_name,
                "title": cleaned_title,
                "author_or_org": (envelope.author_or_org or "").strip(),
                "publish_datetime": pub_dt,
                "publish_date": pub_date,
                "publish_precision": envelope.publish_precision,
                "event_date": (envelope.event_date or "").strip(),
                "available_datetime": avail_dt,
                "ingested_at": ingested_at,
                "external_id": (envelope.external_id or "").strip(),
                "dedup_key": dedup_key,
                "canonical_url": canon_url,
                "original_url": orig_url,
                "content_sha256": content_sha,
                "text_sha256": text_sha,
                "storage_mode": storage_mode,
                "raw_rel_path": raw_rel_path,
                "byte_offset": byte_offset,
                "byte_length": byte_length,
                "line_no": line_no,
                "mime_type": envelope.mime_type,
                "file_ext": ext,
                "version_no": version_no,
                "is_latest": 1,
                "prev_raw_id": prev_raw_id,
                "run_id": run_id,
                "quality_status": qres.quality_status,
                "quality_flags_json": json.dumps(qres.flags, ensure_ascii=False),
                "parse_status": "pending",
                "search_text_preview": preview,
                "tags_json": json.dumps(tags_list, ensure_ascii=False),
                "extra_json": json.dumps(extra_dict, ensure_ascii=False),
            },
            conn=conn,
        )

        self.catalog.upsert_fts(
            raw_id=raw_id,
            title=cleaned_title,
            author_or_org=envelope.author_or_org,
            source_name=envelope.source_name,
            tags_text=" ".join(tags_list),
            body_text=search_body,
            conn=conn,
        )

        if envelope.attachments:
            self._save_attachments(
                raw_id=raw_id,
                parent_raw_rel_path=raw_rel_path,
                attachments=envelope.attachments,
                ingested_at=ingested_at,
                conn=conn,
                skip_existing_sha=False,
            )

        if is_update:
            self.catalog.bump_run_counter(run_id, "updated_count", 1, conn=conn)
            return IngestResult(
                status="updated_version",
                raw_id=raw_id,
                raw_rel_path=raw_rel_path,
                content_sha256=content_sha,
                version_no=version_no,
                reason=f"Updated version {version_no} (prev={prev_raw_id}, write_mode={envelope.write_mode})",
            )

        self.catalog.bump_run_counter(run_id, "created_count", 1, conn=conn)
        return IngestResult(
            status="created",
            raw_id=raw_id,
            raw_rel_path=raw_rel_path,
            content_sha256=content_sha,
            version_no=1,
            reason="",
        )

    def _quarantine_envelope(
        self,
        envelope: RawEnvelope,
        cleaned_title: str,
        canon_url: str,
        raw_bytes: bytes | None,
        src_path: Path | None,
        reason_code: str,
        reason_detail: str,
        ingested_at: str,
        run_id: str | None,
        conn: sqlite3.Connection | None,
    ) -> IngestResult:
        if raw_bytes is not None:
            content_sha = sha256_bytes(raw_bytes)
            byte_size = len(raw_bytes)
        else:
            assert src_path is not None
            content_sha = sha256_file(src_path)
            byte_size = src_path.stat().st_size

        existing_q = self.catalog.find_open_quarantine(envelope.source_id, content_sha, reason_code, conn=conn)
        if existing_q is not None:
            self.catalog.bump_run_counter(run_id, "quarantined_count", 1, conn=conn)
            return IngestResult(
                status="quarantined",
                raw_id=None,
                quarantine_id=existing_q["quarantine_id"],
                raw_rel_path=existing_q["quarantine_rel_path"],
                content_sha256=content_sha,
                version_no=0,
                reason=f"{reason_code}: {reason_detail}",
            )

        quarantine_id = new_ulid("quar")
        quar_rel = build_quarantine_rel_path(
            reason_code=reason_code,
            source_id=envelope.source_id,
            title=cleaned_title,
            content_sha256=content_sha,
            file_ext=envelope.file_ext,
            detected_date=ingested_at[:10],
        )
        abs_quar = self.resolve_abs_path(quar_rel)
        if not abs_quar.exists():
            if raw_bytes is not None:
                _atomic_write_bytes(abs_quar, raw_bytes)
            elif src_path is not None:
                _atomic_copy_file(src_path, abs_quar)

        self.catalog.insert_quarantine(
            {
                "quarantine_id": quarantine_id,
                "run_id": run_id,
                "source_type": envelope.source_type,
                "source_id": envelope.source_id,
                "title": cleaned_title,
                "canonical_url": canon_url,
                "content_sha256": content_sha,
                "quarantine_rel_path": quar_rel,
                "byte_size": byte_size,
                "reason_code": reason_code,
                "reason_detail": reason_detail,
                "detected_at": ingested_at,
                "resolved_status": "open",
            },
            conn=conn,
        )
        self.catalog.bump_run_counter(run_id, "quarantined_count", 1, conn=conn)
        return IngestResult(
            status="quarantined",
            raw_id=None,
            quarantine_id=quarantine_id,
            raw_rel_path=quar_rel,
            content_sha256=content_sha,
            version_no=0,
            reason=f"{reason_code}: {reason_detail}",
        )

    def _enrich_existing(
        self,
        existing: sqlite3.Row,
        envelope: RawEnvelope,
        canon_url: str,
        orig_url: str,
        dedup_key: str,
        pub_date: str,
        pub_dt: str,
        avail_dt: str,
        conn: sqlite3.Connection | None,
    ) -> None:
        """Non-destructively fill empty metadata fields or append channel aliases on dedup hit."""
        updates: dict[str, Any] = {}
        if not existing["author_or_org"] and envelope.author_or_org:
            updates["author_or_org"] = envelope.author_or_org.strip()
        if not existing["publish_date"] and pub_date:
            updates["publish_date"] = pub_date
            updates["publish_datetime"] = pub_dt
            updates["publish_precision"] = envelope.publish_precision
            updates["available_datetime"] = avail_dt
        if not existing["canonical_url"] and canon_url:
            updates["canonical_url"] = canon_url
            updates["original_url"] = orig_url
        if not existing["dedup_key"] and dedup_key:
            updates["dedup_key"] = dedup_key

        old_tags = json.loads(existing["tags_json"] or "[]")
        merged_tags = list(dict.fromkeys([*old_tags, *(t.strip() for t in envelope.tags if t.strip())]))
        if len(merged_tags) > len(old_tags):
            updates["tags_json"] = json.dumps(merged_tags, ensure_ascii=False)

        old_extra = json.loads(existing["extra_json"] or "{}")
        aliases = list(old_extra.get("aliases") or [])
        alias_entry = {"source_id": envelope.source_id, "url": canon_url}
        if (envelope.source_id != existing["source_id"] or (canon_url and canon_url != existing["canonical_url"])) and alias_entry not in aliases:
            aliases.append(alias_entry)
            old_extra["aliases"] = aliases
            updates["extra_json"] = json.dumps(old_extra, ensure_ascii=False)

        if updates:
            self.catalog.enrich_metadata(existing["raw_id"], updates, conn=conn)

    def _save_attachments(
        self,
        raw_id: str,
        parent_raw_rel_path: str,
        attachments: list[AttachmentInput],
        ingested_at: str,
        conn: sqlite3.Connection | None,
        skip_existing_sha: bool = False,
    ) -> None:
        existing_shas: set[str] = set()
        start_seq = 1
        if skip_existing_sha:
            cur = self.catalog.list_attachments(raw_id, conn=conn)
            existing_shas = {a.content_sha256 for a in cur}
            start_seq = len(cur) + 1

        for idx, att in enumerate(attachments, start=start_seq):
            att_bytes, att_path = self._resolve_payload(att.payload)
            if att_bytes is not None:
                att_sha = sha256_bytes(att_bytes)
                att_size = len(att_bytes)
            else:
                assert att_path is not None
                att_sha = sha256_file(att_path)
                att_size = att_path.stat().st_size

            if att_size == 0 or att_sha in existing_shas:
                continue
            existing_shas.add(att_sha)

            att_rel = build_attachment_rel_path(
                parent_raw_rel_path=parent_raw_rel_path,
                raw_id=raw_id,
                seq_no=idx,
                filename=att.filename,
                content_sha256=att_sha,
            )
            abs_att = self.resolve_abs_path(att_rel)
            if not abs_att.exists():
                if att_bytes is not None:
                    _atomic_write_bytes(abs_att, att_bytes)
                else:
                    assert att_path is not None
                    _atomic_copy_file(att_path, abs_att)

            self.catalog.insert_attachment(
                {
                    "attachment_id": new_ulid("att"),
                    "raw_id": raw_id,
                    "kind": att.kind,
                    "rel_path": att_rel,
                    "mime_type": att.mime_type,
                    "byte_size": att_size,
                    "content_sha256": att_sha,
                    "caption": att.caption or "",
                    "seq_no": idx,
                    "created_at": ingested_at,
                },
                conn=conn,
            )

    # --- Pillar 3 Read-Only Consumption & ETL Callback ---
    def iter_pending_for_etl(
        self,
        consumer_name: str,
        consumer_version: str,
        source_types: list[SourceType] | None = None,
        source_ids: list[str] | None = None,
        since_ingested_at: str | None = None,
        only_latest: bool = True,
        limit: int | None = None,
    ) -> Iterator[RawRecord]:
        return self.catalog.iter_pending_for_etl(
            consumer_name=consumer_name,
            consumer_version=consumer_version,
            source_types=source_types,
            source_ids=source_ids,
            since_ingested_at=since_ingested_at,
            only_latest=only_latest,
            limit=limit,
        )

    def get_record(self, raw_id: str) -> RawRecord | None:
        return self.catalog.get_record(raw_id)

    def read_raw_bytes(self, raw_id: str) -> bytes:
        rec = self.catalog.get_record(raw_id)
        if rec is None:
            raise KeyError(f"raw_id not found: {raw_id}")
        abs_path = self.resolve_abs_path(rec.raw_rel_path)
        if not abs_path.is_file():
            raise FileNotFoundError(f"Raw artifact missing on disk: {abs_path}")
        if rec.storage_mode == "jsonl_line":
            with abs_path.open("rb") as f:
                f.seek(rec.byte_offset)
                return f.read(rec.byte_length)
        return abs_path.read_bytes()

    def resolve_abs_path(self, rel_path: str) -> Path:
        safe_rel = ensure_relative_posix(rel_path)
        resolved = (self.data_root / safe_rel).resolve()
        root_resolved = self.data_root.resolve()
        if resolved != root_resolved and root_resolved not in resolved.parents:
            raise ValueError(f"Path escapes DATA_ROOT: {rel_path}")
        return resolved

    def list_attachments(self, raw_id: str) -> list[AttachmentRecord]:
        return self.catalog.list_attachments(raw_id)

    def mark_etl_status(
        self,
        raw_id: str,
        consumer_name: str,
        consumer_version: str,
        status: EtlStatus,
        curated_rel_path: str | None = None,
        extracted_search_text: str | None = None,
        error_message: str = "",
    ) -> None:
        safe_curated = ensure_relative_posix(curated_rel_path, root=self.data_root) if curated_rel_path else None
        self.catalog.mark_etl_status(
            raw_id=raw_id,
            consumer_name=consumer_name,
            consumer_version=consumer_version,
            status=status,
            curated_rel_path=safe_curated,
            extracted_search_text=extracted_search_text,
            error_message=error_message,
        )

    # --- Query convenience wrappers ---
    def search(self, **kwargs: Any) -> dict[str, Any]:
        return self.catalog.search(**kwargs)

    def stats(self) -> dict[str, Any]:
        return self.catalog.stats()
