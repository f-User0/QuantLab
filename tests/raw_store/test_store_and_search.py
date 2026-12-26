"""Unit tests for RawStorePort compliance, dedup/versioning, JSONL news offsets, FTS5 & ETL callbacks."""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _helpers import REAL_WECHAT_325B_STUB, make_valid_pdf_bytes  # noqa: E402

from research_hub.common.contracts import AttachmentInput, RawEnvelope, RawStorePort
from research_hub.raw_store.store import RawStore


def test_raw_store_satisfies_protocol_and_dual_dedup_versioning(tmp_path: Path) -> None:
    store = RawStore(data_root=tmp_path / "data")
    assert isinstance(store, RawStorePort)

    body_v1 = "中国人民银行货币政策委员会2026年第一季度例会强调加大逆周期调节力度，保持流动性合理充裕，促进社会综合融资成本稳中有降。"
    env1 = RawEnvelope(
        source_type="policy",
        source_id="pboc_mpc",
        source_name="货币政策委员会例会",
        title="2026年Q1货币政策委员会例会通稿",
        payload=body_v1,
        mime_type="text/markdown",
        file_ext="md",
        canonical_url="https://www.pbc.gov.cn/mpc/2026q1.html?utm_source=test",
        original_url="https://www.pbc.gov.cn/mpc/2026q1.html?utm_source=test",
        publish_date="2026-03-31",
        publish_precision="day",
        tags=["货币政策", "降准"],
    )
    r1 = store.ingest(env1)
    assert r1.status == "created"
    assert r1.raw_id is not None
    assert r1.version_no == 1
    assert store.exists_url("pboc_mpc", "https://www.pbc.gov.cn/mpc/2026q1.html")
    assert store.get_watermark("pboc_mpc") == "2026-03-31"

    # Identical content -> deduplicated (even with different tracking params), fills author_or_org
    env1_dup = env1.model_copy(
        update={
            "canonical_url": "https://www.pbc.gov.cn/mpc/2026q1.html?from=wechat",
            "author_or_org": "中国人民银行",
        }
    )
    r_dup = store.ingest(env1_dup)
    assert r_dup.status == "deduplicated"
    assert r_dup.raw_id == r1.raw_id
    rec_enriched = store.get_record(r1.raw_id)
    assert rec_enriched is not None
    assert rec_enriched.author_or_org == "中国人民银行"

    # Same URL, updated content -> updated_version (old file untouched, version_no=2)
    body_v2 = body_v1 + "\n补充修订：择机降准降息，维护债券市场平稳运行。"
    env2 = env1.model_copy(update={"payload": body_v2})
    r2 = store.ingest(env2)
    assert r2.status == "updated_version"
    assert r2.version_no == 2
    assert r2.raw_id != r1.raw_id
    assert r2.raw_rel_path != r1.raw_rel_path
    # Both immutable files must exist on disk
    assert store.resolve_abs_path(r1.raw_rel_path).is_file()  # type: ignore[arg-type]
    assert store.resolve_abs_path(r2.raw_rel_path).is_file()  # type: ignore[arg-type]
    assert store.get_record(r1.raw_id).is_latest is False  # type: ignore[union-attr]
    assert store.get_record(r2.raw_id).is_latest is True  # type: ignore[union-attr]


def test_snapshot_replace_mode_and_dedup_key(tmp_path: Path) -> None:
    store = RawStore(data_root=tmp_path / "data")
    csv_v1 = "ts,close\n2026-06-10 10:00,104.25\n"
    csv_v2 = "ts,close\n2026-06-10 10:00,104.25\n2026-06-10 15:00,104.40\n"

    env_v1 = RawEnvelope(
        source_type="market_data",
        source_id="em_kline",
        source_name="东财国债期货",
        dataset_name="futures_5m",
        title="T2609_20260610",
        payload=csv_v1,
        mime_type="text/csv",
        file_ext="csv",
        external_id="T2609_2026-06-10",
        publish_date="2026-06-10",
        publish_precision="day",
        write_mode="snapshot_replace",
    )
    r1 = store.ingest(env_v1)
    assert r1.status == "created"
    assert store.exists_dedup_key("em_kline:T2609_2026-06-10")

    r2 = store.ingest(env_v1.model_copy(update={"payload": csv_v2}))
    assert r2.status == "updated_version"
    assert r2.version_no == 2
    assert store.stats()["total_items"] == 1  # only latest counted


