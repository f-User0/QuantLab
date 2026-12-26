"""Smoke tests for shared common contracts, config, and utilities."""

from pathlib import Path

import pytest

from research_hub.common import (
    RawEnvelope,
    canonicalize_url,
    ensure_relative_posix,
    load_config,
    new_ulid,
    sha256_bytes,
    sha256_text,
)


def test_ulid_and_hashes() -> None:
    u1 = new_ulid("raw")
    u2 = new_ulid("raw")
    assert u1.startswith("raw_")
    assert u1 != u2
    assert len(sha256_bytes(b"hello")) == 64
    assert sha256_text("  a   b ") == sha256_text("a b")


def test_canonicalize_url() -> None:
    u = "https://mp.weixin.qq.com/s?__biz=MzA=&mid=123&idx=1&chksm=abc&scene=21#rd"
    assert canonicalize_url(u) == "https://mp.weixin.qq.com/s?__biz=MzA%3D&idx=1&mid=123"
    u2 = "https://example.com/a?utm_source=x&id=9&spm=1"
    assert canonicalize_url(u2) == "https://example.com/a?id=9"


def test_ensure_relative_posix(tmp_path: Path) -> None:
    sub = tmp_path / "raw" / "report" / "test.pdf"
    assert ensure_relative_posix(sub, root=tmp_path) == "raw/report/test.pdf"
    with pytest.raises(ValueError):
        ensure_relative_posix(Path("/etc/passwd"))


def test_config_and_envelope(tmp_path: Path) -> None:
    cfg = load_config(data_root=tmp_path)
    cfg.ensure_dirs()
    assert cfg.inbox_dir.is_dir()
    assert cfg.raw_dir.is_dir()
    assert cfg.curated_dir.is_dir()

    env = RawEnvelope(
        source_type="report",
        source_id="local_inbox",
        source_name="本地研报收件箱",
        title="测试研报",
        payload=b"%PDF-1.4\n%%EOF",
        mime_type="application/pdf",
        file_ext="pdf",
        publish_datetime="2026-07-01",
        publish_precision="day",
    )
    assert env.source_type == "report"
