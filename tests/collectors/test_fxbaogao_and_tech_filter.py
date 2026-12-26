"""Unit tests for FxbaogaoBrowserConnector (all pure parsers + sync-downloads), Eastmoney keyword sweep, and status-matrix."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

from typer.testing import CliRunner

from research_hub.collectors.cli import app as ingest_app
from research_hub.collectors.connectors.fxbaogao import (
    FxbaogaoBrowserConnector,
    build_fxbaogao_envelope,
    detect_fxbaogao_access_gate,
    is_fxbaogao_download,
    parse_fxbaogao_detail_page,
    parse_fxbaogao_filename,
    parse_fxbaogao_search_api,
    parse_fxbaogao_search_dom,
    render_detail_markdown,
    resolve_fxbaogao_topic,
    resolve_fxbaogao_topic_presets,
)
from research_hub.collectors.connectors.reports import (
    EastmoneyReportConnector,
    match_exclude_keywords,
    match_report_keywords,
    normalize_keywords,
)
from research_hub.collectors.core.base import InMemoryRawStore
from research_hub.collectors.core.status_matrix import build_status_matrix
from research_hub.common.config import HubConfig


def test_fxbaogao_filename_parsing_and_matching(tmp_path: Path):
    meta = parse_fxbaogao_filename("华泰证券_高频量价因子与深度学习择时研究_2026-11-18_【发现报告 fxbaogao.com】_副本.pdf")
    assert meta["author_or_org"] == "华泰证券"
    assert meta["publish_date"] == "2026-11-18"
    assert "发现报告" not in meta["title"]
    assert "副本" not in meta["title"]
    assert "高频量价因子" in meta["title"]

    meta2 = parse_fxbaogao_filename("东证期货-缠论中枢与国债期货技术分析-20260715【发现报告 fxbaogao.com】(1).pdf")
    assert meta2["author_or_org"] == "东证期货"
    assert meta2["publish_date"] == "2026-07-15"
    assert "缠论中枢" in meta2["title"]

    pdf_ok = tmp_path / "中金公司_量价形态因子_【发现报告 fxbaogao.com】.pdf"
    pdf_ok.write_bytes(b"%PDF-1.5 sample")
    pdf_other = tmp_path / "random_file.pdf"
    pdf_other.write_bytes(b"%PDF-1.5 other")
    txt_other = tmp_path / "发现报告.txt"
    txt_other.write_text("not pdf", encoding="utf-8")

    assert is_fxbaogao_download(pdf_ok) is True
    assert is_fxbaogao_download(pdf_other) is False
    assert is_fxbaogao_download(txt_other) is False


def test_fxbaogao_search_api_and_dom_pure_parsers():
    api_payload = {
        "code": 200,
        "data": {
            "dataList": [
                {
                    "docId": "DOC_1001",
                    "title": "<em>高频</em>订单流与微观结构因子研究",
                    "orgName": "国泰君安",
                    "pubTime": "2026-12-20 00:00:00",
                    "pageNum": 32,
                },
                {
                    "docId": "DOC_1002",
                    "title": "基于缠论与均线系统的趋势择时模型",
                    "orgName": "广发证券",
                    "pubTime": 1797638400000,
                },
            ]
        },
    }
    cands = parse_fxbaogao_search_api(api_payload)
    assert len(cands) == 2
    assert cands[0].external_id == "DOC_1001"
    assert "<em>" not in cands[0].title
    assert cands[0].author_or_org == "国泰君安"
    assert cands[0].publish_date == "2026-12-20"
    assert cands[0].canonical_url == "https://www.fxbaogao.com/view?id=DOC_1001"

    dom_html = """
    <ul class="search-list">
      <li>
        <a href="/detail/DOM_888" title="技术分析系列之四：量价背离与动量反转策略">技术分析系列之四：量价背离与动量反转策略</a>
        <span class="broker-name">申万宏源</span>
        <span class="pub-date">2026-12-18</span>
      </li>
    </ul>
    """
    dom_cands = parse_fxbaogao_search_dom(dom_html)
    assert len(dom_cands) == 1
    assert dom_cands[0].external_id == "DOM_888"
    assert dom_cands[0].author_or_org == "申万宏源"
    assert dom_cands[0].publish_date == "2026-12-18"


def test_fxbaogao_detail_parser_and_envelope_modes():
    detail_html = """
    <html>
      <body>
        <header>
          <h1>量价技术分析与高频订单簿信号构建</h1>
          <div class="meta-info"><span class="org-name">中信建投</span> 2026-12-22</div>
        </header>
        <div class="summary">本文基于高频逐笔数据提取量价动量与形态特征。</div>
        <div class="report-catalog">
          <ul><li>一、高频量价特征工程</li><li>二、样本外回测表现</li></ul>
        </div>
        <div class="report-content">
          <p>第一部分介绍订单失衡因子在国债期货上的实证检验。</p>
          <p>第二部分给出缠论笔段结合均线过滤的交易规则。</p>
        </div>
      </body>
    </html>
    """
    detail = parse_fxbaogao_detail_page(detail_html, page_url="https://www.fxbaogao.com/detail/R1")
    assert detail["title"] == "量价技术分析与高频订单簿信号构建"
    assert detail["author_or_org"] == "中信建投"
    assert detail["publish_date"] == "2026-12-22"
    assert len(detail["outline"]) == 2
    assert "订单失衡因子" in detail["readable_text"]

    md = render_detail_markdown(detail)
    assert "## 目录大纲" in md and "一、高频量价特征工程" in md

    cand = parse_fxbaogao_search_api(
        [{"docId": "R1", "title": detail["title"], "orgName": "中信建投", "pubTime": "2026-12-22"}]
    )[0]

    # Mode A: PDF + Page supplement attachment
    env_pdf = build_fxbaogao_envelope(
        source_id="fxbaogao",
        source_name="发现报告",
        candidate=cand,
        detail=detail,
        pdf_bytes=b"%PDF-1.7 fake vip pdf",
        keywords=["高频", "量价"],
        fetch_route="fxbaogao_cdp",
    )
    assert env_pdf.file_ext == "pdf"
    assert env_pdf.mime_type == "application/pdf"
    kinds = {a.kind for a in env_pdf.attachments}
    assert {"metadata", "supplement"}.issubset(kinds)
    assert "高频" in env_pdf.tags

    # Mode B: Page-read-only Markdown
    env_md = build_fxbaogao_envelope(
        source_id="fxbaogao",
        source_name="发现报告",
        candidate=cand,
        detail=detail,
        pdf_bytes=None,
        fetch_route="fxbaogao_cdp",
    )
    assert env_md.file_ext == "md"
    assert env_md.mime_type == "text/markdown"
    assert "page_read_only_no_pdf" in env_md.warnings

    # Access gate detection (never bypasses)
    assert detect_fxbaogao_access_gate("请完成安全验证后继续") == "captcha_required"
    assert detect_fxbaogao_access_gate("请先登录后查看全文") == "login_required"
    assert detect_fxbaogao_access_gate("正常研报正文内容") == ""


def test_fxbaogao_sync_downloads_copy_only_and_dedup(tmp_path: Path):
    dl_dir = tmp_path / "Downloads"
    dl_dir.mkdir()
    orig_pdf = dl_dir / "国盛证券_高频量价因子挖掘体系_2026-12-10_【发现报告 fxbaogao.com】.pdf"
    orig_bytes = b"%PDF-1.5 fxbaogao downloaded content"
    orig_pdf.write_bytes(orig_bytes)

    cfg = HubConfig(project_root=tmp_path, data_root=tmp_path / "data")
    store = InMemoryRawStore()
    conn = FxbaogaoBrowserConnector(
        source_id="fxbaogao",
        source_cfg={"name": "发现报告"},
        hub_cfg=cfg,
    )

    s1 = conn.sync_downloads(store, downloads_dir=dl_dir)
    assert s1.created == 1
    assert s1.errors == 0
    assert orig_pdf.is_file() and orig_pdf.read_bytes() == orig_bytes  # Original NEVER deleted/modified
    env = store.envelopes[0]
    assert env.source_id == "fxbaogao"
    assert env.author_or_org == "国盛证券"
    assert env.publish_date == "2026-12-10"
    assert "发现报告" not in env.title

    # Second run is idempotent via SHA-256 dedup
    s2 = conn.sync_downloads(store, downloads_dir=dl_dir)
    assert s2.created == 0
    assert s2.deduplicated == 1


def test_eastmoney_keyword_multipage_sweep(tmp_path: Path):
    assert normalize_keywords("高频,量价，缠论 技术分析") == ["高频", "量价", "缠论", "技术分析"]
    assert match_report_keywords({"title": "基于高频量价因子的择时策略"}, ["高频", "缠论", "择时"]) == ["高频", "择时"]

    pages = {
        1: {
            "data": [
                {"id": 1, "title": "普通消费行业周报", "orgSName": "某券商", "publishDate": "2026-12-25 00:00:00", "encodeUrl": "E1"},
                {"id": 2, "title": "高频量价因子与订单流择时研究", "orgSName": "华泰证券", "publishDate": "2026-12-24 00:00:00", "encodeUrl": "E2"},
            ]
        },
        2: {
            "data": [
                {"id": 3, "title": "深度学习与技术分析形态识别", "orgSName": "中信证券", "publishDate": "2026-12-23 00:00:00", "encodeUrl": "E3"},
            ]
        },
    }

    class _PagedStubHttp:
        def fetch_route(self) -> str:
            return "http_stub"

        def get_json(self, url: str, *, params: dict[str, Any] | None = None, **kwargs: Any) -> Any:
            pno = int((params or {}).get("pageNo", 1))
            return pages.get(pno, {"data": []})

        def get(self, url: str, **kwargs: Any) -> Any:
            class _R:
                status_code = 200
                text = '<a href="https://pdf.dfcfw.com/pdf/H3_TEST_1.pdf">pdf</a>'
                content = b"%PDF-1.6 fake report" if url.endswith(".pdf") else text.encode()

            return _R()

    cfg = HubConfig(project_root=tmp_path, data_root=tmp_path / "data")
    store = InMemoryRawStore()
    conn = EastmoneyReportConnector(
        source_id="em_quant_tech_reports",
        source_cfg={
            "name": "东财高频技术研报",
            "endpoint": "https://reportapi.eastmoney.com/report/jg",
            "q_type": 2,
            "page_size": 2,
            "max_pages": 5,
            "incremental_mode": "full_scan",
        },
        hub_cfg=cfg,
        http=_PagedStubHttp(),  # type: ignore[arg-type]
    )
    summary = conn.run(store, mode="incremental", limit=5, keywords="高频,量价,技术分析,深度学习")
    assert summary.created == 2
    assert summary.errors == 0
    titles = [e.title for e in store.envelopes]
    assert "高频量价因子与订单流择时研究" in titles
    assert "深度学习与技术分析形态识别" in titles
    assert "普通消费行业周报" not in titles
    assert "高频" in store.envelopes[0].tags


def test_status_matrix_and_cli_commands(tmp_path: Path):
    cfg = HubConfig(project_root=tmp_path, data_root=tmp_path / "data")
    cfg.catalog_dir.mkdir(parents=True, exist_ok=True)
    # Create minimal catalog.db with raw_items table
    db = sqlite3.connect(cfg.catalog_db_path)
    db.execute(
        """
        CREATE TABLE raw_items (
            raw_id TEXT, source_type TEXT, source_id TEXT,
            publish_date TEXT, ingested_at TEXT, is_latest INTEGER
        )
        """
    )
    db.execute(
        "INSERT INTO raw_items VALUES ('r1', 'news', 'cls_telegraph', '2026-12-25', '2026-12-25T15:00:00+08:00', 1)"
    )
    db.commit()
    db.close()

    real_sources_yaml = Path(__file__).resolve().parents[2] / "configs" / "sources.yaml"
    matrix = build_status_matrix(cfg, sources_yaml=real_sources_yaml)
    assert matrix["total_catalog_records"] == 1
    by_id = {e["source_id"]: e for e in matrix["entries"]}
    assert by_id["cls_telegraph"]["bucket"] == "active_with_data"
    assert by_id["cls_telegraph"]["records_count"] == 1
    assert by_id["hibor"]["bucket"] == "blocked_or_replaced"
    assert by_id["fxbaogao"]["bucket"] == "needs_auth_or_setup"

    runner = CliRunner()
    r_mat = runner.invoke(ingest_app, ["status-matrix", "--json"])
    assert r_mat.exit_code == 0
    parsed = json.loads(r_mat.output)
    assert "summary" in parsed and "entries" in parsed

    r_doc = runner.invoke(ingest_app, ["fxbaogao", "doctor", "--json"])
    assert r_doc.exit_code == 0
    doc_data = json.loads(r_doc.output)
    assert "mode_1_cdp" in doc_data and "mode_3_downloads_sync" in doc_data

    r_sync = runner.invoke(ingest_app, ["fxbaogao", "sync-downloads", "--downloads-dir", str(tmp_path), "--dry-run"])
    assert r_sync.exit_code == 0
    sync_data = json.loads(r_sync.output)
    assert sync_data["source_id"] == "fxbaogao"


def test_eastmoney_exclude_keywords_filters_non_financial_noise(tmp_path: Path):
    assert match_exclude_keywords({"title": "2026中国新就业形态与社会化用工白皮书"}, ["就业形态", "白皮书"]) == [
        "就业形态",
        "白皮书",
    ]
    assert match_exclude_keywords({"title": "高频量价因子与订单流微观结构研究"}, ["就业形态", "社会化用工", "白皮书"]) == []

    pages = {
        1: {
            "data": [
                {
                    "id": 101,
                    "title": "新就业形态与灵活用工消费趋势白皮书",
                    "orgSName": "某咨询",
                    "publishDate": "2026-12-25 00:00:00",
                    "encodeUrl": "NOISE1",
                },
                {
                    "id": 102,
                    "title": "高频量价因子构造与微观结构订单流实证",
                    "orgSName": "华泰证券",
                    "publishDate": "2026-12-24 00:00:00",
                    "encodeUrl": "QUANT1",
                },
                {
                    "id": 103,
                    "title": "招聘平台行业深度：社会化用工与量化评估",
                    "orgSName": "某券商",
                    "publishDate": "2026-12-23 00:00:00",
                    "encodeUrl": "NOISE2",
                },
            ]
        }
    }

    class _NoiseStubHttp:
        def fetch_route(self) -> str:
            return "http_stub"

        def get_json(self, url: str, *, params: dict[str, Any] | None = None, **kwargs: Any) -> Any:
            return pages.get(int((params or {}).get("pageNo", 1)), {"data": []})

        def get(self, url: str, **kwargs: Any) -> Any:
            class _R:
                status_code = 200
                text = '<a href="https://pdf.dfcfw.com/pdf/H3_Q1_1.pdf">pdf</a>'
                content = b"%PDF-1.6 quant report" if url.endswith(".pdf") else text.encode()

            return _R()

    cfg = HubConfig(project_root=tmp_path, data_root=tmp_path / "data")
    store = InMemoryRawStore()
    conn = EastmoneyReportConnector(
        source_id="em_quant_tech_reports",
        source_cfg={
            "name": "东财高频技术研报",
            "endpoint": "https://reportapi.eastmoney.com/report/jg",
            "q_type": 2,
            "page_size": 10,
            "max_pages": 2,
            "incremental_mode": "full_scan",
            "keywords": ["形态", "高频量价", "量化", "订单流"],
            "exclude_keywords": ["就业形态", "社会化用工", "灵活用工", "招聘", "消费趋势", "白皮书"],
        },
        hub_cfg=cfg,
        http=_NoiseStubHttp(),  # type: ignore[arg-type]
    )
    summary = conn.run(store, mode="incremental", limit=5)
    assert summary.created == 1
    assert summary.errors == 0
    assert [e.title for e in store.envelopes] == ["高频量价因子构造与微观结构订单流实证"]


def test_fxbaogao_topic_presets_config_and_cli():
    import pytest
    from research_hub.collectors.core.registry import load_registry

    reg = load_registry()
    conn = reg.build("fxbaogao")
    assert isinstance(conn, FxbaogaoBrowserConnector)
    presets = conn.list_topics()
    expected = {"高频量价因子", "微观结构订单流", "技术分析形态择时", "机器学习特征筛选", "量价动量反转"}
    assert expected.issubset(set(presets.keys()))
    assert presets["高频量价因子"]["query"] == "高频 量价 因子"
    assert presets["高频量价因子"]["limit"] == 6

    p = resolve_fxbaogao_topic(conn.cfg, "微观结构订单流")
    assert p["query"] == "微观结构 订单流 因子"
    assert "订单流" in p["tags"]

    assert resolve_fxbaogao_topic_presets({"topics": {"simple": "缠论 择时"}})["simple"]["query"] == "缠论 择时"

    with pytest.raises(KeyError):
        resolve_fxbaogao_topic(conn.cfg, "不存在的主题")

    runner = CliRunner()
    res = runner.invoke(ingest_app, ["fxbaogao", "topics", "--json"])
    assert res.exit_code == 0
    cli_topics = json.loads(res.output)
    assert expected.issubset(set(cli_topics.keys()))


def test_fxbaogao_require_quant_filter():
    from research_hub.collectors.connectors.fxbaogao import filter_fxbaogao_candidate
    from research_hub.collectors.core.base import CandidateRef

    def _cand(title: str, industry: str = "") -> CandidateRef:
        return CandidateRef(
            external_id="1",
            dedup_key="fxbaogao:1",
            title=title,
            canonical_url="https://www.fxbaogao.com/view?id=1",
            original_url="https://www.fxbaogao.com/view?id=1",
            extra={"industry": industry},
        )

    ok1, _ = filter_fxbaogao_candidate(_cand("金融工程专题：基于订单簿失衡的高频量价因子构造"), require_quant=True)
    assert ok1 is True

    ok2, reason2 = filter_fxbaogao_candidate(_cand("房地产行业高频数据跟踪：新房成交量价齐升"), require_quant=True)
    assert ok2 is False
    assert reason2.startswith("excluded:")

    ok3, reason3 = filter_fxbaogao_candidate(_cand("2026年全球半导体晶圆代工展望"), require_quant=True)
    assert ok3 is False
    assert reason3.startswith("excluded:")

    ok4, reason4 = filter_fxbaogao_candidate(_cand("某上市公司年报点评"), require_quant=True)
    assert ok4 is False
    assert reason4 == "missing_quant_signal"

    ok5, reason5 = filter_fxbaogao_candidate(_cand("汽车零部件轻量化技术突破"), require_quant=True)
    assert ok5 is False
    assert reason5.startswith("excluded:")

    ok6, reason6 = filter_fxbaogao_candidate(_cand("国泰君安期货商品研究晨报"), require_quant=True)
    assert ok6 is False
    assert reason6.startswith("excluded:")


def test_arxiv_paper_connector_offline(tmp_path: Path):
    from research_hub.collectors.connectors.reports import ArxivPaperConnector, parse_arxiv_atom_feed

    atom_xml = """<?xml version="1.0" encoding="UTF-8"?>
    <feed xmlns="http://www.w3.org/2005/Atom">
      <entry>
        <id>http://arxiv.org/abs/2612.01234v1</id>
        <published>2026-12-20T12:00:00Z</published>
        <title>Deep Limit Order Book Microstructure and Intraday Alpha</title>
        <summary>We study multi-level order flow imbalance across equities and futures.</summary>
        <author><name>Alice Quant</name></author>
        <author><name>Bob Micro</name></author>
        <category term="q-fin.TR" />
        <link title="pdf" href="https://arxiv.org/pdf/2612.01234v1.pdf" type="application/pdf" />
      </entry>
    </feed>"""

    parsed = parse_arxiv_atom_feed(atom_xml)
    assert len(parsed) == 1
    assert parsed[0]["arxiv_base_id"] == "2612.01234"
    assert parsed[0]["publish_date"] == "2026-12-20"

    class _ArxivStubHttp:
        def fetch_route(self) -> str:
            return "http_stub"

        def get(self, url: str, **kwargs: Any) -> Any:
            class _R:
                status_code = 200
                text = atom_xml
                content = b"%PDF-1.7 arxiv paper" if url.endswith(".pdf") else atom_xml.encode()

            return _R()

    cfg = HubConfig(project_root=tmp_path, data_root=tmp_path / "data")
    store = InMemoryRawStore()
    conn = ArxivPaperConnector(
        source_id="arxiv_microstructure",
        source_cfg={"name": "arXiv Microstructure", "download_pdf": True},
        hub_cfg=cfg,
        http=_ArxivStubHttp(),  # type: ignore[arg-type]
    )
    summary = conn.run(store, mode="incremental", limit=5)
    assert summary.created == 1
    assert summary.errors == 0
    assert store.envelopes[0].file_ext == "pdf"
    assert store.envelopes[0].source_meta["language"] == "en"
    assert store.envelopes[0].dedup_key == "arxiv_microstructure:2612.01234"

    # Also verify id_list mode passes id_list param directly
    captured_params: list[dict[str, Any]] = []

    class _IdListStubHttp(_ArxivStubHttp):
        def get(self, url: str, *, params: dict[str, Any] | None = None, **kwargs: Any) -> Any:
            if params:
                captured_params.append(dict(params))
            return super().get(url, **kwargs)

    conn2 = ArxivPaperConnector(
        source_id="arxiv_microstructure",
        source_cfg={"name": "arXiv Microstructure", "download_pdf": False},
        hub_cfg=cfg,
        http=_IdListStubHttp(),  # type: ignore[arg-type]
    )
    list(conn2.discover(id_list=["1601.00991", "2306.12964"]))
    assert captured_params == [{"id_list": "1601.00991,2306.12964"}]
