"""SQLite WAL + FTS5 (trigram) metadata catalog with short-CJK fallback search."""

from __future__ import annotations

import json
import re
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from research_hub.common.contracts import AttachmentRecord, EtlStatus, RawRecord, SourceType
from research_hub.common.utils import now_iso

SCHEMA_VERSION = 1

_DDL = """
CREATE TABLE IF NOT EXISTS schema_migrations (
    version     INTEGER PRIMARY KEY,
    applied_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ingestion_runs (
    run_id              TEXT PRIMARY KEY,
    run_type            TEXT NOT NULL CHECK (run_type IN ('crawl','migrate','backfill','manual_import')),
    source_type         TEXT,
    source_id           TEXT,
    started_at          TEXT NOT NULL,
    finished_at         TEXT,
    status              TEXT NOT NULL DEFAULT 'running'
                        CHECK (status IN ('running','success','partial','failed')),
    total_seen          INTEGER NOT NULL DEFAULT 0,
    created_count       INTEGER NOT NULL DEFAULT 0,
    deduplicated_count  INTEGER NOT NULL DEFAULT 0,
    updated_count       INTEGER NOT NULL DEFAULT 0,
    quarantined_count   INTEGER NOT NULL DEFAULT 0,
    error_count         INTEGER NOT NULL DEFAULT 0,
    params_json         TEXT NOT NULL DEFAULT '{}',
    summary_json        TEXT NOT NULL DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS raw_items (
    raw_id              TEXT PRIMARY KEY,
    source_type         TEXT NOT NULL CHECK (source_type IN ('report','policy','wechat','news','media','market_data')),
    source_id           TEXT NOT NULL,
    source_name         TEXT NOT NULL,
    title               TEXT NOT NULL,
    author_or_org       TEXT NOT NULL DEFAULT '',

    publish_datetime    TEXT NOT NULL DEFAULT '',
    publish_date        TEXT NOT NULL DEFAULT '',
    publish_precision   TEXT NOT NULL DEFAULT 'unknown'
                        CHECK (publish_precision IN ('second','minute','day','month','unknown')),
    event_date          TEXT NOT NULL DEFAULT '',
    available_datetime  TEXT NOT NULL,
    ingested_at         TEXT NOT NULL,

    external_id         TEXT NOT NULL DEFAULT '',
    dedup_key           TEXT NOT NULL DEFAULT '',
    canonical_url       TEXT NOT NULL DEFAULT '',
    original_url        TEXT NOT NULL DEFAULT '',
    content_sha256      TEXT NOT NULL,
    text_sha256         TEXT NOT NULL DEFAULT '',

    storage_mode        TEXT NOT NULL DEFAULT 'file' CHECK (storage_mode IN ('file','jsonl_line')),
    raw_rel_path        TEXT NOT NULL,
    byte_offset         INTEGER NOT NULL DEFAULT 0,
    byte_length         INTEGER NOT NULL,
    line_no             INTEGER,
    mime_type           TEXT NOT NULL,
    file_ext            TEXT NOT NULL,

    version_no          INTEGER NOT NULL DEFAULT 1,
    is_latest           INTEGER NOT NULL DEFAULT 1 CHECK (is_latest IN (0, 1)),
    prev_raw_id         TEXT REFERENCES raw_items(raw_id),
    run_id              TEXT REFERENCES ingestion_runs(run_id),

    quality_status      TEXT NOT NULL DEFAULT 'ok' CHECK (quality_status IN ('ok','warn','quarantined')),
    quality_flags_json  TEXT NOT NULL DEFAULT '[]',
    parse_status        TEXT NOT NULL DEFAULT 'pending'
                        CHECK (parse_status IN ('pending','parsed','failed','skipped')),

    search_text_preview TEXT NOT NULL DEFAULT '',
    tags_json           TEXT NOT NULL DEFAULT '[]',
    extra_json          TEXT NOT NULL DEFAULT '{}'
);

CREATE INDEX IF NOT EXISTS idx_raw_source_date    ON raw_items(source_type, source_id, publish_date DESC);
CREATE INDEX IF NOT EXISTS idx_raw_publish_date   ON raw_items(publish_date DESC);
CREATE INDEX IF NOT EXISTS idx_raw_ingested_at    ON raw_items(ingested_at DESC);
CREATE INDEX IF NOT EXISTS idx_raw_dedup_key      ON raw_items(dedup_key, is_latest) WHERE dedup_key != '';
CREATE INDEX IF NOT EXISTS idx_raw_canonical_url  ON raw_items(source_id, canonical_url, is_latest) WHERE canonical_url != '';
CREATE INDEX IF NOT EXISTS idx_raw_content_sha    ON raw_items(source_type, content_sha256);
CREATE INDEX IF NOT EXISTS idx_raw_text_sha       ON raw_items(source_id, text_sha256) WHERE text_sha256 != '';
CREATE INDEX IF NOT EXISTS idx_raw_parse_quality  ON raw_items(quality_status, parse_status, is_latest);

CREATE TABLE IF NOT EXISTS attachments (
    attachment_id       TEXT PRIMARY KEY,
    raw_id              TEXT NOT NULL REFERENCES raw_items(raw_id) ON DELETE CASCADE,
    kind                TEXT NOT NULL CHECK (kind IN ('pdf','image','table','audio','subtitle','metadata','supplement')),
    rel_path            TEXT NOT NULL,
    mime_type           TEXT NOT NULL,
    byte_size           INTEGER NOT NULL,
    content_sha256      TEXT NOT NULL,
    caption             TEXT NOT NULL DEFAULT '',
    seq_no              INTEGER NOT NULL DEFAULT 0,
    created_at          TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_att_raw_id ON attachments(raw_id);

CREATE TABLE IF NOT EXISTS quarantine_log (
    quarantine_id       TEXT PRIMARY KEY,
    run_id              TEXT REFERENCES ingestion_runs(run_id),
    source_type         TEXT NOT NULL,
    source_id           TEXT NOT NULL,
    title               TEXT NOT NULL DEFAULT '',
    canonical_url       TEXT NOT NULL DEFAULT '',
    content_sha256      TEXT NOT NULL DEFAULT '',
    quarantine_rel_path TEXT NOT NULL,
    byte_size           INTEGER NOT NULL DEFAULT 0,
    reason_code         TEXT NOT NULL,
    reason_detail       TEXT NOT NULL DEFAULT '',
    detected_at         TEXT NOT NULL,
    resolved_status     TEXT NOT NULL DEFAULT 'open'
                        CHECK (resolved_status IN ('open','reprocessed','discarded'))
);
CREATE INDEX IF NOT EXISTS idx_quar_reason ON quarantine_log(reason_code, resolved_status);
CREATE INDEX IF NOT EXISTS idx_quar_detected ON quarantine_log(detected_at DESC);

CREATE TABLE IF NOT EXISTS etl_checkpoints (
    raw_id              TEXT NOT NULL REFERENCES raw_items(raw_id) ON DELETE CASCADE,
    consumer_name       TEXT NOT NULL,
    consumer_version    TEXT NOT NULL,
    status              TEXT NOT NULL CHECK (status IN ('processing','done','failed','skipped')),
    curated_rel_path    TEXT NOT NULL DEFAULT '',
    error_message       TEXT NOT NULL DEFAULT '',
    updated_at          TEXT NOT NULL,
    PRIMARY KEY (raw_id, consumer_name, consumer_version)
);
CREATE INDEX IF NOT EXISTS idx_etl_consumer_status ON etl_checkpoints(consumer_name, consumer_version, status);

CREATE VIRTUAL TABLE IF NOT EXISTS raw_items_fts USING fts5(
    raw_id UNINDEXED,
    title,
    author_or_org,
    source_name,
    tags_text,
    body_text,
    tokenize = 'trigram'
);
"""


