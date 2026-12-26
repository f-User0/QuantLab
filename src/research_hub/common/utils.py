"""Shared utility functions: ULIDs, SHA-256 hashing, URL normalization, relative POSIX paths."""

from __future__ import annotations

import hashlib
import os
import re
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path, PurePosixPath
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

CN_TZ = timezone(timedelta(hours=8))

_CROCKFORD = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
_TRACKING_PARAMS = {
    "utm_source",
    "utm_medium",
    "utm_campaign",
    "utm_term",
    "utm_content",
    "spm",
    "from",
    "isappinstalled",
    "scene",
    "subscene",
    "clicktime",
    "enterid",
    "sessionid",
    "chksm",
    "mpshare",
    "srcid",
    "sharer_sharetime",
    "sharer_shareid",
    "ascene",
    "devicetype",
    "version",
    "lang",
    "exportkey",
    "pass_ticket",
    "wx_header",
}


def now_iso(tz: timezone = CN_TZ) -> str:
    """Return current ISO-8601 timestamp with +08:00 timezone."""
    return datetime.now(tz).isoformat(timespec="seconds")


def new_ulid(prefix: str = "") -> str:
    """Generate a lexicographically sortable ULID-like identifier."""
    ms = int(time.time() * 1000)
    time_chars = []
    for _ in range(10):
        time_chars.append(_CROCKFORD[ms & 31])
        ms >>= 5
    time_part = "".join(reversed(time_chars))

    rand_bytes = int.from_bytes(os.urandom(10), "big")
    rand_chars = []
    for _ in range(16):
        rand_chars.append(_CROCKFORD[rand_bytes & 31])
        rand_bytes >>= 5
    uid = time_part + "".join(reversed(rand_chars))
    return f"{prefix}_{uid}" if prefix else uid


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_text(text: str) -> str:
    norm = re.sub(r"\s+", " ", text.strip())
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()


def sha256_file(path: Path, chunk_size: int = 1024 * 1024) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            chunk = f.read(chunk_size)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def canonicalize_url(url: str | None) -> str:
    """Normalize URLs for deterministic dedup (strips tracking params & volatile WeChat tokens)."""
    if not url:
        return ""
    url = url.strip()
    if not url or url.startswith("file://"):
        return url

    parts = urlsplit(url)
    scheme = parts.scheme.lower() or "https"
    netloc = parts.netloc.lower()
    path = re.sub(r"/{2,}", "/", parts.path)

    query_pairs = parse_qsl(parts.query, keep_blank_values=False)

    # Special normalization for mp.weixin.qq.com URLs
    if netloc == "mp.weixin.qq.com" and path == "/s":
        keep = {k: v for k, v in query_pairs if k in {"__biz", "mid", "idx"}}
        if {"__biz", "mid", "idx"}.issubset(keep):
            filtered = sorted(keep.items())
            return urlunsplit(("https", netloc, path, urlencode(filtered), ""))

    filtered = sorted((k, v) for k, v in query_pairs if k.lower() not in _TRACKING_PARAMS)
    return urlunsplit((scheme, netloc, path, urlencode(filtered), ""))


def ensure_relative_posix(path: Path | str, root: Path | None = None) -> str:
    """Convert path to a strict relative POSIX string (never absolute, never escaping root)."""
    p = Path(path)
    if root is not None and p.is_absolute():
        p = p.resolve().relative_to(root.resolve())
    if p.is_absolute():
        raise ValueError(f"Absolute path forbidden in catalog/curated records: {path}")
    posix = PurePosixPath(*p.parts).as_posix()
    if posix.startswith("..") or posix.startswith("/"):
        raise ValueError(f"Invalid relative path escaping root: {posix}")
    return posix
