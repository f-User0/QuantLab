"""Single Source of Truth: Inter-module data contracts between Pillar 1, Pillar 2, and Pillar 3.

Boundaries:
  - Pillar 1 (collectors) constructs `RawEnvelope` and writes ONLY via `RawStorePort`.
  - Pillar 2 (raw_store) implements `RawStorePort`, enforces Quality Gate, dedup,
    immutable raw storage, and exposes read-only `RawRecord` records to Pillar 3.
  - Pillar 3 (curated) consumes `RawRecord` read-only and reports ETL progress /
    extracted full-text back to Pillar 2 via `mark_etl_status`.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Iterable, Iterator, Literal, Protocol, runtime_checkable

from pydantic import BaseModel, ConfigDict, Field

SourceType = Literal["report", "policy", "wechat", "news", "media", "market_data"]
PublishPrecision = Literal["second", "minute", "day", "month", "unknown"]
QualityStatus = Literal["ok", "warn", "quarantined"]
IngestStatus = Literal["created", "deduplicated", "updated_version", "quarantined"]
WriteMode = Literal["append_immutable", "snapshot_replace"]
AttachmentKind = Literal["pdf", "image", "table", "audio", "subtitle", "metadata", "supplement"]
EtlStatus = Literal["processing", "done", "failed", "skipped"]


class AttachmentInput(BaseModel):
    """Auxiliary file attached to a RawEnvelope (e.g., PDF report, WeChat image, Excel annex)."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    kind: AttachmentKind
    filename: str
    mime_type: str
    payload: bytes | Path
    source_url: str = ""
    caption: str = ""