def _highlight_excerpt(text: str, terms: list[str], radius: int = 80) -> str:
    """Build a short highlighted snippet around the first matching query term."""
    clean = re.sub(r"\s+", " ", (text or "").strip())
    if not clean:
        return ""
    low = clean.lower()
    pos = -1
    for term in terms:
        idx = low.find(term.lower())
        if idx != -1 and (pos == -1 or idx < pos):
            pos = idx
    if pos == -1:
        snippet = clean[: radius * 2]
        return snippet + ("..." if len(clean) > radius * 2 else "")
    start = max(0, pos - radius)
    end = min(len(clean), pos + radius + 40)
    snippet = clean[start:end]
    if start > 0:
        snippet = "..." + snippet
    if end < len(clean):
        snippet = snippet + "..."
    for term in terms:
        if term:
            snippet = re.sub(re.escape(term), lambda m: f"<mark>{m.group(0)}</mark>", snippet, flags=re.IGNORECASE)
    return snippet


class CatalogDB:
    """Thread-safe SQLite WAL + FTS5 metadata store."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _open_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=30.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode = WAL")
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA synchronous = NORMAL")
        conn.execute("PRAGMA busy_timeout = 10000")
        return conn

    @contextmanager
    def connect(self, conn: sqlite3.Connection | None = None) -> Iterator[sqlite3.Connection]:
        if conn is not None:
            yield conn
            return
        local_conn = self._open_connection()
        try:
            yield local_conn
            local_conn.commit()
        except Exception:
            local_conn.rollback()
            raise
        finally:
            local_conn.close()

    def _init_db(self) -> None:
        with self.connect() as conn:
            conn.executescript(_DDL)
            cur = conn.execute("SELECT MAX(version) FROM schema_migrations").fetchone()
            cur_ver = cur[0] if cur and cur[0] is not None else 0
            if cur_ver < SCHEMA_VERSION:
                conn.execute(
                    "INSERT OR IGNORE INTO schema_migrations(version, applied_at) VALUES (?, ?)",
                    (SCHEMA_VERSION, now_iso()),
                )

    # --- Runs ---
    def create_run(
        self,
        run_id: str,
        run_type: str,
        source_type: str | None,
        source_id: str | None,
        params: dict[str, Any] | None = None,
    ) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO ingestion_runs(
                    run_id, run_type, source_type, source_id, started_at, status, params_json
                ) VALUES (?, ?, ?, ?, ?, 'running', ?)
                """,
                (run_id, run_type, source_type, source_id, now_iso(), json.dumps(params or {}, ensure_ascii=False)),
            )

    def bump_run_counter(
        self,
        run_id: str | None,
        field: str,
        delta: int = 1,
        conn: sqlite3.Connection | None = None,
    ) -> None:
        if not run_id:
            return
        allowed = {"created_count", "deduplicated_count", "updated_count", "quarantined_count", "error_count"}
        if field not in allowed:
            return
        with self.connect(conn) as c:
            c.execute(
                f"UPDATE ingestion_runs SET total_seen = total_seen + ?, {field} = {field} + ? WHERE run_id = ?",
                (delta, delta, run_id),
            )

    def finish_run(
        self,
        run_id: str,
        status: str = "success",
        summary: dict[str, Any] | None = None,
    ) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                UPDATE ingestion_runs
                SET finished_at = ?, status = ?, summary_json = ?
                WHERE run_id = ?
                """,
                (now_iso(), status, json.dumps(summary or {}, ensure_ascii=False), run_id),
            )

    def list_runs(self, limit: int = 50) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM ingestion_runs ORDER BY started_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["params"] = json.loads(d.pop("params_json") or "{}")
                d["summary"] = json.loads(d.pop("summary_json") or "{}")
                out.append(d)
            return out

    # --- Dedup & lookup helpers ---
    def exists_dedup_key(self, dedup_key: str) -> bool:
        if not dedup_key:
            return False
        with self.connect() as conn:
            row = conn.execute(
                "SELECT 1 FROM raw_items WHERE dedup_key = ? LIMIT 1",
                (dedup_key,),
            ).fetchone()
            return row is not None

    def exists_url(self, source_id: str, canonical_url: str) -> bool:
        if not canonical_url:
            return False
        with self.connect() as conn:
            row = conn.execute(
                "SELECT 1 FROM raw_items WHERE source_id = ? AND canonical_url = ? LIMIT 1",
                (source_id, canonical_url),
            ).fetchone()
            return row is not None

    def get_watermark(self, source_id: str) -> str | None:
        with self.connect() as conn:
            row = conn.execute(
                """
                SELECT MAX(CASE WHEN publish_datetime != '' THEN publish_datetime ELSE publish_date END) AS wm
                FROM raw_items
                WHERE source_id = ? AND is_latest = 1 AND (publish_datetime != '' OR publish_date != '')
                """,
                (source_id,),
            ).fetchone()
            return row["wm"] if row and row["wm"] else None

    def find_by_content_hash(
        self,
        source_type: str,
        content_sha256: str,
        conn: sqlite3.Connection | None = None,
    ) -> sqlite3.Row | None:
        with self.connect(conn) as c:
            return c.execute(
                """
                SELECT * FROM raw_items
                WHERE source_type = ? AND content_sha256 = ?
                ORDER BY is_latest DESC, version_no DESC
                LIMIT 1
                """,
                (source_type, content_sha256),
            ).fetchone()

    def find_by_text_hash(
        self,
        source_id: str,
        text_sha256: str,
        conn: sqlite3.Connection | None = None,
    ) -> sqlite3.Row | None:
        if not text_sha256:
            return None
        with self.connect(conn) as c:
            return c.execute(
                """
                SELECT * FROM raw_items
                WHERE source_id = ? AND text_sha256 = ? AND is_latest = 1
                LIMIT 1
                """,
                (source_id, text_sha256),
            ).fetchone()

    def find_latest_by_identity(
        self,
        source_id: str,
        dedup_key: str,
        canonical_url: str,
        conn: sqlite3.Connection | None = None,
    ) -> sqlite3.Row | None:
        with self.connect(conn) as c:
            if dedup_key:
                row = c.execute(
                    "SELECT * FROM raw_items WHERE dedup_key = ? AND is_latest = 1 LIMIT 1",
                    (dedup_key,),
                ).fetchone()
                if row is not None:
                    return row
            if canonical_url:
                return c.execute(
                    """
                    SELECT * FROM raw_items
                    WHERE source_id = ? AND canonical_url = ? AND is_latest = 1
                    LIMIT 1
                    """,
                    (source_id, canonical_url),
                ).fetchone()
            return None

    # --- Insert & Update ---
    def insert_raw_item(self, row_dict: dict[str, Any], conn: sqlite3.Connection | None = None) -> None:
        cols = list(row_dict.keys())
        placeholders = ", ".join("?" for _ in cols)
        col_sql = ", ".join(cols)
        with self.connect(conn) as c:
            c.execute(f"INSERT INTO raw_items({col_sql}) VALUES ({placeholders})", [row_dict[k] for k in cols])

    def mark_not_latest(self, raw_id: str, conn: sqlite3.Connection | None = None) -> None:
        with self.connect(conn) as c:
            c.execute("UPDATE raw_items SET is_latest = 0 WHERE raw_id = ?", (raw_id,))

    def enrich_metadata(
        self,
        raw_id: str,
        updates: dict[str, Any],
        conn: sqlite3.Connection | None = None,
    ) -> None:
        if not updates:
            return
        allowed = {
            "author_or_org",
            "publish_datetime",
            "publish_date",
            "publish_precision",
            "event_date",
            "available_datetime",
            "canonical_url",
            "original_url",
            "external_id",
            "dedup_key",
            "tags_json",
            "extra_json",
            "search_text_preview",
        }
        filtered = {k: v for k, v in updates.items() if k in allowed}
        if not filtered:
            return
        set_clause = ", ".join(f"{k} = ?" for k in filtered)
        with self.connect(conn) as c:
            c.execute(
                f"UPDATE raw_items SET {set_clause} WHERE raw_id = ?",
                [*filtered.values(), raw_id],
            )

    def upsert_fts(
        self,
        raw_id: str,
        title: str,
        author_or_org: str,
        source_name: str,
        tags_text: str,
        body_text: str,
        conn: sqlite3.Connection | None = None,
    ) -> None:
        capped_body = (body_text or "")[:100_000]
        with self.connect(conn) as c:
            c.execute("DELETE FROM raw_items_fts WHERE raw_id = ?", (raw_id,))
            c.execute(
                """
                INSERT INTO raw_items_fts(raw_id, title, author_or_org, source_name, tags_text, body_text)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (raw_id, title or "", author_or_org or "", source_name or "", tags_text or "", capped_body),
            )

    def insert_attachment(self, att: dict[str, Any], conn: sqlite3.Connection | None = None) -> None:
        cols = list(att.keys())
        with self.connect(conn) as c:
            c.execute(
                f"INSERT INTO attachments({', '.join(cols)}) VALUES ({', '.join('?' for _ in cols)})",
                [att[k] for k in cols],
            )

    def list_attachments(self, raw_id: str, conn: sqlite3.Connection | None = None) -> list[AttachmentRecord]:
        with self.connect(conn) as c:
            rows = c.execute(
                "SELECT * FROM attachments WHERE raw_id = ? ORDER BY seq_no ASC, created_at ASC",
                (raw_id,),
            ).fetchall()
            return [AttachmentRecord(**dict(r)) for r in rows]

    def insert_quarantine(self, record: dict[str, Any], conn: sqlite3.Connection | None = None) -> None:
        cols = list(record.keys())
        with self.connect(conn) as c:
            c.execute(
                f"INSERT INTO quarantine_log({', '.join(cols)}) VALUES ({', '.join('?' for _ in cols)})",
                [record[k] for k in cols],
            )

    def find_open_quarantine(
        self,
        source_id: str,
        content_sha256: str,
        reason_code: str,
        conn: sqlite3.Connection | None = None,
    ) -> sqlite3.Row | None:
        with self.connect(conn) as c:
            return c.execute(
                """
                SELECT * FROM quarantine_log
                WHERE source_id = ? AND content_sha256 = ? AND reason_code = ? AND resolved_status = 'open'
                LIMIT 1
                """,
                (source_id, content_sha256, reason_code),
            ).fetchone()

    def list_quarantine(
        self,
        reason_code: str | None = None,
        resolved_status: str | None = None,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []
        if reason_code:
            clauses.append("reason_code = ?")
            params.append(reason_code)
        if resolved_status:
            clauses.append("resolved_status = ?")
            params.append(resolved_status)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        with self.connect() as conn:
            rows = conn.execute(
                f"SELECT * FROM quarantine_log {where} ORDER BY detected_at DESC LIMIT ?",
                [*params, limit],
            ).fetchall()
            return [dict(r) for r in rows]

    def resolve_quarantine(self, quarantine_id: str, resolved_status: str) -> bool:
        if resolved_status not in ("open", "reprocessed", "discarded"):
            raise ValueError(f"Invalid resolved_status: {resolved_status}")
        with self.connect() as conn:
            cur = conn.execute(
                "UPDATE quarantine_log SET resolved_status = ? WHERE quarantine_id = ?",
                (resolved_status, quarantine_id),
            )
            return cur.rowcount > 0

    # --- Record hydration & ETL checkpoints ---
    def _row_to_record(self, row: sqlite3.Row, attachments: list[AttachmentRecord] | None = None) -> RawRecord:
        d = dict(row)
        return RawRecord(
            raw_id=d["raw_id"],
            source_type=d["source_type"],
            source_id=d["source_id"],
            source_name=d["source_name"],
            title=d["title"],
            author_or_org=d["author_or_org"],
            publish_datetime=d["publish_datetime"],
            publish_date=d["publish_date"],
            publish_precision=d["publish_precision"],
            event_date=d["event_date"],
            available_datetime=d["available_datetime"],
            ingested_at=d["ingested_at"],
            canonical_url=d["canonical_url"],
            original_url=d["original_url"],
            dedup_key=d["dedup_key"],
            content_sha256=d["content_sha256"],
            text_sha256=d["text_sha256"],
            storage_mode=d["storage_mode"],
            raw_rel_path=d["raw_rel_path"],
            byte_offset=d["byte_offset"],
            byte_length=d["byte_length"],
            line_no=d["line_no"],
            mime_type=d["mime_type"],
            file_ext=d["file_ext"],
            version_no=d["version_no"],
            is_latest=bool(d["is_latest"]),
            quality_status=d["quality_status"],
            parse_status=d["parse_status"],
            tags=json.loads(d["tags_json"] or "[]"),
            extra=json.loads(d["extra_json"] or "{}"),
            attachments=attachments if attachments is not None else [],
        )

    def get_record(self, raw_id: str) -> RawRecord | None:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM raw_items WHERE raw_id = ?", (raw_id,)).fetchone()
            if row is None:
                return None
            atts = self.list_attachments(raw_id, conn=conn)
            return self._row_to_record(row, atts)

    def get_curated_paths_map(self) -> dict[str, str]:
        """Return latest curated_rel_path per raw_id for dual-link rendering."""
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT raw_id, curated_rel_path
                FROM etl_checkpoints
                WHERE status = 'done' AND curated_rel_path != ''
                ORDER BY updated_at ASC
                """
            ).fetchall()
            return {r["raw_id"]: r["curated_rel_path"] for r in rows}

    def get_etl_checkpoints(self, raw_id: str) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM etl_checkpoints WHERE raw_id = ? ORDER BY updated_at DESC",
                (raw_id,),
            ).fetchall()
            return [dict(r) for r in rows]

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
        clauses = [
            "r.quality_status IN ('ok', 'warn')",
            "NOT EXISTS (SELECT 1 FROM etl_checkpoints e WHERE e.raw_id = r.raw_id AND e.consumer_name = ? AND e.consumer_version = ? AND e.status = 'done')",
        ]
        params: list[Any] = [consumer_name, consumer_version]
        if only_latest:
            clauses.append("r.is_latest = 1")
        if source_types:
            clauses.append(f"r.source_type IN ({', '.join('?' for _ in source_types)})")
            params.extend(source_types)
        if source_ids:
            clauses.append(f"r.source_id IN ({', '.join('?' for _ in source_ids)})")
            params.extend(source_ids)
        if since_ingested_at:
            clauses.append("r.ingested_at >= ?")
            params.append(since_ingested_at)

        sql = f"""
            SELECT r.*
            FROM raw_items r
            WHERE {' AND '.join(clauses)}
            ORDER BY r.ingested_at ASC, r.raw_id ASC
        """
        if limit is not None:
            sql += " LIMIT ?"
            params.append(limit)

        with self.connect() as conn:
            rows = conn.execute(sql, params).fetchall()
            records: list[RawRecord] = []
            for r in rows:
                atts = self.list_attachments(r["raw_id"], conn=conn)
                records.append(self._row_to_record(r, atts))
        yield from records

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
        now = now_iso()
        parse_map = {
            "done": "parsed",
            "failed": "failed",
            "skipped": "skipped",
            "processing": "pending",
        }
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM raw_items WHERE raw_id = ?", (raw_id,)).fetchone()
            if row is None:
                raise KeyError(f"raw_id not found: {raw_id}")

            conn.execute(
                """
                INSERT INTO etl_checkpoints(
                    raw_id, consumer_name, consumer_version, status, curated_rel_path, error_message, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(raw_id, consumer_name, consumer_version) DO UPDATE SET
                    status = excluded.status,
                    curated_rel_path = CASE
                        WHEN excluded.curated_rel_path != '' THEN excluded.curated_rel_path
                        ELSE etl_checkpoints.curated_rel_path
                    END,
                    error_message = excluded.error_message,
                    updated_at = excluded.updated_at
                """,
                (raw_id, consumer_name, consumer_version, status, curated_rel_path or "", error_message or "", now),
            )
            conn.execute(
                "UPDATE raw_items SET parse_status = ? WHERE raw_id = ?",
                (parse_map[status], raw_id),
            )
            if extracted_search_text and extracted_search_text.strip():
                tags = json.loads(row["tags_json"] or "[]")
                tags_text = " ".join(str(t) for t in tags)
                self.upsert_fts(
                    raw_id=raw_id,
                    title=row["title"],
                    author_or_org=row["author_or_org"],
                    source_name=row["source_name"],
                    tags_text=tags_text,
                    body_text=extracted_search_text,
                    conn=conn,
                )
                if not (row["search_text_preview"] or "").strip():
                    preview = re.sub(r"\s+", " ", extracted_search_text.strip())[:400]
                    conn.execute(
                        "UPDATE raw_items SET search_text_preview = ? WHERE raw_id = ?",
                        (preview, raw_id),
                    )

    # --- Search (FTS5 trigram + automatic 1-2 char CJK fallback) ---
    def search(
        self,
        q: str = "",
        source_type: str | None = None,
        source_id: str | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
        file_ext: str | None = None,
        quality_status: str | None = None,
        parse_status: str | None = None,
        tag: str | None = None,
        only_latest: bool = True,
        limit: int = 50,
        offset: int = 0,
    ) -> dict[str, Any]:
        base_clauses: list[str] = []
        base_params: list[Any] = []

        if only_latest:
            base_clauses.append("r.is_latest = 1")
        if source_type:
            base_clauses.append("r.source_type = ?")
            base_params.append(source_type)
        if source_id:
            base_clauses.append("r.source_id = ?")
            base_params.append(source_id)
        if date_from:
            base_clauses.append("r.publish_date >= ?")
            base_params.append(date_from)
        if date_to:
            base_clauses.append("r.publish_date <= ? AND r.publish_date != ''")
            base_params.append(date_to)
        if file_ext:
            base_clauses.append("r.file_ext = ?")
            base_params.append(file_ext.lower().lstrip("."))
        if quality_status:
            base_clauses.append("r.quality_status = ?")
            base_params.append(quality_status)
        if parse_status:
            base_clauses.append("r.parse_status = ?")
            base_params.append(parse_status)
        if tag:
            base_clauses.append("r.tags_json LIKE ?")
            base_params.append(f'%"{tag}"%')

        terms = [t for t in re.split(r"\s+", (q or "").strip()) if t]
        use_fts = bool(terms) and all(len(t) >= 3 for t in terms)

        with self.connect() as conn:
            curated_map = self.get_curated_paths_map()

            if use_fts:
                fts_query = " AND ".join('"' + t.replace('"', '""') + '"' for t in terms)
                where_parts = ["raw_items_fts MATCH ?", *base_clauses]
                where_sql = " AND ".join(where_parts)
                count_params = [fts_query, *base_params]

                total = conn.execute(
                    f"""
                    SELECT COUNT(*) AS cnt
                    FROM raw_items_fts
                    JOIN raw_items r ON r.raw_id = raw_items_fts.raw_id
                    WHERE {where_sql}
                    """,
                    count_params,
                ).fetchone()["cnt"]

                rows = conn.execute(
                    f"""
                    SELECT
                        r.*,
                        snippet(raw_items_fts, 5, '<mark>', '</mark>', '...', 24) AS fts_snippet,
                        bm25(raw_items_fts) AS rank_score
                    FROM raw_items_fts
                    JOIN raw_items r ON r.raw_id = raw_items_fts.raw_id
                    WHERE {where_sql}
                    ORDER BY rank_score ASC, r.publish_date DESC, r.ingested_at DESC
                    LIMIT ? OFFSET ?
                    """,
                    [*count_params, limit, offset],
                ).fetchall()
                search_mode = "fts5_trigram"
            elif terms:
                # Short-term fallback (1-2 char CJK or mixed short tokens)
                # Avoid O(N^2) LEFT JOIN on unindexed FTS5 raw_id: scan FTS5 body_text once in O(N)
                fts_conds = " AND ".join("body_text LIKE ?" for _ in terms)
                fts_params = [f"%{t}%" for t in terms]
                body_match_ids = [
                    row[0]
                    for row in conn.execute(
                        f"SELECT raw_id FROM raw_items_fts WHERE {fts_conds}",
                        fts_params,
                    ).fetchall()
                ]

                meta_clauses: list[str] = []
                meta_params: list[Any] = []
                for t in terms:
                    pat = f"%{t}%"
                    meta_clauses.append(
                        "(r.title LIKE ? OR r.author_or_org LIKE ? OR r.source_name LIKE ? "
                        "OR r.tags_json LIKE ? OR r.search_text_preview LIKE ?)"
                    )
                    meta_params.extend([pat, pat, pat, pat, pat])
                meta_expr = " AND ".join(meta_clauses)

                if body_match_ids:
                    conn.execute("CREATE TEMP TABLE IF NOT EXISTS _tmp_fts_hits (raw_id TEXT PRIMARY KEY)")
                    conn.execute("DELETE FROM _tmp_fts_hits")
                    conn.executemany(
                        "INSERT OR IGNORE INTO _tmp_fts_hits(raw_id) VALUES (?)",
                        [(rid,) for rid in body_match_ids],
                    )
                    match_expr = f"(({meta_expr}) OR r.raw_id IN (SELECT raw_id FROM _tmp_fts_hits))"
                else:
                    match_expr = f"({meta_expr})"

                where_parts = [*base_clauses, match_expr]
                where_sql = " AND ".join(where_parts)
                all_params = [*base_params, *meta_params]

                total = conn.execute(
                    f"SELECT COUNT(*) AS cnt FROM raw_items r WHERE {where_sql}",
                    all_params,
                ).fetchone()["cnt"]

                rows = conn.execute(
                    f"""
                    SELECT r.*
                    FROM raw_items r
                    WHERE {where_sql}
                    ORDER BY r.publish_date DESC, r.ingested_at DESC
                    LIMIT ? OFFSET ?
                    """,
                    [*all_params, limit, offset],
                ).fetchall()
                search_mode = "like_fallback"
            else:
                where_sql = f"WHERE {' AND '.join(base_clauses)}" if base_clauses else ""
                total = conn.execute(
                    f"SELECT COUNT(*) AS cnt FROM raw_items r {where_sql}",
                    base_params,
                ).fetchone()["cnt"]
                rows = conn.execute(
                    f"""
                    SELECT r.*
                    FROM raw_items r
                    {where_sql}
                    ORDER BY r.publish_date DESC, r.ingested_at DESC
                    LIMIT ? OFFSET ?
                    """,
                    [*base_params, limit, offset],
                ).fetchall()
                search_mode = "browse"

            items: list[dict[str, Any]] = []
            for r in rows:
                d = dict(r)
                fts_snippet = d.pop("fts_snippet", None)
                fts_body = d.pop("fts_body", None)
                d.pop("rank_score", None)
                d["tags"] = json.loads(d.pop("tags_json") or "[]")
                d["extra"] = json.loads(d.pop("extra_json") or "{}")
                d["quality_flags"] = json.loads(d.pop("quality_flags_json") or "[]")
                d["is_latest"] = bool(d["is_latest"])
                d["curated_rel_path"] = curated_map.get(d["raw_id"], "")
                if fts_snippet and "<mark>" in fts_snippet:
                    d["snippet"] = fts_snippet
                elif terms:
                    d["snippet"] = _highlight_excerpt(fts_body or d.get("search_text_preview") or d["title"], terms)
                else:
                    d["snippet"] = (d.get("search_text_preview") or "")[:220]
                items.append(d)

        return {
            "total": total,
            "limit": limit,
            "offset": offset,
            "mode": search_mode,
            "items": items,
        }

    # --- Aggregated statistics ---
    def stats(self) -> dict[str, Any]:
        with self.connect() as conn:
            totals = conn.execute(
                """
                SELECT
                    COUNT(*) AS total_items,
                    COALESCE(SUM(byte_length), 0) AS total_bytes,
                    SUM(CASE WHEN parse_status = 'parsed' THEN 1 ELSE 0 END) AS parsed_items,
                    SUM(CASE WHEN quality_status = 'warn' THEN 1 ELSE 0 END) AS warn_items,
                    MIN(NULLIF(publish_date, '')) AS min_date,
                    MAX(NULLIF(publish_date, '')) AS max_date
                FROM raw_items
                WHERE is_latest = 1
                """
            ).fetchone()

            by_type = [
                dict(r)
                for r in conn.execute(
                    """
                    SELECT
                        source_type,
                        COUNT(*) AS count,
                        COALESCE(SUM(byte_length), 0) AS bytes,
                        SUM(CASE WHEN parse_status = 'parsed' THEN 1 ELSE 0 END) AS parsed,
                        MIN(NULLIF(publish_date, '')) AS min_date,
                        MAX(NULLIF(publish_date, '')) AS max_date
                    FROM raw_items
                    WHERE is_latest = 1
                    GROUP BY source_type
                    ORDER BY count DESC
                    """
                ).fetchall()
            ]

            by_source = [
                dict(r)
                for r in conn.execute(
                    """
                    SELECT
                        source_type,
                        source_id,
                        MAX(source_name) AS source_name,
                        COUNT(*) AS count,
                        COALESCE(SUM(byte_length), 0) AS bytes,
                        SUM(CASE WHEN parse_status = 'parsed' THEN 1 ELSE 0 END) AS parsed,
                        MIN(NULLIF(publish_date, '')) AS min_date,
                        MAX(NULLIF(publish_date, '')) AS max_date,
                        MAX(ingested_at) AS last_ingested_at
                    FROM raw_items
                    WHERE is_latest = 1
                    GROUP BY source_type, source_id
                    ORDER BY source_type ASC, count DESC
                    """
                ).fetchall()
            ]

            by_month = [
                dict(r)
                for r in conn.execute(
                    """
                    SELECT
                        CASE WHEN publish_date != '' THEN substr(publish_date, 1, 7) ELSE 'unknown' END AS month,
                        COUNT(*) AS count,
                        COALESCE(SUM(byte_length), 0) AS bytes
                    FROM raw_items
                    WHERE is_latest = 1
                    GROUP BY month
                    ORDER BY month DESC
                    """
                ).fetchall()
            ]

            quarantine_open = conn.execute(
                "SELECT COUNT(*) AS cnt FROM quarantine_log WHERE resolved_status = 'open'"
            ).fetchone()["cnt"]
            quarantine_total = conn.execute("SELECT COUNT(*) AS cnt FROM quarantine_log").fetchone()["cnt"]
            quarantine_by_reason = [
                dict(r)
                for r in conn.execute(
                    """
                    SELECT reason_code, COUNT(*) AS count
                    FROM quarantine_log
                    GROUP BY reason_code
                    ORDER BY count DESC
                    """
                ).fetchall()
            ]

            att_stats = conn.execute(
                "SELECT COUNT(*) AS count, COALESCE(SUM(byte_size), 0) AS bytes FROM attachments"
            ).fetchone()

        return {
            "total_items": totals["total_items"] or 0,
            "total_bytes": totals["total_bytes"] or 0,
            "parsed_items": totals["parsed_items"] or 0,
            "warn_items": totals["warn_items"] or 0,
            "min_date": totals["min_date"] or "",
            "max_date": totals["max_date"] or "",
            "attachments_count": att_stats["count"] or 0,
            "attachments_bytes": att_stats["bytes"] or 0,
            "quarantine_open": quarantine_open or 0,
            "quarantine_total": quarantine_total or 0,
            "quarantine_by_reason": quarantine_by_reason,
            "by_type": by_type,
            "by_source": by_source,
            "by_month": by_month,
        }

    def list_all_latest_items(self) -> list[dict[str, Any]]:
        """Fetch all latest raw_items for static Markdown view generation."""
        with self.connect() as conn:
            curated_map = self.get_curated_paths_map()
            rows = conn.execute(
                """
                SELECT * FROM raw_items
                WHERE is_latest = 1
                ORDER BY publish_date DESC, publish_datetime DESC, ingested_at DESC
                """
            ).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["tags"] = json.loads(d.pop("tags_json") or "[]")
                d["extra"] = json.loads(d.pop("extra_json") or "{}")
                d["quality_flags"] = json.loads(d.pop("quality_flags_json") or "[]")
                d["curated_rel_path"] = curated_map.get(d["raw_id"], "")
                out.append(d)
            return out
