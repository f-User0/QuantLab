"""Comprehensive tests for Iteration v6: UnifiedResearchDB + Decoupled Pure REST API (/api/v1)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "raw_store"))
from _helpers import make_valid_pdf_bytes  # noqa: E402

from research_hub.api.app import create_app
from research_hub.common.contracts import RawEnvelope
from research_hub.raw_store.store import RawStore
from research_hub.raw_store.unified_db import UnifiedResearchDB


def _seed_v6_workspace(tmp_path: Path) -> tuple[RawStore, str]:
    store = RawStore(data_root=tmp_path / "data")
    pdf_res = store.ingest(
        RawEnvelope(
            source_type="report",
            source_id="fxbaogao_legacy",
            source_name="发现报告存量研报",
            title="国债期货高频量价与微观结构因子研究",
            author_or_org="东证期货研究所",
            payload=make_valid_pdf_bytes(),
            mime_type="application/pdf",
            file_ext="pdf",
            publish_date="2026-01-15",
            publish_precision="day",
        )
    )
    assert pdf_res.raw_id is not None

    docs_dir = store.config.curated_dir / "documents"
    docs_dir.mkdir(parents=True, exist_ok=True)
    doc_row = {
        "doc_id": "doc_v6_001",
        "raw_id": pdf_res.raw_id,
        "source_type": "report",
        "source_id": "fxbaogao_legacy",
        "title": "国债期货高频量价与微观结构因子研究",
        "author_or_org": "东证期货研究所",
        "publish_datetime": "2026-01-15",
        "publish_date": "2026-01-15",
        "page_count": 24,
        "char_count": 18500,
        "md_rel_path": "curated/documents/doc_v6_001.md",
        "content_sha256": "abc123",
    }
    (docs_dir / "documents.jsonl").write_text(json.dumps(doc_row, ensure_ascii=False) + "\n", encoding="utf-8")

    assets_dir = store.config.curated_dir / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)
    rows = [
        {
            "asset_id": "ast_v6_f1",
            "asset_category": "factor",
            "asset_type": "factor",
            "factor_subtype": "high_freq_volume_price",
            "domain": "rates_bond",
            "horizon_and_freq": "5m",
            "title": "国债尾盘成交量加权偏离因子",
            "subtitle": "刻画尾盘交易盘与配置盘分歧",
            "summary": "利用5分钟高频量价计算尾盘成交量加权收益率偏离。",
            "core_hypothesis": "尾盘成交量急剧放大并推低收益率时次日存在均值回复。",
            "method_overview": "计算日内加权收益率与收盘收益率差值。",
            "formula_latex": r"\text{VWD}_t = y_{t,\text{vwap}} - y_{t,\text{close}}",
            "formula_or_logic": "VWD = sum(V_i * y_i)/sum(V_i) - y_close",
            "is_asset_agnostic": False,
            "target_assets": ["10Y_CGB", "T_FUTURES"],
            "evidence_quotes": [
                {
                    "doc_id": "doc_v6_001",
                    "raw_id": pdf_res.raw_id,
                    "title": "国债期货高频量价与微观结构因子研究",
                    "source_id": "fxbaogao_legacy",
                    "pdf_page": 7,
                    "report_page": "7",
                    "quote": "尾盘成交量加权偏离在样本外 IC 达 0.09。",
                }
            ],
            "extractor_meta": {"extractor_type": "local_mlx", "model": "mlx-community/Qwen2.5-14B-Instruct-4bit"},
            "verification_status": "ready_for_test",
            "data_readiness_score": 0.92,
            "publish_datetime": "2026-01-15",
        },
        {
            "asset_id": "ast_v6_f2",
            "asset_category": "factor",
            "asset_type": "factor",
            "factor_subtype": "macro_rates",
            "domain": "macro",
            "horizon_and_freq": "daily",
            "title": "DR007 资金面拥挤度指标",
            "summary": "刻画银行间流动性边际收紧对短端利率的传导。",
            "core_hypothesis": "当 DR007 显著高于政策利率走廊中枢时，短端利率承压。",
            "formula_or_logic": "zscore(DR007 - OMO_7D, 20)",
            "is_asset_agnostic": False,
            "target_assets": ["1Y_CGB"],
            "evidence_quotes": [],
            "verification_status": "untested",
            "data_readiness_score": 0.65,
            "publish_datetime": "2026-01-10",
        },
        {
            "asset_id": "ast_v6_m1",
            "asset_category": "methodology",
            "asset_type": "methodology",
            "methodology_subtype": "backtest_eval",
            "domain": "quant_methodology",
            "horizon_and_freq": "daily",
            "title": "Purged K-Fold 时序防泄漏交叉验证框架",
            "summary": "通过引入标签隔离带防止金融时间序列回测前视偏差。",
            "core_hypothesis": "在训练集与验证集边界剔除重叠窗口可显著降低样本内虚高。",
            "method_overview": "在标准 K 折切分后加入 Purge 与 Embargo 缓冲区间。",
            "is_asset_agnostic": True,
            "target_assets": [],
            "evidence_quotes": [],
            "extractor_meta": {"extractor_type": "local_mlx", "model": "mlx-community/Qwen2.5-14B-Instruct-4bit"},
            "verification_status": "verified",
            "data_readiness_score": 1.0,
            "publish_datetime": "2026-01-12",
        },
    ]
    (assets_dir / "research_assets.jsonl").write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n",
        encoding="utf-8",
    )
    return store, pdf_res.raw_id


def test_unified_db_sync_idempotency_sql_fts5_and_join_enrichment(tmp_path: Path) -> None:
    store, pdf_raw_id = _seed_v6_workspace(tmp_path)
    db = UnifiedResearchDB(store)

    # 1. Cold sync from curated JSONL is idempotent
    res1 = db.sync_from_curated()
    assert res1["ok"] is True
    assert res1["documents_synced"] == 1
    assert res1["assets_synced"] == 3
    assert res1["sources_synced"] == 1
    assert res1["total_in_db"] == 3

    res2 = db.sync_from_curated()
    assert res2["total_in_db"] == 3
    with store.catalog.connect() as conn:
        src_cnt = conn.execute("SELECT COUNT(*) FROM asset_sources").fetchone()[0]
        assert src_cnt == 1

    # 2. Pure SQL + FTS5 search: >=3 chars via FTS5 trigram
    fts_res = db.query_assets(q="Purged")
    assert fts_res["total"] == 1
    assert fts_res["items"][0]["asset_id"] == "ast_v6_m1"

    fts_cjk = db.query_assets(q="成交量")
    assert fts_cjk["total"] == 1
    assert fts_cjk["items"][0]["asset_id"] == "ast_v6_f1"

    # 3. 1~2 char CJK linear LIKE fallback
    short_cjk = db.query_assets(q="国债")
    assert short_cjk["total"] == 1
    assert short_cjk["items"][0]["asset_id"] == "ast_v6_f1"

    short_cjk2 = db.query_assets(q="利率")
    assert short_cjk2["total"] == 1
    assert short_cjk2["items"][0]["asset_id"] == "ast_v6_f2"

    # 4. Multi-dimensional filtering + joined raw_items enrichment + KPI breakdown
    detail = db.get_asset("ast_v6_f1")
    assert detail is not None
    assert detail["evidence_quotes"][0]["raw_id"] == pdf_raw_id
    assert detail["evidence_quotes"][0]["raw_rel_path"].startswith("raw/report/")
    assert detail["evidence_quotes"][0]["file_ext"] == "pdf"
    assert detail["evidence_quotes"][0]["author_or_org"] == "东证期货研究所"

    sub_res = db.query_assets(category="factor", subtype="macro_rates")
    assert [it["asset_id"] for it in sub_res["items"]] == ["ast_v6_f2"]
    kpi = sub_res["kpi"]
    assert kpi["total_assets"] == 3
    assert kpi["factor_count"] == 2
    assert kpi["methodology_count"] == 1
    assert kpi["verified_count"] == 1
    assert kpi["agnostic_count"] == 1
    assert len(kpi["by_subtype"]) == 3


def test_v6_patch_reclassify_and_batch_actions_with_zero_drift_persistence(tmp_path: Path) -> None:
    store, _ = _seed_v6_workspace(tmp_path)
    app = create_app(store, serve_frontend=False)
    client = TestClient(app)

    # 1. Single PATCH: reclassify factor -> methodology & update subtype + note
    patch_resp = client.patch(
        "/api/v1/assets/ast_v6_f2",
        json={
            "asset_category": "methodology",
            "methodology_subtype": "feature_selection",
            "verification_status": "ready_for_test",
            "verification_note": "人工复核后归入特征筛选方法论",
        },
    )
    assert patch_resp.status_code == 200
    patched = patch_resp.json()["asset"]
    assert patched["asset_category"] == "methodology"
    assert patched["methodology_subtype"] == "feature_selection"
    assert patched["verification_status"] == "ready_for_test"

    # Verify zero-drift write-back to curated JSONL + Parquet
    jsonl_path = store.config.curated_dir / "assets" / "research_assets.jsonl"
    jsonl_map = {
        json.loads(line)["asset_id"]: json.loads(line)
        for line in jsonl_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    }
    assert jsonl_map["ast_v6_f2"]["asset_category"] == "methodology"
    assert jsonl_map["ast_v6_f2"]["methodology_subtype"] == "feature_selection"
    assert (store.config.curated_dir / "assets" / "research_assets.parquet").is_file()

    # 2. Batch set_status
    b_status = client.post(
        "/api/v1/assets/batch-action",
        json={
            "asset_ids": ["ast_v6_f1", "ast_v6_f2"],
            "action": "set_status",
            "status": "verified",
            "note": "批量样本外回测通过",
        },
    )
    assert b_status.status_code == 200
    assert b_status.json()["updated_count"] == 2
    assert client.get("/api/v1/assets/ast_v6_f1").json()["verification_status"] == "verified"

    # 3. Batch reclassify back to factor with explicit subtype
    b_reclass = client.post(
        "/api/v1/assets/batch-action",
        json={
            "asset_ids": ["ast_v6_f2"],
            "action": "reclassify",
            "asset_category": "factor",
            "subtype": "macro_rates",
        },
    )
    assert b_reclass.status_code == 200
    f2_after = client.get("/api/v1/assets/ast_v6_f2").json()
    assert f2_after["asset_category"] == "factor"
    assert f2_after["factor_subtype"] == "macro_rates"
    assert f2_after["methodology_subtype"] == ""

    # 4. Batch export
    b_export = client.post(
        "/api/v1/assets/batch-action",
        json={"asset_ids": ["ast_v6_f1", "ast_v6_m1"], "action": "export"},
    )
    assert b_export.status_code == 200
    assert b_export.json()["export_package"]["count"] == 2

    # 5. Batch archive removes from default main list, queryable via audit_status=archived
    b_arch = client.post(
        "/api/v1/assets/batch-action",
        json={"asset_ids": ["ast_v6_f2"], "action": "archive"},
    )
    assert b_arch.status_code == 200
    assert b_arch.json()["updated_count"] == 1

    main_list = client.get("/api/v1/assets").json()
    assert main_list["total"] == 2
    assert "ast_v6_f2" not in {it["asset_id"] for it in main_list["items"]}

    arch_list = client.get("/api/v1/assets", params={"audit_status": "archived"}).json()
    assert [it["asset_id"] for it in arch_list["items"]] == ["ast_v6_f2"]

    # 6. Validation errors on bad batch payloads
    assert client.post("/api/v1/assets/batch-action", json={"asset_ids": [], "action": "archive"}).status_code == 400
    assert client.post("/api/v1/assets/batch-action", json={"asset_ids": ["ast_v6_f1"], "action": "unknown"}).status_code == 400


def test_v6_cors_iframe_headers_api_only_mode_prompts_health_and_security(tmp_path: Path) -> None:
    store, pdf_raw_id = _seed_v6_workspace(tmp_path)

    # Seed a prompt_runs audit record in SQLite
    db = UnifiedResearchDB(store)
    with store.catalog.connect() as conn:
        conn.execute(
            """
            INSERT INTO prompt_runs(
                run_id, prompt_key, prompt_version, model_name,
                docs_processed, factors_created, methodologies_created,
                started_at, finished_at, summary_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "prun_v6_001",
                "factor_memo_synthesis_v5",
                "factor-memo-synthesis-v5",
                "mlx-community/Qwen2.5-14B-Instruct-4bit",
                10,
                12,
                3,
                "2026-01-16T09:00:00+08:00",
                "2026-01-16T09:05:00+08:00",
                json.dumps({"note": "v6 batch test"}),
            ),
        )

    # Create a curated figure PNG for security check
    fig_dir = store.config.curated_dir / "assets" / "figures"
    fig_dir.mkdir(parents=True, exist_ok=True)
    png_bytes = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDRv6_test_png"
    (fig_dir / "v6_ic.png").write_bytes(png_bytes)

    # 1. Pure API-only mode (serve_frontend=False)
    api_only_client = TestClient(create_app(store, serve_frontend=False))

    root_resp = api_only_client.get("/")
    assert root_resp.status_code == 200
    assert root_resp.json()["mode"] == "api_only"
    assert api_only_client.get("/docs").status_code == 200
    assert api_only_client.get("/openapi.json").status_code == 200

    health = api_only_client.get("/api/v1/health")
    assert health.status_code == 200
    h_json = health.json()
    assert h_json["status"] == "ok"
    assert h_json["mode"] == "api_only"
    assert h_json["frontend_mounted"] is False
    assert h_json["db"]["tables"]["research_assets"] == 3
    assert h_json["db"]["tables"]["raw_items"] == 1
    assert h_json["db"]["tables"]["prompt_runs"] == 1

    # 2. CORS preflight & iframe embedding headers
    preflight = api_only_client.options(
        "/api/v1/assets",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "PATCH",
            "Access-Control-Request-Headers": "Content-Type",
        },
    )
    assert preflight.status_code == 200
    assert preflight.headers.get("access-control-allow-origin") in ("*", "http://localhost:5173")
    assert "PATCH" in preflight.headers.get("access-control-allow-methods", "")

    assert "frame-ancestors *" in health.headers.get("content-security-policy", "")
    assert "x-frame-options" not in {k.lower() for k in health.headers.keys()}

    # 3. /api/v1/prompts returns prompt registry + prompt_runs history
    prompts_resp = api_only_client.get("/api/v1/prompts")
    assert prompts_resp.status_code == 200
    p_data = prompts_resp.json()
    assert p_data["prompt_count"] >= 1
    assert len(p_data["prompt_runs"]) == 1
    assert p_data["prompt_runs"][0]["run_id"] == "prun_v6_001"

    # 4. /api/v1/raw alias and /api/v1/db/sync
    raw_resp = api_only_client.get("/api/v1/raw", params={"q": "国债"})
    assert raw_resp.status_code == 200
    assert raw_resp.json()["items"][0]["raw_id"] == pdf_raw_id

    sync_resp = api_only_client.post("/api/v1/db/sync")
    assert sync_resp.status_code == 200
    assert sync_resp.json()["ok"] is True

    # 5. /api/v1/curated/file/ valid serving & path traversal blocking
    ok_png = api_only_client.get("/api/v1/curated/file/assets/figures/v6_ic.png")
    assert ok_png.status_code == 200
    assert ok_png.content == png_bytes

    for evil in (
        "/api/v1/curated/file/..%2Fcatalog%2Fcatalog.db",
        "/api/v1/curated/file/assets/../../catalog/catalog.db",
        "/api/v1/curated/file/%2e%2e/%2e%2e/configs/hub.yaml",
    ):
        assert api_only_client.get(evil).status_code in (400, 403, 404)

    # 6. Fullstack static mode (serve_frontend=True) mounts frontend/ when index.html exists
    if (store.config.project_root / "frontend" / "index.html").is_file():
        full_client = TestClient(create_app(store, serve_frontend=True))
        fh = full_client.get("/api/v1/health").json()
        assert fh["mode"] == "fullstack_static"
        assert fh["frontend_mounted"] is True
        assert full_client.get("/").status_code == 200
        assert "text/html" in full_client.get("/").headers.get("content-type", "")
