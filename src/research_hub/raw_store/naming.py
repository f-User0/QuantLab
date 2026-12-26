"""Filename sanitization, dirty-suffix stripping, and 6-source-type raw path partitioning."""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import PurePosixPath
from typing import Sequence

from research_hub.common.contracts import PublishPrecision, RawEnvelope
from research_hub.common.utils import ensure_relative_posix

_INVALID_CHARS = re.compile(r'[\\/:*?"<>|\r\n\t\x00-\x1f]+')
_MULTI_SEP = re.compile(r"[_\s]+")
_DATE_RE = re.compile(r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})")
_DATETIME_HM_RE = re.compile(r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})[T\s](\d{1,2}):(\d{2})")
_COMPACT_DATE_RE = re.compile(r"^(\d{4})(\d{2})(\d{2})$")

DEFAULT_DIRTY_TITLE_PATTERNS: tuple[str, ...] = (
    r"_?【发现报告[^】]*】",
    r"_?\[发现报告[^\]]*\]",
    r"_?fxbaogao\.com",
    r"_?慧博投研资讯",
    r"_?萝卜投研",
    r"(?:_|\s)+副本(?:\(\d+\))?$",
    r"\(\d+\)$",
)


def clean_title(title: str, extra_patterns: Sequence[str] | None = None) -> str:
    """Strip common aggregator watermarks and duplicate suffixes from titles."""
    text = (title or "").strip()
    if not text:
        return "untitled"
    patterns = extra_patterns if extra_patterns is not None else DEFAULT_DIRTY_TITLE_PATTERNS
    for pat in patterns:
        text = re.sub(pat, "", text, flags=re.IGNORECASE).strip()
    text = re.sub(r"[_\s]+$", "", text).strip()
    text = re.sub(r"\s+", " ", text)
    return text or "untitled"


def slugify(text: str, maxlen: int = 48, fallback: str = "untitled") -> str:
    """Create a filesystem-safe, human-readable slug preserving CJK and ASCII chars."""
    cleaned = clean_title(text)
    s = _INVALID_CHARS.sub("_", cleaned)
    s = _MULTI_SEP.sub("_", s).strip("._- ")
    if len(s) > maxlen:
        s = s[:maxlen].rstrip("._- ")
    return s or fallback


def sanitize_ext(ext: str) -> str:
    s = (ext or "bin").strip().lower().lstrip(".")
    s = re.sub(r"[^a-z0-9]", "", s)
    return s or "bin"


def derive_publish_date(publish_datetime: str = "", publish_date: str = "") -> str:
    """Extract normalized YYYY-MM-DD publish_date without fabricating missing parts."""
    for candidate in (publish_date, publish_datetime):
        val = (candidate or "").strip()
        if not val:
            continue
        m = _DATE_RE.search(val)
        if m:
            y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
            if 1900 <= y <= 2100 and 1 <= mo <= 12 and 1 <= d <= 31:
                return f"{y:04d}-{mo:02d}-{d:02d}"
        m2 = _COMPACT_DATE_RE.match(val)
        if m2:
            return f"{m2.group(1)}-{m2.group(2)}-{m2.group(3)}"
    return ""


def infer_year_month(publish_date: str, fallback_iso: str = "") -> tuple[str, str]:
    """Return (YYYY, MM) partition strings from publish_date or fallback timestamp."""
    if publish_date and len(publish_date) >= 7 and publish_date[:4].isdigit():
        return publish_date[:4], publish_date[5:7]
    if fallback_iso:
        d = derive_publish_date(fallback_iso)
        if d:
            return d[:4], d[5:7]
    return "unknown", "00"


def pub_prefix(
    publish_datetime: str = "",
    publish_date: str = "",
    publish_precision: PublishPrecision = "unknown",
) -> str:
    """Format filename date prefix honestly according to publish_precision."""
    if publish_precision in ("minute", "second") and publish_datetime:
        m = _DATETIME_HM_RE.search(publish_datetime)
        if m:
            y, mo, d, hh, mm = (int(m.group(i)) for i in range(1, 6))
            return f"{y:04d}{mo:02d}{d:02d}-{hh:02d}{mm:02d}"
    d_str = derive_publish_date(publish_datetime, publish_date)
    if d_str:
        return d_str.replace("-", "")
    return "00000000"


