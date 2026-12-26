"""Offline fixture-mocked tests for Policy, Reports, LocalInbox, News, Market connectors, CLI, and MCP."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from bs4 import BeautifulSoup
from typer.testing import CliRunner

from research_hub.collectors.cli import app as ingest_app
from research_hub.collectors.connectors.market import (
    EastmoneyKlineConnector,
    EastmoneyMacroConnector,
    SinaFuturesConnector,
    parse_eastmoney_klines_to_csv,
    parse_sina_jsonp_bars_to_csv,
)
from research_hub.collectors.connectors.news import (
    ClsTelegraphConnector,
    WscnLivesConnector,
    cls_sign,
)
from research_hub.collectors.connectors.policy import (
    GovJsonApiPolicyConnector,
    PbocPolicyConnector,
    StaticListPolicyConnector,
    extract_precise_pub_datetime,
)
from research_hub.collectors.connectors.reports import (
    EastmoneyReportConnector,
    GlobalCentralBankRssConnector,
    LocalInboxConnector,
    parse_inbox_filename,
)
from research_hub.collectors.core.base import InMemoryRawStore
from research_hub.collectors.mcp_server import create_mcp
from research_hub.common.config import HubConfig


class _StubResp:
    def __init__(self, content: bytes | str, status_code: int = 200, headers: dict | None = None):
        if isinstance(content, str):
            self.text = content
            self.content = content.encode("utf-8")
        else:
            self.content = content
            self.text = content.decode("utf-8", errors="replace")
        self.status_code = status_code
        self.headers = headers or {}

    def json(self) -> Any:
        return json.loads(self.text)


class _StubHttp:
    def __init__(self, mapping: dict[str, Any]):
        self.mapping = mapping

    def fetch_route(self) -> str:
        return "http_stub"

    def _lookup(self, url: str) -> Any:
        for key, val in self.mapping.items():
            if key in url:
                return val
        raise KeyError(f"Unmocked URL: {url}")

    def get(self, url: str, **kwargs) -> _StubResp:
        val = self._lookup(url)
        return val if isinstance(val, _StubResp) else _StubResp(val)

    def get_json(self, url: str, **kwargs) -> Any:
        val = self._lookup(url)
        if isinstance(val, _StubResp):
            return val.json()
        return val if isinstance(val, (dict, list)) else json.loads(val)


def test_policy_precise_datetime_excludes_pboc_cms_createdate():
    gov_html = '<meta name="firstpublishedtime" content="2026-07-08 18:53:00">'
    dt, prec = extract_precise_pub_datetime(BeautifulSoup(gov_html, "lxml"))
    assert dt == "2026-07-08T18:53:00+08:00"
    assert prec == "second"

    pboc_cms_html = '<meta name="createDate" content="2025-12-10 09:00:00">'
    dt2, prec2 = extract_precise_pub_datetime(BeautifulSoup(pboc_cms_html, "lxml"))
    assert dt2 == ""
    assert prec2 == "unknown"


def test_policy_gov_and_pboc_pdf_offline(tmp_path: Path):
    cfg = HubConfig(project_root=tmp_path, data_root=tmp_path / "data")
    store = InMemoryRawStore()

    gov_http = _StubHttp(
        {
            "search-gov/data": {
                "searchVO": {
                    "catMap": {
                        "gongwen": {
                            "listVO": [
                                {
                                    "title": "国务院关于<em>国债</em>市场高质量发展的意见",
                                    "url": "https://www.gov.cn/zhengce/content/2026-07/content_1.htm",
                                    "pubtime": 1783497600000,
                                    "pcode": "国发〔2026〕1号",
                                    "puborg": "国务院",
                                    "childtype": "财政、金融、审计",
                                }
                            ]
                        }
                    }
                }
            },
            "content_1.htm": '<html><head><meta name="firstpublishedtime" content="2026-07-08 18:53"></head><body><div id="UCAP-CONTENT">正文内容关于国债发行与流动性管理。</div></body></html>',
        }
    )
    gov_conn = GovJsonApiPolicyConnector(
        source_id="gov_policy_lib",
        source_cfg={
            "name": "国务院政策文件库",
            "endpoint": "https://sousuo.www.gov.cn/search-gov/data",
            "result_path": "searchVO.catMap.gongwen.listVO",
            "filter": {"mode": "none"},
        },
        hub_cfg=cfg,
        http=gov_http,  # type: ignore[arg-type]
    )
    s_gov = gov_conn.run(store, mode="incremental", limit=5)
    assert s_gov.created == 1
    env = store.envelopes[0]
    assert env.source_type == "policy"
    assert env.publish_datetime == "2026-07-08T18:53+08:00"
    assert env.publish_precision == "minute"
    assert "<em>" not in env.title

    # PBOC MPR with PDF attachment
    pboc_http = _StubHttp(
        {
            "index.html": '<table><tr><td><a href="q1.html">2026年第一季度中国货币政策执行报告</a> 2026-05-10</td></tr></table>',
            "q1.html": '<div id="zoom">报告摘要</div><a href="report_q1.pdf">下载全文</a>',
            "report_q1.pdf": _StubResp(b"%PDF-1.7 fake pboc report content"),
        }
    )
    pboc_conn = PbocPolicyConnector(
        source_id="pboc_mpr",
        source_cfg={
            "name": "货政执行报告",
            "index": "http://www.pbc.gov.cn/index.html",
            "link_keyword": "货币政策执行报告",
            "two_level": False,
            "follow_pdf": True,
        },
        hub_cfg=cfg,
        http=pboc_http,  # type: ignore[arg-type]
    )
    s_pboc = pboc_conn.run(store, mode="incremental", limit=2)
    assert s_pboc.created == 1
    penv = store.envelopes[-1]
    assert len(penv.attachments) == 1
    assert penv.attachments[0].kind == "pdf"
    assert penv.publish_date == "2026-05-10"


def test_eastmoney_report_pdf_and_rss_offline(tmp_path: Path):
    cfg = HubConfig(project_root=tmp_path, data_root=tmp_path / "data")
    store = InMemoryRawStore()

    em_http = _StubHttp(
        {
            "report/jg": {
                "hits": 1,
                "data": [
                    {
                        "id": 999,
                        "title": "国债技术分析与宏观利率框架",
                        "orgSName": "中信证券",
                        "publishDate": "2026-12-25 00:00:00.000",
                        "encodeUrl": "ABC123",
                    }
                ],
            },
            "zw_macresearch.jshtml": '<a href="https://pdf.dfcfw.com/pdf/H3_AP20261225_1.pdf">PDF</a>',
            "H3_AP20261225_1.pdf": _StubResp(b"%PDF-1.5 broker report bytes"),
        }
    )
    em_conn = EastmoneyReportConnector(
        source_id="em_macro_report",
        source_cfg={"name": "东方财富宏观研报", "endpoint": "https://reportapi.eastmoney.com/report/jg", "q_type": 3},
        hub_cfg=cfg,
        http=em_http,  # type: ignore[arg-type]
    )
    res = em_conn.run(store, mode="incremental", limit=1)
    assert res.created == 1
    env = store.envelopes[0]
    assert env.file_ext == "pdf"
    assert env.mime_type == "application/pdf"
    assert env.publish_date == "2026-12-25"
    assert env.publish_precision == "day"
    assert env.attachments[0].kind == "metadata"

    rss_xml = """<?xml version="1.0" encoding="utf-8"?>
    <rss version="2.0"><channel><title>Fed</title>
      <item>
        <title>Federal Reserve issues FOMC statement</title>
        <link>https://www.federalreserve.gov/newsevents/pressreleases/monetary20261218a.htm</link>
        <pubDate>Fri, 18 Dec 2026 19:00:00 GMT</pubDate>
        <description>Policy rate maintained.</description>
      </item>
    </channel></rss>"""
    rss_conn = GlobalCentralBankRssConnector(
        source_id="fed_rss",
        source_cfg={"name": "Fed RSS", "feeds": ["https://www.federalreserve.gov/feeds/press_monetary.xml"], "org_name": "Federal Reserve"},
        hub_cfg=cfg,
        http=_StubHttp({"press_monetary.xml": rss_xml}),  # type: ignore[arg-type]
    )
    res_rss = rss_conn.run(store, mode="incremental", limit=2)
    assert res_rss.created == 1
    assert store.envelopes[-1].publish_precision == "second"


def test_local_inbox_cleans_dirty_filename_and_deduplicates(tmp_path: Path):
    parsed = parse_inbox_filename("东证期货_基本面量化之一：国债的重要因子_2026-07-15_【发现报告 fxbaogao.com】_副本.pdf")
    assert parsed["author_or_org"] == "东证期货"
    assert "发现报告" not in parsed["title"]
    assert "副本" not in parsed["title"]
    assert parsed["publish_date"] == "2026-07-15"

    cfg = HubConfig(project_root=tmp_path, data_root=tmp_path / "data")
    cfg.inbox_dir.mkdir(parents=True, exist_ok=True)
    pdf_file = cfg.inbox_dir / "国盛证券_国债利率先行指标体系构建_【发现报告 fxbaogao.com】.pdf"
    pdf_file.write_bytes(b"%PDF-1.4 test local report")

    store = InMemoryRawStore()
    conn = LocalInboxConnector(source_id="local_inbox", source_cfg={"name": "本地研报收件箱"}, hub_cfg=cfg)
    s1 = conn.run(store, mode="incremental")
    assert s1.created == 1
    assert store.envelopes[0].author_or_org == "国盛证券"
    assert store.envelopes[0].payload == pdf_file

    # Second run skips already-ingested file by SHA-256 dedup_key
    s2 = conn.run(store, mode="incremental")
    assert s2.created == 0
    assert s2.deduplicated == 1


def test_news_and_market_parsers_offline(tmp_path: Path):
    assert len(cls_sign({"app": "CailianpressWeb", "os": "web", "rn": "3", "sv": "8.4.6"})) == 32

    cfg = HubConfig(project_root=tmp_path, data_root=tmp_path / "data")
    store = InMemoryRawStore()
    cls_http = _StubHttp(
        {
            "get_roll_list": {
                "errno": 0,
                "data": {
                    "roll_data": [
                        {
                            "id": 1001,
                            "ctime": 1798180000,
                            "title": "央行开展逆回购操作",
                            "content": "央行今日开展1000亿元7天期逆回购操作。",
                            "shareurl": "https://www.cls.cn/detail/1001",
                        }
                    ]
                },
            }
        }
    )
    cls_conn = ClsTelegraphConnector(
        source_id="cls_telegraph",
        source_cfg={"name": "财联社", "endpoint": "https://www.cls.cn/v1/roll/get_roll_list"},
        hub_cfg=cfg,
        http=cls_http,  # type: ignore[arg-type]
    )
    r_cls = cls_conn.run(store, mode="incremental", limit=2)
    assert r_cls.created == 1
    assert store.envelopes[0].source_type == "news"
    assert store.envelopes[0].publish_precision == "second"

    # Market CSV parsers
    csv_text, first_ts, last_ts = parse_eastmoney_klines_to_csv(
        ["2026-12-25 14:35,110.410,110.415,110.420,110.405,120,132498000"]
    )
    assert "datetime,open,close,high,low,volume,amount" in csv_text
    assert first_ts == last_ts == "2026-12-25 14:35"

    sina_csv, cnt, slast = parse_sina_jsonp_bars_to_csv(
        '/*<script>*/var=([{"d":"2026-12-25 14:40:00","o":"110.4","h":"110.5","l":"110.3","c":"110.45","v":"50","p":"1000"}])'
    )
    assert cnt == 1
    assert slast == "2026-12-25 14:40:00"
    assert "110.45" in sina_csv

    kline_http = _StubHttp(
        {
            "kline/get": {
                "data": {
                    "name": "十债主连",
                    "klines": ["2026-12-25 14:40,110.415,110.415,110.415,110.410,7,7728950.000"],
                }
            }
        }
    )
    kconn = EastmoneyKlineConnector(
        source_id="eastmoney_kline",
        source_cfg={
            "name": "东财K线",
            "endpoint": "https://push2his.eastmoney.com/api/qt/stock/kline/get",
            "instruments": [{"secid": "220.TM", "symbol": "T_MAIN", "name": "10Y国债期货主连", "freqs": ["5m"]}],
        },
        hub_cfg=cfg,
        http=kline_http,  # type: ignore[arg-type]
    )
    rk = kconn.run(store, mode="incremental", limit=1)
    assert rk.created == 1
    kenv = store.envelopes[-1]
    assert kenv.source_type == "market_data"
    assert kenv.write_mode == "snapshot_replace"
    assert kenv.dataset_name == "kline_5m"


def test_cli_and_mcp_registration(tmp_path: Path):
    runner = CliRunner()
    r1 = runner.invoke(ingest_app, ["list-sources"])
    assert r1.exit_code == 0
    assert "eastmoney_kline" in r1.output
    assert "fxbaogao" in r1.output

    r2 = runner.invoke(ingest_app, ["doctor", "--json"])
    assert r2.exit_code == 0
    doc_payload = json.loads(r2.output)
    assert "chrome_executable" in doc_payload

    r3 = runner.invoke(ingest_app, ["inbox", "--path", str(tmp_path), "--dry-run"])
    assert r3.exit_code == 0
    inbox_payload = json.loads(r3.output)
    assert inbox_payload["source_id"] == "local_inbox"

    mcp = create_mcp()
    assert mcp is not None
