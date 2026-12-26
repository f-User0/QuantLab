"""Tests for static Markdown views, FastAPI Web dashboard, ijson backfill, CLI, and factor-lab migration."""

from __future__ import annotations

import json
import sys
import zipfile
from pathlib import Path

from fastapi.testclient import TestClient
from typer.testing import CliRunner

sys.path.insert(0, str(Path(__file__).parent))
from _helpers import REAL_WECHAT_325B_STUB, make_valid_pdf_bytes  # noqa: E402

from research_hub.common.contracts import RawEnvelope
from research_hub.raw_store.backfill import backfill_market_file, backfill_policy_raw, backfill_wechat_json
from research_hub.raw_store.cli import app as raw_cli_app
from research_hub.raw_store.store import RawStore
from research_hub.raw_store.views import generate_views
from research_hub.raw_store.web.app import create_app

# Allow importing scripts/migrate_factor_lab.py cleanly
SCRIPTS_DIR = Path(__file__).resolve().parents[2] / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))
import migrate_factor_lab as mfl  # noqa: E402


def test_static_markdown_views_zero_absolute_paths_and_dual_links(tmp_path: Path) -> None:
    store = RawStore(data_root=tmp_path / "data")
    r = store.ingest(
        RawEnvelope(
            source_type="policy",
            source_id="politburo",
            source_name="中共中央政治局会议",
            title="分析研究当前经济形势和经济工作",
            payload=(
                "会议指出，要实施更加积极的财政政策和适度宽松的货币政策，加强超常规逆周期调节，大力提振消费，"
                "提高投资效益，全方位扩大国内需求，稳住楼市股市，防范化解重点领域风险和外部冲击，稳定预期、激发活力。"
            ),
            mime_type="text/markdown",
            file_ext="md",
            publish_date="2026-04-28",
            publish_precision="day",
        )
    )
    assert r.raw_id is not None
    store.mark_etl_status(
        raw_id=r.raw_id,
        consumer_name="default_cleaner",
        consumer_version="v1.0",
        status="done",
        curated_rel_path="curated/docs/policy/politburo_20260428.md",
    )
    # Also add a quarantined item so quality_report.md is populated
    store.ingest(
        RawEnvelope(
            source_type="wechat",
            source_id="wechat_x",
            source_name="测试",
            title="空壳",
            payload=REAL_WECHAT_325B_STUB,
            mime_type="text/plain",
            file_ext="txt",
        )
    )

    outputs = generate_views(store)
    assert "INDEX.md" in outputs
    assert "recent_30d.md" in outputs
    assert "quality_report.md" in outputs

    # Verify ZERO absolute paths exist in ANY generated Markdown view
    for name, md_path in outputs.items():
        text = md_path.read_text(encoding="utf-8")
        assert str(tmp_path) not in text, f"Absolute path leaked in {name}"
        assert "/Users/" not in text, f"Absolute /Users/ path leaked in {name}"

    src_md = (store.config.catalog_views_dir / "by_source" / "policy__politburo.md").read_text(encoding="utf-8")
    assert "[可读版](../../../curated/docs/policy/politburo_20260428.md)" in src_md
    assert "raw/policy/politburo/2026/" in src_md


