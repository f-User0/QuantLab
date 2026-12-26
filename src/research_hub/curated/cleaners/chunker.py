"""Section-aware document chunker protecting tables and formulas with dual page lineage."""

from __future__ import annotations

import hashlib
import re
from typing import Iterable

from research_hub.curated.schemas import CleanedDocument, DocumentChunk, PageMapEntry

_HEADING_RE = re.compile(
    r"^(?:"
    r"#{1,6}\s+.+|"
    r"[一二三四五六七八九十]+[、.．]\s*.+|"
    r"\d+(?:\.\d+){0,2}\s+\S.+|"
    r"（[一二三四五六七八九十\d]+）\s*\S.+"
    r")$"
)
_FORMULA_RE = re.compile(r"(?:\$\$|\$[^$\n]+\$|=\s*[A-Za-z0-9_(（Σ]|Σ|∑|Δ|β|α|σ|计算公式|定义为)")
_TABLE_LINE_RE = re.compile(r"^\s*\|.+\|\s*$")


def _estimate_tokens(text: str) -> int:
    # Rough token estimate: CJK ~1 char/token, ASCII words ~4 chars/token
    cjk = len(re.findall(r"[\u4e00-\u9fff]", text))
    other = max(0, len(text) - cjk)
    return cjk + max(1, other // 4) if text else 0


def _locate_page(char_offset: int, page_map: list[PageMapEntry]) -> tuple[int, str]:
    if not page_map:
        return 0, ""
    for entry in page_map:
        if entry.char_start <= char_offset < max(entry.char_end, entry.char_start + 1):
            return entry.pdf_page, entry.report_page
    last = page_map[-1]
    return last.pdf_page, last.report_page


def _split_blocks_preserving_tables(body: str) -> list[tuple[int, int, str, bool]]:
    """Split markdown into logical blocks (paragraphs / headings / intact tables).

    Returns list of (char_start, char_end, text, is_table).
    Tables are NEVER split across chunks.
    """
    blocks: list[tuple[int, int, str, bool]] = []
    lines = body.splitlines(keepends=True)
    pos = 0
    buf: list[str] = []
    buf_start = 0
    in_table = False

    def flush() -> None:
        nonlocal buf
        if not buf:
            return
        raw = "".join(buf)
        stripped = raw.strip()
        if stripped:
            lead_ws = len(raw) - len(raw.lstrip())
            start = buf_start + lead_ws
            end = start + len(stripped)
            blocks.append((start, end, stripped, in_table))
        buf = []

    for line in lines:
        line_is_table = bool(_TABLE_LINE_RE.match(line))
        line_is_blank = not line.strip()

        if line_is_table:
            if not in_table:
                flush()
                in_table = True
                buf_start = pos
            buf.append(line)
        elif line_is_blank:
            flush()
            in_table = False
        else:
            if in_table:
                flush()
                in_table = False
            if not buf:
                buf_start = pos
            # Headings start their own block
            if _HEADING_RE.match(line.strip()) and len(line.strip()) <= 80:
                flush()
                buf_start = pos
                buf.append(line)
                flush()
            else:
                buf.append(line)
        pos += len(line)

    flush()
    return blocks


def chunk_document(
    doc: CleanedDocument,
    *,
    target_chars: int = 900,
    max_chars: int = 1400,
    overlap_chars: int = 120,
) -> list[DocumentChunk]:
    """Chunk a CleanedDocument into section-aware DocumentChunks without splitting tables/formulas."""
    chunks: list[DocumentChunk] = []
    body = doc.body_markdown or ""
    blocks = _split_blocks_preserving_tables(body)

    section_stack: list[str] = []
    cur_blocks: list[tuple[int, int, str, bool]] = []
    cur_len = 0

    def current_section() -> str:
        return " > ".join(section_stack[-3:]) if section_stack else ""

    def emit_chunk(items: list[tuple[int, int, str, bool]], modality: str = "prose") -> None:
        if not items:
            return
        text = "\n\n".join(b[2] for b in items).strip()
        if not text:
            return
        c_start = items[0][0]
        c_end = items[-1][1]
        pdf_page, report_page = _locate_page(c_start, doc.page_map)
        has_table = any(b[3] for b in items)
        has_formula = bool(_FORMULA_RE.search(text))
        idx = len(chunks)
        cid = hashlib.sha256(f"{doc.doc_id}|{idx}|{c_start}|{c_end}".encode("utf-8")).hexdigest()[:16]
        chunks.append(
            DocumentChunk(
                chunk_id=f"chk_{cid}",
                doc_id=doc.doc_id,
                raw_id=doc.raw_id,
                source_type=doc.source_type,
                source_id=doc.source_id,
                title=doc.title,
                publish_datetime=doc.publish_datetime,
                chunk_index=idx,
                section_path=current_section(),
                pdf_page=pdf_page,
                report_page=report_page,
                char_start=c_start,
                char_end=c_end,
                source_modality="table" if (len(items) == 1 and has_table) else modality,
                text=text,
                token_est=_estimate_tokens(text),
                contains_table=has_table,
                contains_formula=has_formula,
                contains_figure=False,
            )
        )

    for blk in blocks:
        b_start, b_end, b_text, is_table = blk
        if not is_table and _HEADING_RE.match(b_text) and len(b_text) <= 80:
            if cur_blocks and cur_len >= target_chars // 2:
                emit_chunk(cur_blocks)
                cur_blocks = []
                cur_len = 0
            clean_h = re.sub(r"^#{1,6}\s+", "", b_text).strip()
            if section_stack and section_stack[-1] == clean_h:
                pass
            elif b_text.startswith("# ") or re.match(r"^[一二三四五六七八九十]+[、.．]", b_text):
                section_stack = [clean_h]
            else:
                if len(section_stack) >= 3:
                    section_stack[-1] = clean_h
                else:
                    section_stack.append(clean_h)
            cur_blocks.append(blk)
            cur_len += len(b_text)
            continue

        # Never break an intact table or a formula block
        if is_table:
            if cur_blocks and cur_len + len(b_text) > max_chars:
                emit_chunk(cur_blocks)
                cur_blocks = []
                cur_len = 0
            if len(b_text) > max_chars:
                # Emit oversized table as its own intact chunk
                emit_chunk([blk], modality="table")
                continue
            cur_blocks.append(blk)
            cur_len += len(b_text)
            continue

        if cur_blocks and cur_len + len(b_text) > max_chars:
            emit_chunk(cur_blocks)
            # Keep tail overlap block if small & non-table
            if overlap_chars > 0 and not cur_blocks[-1][3] and len(cur_blocks[-1][2]) <= overlap_chars * 2:
                cur_blocks = [cur_blocks[-1]]
                cur_len = len(cur_blocks[0][2])
            else:
                cur_blocks = []
                cur_len = 0

        cur_blocks.append(blk)
        cur_len += len(b_text)
        if cur_len >= target_chars:
            emit_chunk(cur_blocks)
            if overlap_chars > 0 and not cur_blocks[-1][3] and len(cur_blocks[-1][2]) <= overlap_chars * 2:
                cur_blocks = [cur_blocks[-1]]
                cur_len = len(cur_blocks[0][2])
            else:
                cur_blocks = []
                cur_len = 0

    if cur_blocks:
        emit_chunk(cur_blocks)

    # Also attach structured tables that weren't inlined and OCR/VLM figures as modality chunks
    for fig in doc.figures:
        content = "\n".join(p for p in [fig.caption, fig.vlm_summary, fig.latex_formula, fig.ocr_text] if p).strip()
        if not content:
            continue
        idx = len(chunks)
        cid = hashlib.sha256(f"{doc.doc_id}|fig|{fig.figure_id}".encode("utf-8")).hexdigest()[:16]
        chunks.append(
            DocumentChunk(
                chunk_id=f"chk_{cid}",
                doc_id=doc.doc_id,
                raw_id=doc.raw_id,
                source_type=doc.source_type,
                source_id=doc.source_id,
                title=doc.title,
                publish_datetime=doc.publish_datetime,
                chunk_index=idx,
                section_path=fig.caption or "Figure",
                pdf_page=fig.pdf_page,
                report_page=fig.report_page,
                char_start=0,
                char_end=len(content),
                source_modality="vlm_figure" if fig.parse_tier == "tier2b_vlm" else "ocr_image",
                text=content,
                token_est=_estimate_tokens(content),
                contains_table=False,
                contains_formula=bool(fig.latex_formula or _FORMULA_RE.search(content)),
                contains_figure=True,
            )
        )

    return chunks
