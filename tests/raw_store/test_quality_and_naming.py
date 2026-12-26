"""Unit tests for naming, dirty-suffix stripping, and Quality Gate rules."""

from __future__ import annotations

import io
from pathlib import Path

from pypdf import PdfWriter

from research_hub.common.contracts import RawEnvelope
from research_hub.raw_store.naming import build_raw_rel_path, clean_title
from research_hub.raw_store.quality import QualityGate

REAL_WECHAT_325B_STUB = (
    "【正文】\n知道了\n微信扫一扫使用小程序\n取消\n允许\n取消\n允许\n取消\n允许\n×\n分析\n"
    "微信扫一扫可打开此内容，使用完整服务\n：\n，\n，\n，\n，\n，\n，\n，\n，\n，\n，\n，\n，\n。\n"
    "视频\n小程序\n赞\n，轻点两下取消赞\n在看\n，轻点两下取消在看\n分享\n留言\n收藏\n听过"
)


def make_valid_pdf_bytes() -> bytes:
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


def test_clean_title_strips_dirty_download_suffixes() -> None:
    raw = "东证期货_金融工程专题报告：基本面量化之一：国债的重要因子_【发现报告 fxbaogao.com】_副本"
    assert clean_title(raw) == "东证期货_金融工程专题报告：基本面量化之一：国债的重要因子"
    assert clean_title("财通证券_短端的锚(1)") == "财通证券_短端的锚"


def test_build_raw_rel_path_six_source_types() -> None:
    sha = "a1b2c3d4" + "0" * 56
    cases = [
        (
            RawEnvelope(
                source_type="report",
                source_id="fxbaogao",
                source_name="发现报告",
                title="利率债周报_【发现报告 fxbaogao.com】_副本",
                author_or_org="中金公司",
                payload=b"x",
                mime_type="application/pdf",
                file_ext="pdf",
                publish_date="2026-05-12",
                publish_precision="day",
            ),
            "raw/report/fxbaogao/2026/05/20260512_中金公司_利率债周报_a1b2c3d4.pdf",
        ),
        (
            RawEnvelope(
                source_type="policy",
                source_id="gov_policy_lib",
                source_name="国务院政策库",
                title="扩大消费规划批复",
                payload="body",
                mime_type="text/markdown",
                file_ext="md",
                publish_datetime="2026-07-13T17:05:00+08:00",
                publish_precision="minute",
            ),
            "raw/policy/gov_policy_lib/2026/20260713-1705_扩大消费规划批复_a1b2c3d4.md",
        ),
        (
            RawEnvelope(
                source_type="wechat",
                source_id="wechat_htgs",
                source_name="华泰固收",
                account_or_channel="华泰证券固收研究",
                title="6月金融数据点评",
                payload="body",
                mime_type="text/plain",
                file_ext="txt",
                publish_date="2025-07-14",
                publish_precision="day",
            ),
            "raw/wechat/华泰证券固收研究/2025/07/20250714_6月金融数据点评_a1b2c3d4.txt",
        ),
        (
            RawEnvelope(
                source_type="news",
                source_id="cls_telegraph",
                source_name="财联社电报",
                title="央行开展逆回购",
                payload="{}",
                mime_type="application/json",
                file_ext="json",
                publish_date="2026-06-01",
                publish_precision="minute",
            ),
            "raw/news/cls_telegraph/2026/06/2026-06-01.jsonl",
        ),
        (
            RawEnvelope(
                source_type="media",
                source_id="bilibili",
                source_name="B站",
                account_or_channel="付鹏财经",
                external_id="BV1xx411c7mD",
                title="美债曲线倒挂解析",
                payload="subtitle",
                mime_type="text/plain",
                file_ext="srt",
                publish_date="2026-03-08",
                publish_precision="day",
            ),
            "raw/media/bilibili/付鹏财经/2026/20260308_美债曲线倒挂解析_BV1xx411c7mD_a1b2c3d4.srt",
        ),
        (
            RawEnvelope(
                source_type="market_data",
                source_id="wind_legacy",
                source_name="Wind存量库",
                dataset_name="indicators_dict",
                title="api_wind_indicators_all",
                payload="a,b\n1,2\n",
                mime_type="text/csv",
                file_ext="csv",
                publish_date="2026-06-10",
                publish_precision="day",
            ),
            "raw/market_data/wind_legacy/indicators_dict/reference/20260610_api_wind_indicators_all_a1b2c3d4.csv",
        ),
    ]
    for env, expected in cases:
        rel = build_raw_rel_path(env, sha)
        assert rel == expected
        assert not rel.startswith("/")


