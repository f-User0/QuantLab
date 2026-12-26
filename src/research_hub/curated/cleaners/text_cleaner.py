"""General text cleaning: OpenCC t2s, paragraph dedup, HTML/Excel/Subtitle extraction."""

from __future__ import annotations

import hashlib
import html as html_lib
import json
import re
import unicodedata
from pathlib import Path
from typing import Any

from bs4 import BeautifulSoup
from opencc import OpenCC

from research_hub.curated.schemas import ExtractedTable

_OPENCC_T2S: OpenCC | None = None

_MULTINL = re.compile(r"\n{3,}")
_BOILERPLATE_LINE = re.compile(
    r"(?:请务必阅读.*(?:免责声明|法律声明|重要声明)|"
    r"本报告(?:仅供|版权归|由).*所有|"
    r"分析师承诺|执业证书编号|SAC\s*执业证书|"
    r"fxbaogao\.com|发现报告|"
    r"^(?:扫码关注|点击上方蓝字|长按二维码|阅读原文|免责声明)[:：]?\s*$)",
    re.IGNORECASE,
)
_VTT_TIMING = re.compile(
    r"(?P<s>\d{1,2}:\d{2}:\d{2}[.,]\d{3})\s*-->\s*(?P<e>\d{1,2}:\d{2}:\d{2}[.,]\d{3})"
)
_SRT_INDEX = re.compile(r"^\d+$")
_TRANSITION = re.compile(
    r"^(?:首先|其次|再次|另外|此外|与此同时|然而|但是|不过|因此|所以|那么|接下来|"
    r"最后|总之|总的来说|换句话说|第一|第二|第三|第四|关于|至于|从.+来看)"
)
_SENTENCE_SPLIT = re.compile(r"(?<=[。！？!?])")
_DEFAULT_HTML_SELECTORS = [
    "#js_content",
    "#UCAP-CONTENT",
    "#zoom",
    ".TRS_Editor",
    ".mw-parser-output",
    ".article-content",
    ".pages_content",
    "article",
    "main",
]


def _get_opencc() -> OpenCC:
    global _OPENCC_T2S
    if _OPENCC_T2S is None:
        _OPENCC_T2S = OpenCC("t2s")
    return _OPENCC_T2S


def to_simplified_chinese(text: str) -> tuple[str, bool]:
    """Convert Traditional Chinese to Simplified Chinese via OpenCC (t2s).

    Returns (converted_text, changed_flag).
    """
    if not text:
        return "", False
    converted = _get_opencc().convert(text)
    return converted, (converted != text)


def _norm_compare(s: str) -> str:
    return re.sub(r"[\s\W_]+", "", s or "")


def deduplicate_paragraphs(text: str, window: int = 4) -> tuple[str, int]:
    """Remove exact and near-exact duplicate paragraphs (fixes 12371 repeated lead paragraphs).

    Checks each paragraph against the previous `window` kept paragraphs:
    - Exact normalized match -> drop.
    - Lead-sentence containment (shorter paragraph >= 25 chars fully contained inside a
      neighboring longer paragraph within the first 6 paragraphs) -> keep the longer one.
    """
    if not text:
        return "", 0
    raw_paras = [p.strip() for p in re.split(r"\n+", text.replace("\r\n", "\n")) if p.strip()]
    kept: list[str] = []
    kept_norms: list[str] = []
    removed = 0

    for idx, para in enumerate(raw_paras):
        n = _norm_compare(para)
        if not n:
            continue
        recent = kept_norms[-window:]
        if n in recent:
            removed += 1
            continue

        # Handle lead-paragraph duplication where a shorter caption/lead repeats a full paragraph
        if idx < 8 and len(n) >= 20:
            replaced = False
            skipped = False
            for j in range(max(0, len(kept_norms) - window), len(kept_norms)):
                prev_n = kept_norms[j]
                if len(prev_n) >= 20 and n in prev_n:
                    skipped = True
                    removed += 1
                    break
                if len(prev_n) >= 20 and prev_n in n:
                    kept[j] = para
                    kept_norms[j] = n
                    removed += 1
                    replaced = True
                    break
            if skipped or replaced:
                continue

        kept.append(para)
        kept_norms.append(n)

    return "\n\n".join(kept), removed