def build_raw_rel_path(
    envelope: RawEnvelope,
    content_sha256: str,
    ingested_at: str = "",
) -> str:
    """Compute strict relative POSIX path under DATA_ROOT for all 6 source_types."""
    sha8 = content_sha256[:8]
    ext = sanitize_ext(envelope.file_ext)
    src_id = slugify(envelope.source_id, maxlen=40, fallback="unknown_source").lower()
    p_date = derive_publish_date(envelope.publish_datetime, envelope.publish_date)
    year, month = infer_year_month(p_date, ingested_at or envelope.crawl_datetime)
    prefix = pub_prefix(envelope.publish_datetime, p_date, envelope.publish_precision)
    title_slug = slugify(envelope.title, maxlen=48)

    if envelope.source_type == "news":
        day_name = p_date if p_date else (derive_publish_date(ingested_at) or datetime.now().strftime("%Y-%m-%d"))
        rel = PurePosixPath("raw", "news", src_id, year, month, f"{day_name}.jsonl")
        return ensure_relative_posix(rel.as_posix())

    if envelope.source_type == "report":
        org_slug = slugify(envelope.author_or_org, maxlen=20, fallback="") if envelope.author_or_org else ""
        if org_slug and not title_slug.startswith(org_slug):
            fname = f"{prefix}_{org_slug}_{title_slug}_{sha8}.{ext}"
        else:
            fname = f"{prefix}_{title_slug}_{sha8}.{ext}"
        rel = PurePosixPath("raw", "report", src_id, year, month, fname)
        return ensure_relative_posix(rel.as_posix())

    if envelope.source_type == "policy":
        fname = f"{prefix}_{title_slug}_{sha8}.{ext}"
        rel = PurePosixPath("raw", "policy", src_id, year, fname)
        return ensure_relative_posix(rel.as_posix())

    if envelope.source_type == "wechat":
        account = envelope.account_or_channel or envelope.author_or_org or src_id
        acct_slug = slugify(account, maxlen=32, fallback="unknown_account")
        fname = f"{prefix}_{title_slug}_{sha8}.{ext}"
        rel = PurePosixPath("raw", "wechat", acct_slug, year, month, fname)
        return ensure_relative_posix(rel.as_posix())

    if envelope.source_type == "media":
        channel = slugify(envelope.account_or_channel or envelope.author_or_org or "general", maxlen=32, fallback="general")
        ext_id_slug = slugify(envelope.external_id, maxlen=20, fallback="") if envelope.external_id else ""
        if ext_id_slug:
            fname = f"{prefix}_{title_slug}_{ext_id_slug}_{sha8}.{ext}"
        else:
            fname = f"{prefix}_{title_slug}_{sha8}.{ext}"
        rel = PurePosixPath("raw", "media", src_id, channel, year, fname)
        return ensure_relative_posix(rel.as_posix())

    # market_data
    dataset = slugify(envelope.dataset_name or "general", maxlen=36, fallback="general").lower()
    is_ref = any(k in dataset for k in ("dict", "calendar", "reference", "indicator"))
    sub = "reference" if is_ref else year
    fname = f"{prefix}_{title_slug}_{sha8}.{ext}"
    rel = PurePosixPath("raw", "market_data", src_id, dataset, sub, fname)
    return ensure_relative_posix(rel.as_posix())


def build_attachment_rel_path(
    parent_raw_rel_path: str,
    raw_id: str,
    seq_no: int,
    filename: str,
    content_sha256: str,
) -> str:
    """Compute attachment path inside sibling _assets/<raw_id>/ folder."""
    parent_dir = PurePosixPath(parent_raw_rel_path).parent
    p = PurePosixPath(filename)
    ext = sanitize_ext(p.suffix)
    stem = slugify(p.stem, maxlen=36, fallback=f"att_{seq_no:03d}")
    fname = f"{seq_no:03d}_{stem}_{content_sha256[:8]}.{ext}"
    rel = parent_dir / "_assets" / raw_id / fname
    return ensure_relative_posix(rel.as_posix())


def build_quarantine_rel_path(
    reason_code: str,
    source_id: str,
    title: str,
    content_sha256: str,
    file_ext: str,
    detected_date: str | None = None,
) -> str:
    """Compute relative POSIX path under quarantine/<YYYY-MM-DD>/<reason_code>/."""
    day = detected_date or datetime.now().strftime("%Y-%m-%d")
    rc = slugify(reason_code, maxlen=32, fallback="unknown_reason").lower()
    src = slugify(source_id, maxlen=24, fallback="unknown").lower()
    slug = slugify(title, maxlen=36, fallback="untitled")
    ext = sanitize_ext(file_ext)
    sha8 = (content_sha256 or "00000000")[:8]
    rel = PurePosixPath("quarantine", day, rc, f"{src}_{slug}_{sha8}.{ext}")
    return ensure_relative_posix(rel.as_posix())
