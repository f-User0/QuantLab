"""Quality Gate: pre-ingestion validation, anti-crawl stub detection, and UTF-8 normalization."""

from __future__ import annotations

import csv
import io
import json
import re
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
from pypdf import PdfReader

from research_hub.common.config import HubConfig
from research_hub.common.contracts import QualityStatus, RawEnvelope
from research_hub.common.utils import sha256_text
from research_hub.raw_store.naming import derive_publish_date, sanitize_ext

TEXT_EXTS = {
    "txt",
    "md",
    "markdown",
    "html",
    "htm",
    "json",
    "jsonl",
    "csv",
    "tsv",
    "srt",
    "vtt",
    "xml",
    "yaml",
    "yml",
}

BINARY_EXTS = {
    "pdf",
    "xlsx",
    "xls",
    "parquet",
    "jpg",
    "jpeg",
    "png",
    "webp",
    "gif",
    "mp3",
    "m4a",
    "wav",
    "mp4",
    "zip",
}

_HTML_TAG_RE = re.compile(r"<script[^>]*>.*?</script>|<style[^>]*>.*?</style>|<[^>]+>", re.I | re.S)
_CTRL_CHAR_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_PUNCT_SPACE_RE = re.compile(r"[\s\W_]+", re.U)


@dataclass
class QualityResult:
    passed: bool
    quality_status: QualityStatus
    reason_code: str = ""
    reason_detail: str = ""
    flags: list[str] = field(default_factory=list)
    normalized_bytes: bytes | None = None
    extracted_text: str = ""
    text_sha256: str = ""