def strip_boilerplate_lines(text: str) -> tuple[str, int]:
    """Strip common research disclaimer / watermark / running boilerplate lines."""
    if not text:
        return "", 0
    out: list[str] = []
    removed = 0
    for line in text.replace("\r\n", "\n").split("\n"):
        stripped = line.strip()
        if stripped and _BOILERPLATE_LINE.search(stripped) and len(stripped) < 160:
            removed += 1
            continue
        out.append(line)
    cleaned = _MULTINL.sub("\n\n", "\n".join(out)).strip()
    return cleaned, removed


def clean_general_text(
    text: str,
    *,
    convert_trad: bool = True,
    dedup_paras: bool = True,
    strip_boilerplate: bool = True,
) -> tuple[str, dict[str, Any]]:
    """Run unified cleaning pipeline on plain text/markdown body."""
    cleaned = (text or "").replace("\r\n", "\n").replace("\r", "\n").replace("\u200b", "")
    trad_applied = False
    if convert_trad:
        cleaned, trad_applied = to_simplified_chinese(cleaned)
    boilerplate_removed = 0
    if strip_boilerplate:
        cleaned, boilerplate_removed = strip_boilerplate_lines(cleaned)
    dedup_removed = 0
    if dedup_paras:
        cleaned, dedup_removed = deduplicate_paragraphs(cleaned)
    cleaned = _MULTINL.sub("\n\n", cleaned).strip()
    return cleaned, {
        "trad_to_simp_applied": trad_applied,
        "boilerplate_lines_removed": boilerplate_removed,
        "dedup_paragraphs_removed": dedup_removed,
    }


def extract_html_body(
    raw_html: bytes | str,
    *,
    selectors: list[str] | None = None,
    min_len: int = 80,
    convert_trad: bool = True,
) -> tuple[str, dict[str, Any]]:
    """Extract clean article body from HTML via longest-text candidate container + dedup."""
    soup = BeautifulSoup(raw_html, "lxml")
    for tag in soup(["script", "style", "noscript", "iframe", "header", "footer", "nav"]):
        tag.decompose()

    best = ""
    for sel in selectors or _DEFAULT_HTML_SELECTORS:
        for node in soup.select(sel):
            t = node.get_text("\n", strip=True)
            if len(t) > len(best):
                best = t
    if len(best) < min_len:
        for node in soup.find_all(["div", "article", "td", "section"]):
            t = node.get_text("\n", strip=True)
            if len(t) > len(best):
                best = t
    if not best:
        best = soup.get_text("\n", strip=True)

    return clean_general_text(best, convert_trad=convert_trad, dedup_paras=True, strip_boilerplate=True)


