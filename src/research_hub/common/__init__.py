"""Shared contracts, configuration, and utilities for Research Hub."""

from .config import HubConfig, load_config
from .contracts import (
    AttachmentInput,
    AttachmentKind,
    AttachmentRecord,
    BatchIngestReport,
    IngestResult,
    IngestStatus,
    PublishPrecision,
    QualityStatus,
    RawEnvelope,
    RawRecord,
    RawStorePort,
    SourceType,
    WriteMode,
)
from .utils import (
    canonicalize_url,
    ensure_relative_posix,
    new_ulid,
    now_iso,
    sha256_bytes,
    sha256_file,
    sha256_text,
)

__all__ = [
    "AttachmentInput",
    "AttachmentKind",
    "AttachmentRecord",
    "BatchIngestReport",
    "HubConfig",
    "IngestResult",
    "IngestStatus",
    "PublishPrecision",
    "QualityStatus",
    "RawEnvelope",
    "RawRecord",
    "RawStorePort",
    "SourceType",
    "WriteMode",
    "canonicalize_url",
    "ensure_relative_posix",
    "load_config",
    "new_ulid",
    "now_iso",
    "sha256_bytes",
    "sha256_file",
    "sha256_text",
]