class QualityGate:
    """Enforces 6 pre-ingestion quality checks driven by configs/quality_rules.yaml."""

    def __init__(self, config: HubConfig | None = None, rules_path: Path | None = None) -> None:
        self.rules: dict[str, Any] = self._load_rules(config, rules_path)
        if config is not None:
            mc = self.rules.setdefault("min_chars", {})
            mc["wechat"] = config.quality.min_chars_wechat
            mc["policy"] = config.quality.min_chars_policy
            mc["news"] = config.quality.min_chars_news
            self.rules["max_garble_ratio"] = config.quality.max_garble_ratio

    @staticmethod
    def _load_rules(config: HubConfig | None, rules_path: Path | None) -> dict[str, Any]:
        candidates: list[Path] = []
        if rules_path is not None:
            candidates.append(rules_path)
        if config is not None:
            candidates.append(config.configs_dir / "quality_rules.yaml")
        for p in candidates:
            if p.is_file():
                with p.open("r", encoding="utf-8") as f:
                    return yaml.safe_load(f) or {}
        return {
            "junk_filenames": [".DS_Store", "Thumbs.db", "desktop.ini"],
            "junk_path_prefixes": ["__MACOSX", "~$", "._"],
            "min_chars": {"wechat": 60, "policy": 60, "news": 12, "media": 10, "report": 0, "market_data": 0},
            "max_garble_ratio": 0.03,
            "max_control_char_ratio": 0.02,
            "wechat_stub_markers": ["微信扫一扫使用小程序", "轻点两下取消赞", "轻点两下取消在看", "微信扫一扫可打开此内容"],
            "wechat_stub_noise_tokens": [
                "【正文】", "知道了", "微信扫一扫使用小程序", "取消", "允许", "×", "分析",
                "微信扫一扫可打开此内容，使用完整服务", "视频", "小程序", "赞", "轻点两下取消赞",
                "在看", "轻点两下取消在看", "分享", "留言", "收藏", "听过",
            ],
            "wechat_stub_max_net_chars": 80,
            "generic_anti_crawl_markers": [
                "环境异常", "请完成验证", "该内容已被发布者删除", "此内容因违规无法查看",
                "403 Forbidden", "Access Denied", "Too Many Requests",
            ],
            "generic_anti_crawl_max_net_chars": 120,
        }

    def check(self, envelope: RawEnvelope, raw_bytes: bytes | None = None, file_path: Path | None = None) -> QualityResult:
        """Run all 6 Quality Gate rules against a RawEnvelope and its bytes/path."""
        ext = sanitize_ext(envelope.file_ext)
        flags: list[str] = []

        # 1. System junk & empty file interception
        title_or_name = (envelope.title or "").strip()
        orig_name = file_path.name if file_path is not None else ""
        junk_names = set(self.rules.get("junk_filenames") or [])
        junk_prefixes = tuple(self.rules.get("junk_path_prefixes") or [])
        for name in (title_or_name, orig_name):
            if not name:
                continue
            if name in junk_names or any(name.startswith(pref) or f"/{pref}" in name for pref in junk_prefixes):
                return QualityResult(
                    passed=False,
                    quality_status="quarantined",
                    reason_code="junk_file",
                    reason_detail=f"System/temporary junk file rejected: {name}",
                )

        byte_size = file_path.stat().st_size if (file_path is not None and raw_bytes is None) else len(raw_bytes or b"")
        if byte_size == 0:
            return QualityResult(
                passed=False,
                quality_status="quarantined",
                reason_code="empty_file",
                reason_detail="Payload size is 0 bytes",
            )

        is_text = ext in TEXT_EXTS or (envelope.mime_type or "").startswith("text/")
        if ext in BINARY_EXTS:
            is_text = False

        # Branch A: Binary formats (PDF / XLSX / Images / Parquet / Audio) — NEVER mutate bytes
        if not is_text:
            return self._check_binary(envelope, ext, raw_bytes, file_path, flags)

        # Branch B: Text formats — UTF-8 BOM stripping, LF normalization, garble & stub checks
        data = raw_bytes if raw_bytes is not None else file_path.read_bytes()  # type: ignore[union-attr]
        return self._check_text(envelope, ext, data, flags)

    def _check_binary(
        self,
        envelope: RawEnvelope,
        ext: str,
        raw_bytes: bytes | None,
        file_path: Path | None,
        flags: list[str],
    ) -> QualityResult:
        if ext == "pdf":
            return self._check_pdf(envelope, raw_bytes, file_path, flags)
        if ext == "xlsx":
            return self._check_xlsx(envelope, raw_bytes, file_path, flags)

        self._append_soft_warnings(envelope, flags)
        status: QualityStatus = "warn" if flags else "ok"
        search_txt = (envelope.search_text or "").strip()
        return QualityResult(
            passed=True,
            quality_status=status,
            flags=flags,
            normalized_bytes=None,
            extracted_text=search_txt,
            text_sha256=sha256_text(search_txt) if search_txt else "",
        )

    def _check_pdf(
        self,
        envelope: RawEnvelope,
        raw_bytes: bytes | None,
        file_path: Path | None,
        flags: list[str],
    ) -> QualityResult:
        if file_path is not None and raw_bytes is None:
            with file_path.open("rb") as f:
                head = f.read(16)
                f.seek(max(0, file_path.stat().st_size - 2048))
                tail = f.read(2048)
        else:
            buf = raw_bytes or b""
            head = buf[:16]
            tail = buf[-2048:]

        if not head.startswith(b"%PDF-"):
            return QualityResult(
                passed=False,
                quality_status="quarantined",
                reason_code="corrupt_pdf",
                reason_detail=f"Missing %PDF- magic header (got {head[:12]!r})",
            )
        if b"%%EOF" not in tail:
            return QualityResult(
                passed=False,
                quality_status="quarantined",
                reason_code="corrupt_pdf",
                reason_detail="Missing %%EOF trailer in PDF",
            )
        try:
            stream: Any = file_path if (file_path is not None and raw_bytes is None) else io.BytesIO(raw_bytes or b"")
            reader = PdfReader(stream)
            num_pages = len(reader.pages)
            if num_pages < 1:
                return QualityResult(
                    passed=False,
                    quality_status="quarantined",
                    reason_code="corrupt_pdf",
                    reason_detail="PDF has 0 pages",
                )
            # Lightweight check on first 2 pages to detect scan-only PDFs for Pillar 3 OCR hint
            sample_text = ""
            for page in reader.pages[:2]:
                try:
                    sample_text += (page.extract_text() or "").strip()
                except Exception:
                    pass
            if len(sample_text.strip()) < 20:
                flags.append("pdf_no_text_layer")
        except Exception as exc:
            return QualityResult(
                passed=False,
                quality_status="quarantined",
                reason_code="corrupt_pdf",
                reason_detail=f"PDF parse error: {exc}",
            )

        self._append_soft_warnings(envelope, flags)
        status: QualityStatus = "warn" if flags else "ok"
        search_txt = (envelope.search_text or "").strip()
        return QualityResult(
            passed=True,
            quality_status=status,
            flags=flags,
            normalized_bytes=None,
            extracted_text=search_txt,
            text_sha256=sha256_text(search_txt) if search_txt else "",
        )

    def _check_xlsx(
        self,
        envelope: RawEnvelope,
        raw_bytes: bytes | None,
        file_path: Path | None,
        flags: list[str],
    ) -> QualityResult:
        head = raw_bytes[:4] if raw_bytes is not None else file_path.open("rb").read(4)  # type: ignore[union-attr]
        if head != b"PK\x03\x04":
            return QualityResult(
                passed=False,
                quality_status="quarantined",
                reason_code="corrupt_xlsx",
                reason_detail="XLSX does not start with ZIP magic PK\\x03\\x04",
            )
        try:
            src: Any = file_path if (file_path is not None and raw_bytes is None) else io.BytesIO(raw_bytes or b"")
            with zipfile.ZipFile(src, "r") as zf:
                names = set(zf.namelist())
                if "xl/workbook.xml" not in names:
                    return QualityResult(
                        passed=False,
                        quality_status="quarantined",
                        reason_code="corrupt_xlsx",
                        reason_detail="ZIP archive missing xl/workbook.xml",
                    )
        except Exception as exc:
            return QualityResult(
                passed=False,
                quality_status="quarantined",
                reason_code="corrupt_xlsx",
                reason_detail=f"Invalid XLSX zip structure: {exc}",
            )

        self._append_soft_warnings(envelope, flags)
        status: QualityStatus = "warn" if flags else "ok"
        return QualityResult(
            passed=True,
            quality_status=status,
            flags=flags,
            normalized_bytes=None,
            extracted_text=(envelope.search_text or "").strip(),
        )

    def _check_text(
        self,
        envelope: RawEnvelope,
        ext: str,
        raw_bytes: bytes,
        flags: list[str],
    ) -> QualityResult:
        # Strip UTF-8 BOM if present
        had_bom = raw_bytes.startswith(b"\xef\xbb\xbf")
        payload_no_bom = raw_bytes[3:] if had_bom else raw_bytes
        if had_bom:
            flags.append("bom_stripped")

        # Decode UTF-8 (fallback to GB18030 if strict UTF-8 fails, then normalize to UTF-8)
        text: str | None = None
        try:
            text = payload_no_bom.decode("utf-8")
        except UnicodeDecodeError:
            try:
                text = payload_no_bom.decode("gb18030")
                flags.append("transcoded_from_gb18030")
            except UnicodeDecodeError:
                text = payload_no_bom.decode("utf-8", errors="replace")

        # Normalize CRLF -> LF
        normalized_text = text.replace("\r\n", "\n").replace("\r", "\n")

        # Garble & control char ratio checks
        total_len = max(len(normalized_text), 1)
        garble_ratio = normalized_text.count("\ufffd") / total_len
        max_garble = float(self.rules.get("max_garble_ratio", 0.03))
        if garble_ratio > max_garble:
            return QualityResult(
                passed=False,
                quality_status="quarantined",
                reason_code="encoding_garbled",
                reason_detail=f"Replacement character ratio {garble_ratio:.2%} exceeds {max_garble:.2%}",
            )

        ctrl_count = len(_CTRL_CHAR_RE.findall(normalized_text))
        ctrl_ratio = ctrl_count / total_len
        max_ctrl = float(self.rules.get("max_control_char_ratio", 0.02))
        if ctrl_ratio > max_ctrl:
            return QualityResult(
                passed=False,
                quality_status="quarantined",
                reason_code="encoding_garbled",
                reason_detail=f"Control character ratio {ctrl_ratio:.2%} exceeds {max_ctrl:.2%}",
            )

        # Structured text integrity checks (JSON / JSONL / CSV)
        if ext == "json":
            try:
                parsed = json.loads(normalized_text)
            except Exception as exc:
                return QualityResult(
                    passed=False,
                    quality_status="quarantined",
                    reason_code="corrupt_json",
                    reason_detail=f"Invalid JSON: {exc}",
                )
            plain_for_check = self._extract_json_text(parsed)
        elif ext == "jsonl":
            non_empty_lines = [ln for ln in normalized_text.splitlines() if ln.strip()]
            if not non_empty_lines:
                return QualityResult(
                    passed=False,
                    quality_status="quarantined",
                    reason_code="empty_file",
                    reason_detail="JSONL contains no records",
                )
            sample_texts: list[str] = []
            for idx, ln in enumerate(non_empty_lines[:50]):
                try:
                    obj = json.loads(ln)
                    sample_texts.append(self._extract_json_text(obj))
                except Exception as exc:
                    return QualityResult(
                        passed=False,
                        quality_status="quarantined",
                        reason_code="corrupt_json",
                        reason_detail=f"Invalid JSONL at line {idx + 1}: {exc}",
                    )
            plain_for_check = "\n".join(sample_texts)
        elif ext == "csv":
            head_low = normalized_text[:256].lstrip().lower()
            if head_low.startswith("<html") or head_low.startswith("<!doctype"):
                return QualityResult(
                    passed=False,
                    quality_status="quarantined",
                    reason_code="corrupt_csv",
                    reason_detail="CSV payload starts with HTML tag",
                )
            try:
                reader = csv.reader(io.StringIO(normalized_text))
                header = next(reader, None)
                if not header or not any(cell.strip() for cell in header):
                    return QualityResult(
                        passed=False,
                        quality_status="quarantined",
                        reason_code="corrupt_csv",
                        reason_detail="CSV has empty header row",
                    )
            except Exception as exc:
                return QualityResult(
                    passed=False,
                    quality_status="quarantined",
                    reason_code="corrupt_csv",
                    reason_detail=f"CSV parse failed: {exc}",
                )
            plain_for_check = (envelope.search_text or "").strip() or normalized_text[:4000]
        elif ext in ("html", "htm"):
            plain_for_check = _HTML_TAG_RE.sub(" ", normalized_text)
            plain_for_check = re.sub(r"\s+", " ", plain_for_check).strip()
        else:
            plain_for_check = normalized_text

        # Anti-crawl & WeChat 325B stub detection (applicable to content types)
        if envelope.source_type in ("wechat", "policy", "news", "media"):
            stub_err = self._detect_anti_crawl_stub(plain_for_check)
            if stub_err is not None:
                return stub_err

        # Minimum effective characters check
        min_chars_map = self.rules.get("min_chars") or {}
        min_chars = int(min_chars_map.get(envelope.source_type, 0))
        if min_chars > 0:
            effective_text = self._strip_front_matter(plain_for_check)
            effective_len = len(re.sub(r"\s+", "", effective_text))
            if effective_len < min_chars:
                return QualityResult(
                    passed=False,
                    quality_status="quarantined",
                    reason_code="too_short",
                    reason_detail=f"Effective text length {effective_len} < minimum {min_chars} for {envelope.source_type}",
                )

        self._append_soft_warnings(envelope, flags)
        normalized_bytes = normalized_text.encode("utf-8")
        # Only report normalized_bytes if normalization changed something or for consistent writing
        search_txt = (envelope.search_text or "").strip() or plain_for_check
        # Don't flag bom_stripped as a 'warn' quality issue; warn only for real data-quality gaps
        warn_flags = [f for f in flags if f not in ("bom_stripped", "transcoded_from_gb18030")]
        status: QualityStatus = "warn" if warn_flags else "ok"
        return QualityResult(
            passed=True,
            quality_status=status,
            flags=flags,
            normalized_bytes=normalized_bytes,
            extracted_text=search_txt,
            text_sha256=sha256_text(plain_for_check) if plain_for_check.strip() else "",
        )

    def _detect_anti_crawl_stub(self, text: str) -> QualityResult | None:
        # 1. WeChat anti-crawl stub fingerprint
        wc_markers = self.rules.get("wechat_stub_markers") or []
        hits = [m for m in wc_markers if m in text]
        if len(hits) >= 2:
            cleaned = text
            for tok in self.rules.get("wechat_stub_noise_tokens") or []:
                cleaned = cleaned.replace(tok, "")
            net_chars = len(_PUNCT_SPACE_RE.sub("", cleaned))
            max_net = int(self.rules.get("wechat_stub_max_net_chars", 80))
            if net_chars <= max_net:
                return QualityResult(
                    passed=False,
                    quality_status="quarantined",
                    reason_code="wechat_anti_crawl_stub",
                    reason_detail=f"Matched WeChat stub markers {hits[:3]} with net chars={net_chars}",
                )

        # 2. Generic anti-crawl / deleted page templates
        gen_markers = self.rules.get("generic_anti_crawl_markers") or []
        max_gen = int(self.rules.get("generic_anti_crawl_max_net_chars", 120))
        net_total = len(_PUNCT_SPACE_RE.sub("", text))
        for m in gen_markers:
            if m in text and net_total <= max_gen:
                return QualityResult(
                    passed=False,
                    quality_status="quarantined",
                    reason_code="anti_crawl_stub",
                    reason_detail=f"Matched anti-crawl/deleted marker '{m}' with net chars={net_total}",
                )
        return None

    @staticmethod
    def _strip_front_matter(text: str) -> str:
        if text.startswith("---\n"):
            end = text.find("\n---\n", 4)
            if end != -1:
                return text[end + 5 :]
        return text

    @staticmethod
    def _extract_json_text(obj: Any) -> str:
        if isinstance(obj, str):
            return obj
        if isinstance(obj, dict):
            parts = []
            for key in ("title", "content", "body", "text", "summary", "digest", "brief"):
                val = obj.get(key)
                if isinstance(val, str) and val.strip():
                    parts.append(val.strip())
            if parts:
                return "\n".join(parts)
            return json.dumps(obj, ensure_ascii=False)[:4000]
        if isinstance(obj, list):
            return json.dumps(obj[:20], ensure_ascii=False)[:4000]
        return str(obj)

    @staticmethod
    def _append_soft_warnings(envelope: RawEnvelope, flags: list[str]) -> None:
        if not derive_publish_date(envelope.publish_datetime, envelope.publish_date):
            flags.append("missing_publish_date")
        if envelope.source_type in ("report", "wechat") and not (envelope.author_or_org or "").strip():
            flags.append("missing_author")