def test_news_daily_jsonl_aggregation_and_exact_byte_offset_read(tmp_path: Path) -> None:
    store = RawStore(data_root=tmp_path / "data")
    items = [
        RawEnvelope(
            source_type="news",
            source_id="cls_telegraph",
            source_name="财联社电报",
            title=f"快讯第{i}条：央行公开市场净投放{i * 100}亿元",
            payload=json.dumps({"seq": i, "content": f"央行今日开展7天期逆回购操作，净投放{i * 100}亿元。"}, ensure_ascii=False),
            mime_type="application/json",
            file_ext="json",
            external_id=f"cls_{i}",
            publish_datetime=f"2026-06-12T09:{i:02d}:00+08:00",
            publish_precision="minute",
        )
        for i in range(1, 6)
    ]
    report = store.ingest_batch(items)
    assert report.created == 5
    assert report.errors == 0

    # All 5 news items share ONE single daily JSONL file
    res = store.search(source_type="news", limit=10)
    assert res["total"] == 5
    rel_paths = {it["raw_rel_path"] for it in res["items"]}
    assert rel_paths == {"raw/news/cls_telegraph/2026/06/2026-06-12.jsonl"}

    # Verify exact O(1) seek read returns the exact JSON line for each item
    for it in res["items"]:
        raw_bytes = store.read_raw_bytes(it["raw_id"])
        obj = json.loads(raw_bytes.decode("utf-8"))
        assert obj["raw_id"] == it["raw_id"]
        assert obj["title"] == it["title"]
        assert "净投放" in obj["payload"]["content"]


def test_fts5_long_and_short_cjk_search_plus_pdf_backfill_and_attachments(tmp_path: Path) -> None:
    store = RawStore(data_root=tmp_path / "data")

    # 1. Quarantine a WeChat 325B stub
    q_res = store.ingest(
        RawEnvelope(
            source_type="wechat",
            source_id="wechat_test",
            source_name="测试公众号",
            title="被拦截文章",
            payload=REAL_WECHAT_325B_STUB,
            mime_type="text/plain",
            file_ext="txt",
        )
    )
    assert q_res.status == "quarantined"
    assert q_res.quarantine_id is not None

    # 2. Ingest a valid PDF report with an image attachment
    pdf_bytes = make_valid_pdf_bytes()
    pdf_res = store.ingest(
        RawEnvelope(
            source_type="report",
            source_id="em_report",
            source_name="东方财富研报",
            title="国债收益率曲线陡峭化专题",
            author_or_org="国盛证券",
            payload=pdf_bytes,
            mime_type="application/pdf",
            file_ext="pdf",
            publish_date="2026-05-20",
            publish_precision="day",
            attachments=[
                AttachmentInput(
                    kind="image",
                    filename="curve_chart.png",
                    mime_type="image/png",
                    payload=b"\x89PNG\r\n\x1a\nfakeimagebytes",
                    caption="10Y-1Y期限利差",
                )
            ],
        )
    )
    assert pdf_res.status == "created"
    assert pdf_res.raw_id is not None
    atts = store.list_attachments(pdf_res.raw_id)
    assert len(atts) == 1
    assert store.resolve_abs_path(atts[0].rel_path).is_file()

    # Before ETL text backfill, searching for internal PDF term returns 0
    assert store.search(q="特别国债发行节奏")["total"] == 0

    # Pillar 3 iterates pending items (quarantined item must NOT appear; PDF with warn flag MUST appear)
    pending = list(store.iter_pending_for_etl(consumer_name="default_cleaner", consumer_version="v1.0"))
    assert [p.raw_id for p in pending] == [pdf_res.raw_id]

    # Pillar 3 marks ETL done and sends extracted PDF text back into Pillar 2 FTS5
    store.mark_etl_status(
        raw_id=pdf_res.raw_id,
        consumer_name="default_cleaner",
        consumer_version="v1.0",
        status="done",
        curated_rel_path="curated/docs/report/2026/curve.md",
        extracted_search_text="本报告系统测算超长期特别国债发行节奏与央行买债操作对十年期国债利率的边际冲击，预计降息窗口在三季度打开。",
    )

    # Now pending queue for v1.0 is empty, while a new consumer v2.0 still sees it!
    assert list(store.iter_pending_for_etl("default_cleaner", "v1.0")) == []
    assert len(list(store.iter_pending_for_etl("default_cleaner", "v2.0"))) == 1

    # Long CJK phrase (>=3 chars) -> FTS5 trigram
    long_hit = store.search(q="特别国债发行节奏")
    assert long_hit["mode"] == "fts5_trigram"
    assert long_hit["total"] == 1
    assert long_hit["items"][0]["raw_id"] == pdf_res.raw_id
    assert long_hit["items"][0]["curated_rel_path"] == "curated/docs/report/2026/curve.md"

    # Short 2-char CJK ("降息") -> automatic LIKE fallback still finds PDF body!
    short2_hit = store.search(q="降息")
    assert short2_hit["mode"] == "like_fallback"
    assert short2_hit["total"] == 1
    assert "<mark>降息</mark>" in short2_hit["items"][0]["snippet"]

    # Single 1-char CJK ("债") -> automatic LIKE fallback
    short1_hit = store.search(q="债")
    assert short1_hit["mode"] == "like_fallback"
    assert short1_hit["total"] == 1