class RawEnvelope(BaseModel):
    """Standard ingestion contract submitted from Pillar 1 (collectors) to Pillar 2 (raw_store)."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    # Identity & provenance
    source_type: SourceType
    source_id: str  # e.g., "pboc_mpr", "em_macro_report", "cls_telegraph", "em_kline"
    source_name: str  # human-readable Chinese/English name
    title: str
    payload: bytes | str | Path  # raw bytes, UTF-8 text, or staging file Path for large files
    mime_type: str
    file_ext: str  # lowercase without dot, e.g., "pdf", "html", "md", "txt", "json", "csv", "xlsx"

    # Dedup & external reference
    external_id: str = ""  # source-native ID (infoCode, BV id, tweet/flash id, etc.)
    dedup_key: str = ""  # optional explicit idempotency key; defaults to f"{source_id}:{external_id}"
    canonical_url: str = ""
    original_url: str = ""
    author_or_org: str = ""

    # Point-in-Time (PIT) time anchors — NEVER fabricate precision
    publish_datetime: str = ""  # "YYYY-MM-DDTHH:MM:SS+08:00" or "YYYY-MM-DD"
    publish_date: str = ""  # "YYYY-MM-DD" (derived automatically from publish_datetime if omitted)
    publish_precision: PublishPrecision = "unknown"
    event_date: str = ""  # optional meeting/stats period date distinct from publication date
    available_datetime: str = ""  # true observable PIT timestamp (falls back to publish_datetime/ingested_at)
    crawl_datetime: str = ""  # ISO-8601 capture timestamp

    # Partition helpers
    dataset_name: str = ""  # recommended for market_data (e.g., "futures_5m", "treasury_yield")
    account_or_channel: str = ""  # recommended for wechat / media subfolder grouping
    write_mode: WriteMode = "append_immutable"

    # Search, tags, attachments & objective source metadata
    search_text: str = ""  # optional plain text for immediate FTS indexing
    tags: list[str] = Field(default_factory=list)
    attachments: list[AttachmentInput] = Field(default_factory=list)
    source_meta: dict[str, Any] = Field(default_factory=dict)

    # Acquisition audit fields
    connector_id: str = ""
    auth_mode: str = "none"
    fetch_route: str = ""
    http_status: int | None = None
    warnings: list[str] = Field(default_factory=list)


class IngestResult(BaseModel):
    """Receipt returned by Pillar 2 after processing a RawEnvelope."""

    status: IngestStatus
    raw_id: str | None = None
    quarantine_id: str | None = None
    raw_rel_path: str | None = None
    content_sha256: str = ""
    version_no: int = 1
    reason: str = ""


class BatchIngestReport(BaseModel):
    """Aggregate summary of a batch ingestion operation."""

    run_id: str
    total_seen: int = 0
    created: int = 0
    deduplicated: int = 0
    updated_version: int = 0
    quarantined: int = 0
    errors: int = 0
    error_samples: list[str] = Field(default_factory=list)


class AttachmentRecord(BaseModel):
    """Persisted attachment metadata stored in catalog.db."""

    attachment_id: str
    raw_id: str
    kind: AttachmentKind
    rel_path: str  # relative POSIX path under DATA_ROOT
    mime_type: str
    byte_size: int
    content_sha256: str
    caption: str = ""
    seq_no: int = 0
    created_at: str = ""


class RawRecord(BaseModel):
    """Read-only view of an ingested raw artifact exposed from Pillar 2 to Pillar 3."""

    raw_id: str
    source_type: SourceType
    source_id: str
    source_name: str
    title: str
    author_or_org: str = ""
    publish_datetime: str = ""
    publish_date: str = ""
    publish_precision: PublishPrecision = "unknown"
    event_date: str = ""
    available_datetime: str = ""
    ingested_at: str = ""
    canonical_url: str = ""
    original_url: str = ""
    dedup_key: str = ""
    content_sha256: str
    text_sha256: str = ""
    storage_mode: Literal["file", "jsonl_line"] = "file"
    raw_rel_path: str  # strict relative POSIX path under DATA_ROOT
    byte_offset: int = 0
    byte_length: int = 0
    line_no: int | None = None
    mime_type: str
    file_ext: str
    version_no: int = 1
    is_latest: bool = True
    quality_status: QualityStatus = "ok"
    parse_status: str = "pending"
    tags: list[str] = Field(default_factory=list)
    extra: dict[str, Any] = Field(default_factory=dict)
    attachments: list[AttachmentRecord] = Field(default_factory=list)


@runtime_checkable
class RawStorePort(Protocol):
    """Protocol implemented by Pillar 2 (`RawStore`) and consumed by Pillar 1 & Pillar 3."""

    # --- Pillar 1 write & dedup/watermark hooks ---
    def start_run(
        self,
        run_type: Literal["crawl", "migrate", "backfill", "manual_import"],
        source_type: str | None = None,
        source_id: str | None = None,
        params: dict[str, Any] | None = None,
    ) -> str: ...

    def finish_run(
        self,
        run_id: str,
        status: Literal["success", "partial", "failed"] = "success",
        summary: dict[str, Any] | None = None,
    ) -> None: ...

    def exists_dedup_key(self, dedup_key: str) -> bool: ...

    def exists_url(self, source_id: str, canonical_url: str) -> bool: ...

    def get_watermark(self, source_id: str) -> str | None: ...

    def ingest(self, envelope: RawEnvelope, run_id: str | None = None) -> IngestResult: ...

    def ingest_batch(
        self,
        envelopes: Iterable[RawEnvelope],
        run_id: str | None = None,
        commit_every: int = 500,
    ) -> BatchIngestReport: ...

    # --- Pillar 3 read-only consumption & status callback hooks ---
    def iter_pending_for_etl(
        self,
        consumer_name: str,
        consumer_version: str,
        source_types: list[SourceType] | None = None,
        source_ids: list[str] | None = None,
        since_ingested_at: str | None = None,
        only_latest: bool = True,
        limit: int | None = None,
    ) -> Iterator[RawRecord]: ...

    def get_record(self, raw_id: str) -> RawRecord | None: ...

    def read_raw_bytes(self, raw_id: str) -> bytes: ...

    def resolve_abs_path(self, rel_path: str) -> Path: ...

    def list_attachments(self, raw_id: str) -> list[AttachmentRecord]: ...

    def mark_etl_status(
        self,
        raw_id: str,
        consumer_name: str,
        consumer_version: str,
        status: EtlStatus,
        curated_rel_path: str | None = None,
        extracted_search_text: str | None = None,
        error_message: str = "",
    ) -> None: ...