def _escape_md_cell(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if isinstance(value, float) and not value.is_integer():
            return f"{value:.3f}"
        return str(value)
    s = str(value).replace("\r", " ").replace("\n", " ").strip()
    return s.replace("|", "\\|")


def rows_to_markdown_table(headers: list[str], rows: list[list[str]]) -> str:
    if not headers:
        return ""
    col_n = len(headers)
    norm_headers = [_escape_md_cell(h) or f"col_{i+1}" for i, h in enumerate(headers)]
    lines = [
        "| " + " | ".join(norm_headers) + " |",
        "| " + " | ".join(["---"] * col_n) + " |",
    ]
    for r in rows:
        padded = list(r[:col_n]) + [""] * max(0, col_n - len(r))
        lines.append("| " + " | ".join(_escape_md_cell(c) for c in padded) + " |")
    return "\n".join(lines)


def excel_to_tables(
    xlsx_path: Path | str,
    *,
    max_header_scan_rows: int = 5,
    max_rows_per_sheet: int | None = None,
) -> list[ExtractedTable]:
    """Pure Excel table parser with merged-cell title-row auto-detection (inherited from DM).

    Picks the header row among the first `max_header_scan_rows` rows that has the
    highest number of distinct non-empty cell values, avoiding false positives on
    merged banner rows like '数据来源：DM...'.
    """
    import openpyxl

    path = Path(xlsx_path)
    wb = openpyxl.load_workbook(str(path), data_only=True, read_only=True)
    tables: list[ExtractedTable] = []
    try:
        for sheet_idx, ws in enumerate(wb.worksheets, start=1):
            raw_rows = list(ws.iter_rows(values_only=True))
            if not raw_rows:
                continue

            def _distinct_count(row: tuple[Any, ...]) -> int:
                return len({str(v).strip() for v in (row or ()) if v is not None and str(v).strip()})

            scan_n = min(max_header_scan_rows, len(raw_rows))
            head_idx = max(range(scan_n), key=lambda i: _distinct_count(raw_rows[i]))
            raw_header = raw_rows[head_idx]
            keep_cols = [i for i, v in enumerate(raw_header) if v is not None and str(v).strip()]
            if not keep_cols:
                continue

            headers = [str(raw_header[i]).strip() for i in keep_cols]
            data_rows: list[list[str]] = []
            for r in raw_rows[head_idx + 1 :]:
                if not any(v not in (None, "") for v in (r or ())):
                    continue
                vals = [_escape_md_cell(r[i] if i < len(r) else "") for i in keep_cols]
                data_rows.append(vals)
                if max_rows_per_sheet and len(data_rows) >= max_rows_per_sheet:
                    break

            md = rows_to_markdown_table(headers, data_rows)
            tables.append(
                ExtractedTable(
                    table_id=f"xlsx_s{sheet_idx}_{ws.title}",
                    pdf_page=sheet_idx,
                    caption=ws.title,
                    headers=headers,
                    rows=data_rows,
                    markdown=md,
                    parse_tier="tier1_table",
                )
            )
    finally:
        wb.close()
    return tables


def _content_fingerprint(text: str) -> str:
    """Hash of content characters excluding punctuation and layout whitespace."""
    chars = []
    for ch in text:
        cat = unicodedata.category(ch)
        if cat.startswith(("P", "Z", "C")):
            continue
        chars.append(ch.lower())
    return hashlib.sha256("".join(chars).encode("utf-8")).hexdigest()


def verify_content_preserved(raw_text: str, processed_text: str) -> tuple[bool, str, str]:
    """Verify strict character conservation (no dropped/added/altered content chars)."""
    h_in = _content_fingerprint(raw_text)
    h_out = _content_fingerprint(processed_text)
    return (h_in == h_out), h_in, h_out


def clean_subtitle_text(
    payload: bytes | str,
    *,
    ext: str = "vtt",
    target_paragraph_chars: int = 260,
    maximum_paragraph_chars: int = 500,
    convert_trad: bool = True,
) -> tuple[str, dict[str, Any]]:
    """Parse VTT/SRT/JSON3 subtitles, deduplicate rolling captions, and paragraph cleanly."""
    raw_bytes = payload.encode("utf-8") if isinstance(payload, str) else payload
    segments: list[str] = []

    if ext.lower() == "json3" or raw_bytes.lstrip().startswith(b"{"):
        data = json.loads(raw_bytes.decode("utf-8-sig"))
        for ev in data.get("events", []):
            txt = "".join(seg.get("utf8", "") for seg in ev.get("segs", []))
            txt = re.sub(r"<[^>]+>", "", html_lib.unescape(txt)).replace("\u200b", "")
            txt = re.sub(r"\s+", " ", txt).strip()
            if txt and (not segments or segments[-1] != txt):
                segments.append(txt)
    else:
        lines = raw_bytes.decode("utf-8-sig", errors="replace").replace("\r", "").split("\n")
        for line in lines:
            s = line.strip()
            if not s or s.upper().startswith("WEBVTT") or s.startswith("NOTE"):
                continue
            if _VTT_TIMING.search(s) or _SRT_INDEX.fullmatch(s):
                continue
            s = re.sub(r"<[^>]+>", "", html_lib.unescape(s)).replace("\u200b", "")
            s = re.sub(r"\s+", " ", s).strip()
            if s and (not segments or segments[-1] != s):
                segments.append(s)

    joined_raw = "".join(segments)
    trad_applied = False
    if convert_trad:
        joined_norm, trad_applied = to_simplified_chinese(joined_raw)
    else:
        joined_norm = joined_raw

    # Sentence-based paragraph grouping with transition cue awareness
    sentences = [s.strip() for s in _SENTENCE_SPLIT.split(joined_norm) if s.strip()]
    paragraphs: list[str] = []
    buf: list[str] = []
    buf_len = 0
    for sent in sentences:
        if buf and (
            buf_len + len(sent) > maximum_paragraph_chars
            or (buf_len >= target_paragraph_chars and _TRANSITION.match(sent))
        ):
            paragraphs.append("".join(buf))
            buf = [sent]
            buf_len = len(sent)
        else:
            buf.append(sent)
            buf_len += len(sent)
    if buf:
        paragraphs.append("".join(buf))

    out_text = "\n\n".join(paragraphs)
    preserved, h_in, h_out = verify_content_preserved(joined_norm, out_text)
    return out_text, {
        "trad_to_simp_applied": trad_applied,
        "segment_count": len(segments),
        "paragraph_count": len(paragraphs),
        "content_preserved": preserved,
        "input_content_hash": h_in,
        "output_content_hash": h_out,
    }
