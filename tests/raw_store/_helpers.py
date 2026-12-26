"""Shared test helpers for Pillar 2 (raw_store) unit tests."""

from __future__ import annotations

import io

from pypdf import PdfWriter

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
