"""Unit tests for text cleaner, OpenCC t2s, paragraph dedup, Excel/VTT, chunker, and tiered PDF routing."""

from __future__ import annotations

from pathlib import Path

import openpyxl
import pymupdf

from research_hub.curated.cleaners.chunker import chunk_document
from research_hub.curated.cleaners.pdf_parser import (
    PdfParserConfig,
    TieredPdfParser,
    is_decorative_image,
    probe_pdf_page,
)
from research_hub.curated.cleaners.text_cleaner import (
    clean_general_text,
    clean_subtitle_text,
    deduplicate_paragraphs,
    excel_to_tables,
    extract_html_body,
    to_simplified_chinese,
    verify_content_preserved,
)
from research_hub.curated.schemas import CleanedDocument, PageMapEntry


def test_opencc_traditional_to_simplified() -> None:
    trad = "1954年中華人民共和國國務院政府工作報告：實施積極的財政政策與穩健的貨幣政策，擴大內需。"
    simp, changed = to_simplified_chinese(trad)
    assert changed is True
    assert "中华人民共和国国务院政府工作报告" in simp
    assert "积极的财政政策" in simp
    assert "稳健的货币政策" in simp


def test_paragraph_deduplication_fixes_cewc_repeated_lead() -> None:
    # Real pattern observed in 12371.cn CEWC 2025 article
    raw = (
        "12月10日至11日，中央经济工作会议在北京举行。中共中央总书记、国家主席、中央军委主席习近平出席会议并发表重要讲话。\n"
        "12月10日至11日，中央经济工作会议在北京举行。中共中央总书记、国家主席、中央军委主席习近平出席会议并发表重要讲话。\n"
        "12月10日至11日，中央经济工作会议在北京举行。中共中央总书记、国家主席、中央军委主席习近平出席会议并发表重要讲话。李强作总结讲话。\n"
        "会议指出，要实施更加积极的财政政策和适度宽松的货币政策。"
    )
    cleaned, removed = deduplicate_paragraphs(raw)
    assert removed >= 2
    assert cleaned.count("中央经济工作会议在北京举行") == 1
    assert "李强作总结讲话" in cleaned
    assert "适度宽松的货币政策" in cleaned


def test_html_longest_container_skips_empty_decoy() -> None:
    html = """
    <html><body>
      <div id="UCAP-CONTENT"></div>
      <div class="TRS_Editor">
        <p>中国人民银行货币政策委员会召开季度例会，研究下一阶段货币政策主要思路。</p>
        <p>中国人民银行货币政策委员会召开季度例会，研究下一阶段货币政策主要思路。</p>
        <p>会议强调要加大宏观调控力度，保持流动性合理充裕，促进社会综合融资成本稳中有降。</p>
      </div>
    </body></html>
    """
    body, audit = extract_html_body(html)
    assert "货币政策委员会" in body
    assert "流动性合理充裕" in body
    assert audit["dedup_paragraphs_removed"] == 1


def test_excel_merged_banner_header_autodetect(tmp_path: Path) -> None:
    xlsx = tmp_path / "dm_sample.xlsx"
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "资金报价"
    ws.append(["数据来源：DM 同业报价", "数据来源：DM 同业报价", "数据来源：DM 同业报价"])
    ws.append(["品种", "加权利率(%)", "成交量(亿元)"])
    ws.append(["DR007", 1.4021, 2170.5])
    ws.append(["R007", 1.55, 3100.0])
    wb.save(xlsx)

    tables = excel_to_tables(xlsx)
    assert len(tables) == 1
    t = tables[0]
    assert t.headers == ["品种", "加权利率(%)", "成交量(亿元)"]
    assert len(t.rows) == 2
    assert "1.402" in t.markdown
    assert "| 品种 | 加权利率(%) | 成交量(亿元) |" in t.markdown


def test_subtitle_vtt_clean_and_content_conservation() -> None:
    vtt = """WEBVTT

00:00:01.000 --> 00:00:03.000
大家好今天我們聊一下國債期貨基差交易策略。

00:00:03.000 --> 00:00:05.000
大家好今天我們聊一下國債期貨基差交易策略。

00:00:05.000 --> 00:00:09.000
首先当净基差处于历史低位时可以关注做多基差机会。
"""
    out, audit = clean_subtitle_text(vtt, ext="vtt")
    assert audit["trad_to_simp_applied"] is True
    assert audit["content_preserved"] is True
    assert out.count("国债期货基差交易策略") == 1
    preserved, _, _ = verify_content_preserved("你好世界。", "你好，世界！")
    assert preserved is True
    not_preserved, _, _ = verify_content_preserved("你好世界", "你好世")
    assert not_preserved is False