def test_fastapi_web_dashboard_routes_and_previews(tmp_path: Path) -> None:
    store = RawStore(data_root=tmp_path / "data")
    pdf_r = store.ingest(
        RawEnvelope(
            source_type="report",
            source_id="em_report",
            source_name="东财研报",
            title="十年国债利率定价模型",
            author_or_org="东证期货",
            payload=make_valid_pdf_bytes(),
            mime_type="application/pdf",
            file_ext="pdf",
            publish_date="2026-05-10",
            publish_precision="day",
        )
    )
    csv_r = store.ingest(
        RawEnvelope(
            source_type="market_data",
            source_id="wind_legacy",
            source_name="Wind",
            dataset_name="yield_curve",
            title="daily_yield",
            payload="date,1y,10y\n2026-05-10,1.45,1.88\n2026-05-11,1.46,1.90\n",
            mime_type="text/csv",
            file_ext="csv",
            publish_date="2026-05-11",
            publish_precision="day",
        )
    )
    news_r = store.ingest(
        RawEnvelope(
            source_type="news",
            source_id="cls",
            source_name="财联社",
            title="资金面宽松DR007下行",
            payload=json.dumps({"content": "银行间市场流动性充裕，DR007下行5bp。"}, ensure_ascii=False),
            mime_type="application/json",
            file_ext="json",
            publish_date="2026-05-11",
            publish_precision="minute",
        )
    )
    quar_r = store.ingest(
        RawEnvelope(
            source_type="wechat",
            source_id="wechat_q",
            source_name="Q",
            title="stub",
            payload=REAL_WECHAT_325B_STUB,
            mime_type="text/plain",
            file_ext="txt",
        )
    )

    app = create_app(store=store)
    client = TestClient(app)

    assert client.get("/").status_code == 200
    st = client.get("/api/stats").json()
    assert st["total_items"] == 3
    assert st["quarantine_open"] == 1

    # Search short CJK & long phrase
    s_res = client.get("/api/search", params={"q": "利率"}).json()
    assert s_res["total"] == 1
    assert s_res["items"][0]["raw_id"] == pdf_r.raw_id

    # PDF preview & file stream
    p_pdf = client.get(f"/api/raw/{pdf_r.raw_id}/preview").json()
    assert p_pdf["kind"] == "pdf"
    f_pdf = client.get(f"/api/raw/{pdf_r.raw_id}/file")
    assert f_pdf.status_code == 200
    assert f_pdf.content.startswith(b"%PDF-")

    # CSV table preview
    p_csv = client.get(f"/api/raw/{csv_r.raw_id}/preview").json()
    assert p_csv["kind"] == "csv"
    assert p_csv["headers"] == ["date", "1y", "10y"]
    assert len(p_csv["rows"]) == 2

    # JSONL news exact line preview & file endpoint
    p_news = client.get(f"/api/raw/{news_r.raw_id}/preview").json()
    assert p_news["kind"] == "json"
    assert "DR007" in p_news["content"]
    f_news = client.get(f"/api/raw/{news_r.raw_id}/file")
    assert f_news.status_code == 200
    assert json.loads(f_news.content)["raw_id"] == news_r.raw_id

    # Quarantine listing & resolve
    q_list = client.get("/api/quarantine").json()
    assert len(q_list) == 1
    res_q = client.post(f"/api/quarantine/{quar_r.quarantine_id}/resolve", json={"resolved_status": "discarded"})
    assert res_q.status_code == 200
    assert client.get("/api/stats").json()["quarantine_open"] == 0

    # Rebuild catalog via API
    rb = client.post("/api/catalog/rebuild")
    assert rb.status_code == 200
    assert rb.json()["ok"] is True


def test_ijson_streaming_backfill_idempotency_and_policy_raw_market(tmp_path: Path) -> None:
    store = RawStore(data_root=tmp_path / "data")

    # 1. WeChat JSON streaming backfill (valid + stub + duplicate)
    wc_json = tmp_path / "articles_full.json"
    articles = [
        {
            "account_name": "华泰证券固收研究",
            "title": "6月金融数据深度点评",
            "date": "2026-07-14",
            "link": "https://mp.weixin.qq.com/s?__biz=MzA1&mid=1001&idx=1&chksm=aaa#rd",
            "content": (
                "央行公布最新金融数据，社融同比增速回升至年内高点，政府债靠前发力与信贷结构改善共同支撑债市基本面。"
                "资金面保持合理充裕，短端利率下行带动国债收益率曲线进一步陡峭化，建议关注中短久期利率债配置机会。"
            ),
        },
        {
            "account_name": "中金固定收益研究",
            "title": "反爬失败页",
            "date": "2026-07-14",
            "link": "https://mp.weixin.qq.com/s?__biz=MzA2&mid=1002&idx=1",
            "content": REAL_WECHAT_325B_STUB,
        },
    ]
    wc_json.write_text(json.dumps(articles, ensure_ascii=False), encoding="utf-8")

    rep1 = backfill_wechat_json(store, wc_json)
    assert rep1.created == 1
    assert rep1.quarantined == 1

    # Re-run with same file -> 100% idempotent deduplication (zero new items created)
    rep2 = backfill_wechat_json(store, wc_json)
    assert rep2.created == 0
    assert rep2.deduplicated == 1

    # 2. Policy raw HTML recovery attaches to existing policy record
    pol = store.ingest(
        RawEnvelope(
            source_type="policy",
            source_id="cewc",
            source_name="中央经济工作会议",
            title="2025年中央经济工作会议",
            payload=(
                "2025年中央经济工作会议在北京举行，会议部署实施更加积极的财政政策和适度宽松的货币政策，扩大国内需求，"
                "提高财政赤字率，增加发行超长期特别国债，适时降准降息，保持流动性充裕，推动经济持续回升向好。"
            ),
            mime_type="text/markdown",
            file_ext="md",
            publish_date="2025-12-11",
            publish_precision="day",
        )
    )
    raw_recovery_dir = tmp_path / "recovered_raw" / "cewc" / "2025"
    raw_recovery_dir.mkdir(parents=True)
    (raw_recovery_dir / "20251211_2025年中央经济工作会议_f098cbb5.html").write_text(
        "<html><body><h1>2025年中央经济工作会议</h1><p>原文快照内容足够长以满足归档留证要求。</p></body></html>",
        encoding="utf-8",
    )
    pol_rep1 = backfill_policy_raw(store, tmp_path / "recovered_raw")
    assert pol_rep1["attached"] == 1
    assert len(store.list_attachments(pol.raw_id)) == 1  # type: ignore[arg-type]
    # Re-run policy backfill -> deduplicated
    pol_rep2 = backfill_policy_raw(store, tmp_path / "recovered_raw")
    assert pol_rep2["attached"] == 0
    assert pol_rep2["deduplicated"] == 1

    # 3. Market file backfill
    mkt_csv = tmp_path / "api_wind_daily.csv"
    mkt_csv.write_bytes(b"\xef\xbb\xbfdate,TB0YWI0C\n2026-06-10,1.85\n")
    m1 = backfill_market_file(store, mkt_csv, source_id="wind_legacy", dataset_name="daily_long", publish_date="2026-06-10")
    assert m1.status == "created"
    m2 = backfill_market_file(store, mkt_csv, source_id="wind_legacy", dataset_name="daily_long", publish_date="2026-06-10")
    assert m2.status == "deduplicated"


