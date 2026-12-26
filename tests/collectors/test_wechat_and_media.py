"""Unit tests for WeChat lxml parser (nested div bugfix), WeRead error codes, WBI signer, captions & DM parser."""

from __future__ import annotations

import pytest

from research_hub.collectors.connectors.dm import parse_dm_matrix_payload
from research_hub.collectors.connectors.media import (
    WbiSigner,
    parse_bilibili_json_caption,
    parse_srt_or_vtt,
)
from research_hub.collectors.connectors.wechat import (
    _check_weread_errcode,
    parse_wechat_article_html,
)
from research_hub.collectors.core.http import AuthRequiredError


def test_wechat_html_parser_preserves_nested_divs_and_extracts_images():
    """Regression test: legacy regex `<div id="js_content">(.*?)</div>` truncated at first nested </div>."""
    html = """
    <html>
      <head>
        <meta property="og:title" content="固收深度：十年国债收益率曲线形态分析" />
      </head>
      <body>
        <span id="js_name">中金固定收益研究</span>
        <div id="js_content">
          <div class="section-box"><p>第一段：宏观流动性保持合理充裕。</p></div>
          <section>
            <div><p>第二段：曲线陡峭化交易逻辑依然有效，30Y-10Y利差收窄。</p></div>
            <img data-src="https://mmbiz.qpic.cn/mmbiz_png/chart_yield_01.png" />
            <img src="https://mmbiz.qpic.cn/mmbiz_jpg/avatar_qrcode.jpg" />
            <img src="data:image/svg+xml;base64,PHN2Zz4=" />
            <img data-src="//mmbiz.qpic.cn/mmbiz_png/chart_spread_02.png" />
          </section>
          <script>console.log("should be stripped");</script>
          <div><p>第三段：尾部核心结论不可被截断！</p></div>
        </div>
      </body>
    </html>
    """
    parsed = parse_wechat_article_html(html)
    assert parsed["title"] == "固收深度：十年国债收益率曲线形态分析"
    assert parsed["author"] == "中金固定收益研究"
    assert "第一段：宏观流动性保持合理充裕。" in parsed["body_text"]
    assert "第二段：曲线陡峭化交易逻辑依然有效" in parsed["body_text"]
    assert "第三段：尾部核心结论不可被截断！" in parsed["body_text"]
    assert "console.log" not in parsed["body_text"]
    assert parsed["image_urls"] == [
        "https://mmbiz.qpic.cn/mmbiz_png/chart_yield_01.png",
        "https://mmbiz.qpic.cn/mmbiz_png/chart_spread_02.png",
    ]


def test_weread_errcode_diagnostics():
    _check_weread_errcode({"errcode": 0}, "https://weread.qq.com/web/mp/articles")

    with pytest.raises(AuthRequiredError) as exc_2041:
        _check_weread_errcode({"errcode": -2041, "errmsg": "no permission"}, "https://weread.qq.com")
    assert exc_2041.value.error_code == "weread_refollow_required"

    with pytest.raises(AuthRequiredError) as exc_2012:
        _check_weread_errcode({"errcode": -2012, "errmsg": "login timeout"}, "https://weread.qq.com")
    assert exc_2012.value.error_code == "weread_session_expired"


def test_wbi_signer_deterministic():
    img_key = "7cd084941338484aae1ad9425b84077c"
    sub_key = "4932caff0ff746eab6f01bf08b70ac45"
    mkey = WbiSigner.mixin_key(img_key, sub_key)
    assert len(mkey) == 32
    signed = WbiSigner.sign({"aid": 12345, "cid": 67890, "empty": ""}, img_key=img_key, sub_key=sub_key, timestamp=1700000000)
    assert "empty" not in signed
    assert signed["wts"] == "1700000000"
    assert len(signed["w_rid"]) == 32


def test_caption_parsers():
    vtt = """WEBVTT

00:00:01.000 --> 00:00:03.500
<b>今天讨论国债利率</b>

00:00:03.500 --> 00:00:06.000
今天讨论国债利率

00:00:06.000 --> 00:00:09.250
重点看央行逆回购投放
"""
    segs = parse_srt_or_vtt(vtt)
    assert len(segs) == 2  # consecutive duplicate line collapsed
    assert segs[0] == {"start": 1.0, "end": 3.5, "text": "今天讨论国债利率"}
    assert segs[1]["end"] == 9.25

    bili_segs = parse_bilibili_json_caption({"body": [{"from": 0.5, "to": 2.0, "content": "你好"}]})
    assert bili_segs == [{"start": 0.5, "end": 2.0, "text": "你好"}]


def test_dm_matrix_pure_parser():
    raw = {"AAA+": {"1Y": {"bond": "24国债01", "yield": 1.42, "change_bp": -1.5, "trades": 12, "remaining_tenor": "0.9Y"}}}
    parsed = parse_dm_matrix_payload(raw)
    assert parsed["AAA+"]["1Y"]["yield"] == 1.42
    assert parsed["AAA+"]["1Y"]["bond"] == "24国债01"