def test_chunker_preserves_intact_tables_and_dual_pages() -> None:
    table_md = "\n".join(
        [
            "| 指标 | 类别 | 方向 |",
            "| --- | --- | --- |",
            *[f"| 指标_{i} | 经济增长 | 负相关 |" for i in range(15)],
        ]
    )
    body = f"# 一、核心因子\n\n本节总结国债利率先行指标体系，公式 Premium = YTM_market - YTM_curve。\n\n{table_md}\n\n# 二、策略规则\n\n当溢价幅度超过阈值时做多高估券。"
    p2_start = body.index("# 二、策略规则")
    doc = CleanedDocument(
        doc_id="doc_test_1",
        raw_id="raw_test_1",
        source_type="report",
        source_id="broker_pdf",
        title="测试研报",
        content_sha256="abc",
        body_markdown=body,
        page_count=2,
        page_map=[
            PageMapEntry(pdf_page=1, report_page="14", char_start=0, char_end=p2_start),
            PageMapEntry(pdf_page=2, report_page="15", char_start=p2_start, char_end=len(body)),
        ],
    )
    chunks = chunk_document(doc, target_chars=200, max_chars=400, overlap_chars=50)
    assert len(chunks) >= 2
    table_chunks = [c for c in chunks if c.contains_table]
    assert len(table_chunks) == 1
    # Every single table row must remain intact inside that single chunk
    assert "指标_0" in table_chunks[0].text and "指标_14" in table_chunks[0].text
    assert any(c.contains_formula for c in chunks)
    assert any(c.pdf_page == 2 and c.report_page == "15" for c in chunks)


def test_tiered_pdf_routing_vector_safeguard_and_dedup(tmp_path: Path) -> None:
    def _build_pdf(path: Path, disclaimer: str) -> None:
        doc = pymupdf.open()
        # Page 1: normal text + real table with anchor + footer page number "3"
        p1 = doc.new_page(width=595, height=842)
        p1.insert_text((50, 70), "Section 1: Bond Factors\nTable 1: Key Indicators\nPricing_Error = abs(YTM_curve - YTM_market)", fontsize=11)
        # Draw a clean 3x3 table grid
        x0, y0, cw, ch = 50, 140, 140, 24
        for r in range(4):
            p1.draw_line((x0, y0 + r * ch), (x0 + 3 * cw, y0 + r * ch))
        for c in range(4):
            p1.draw_line((x0 + c * cw, y0), (x0 + c * cw, y0 + 3 * ch))
        grid = [["Factor", "Category", "Freq"], ["PMI", "Growth", "Monthly"], ["DR007", "Liquidity", "Daily"]]
        for r, row in enumerate(grid):
            for c, val in enumerate(row):
                p1.insert_text((x0 + c * cw + 6, y0 + r * ch + 16), val, fontsize=10)
        p1.insert_text((290, 810), "3", fontsize=10)

        # Page 2: dense vector chart (>220 drawings) -> MUST trigger is_vector_heavy safeguard
        p2 = doc.new_page(width=595, height=842)
        p2.insert_text((50, 70), "Section 2: Vector Yield Curve Chart", fontsize=11)
        for i in range(230):
            p2.draw_line((50 + i * 2, 200), (50 + i * 2, 260 + (i % 20)))
        p2.insert_text((290, 810), "4", fontsize=10)
        p2.insert_text((50, 740), f"Disclaimer: {disclaimer}", fontsize=9)
        doc.save(path)
        doc.close()

    pdf_a = tmp_path / "report_a.pdf"
    pdf_b = tmp_path / "report_b.pdf"
    _build_pdf(pdf_a, "Version A line wrap only for reference.")
    _build_pdf(pdf_b, "Version B extra legal notice\nnot investment advice.")

    # Direct probe check on vector-heavy safeguard
    raw_doc = pymupdf.open(pdf_a)
    cfg = PdfParserConfig(enable_tables=True, enable_ocr=False, vector_heavy_threshold=200)
    probe2 = probe_pdf_page(raw_doc[1], 2, cfg)
    raw_doc.close()
    assert probe2.is_vector_heavy is True
    assert probe2.needs_table_extract is False
    assert probe2.report_page == "4"

    # Full tiered parse + dedup fingerprint check
    parser = TieredPdfParser(cfg)
    doc_a = parser.parse(pdf_a, title="report_a")
    doc_b = parser.parse(pdf_b, title="report_b")
    parser.close()

    assert doc_a.page_count == 2
    assert doc_a.page_map[0].report_page == "3"
    assert doc_a.page_map[1].report_page == "4"
    assert doc_a.page_map[1].is_vector_heavy is True
    assert len(doc_a.tables) >= 1
    assert "DR007" in doc_a.tables[0].markdown
    assert doc_a.dedup_group_id == doc_b.dedup_group_id

    # Decorative image filter test
    assert is_decorative_image(60, 60)[0] is True
    assert is_decorative_image(150, 150)[0] is True
    assert is_decorative_image(1200, 30)[0] is True
    assert is_decorative_image(800, 500)[0] is False