def test_migrate_factor_lab_mini_fixture_and_cli(tmp_path: Path) -> None:
    # Build realistic mini factor-lab structure covering all 5 domains + redundant zips
    fl = tmp_path / "factor-lab"

    # 1. Policy text + manifest (with legacy absolute path) + redundant text.zip
    pol_dir = fl / "定向数据解读" / "results" / "text" / "politburo" / "2026"
    pol_dir.mkdir(parents=True)
    md_file = pol_dir / "20260428_经济工作.md"
    md_file.write_text(
        "---\ntitle: 经济工作\n---\n"
        "中共中央政治局召开会议分析研究当前经济形势和经济工作，强调坚持稳中求进工作总基调，强化财政政策与货币政策协同发力，"
        "加快地方政府专项债券发行使用进度，保持流动性合理充裕，巩固和增强经济回升向好态势。",
        encoding="utf-8",
    )
    manifest_rec = {
        "source_id": "politburo",
        "source_name": "中共中央政治局会议",
        "title": "分析研究当前经济形势和经济工作",
        "publish_date": "2026-04-28",
        "publish_datetime": "2026-04-28",
        "publish_precision": "day",
        "url": "https://www.12371.cn/2026/04/28/test.shtml",
        "text_path": "/Users/fengrl/Documents/old/定向数据解读/results/text/politburo/2026/20260428_经济工作.md",
    }
    (fl / "定向数据解读" / "results" / "manifest.jsonl").write_text(
        json.dumps(manifest_rec, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    with zipfile.ZipFile(fl / "定向数据解读" / "results" / "text.zip", "w") as zf:
        zf.writestr("text/politburo/2026/dummy.md", "should be skipped")

    # 2. WeChat texts (1 valid + 1 325B stub) + articles_index.csv (with 1 extra missing LFS entry)
    wc_base = fl / "公众号宏观整理" / "公众号爬取" / "results" / "公众号爬取原始资料"
    wc_txts = wc_base / "full_crawl_all_merged_20260714_095121" / "texts"
    wc_txts.mkdir(parents=True)
    (wc_txts / "aaa111.txt").write_text(
        "【正文】\n【华泰固收】社融点评\n原创\n华泰固收\n"
        "6月社会融资规模超出市场预期，政府债发行加速带动流动性环境维持合理充裕，利率曲线呈现牛陡特征。"
        "从结构来看，居民中长期贷款边际企稳，企业债券融资放量，后续重点观察财政支出节奏与公开市场操作变化。",
        encoding="utf-8",
    )
    (wc_txts / "bbb222.txt").write_text(REAL_WECHAT_325B_STUB, encoding="utf-8")
    wc_idx_dir = wc_base / "full_crawl_all_merged_20260720"
    wc_idx_dir.mkdir(parents=True)
    (wc_idx_dir / "articles_index.csv").write_text(
        "date,account_name,title,link,source_dir\n"
        "2026-07-14,华泰证券固收研究,【华泰固收】社融点评,https://mp.weixin.qq.com/s?__biz=1&mid=2&idx=1,d1\n"
        "2026-07-18,中金固定收益研究,仅在LFS中的缺失文章,https://mp.weixin.qq.com/s?__biz=1&mid=3&idx=1,d2\n",
        encoding="utf-8",
    )

    # 3. Report PDF with dirty fxbaogao suffix
    pdf_dir = fl / "国债现货研报提取" / "国债现货研报"
    pdf_dir.mkdir(parents=True)
    (pdf_dir / "东证期货_国债重要因子_【发现报告 fxbaogao.com】_副本.pdf").write_bytes(make_valid_pdf_bytes())

    # 4. Wind db_data
    wind_dir = fl / "宏观判断" / "db_data"
    (wind_dir / "output").mkdir(parents=True)
    (wind_dir / "api_wind_indicators_all.csv").write_text("id,indicators_code\n1,TB0YWI0C\n", encoding="utf-8")
    (wind_dir / "api_wind_date.csv").write_bytes(b"\xef\xbb\xbfrdate,week_id\n2026-06-10,202624\n")
    (wind_dir / "output" / "daily_output.csv").write_text("date,TB0YWI0C\n2026-06-10,1.88\n", encoding="utf-8")

    # 5. THS macro chain + image + redundant garbled zip
    ths_dir = fl / "宏观传导链路" / "同花顺"
    (ths_dir / "截图").mkdir(parents=True)
    (ths_dir / "国债期货影响因素.md").write_text(
        "# 国债期货影响因素\n资金面、通胀预期、政府债供给节奏与海外美债收益率构成国债期货核心定价锚。",
        encoding="utf-8",
    )
    (ths_dir / "截图" / "chart1.jpg").write_bytes(b"\xff\xd8\xff\xe0fakejpegdata")
    with zipfile.ZipFile(ths_dir / "截图(1).zip", "w") as zf:
        zf.writestr("junk.jpg", b"skipme")

    data_root = tmp_path / "hub_data"
    store = RawStore(data_root=data_root)

    # First run
    res1 = mfl.migrate_factor_lab(fl, store=store, refresh_views=True)
    assert res1["sections"]["policy"]["created"] == 1
    assert res1["sections"]["wechat"]["created"] == 1
    assert res1["sections"]["wechat"]["quarantined"] == 1
    assert res1["sections"]["wechat"]["missing_body_count"] == 1
    assert res1["sections"]["report_pdf"]["created"] == 1
    assert res1["sections"]["wind_market_data"]["created"] == 3
    assert res1["sections"]["ths_macro_chain"]["created"] == 1
    assert (data_root / "catalog" / "backfill_gap_report.json").is_file()

    # Verify zip files were NOT ingested
    assert store.search(file_ext="zip")["total"] == 0
    # Verify PDF dirty suffix stripped
    pdf_item = store.search(source_id="fxbaogao_legacy")["items"][0]
    assert "发现报告" not in pdf_item["title"]
    assert pdf_item["author_or_org"] == "东证期货"

    # Second run -> 100% idempotent (0 new created across all sections)
    res2 = mfl.migrate_factor_lab(fl, store=store, refresh_views=False)
    for sec_name, sec in res2["sections"].items():
        assert sec.get("created", 0) == 0, f"Section {sec_name} created duplicates on rerun"

    # CLI smoke test against migrated store
    runner = CliRunner()
    r_stats = runner.invoke(raw_cli_app, ["stats", "--data-root", str(data_root), "--json"])
    assert r_stats.exit_code == 0
    assert json.loads(r_stats.stdout)["total_items"] == 7

    r_search = runner.invoke(raw_cli_app, ["search", "社融", "--data-root", str(data_root), "--json"])
    assert r_search.exit_code == 0
    assert json.loads(r_search.stdout)["total"] == 1

    r_quar = runner.invoke(raw_cli_app, ["quarantine", "list", "--data-root", str(data_root), "--json"])
    assert r_quar.exit_code == 0
    quar_items = json.loads(r_quar.stdout)
    assert len(quar_items) == 1
    assert quar_items[0]["reason_code"] == "wechat_anti_crawl_stub"