def test_quality_gate_blocks_wechat_325b_stub() -> None:
    gate = QualityGate()
    env = RawEnvelope(
        source_type="wechat",
        source_id="wechat_test",
        source_name="测试号",
        title="某文章",
        payload=REAL_WECHAT_325B_STUB,
        mime_type="text/plain",
        file_ext="txt",
        publish_date="2026-07-12",
    )
    res = gate.check(env, raw_bytes=REAL_WECHAT_325B_STUB.encode("utf-8"))
    assert not res.passed
    assert res.quality_status == "quarantined"
    assert res.reason_code == "wechat_anti_crawl_stub"


def test_quality_gate_blocks_empty_junk_corrupt_pdf_and_json() -> None:
    gate = QualityGate()

    # Empty file
    empty_env = RawEnvelope(
        source_type="policy", source_id="p", source_name="p", title="empty",
        payload=b"", mime_type="text/plain", file_ext="txt",
    )
    assert gate.check(empty_env, raw_bytes=b"").reason_code == "empty_file"

    # Junk .DS_Store
    junk_env = RawEnvelope(
        source_type="report", source_id="r", source_name="r", title=".DS_Store",
        payload=b"1234", mime_type="application/octet-stream", file_ext="bin",
    )
    assert gate.check(junk_env, raw_bytes=b"1234").reason_code == "junk_file"

    # Fake HTML disguised as PDF
    fake_pdf = RawEnvelope(
        source_type="report", source_id="r", source_name="r", title="fake",
        payload=b"<html>403 Forbidden</html>", mime_type="application/pdf", file_ext="pdf",
    )
    assert gate.check(fake_pdf, raw_bytes=b"<html>403 Forbidden</html>").reason_code == "corrupt_pdf"

    # Truncated PDF missing %%EOF
    trunc_pdf = b"%PDF-1.4\n1 0 obj <<>> endobj\n"
    assert gate.check(fake_pdf, raw_bytes=trunc_pdf).reason_code == "corrupt_pdf"

    # Valid blank PDF passes with soft warn flag pdf_no_text_layer
    valid_pdf_bytes = make_valid_pdf_bytes()
    valid_pdf_env = RawEnvelope(
        source_type="report", source_id="r", source_name="r", title="有效研报",
        author_or_org="华泰证券", payload=valid_pdf_bytes, mime_type="application/pdf",
        file_ext="pdf", publish_date="2026-05-01",
    )
    ok_res = gate.check(valid_pdf_env, raw_bytes=valid_pdf_bytes)
    assert ok_res.passed
    assert "pdf_no_text_layer" in ok_res.flags

    # Corrupt JSON
    bad_json = RawEnvelope(
        source_type="news", source_id="cls", source_name="财联社", title="bad",
        payload="{not valid json", mime_type="application/json", file_ext="json",
    )
    assert gate.check(bad_json, raw_bytes=b"{not valid json").reason_code == "corrupt_json"


def test_quality_gate_strips_utf8_bom_and_normalizes_crlf() -> None:
    gate = QualityGate()
    bom_csv = b"\xef\xbb\xbfdate,value\r\n2026-01-01,2.35\r\n"
    env = RawEnvelope(
        source_type="market_data",
        source_id="wind_legacy",
        source_name="Wind",
        dataset_name="calendar",
        title="api_wind_date",
        payload=bom_csv,
        mime_type="text/csv",
        file_ext="csv",
        publish_date="2026-06-10",
    )
    res = gate.check(env, raw_bytes=bom_csv)
    assert res.passed
    assert res.quality_status == "ok"
    assert "bom_stripped" in res.flags
    assert res.normalized_bytes == b"date,value\n2026-01-01,2.35\n"
    assert not res.normalized_bytes.startswith(b"\xef\xbb\xbf")
