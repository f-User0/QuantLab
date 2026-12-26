"""Pure decoupled REST API backend for Research Hub (Iteration v6).

Zero Jinja2 template rendering. All business endpoints are strictly typed JSON REST APIs
mounted under `/api/v1/...` with backward-compatible `/api/...` aliases, backed by the
unified SQLite WAL + FTS5 database (`UnifiedResearchDB` inside `data/catalog/catalog.db`).
"""

from __future__ import annotations

import csv
import json
import mimetypes
import os
import subprocess
import sys
from pathlib import Path
from typing import Any
from urllib.parse import quote, unquote

from fastapi import APIRouter, FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from research_hub.api.schema_docs import build_schema_payload, render_schema_markdown
from research_hub.common.config import HubConfig
from research_hub.common.utils import now_iso
from research_hub.raw_store.charts import build_charts_overview, build_market_curves
from research_hub.raw_store.sources_matrix import build_sources_matrix
from research_hub.raw_store.store import RawStore
from research_hub.raw_store.unified_db import UnifiedResearchDB
from research_hub.raw_store.views import generate_views

LEGACY_STATIC_DIR = Path(__file__).resolve().parent.parent / "raw_store" / "web" / "static"

_OPENAPI_TAGS = [
    {
        "name": "Discovery & Schema",
        "description": "自描述 API 清单、Markdown/llms.txt 说明书与服务健康检查。外部渠道仅需 localhost 地址即可发现完整库表结构与接口契约。",
    },
    {
        "name": "Research Assets",
        "description": "统一具体因子（factor）与方法论（methodology）检索、按资产范围(asset_class)/频率(freq)/状态筛选、单条纠偏与批量整理。",
    },
    {
        "name": "Raw Zone",
        "description": "不可变原始研报 PDF、政策文档、行情快照与附件检索、流式查看与本机打开。",
    },
    {
        "name": "Telemetry & Charts",
        "description": "入库统计、全渠道信源矩阵、隔离区质检日志与真实市场/宏观曲线数据。",
    },
    {
        "name": "Prompts & Maintenance",
        "description": "本地大模型 Prompt 注册表、运行批次审计、数据库幂等同步与静态 Markdown 目录重建。",
    },
]


class ResolveQuarantineRequest(BaseModel):
    resolved_status: str


class VerifyAssetRequest(BaseModel):
    status: str
    note: str | None = None
    metrics: dict[str, Any] | None = None


class PatchAssetRequest(BaseModel):
    verification_status: str | None = None
    verification_note: str | None = None
    asset_category: str | None = None
    factor_subtype: str | None = None
    methodology_subtype: str | None = None
    audit_status: str | None = None
    backtest_refs: list[dict[str, Any]] | None = None


class BatchActionRequest(BaseModel):
    asset_ids: list[str] = Field(default_factory=list)
    action: str
    status: str | None = None
    verification_status: str | None = None
    note: str | None = None
    asset_category: str | None = None
    subtype: str | None = None


class ExportBatchRequest(BaseModel):
    asset_ids: list[str] = Field(default_factory=list)


def _open_local_path(abs_path: Path, reveal: bool = False) -> None:
    if not abs_path.exists():
        raise HTTPException(status_code=404, detail=f"File not found on disk: {abs_path.name}")
    if sys.platform == "darwin":
        cmd = ["open", "-R", str(abs_path)] if reveal else ["open", str(abs_path)]
    elif sys.platform.startswith("linux"):
        cmd = ["xdg-open", str(abs_path.parent if reveal else abs_path)]
    else:
        cmd = ["explorer", f"/select,{abs_path}"] if reveal else ["cmd", "/c", "start", "", str(abs_path)]
    subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def _resolve_store(store_or_cfg: RawStore | HubConfig | Path | str | None) -> RawStore:
    if isinstance(store_or_cfg, RawStore):
        return store_or_cfg
    if isinstance(store_or_cfg, HubConfig):
        return RawStore(config=store_or_cfg)
    if isinstance(store_or_cfg, (Path, str)):
        return RawStore(data_root=Path(store_or_cfg))
    return RawStore()


def _parse_cors_origins() -> tuple[list[str], bool]:
    raw = os.environ.get("RHUB_CORS_ORIGINS", "*").strip()
    if not raw or raw == "*":
        return ["*"], False
    origins = [o.strip() for o in raw.split(",") if o.strip()]
    if not origins or "*" in origins:
        return ["*"], False
    return origins, True


def create_app(
    store_or_cfg: RawStore | HubConfig | Path | str | None = None,
    *,
    serve_frontend: bool = True,
) -> FastAPI:
    """Create the decoupled Research Hub FastAPI application.

    Args:
        store_or_cfg: RawStore, HubConfig, data_root path, or None (uses default config).
        serve_frontend: When True and `<project_root>/frontend/index.html` exists, mounts
            static frontend assets at `/`. When False, exposes pure REST API + `/docs` only.
    """
    active_store = _resolve_store(store_or_cfg)
    db = UnifiedResearchDB(active_store)
    db.ensure_synced()

    frontend_dir = active_store.config.project_root / "frontend"
    frontend_available = (frontend_dir / "index.html").is_file()
    frontend_mounted = bool(serve_frontend and frontend_available)

    app = FastAPI(
        title="Research Hub · 统一投研数据 REST API",
        description=(
            "前后端彻底分离的本地优先统一投研数据 REST API（SQLite WAL + FTS5）。\n\n"
            "- **AI / 外部渠道自描述文档**：`GET /llms.txt` 或 `GET /api-docs.md`\n"
            "- **结构化 JSON Schema 清单**：`GET /api/v1/schema`\n"
            "- **交互式 OpenAPI 调试**：`GET /docs` · `GET /openapi.json`"
        ),
        version="0.6.0",
        openapi_tags=_OPENAPI_TAGS,
    )
    app.state.store = active_store
    app.state.db = db
    app.state.serve_frontend = serve_frontend
    app.state.frontend_mounted = frontend_mounted

    # CORS middleware for independent frontend port / cross-platform iframe embedding
    cors_origins, allow_creds = _parse_cors_origins()
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins,
        allow_credentials=allow_creds,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def allow_iframe_embedding(request: Request, call_next: Any) -> Response:
        response: Response = await call_next(request)
        if "x-frame-options" in response.headers:
            del response.headers["x-frame-options"]
        if "content-security-policy" not in response.headers:
            response.headers["Content-Security-Policy"] = "frame-ancestors *"
        path = request.url.path
        if path in ("/", "/index.html") or path.startswith("/src/") or path.startswith("/assets/"):
            response.headers["Cache-Control"] = "no-cache"
        return response

    # =========================================================================
    # Versioned REST Router (mounted at /api/v1 AND aliased at /api)
    # =========================================================================
    router = APIRouter()

    @router.get("/health", tags=["Discovery & Schema"], summary="服务健康检查与数据库各表统计")
    def api_health() -> dict[str, Any]:
        return {
            "status": "ok",
            "version": "0.6.0",
            "mode": "fullstack_static" if frontend_mounted else "api_only",
            "serve_frontend": serve_frontend,
            "frontend_mounted": frontend_mounted,
            "frontend_dir": str(frontend_dir.name) if frontend_available else "",
            "db": db.db_stats(),
        }

    @router.get(
        "/schema",
        tags=["Discovery & Schema"],
        summary="自描述 API 与统一数据库 Schema 清单 (JSON)",
        description="返回服务发现入口、SQLite 全部 8 张表列字典与实时行数、标准筛选枚举、实时统计概览、全部端点清单及可运行代码示例。",
    )
    def api_schema(request: Request) -> dict[str, Any]:
        base_url = str(request.base_url).rstrip("/")
        return build_schema_payload(active_store, db, base_url=base_url)

    # --- Unified Research Assets (Factors & Methodologies) ---
    @router.get(
        "/assets",
        tags=["Research Assets"],
        summary="查询具体因子与方法论（支持资产范围/频率桶/状态/FTS5检索）",
    )
    def api_assets_list(
        q: str = Query(default="", description="全文检索词（>=3字走 FTS5，1~2字中文走 LIKE 兜底）"),
        category: str = Query(default="", pattern="^(|all|factor|methodology)$", description="顶层大类：factor | methodology | all"),
        subtype: str | None = Query(default=None, description="子类型代码"),
        domain: str | None = Query(default=None, description="研究领域"),
        asset_type: str | None = Query(default=None, description="细粒度资产类型"),
        asset_class: str | None = Query(
            default=None,
            description="标准化资产范围：a_share | hk_equity | commodity_futures | index_derivatives | rates_bond | etf | overseas_equity | agnostic",
        ),
        freq: str | None = Query(
            default=None,
            description="标准化频率桶（tick | minute | hourly | daily | weekly | monthly | other）或精确频率值（如 1m / 5m）",
        ),
        asset_scope: str = Query(default="all", pattern="^(all|agnostic|specific)$", description="向后兼容：通用/特定资产过滤"),
        target_asset: str | None = Query(default=None, description="精确标的过滤"),
        verification_status: str | None = Query(default=None, description="验证状态：untested | ready_for_test | verified | falsified | archived"),
        min_readiness: float | None = Query(default=None, ge=0.0, le=1.0, description="最低数据就绪度"),
        quality_tier: str | None = Query(default=None, description="质量分层：tier_s_empirical | tier_a_verified | tier_b_basic"),
        has_empirical: bool | None = Query(default=None, description="是否包含有效实证指标"),
        has_empirical_metrics: bool | None = Query(default=None, include_in_schema=False),
        audit_status: str | None = Query(default="main", description="队列状态：main（默认）| archived | audit_queue | all"),
        extractor: str | None = Query(default=None, description="抽取器类型：local_mlx | rule"),
        include_audit_queue: bool = Query(default=False, description="是否包含待审核队列"),
        sort_by: str = Query(default="default", description="排序字段：default | readiness | updated_at | publish_datetime | source_count | title"),
        limit: int = Query(default=30, ge=1, le=200),
        offset: int = Query(default=0, ge=0),
    ) -> dict[str, Any]:
        return db.query_assets(
            q=q,
            category=category or "all",
            subtype=subtype or None,
            domain=domain or None,
            asset_type=asset_type or None,
            asset_class=asset_class or None,
            freq=freq or None,
            asset_scope=asset_scope,
            target_asset=target_asset or None,
            verification_status=verification_status or None,
            min_readiness=min_readiness,
            quality_tier=quality_tier or None,
            has_empirical=has_empirical if has_empirical is not None else has_empirical_metrics,
            audit_status=audit_status or "main",
            extractor=extractor or None,
            include_audit_queue=include_audit_queue,
            sort_by=sort_by,
            limit=limit,
            offset=offset,
        )

    @router.post("/assets/batch-action", tags=["Research Assets"], summary="事务内批量整理（改状态/重分类/归档/导出）")
    def api_assets_batch_action(body: BatchActionRequest) -> dict[str, Any]:
        try:
            return db.batch_action(
                asset_ids=body.asset_ids,
                action=body.action,
                status=body.status or body.verification_status,
                note=body.note,
                asset_category=body.asset_category,
                subtype=body.subtype,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.post("/assets/export-batch", tags=["Research Assets"], summary="批量导出结构化 JSON 迁移包")
    def api_assets_export_batch(body: ExportBatchRequest) -> Response:
        if not body.asset_ids:
            raise HTTPException(status_code=400, detail="asset_ids must not be empty")
        payload = db.build_export_package(body.asset_ids)
        if payload["count"] == 0:
            raise HTTPException(status_code=404, detail="No matching asset_ids found")
        content = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
        fname = quote(f"research_assets_batch_{payload['count']}.json")
        headers = {"Content-Disposition": f"attachment; filename*=UTF-8''{fname}"}
        return Response(content=content, media_type="application/json; charset=utf-8", headers=headers)

    @router.get("/assets/{asset_id}", tags=["Research Assets"], summary="获取单条因子或方法论完整研究笔记")
    def api_asset_detail(asset_id: str) -> dict[str, Any]:
        item = db.get_asset(asset_id)
        if item is None:
            raise HTTPException(status_code=404, detail=f"asset_id not found: {asset_id}")
        return item

    @router.patch("/assets/{asset_id}", tags=["Research Assets"], summary="单条更新状态、备注或跨类纠偏（factor <-> methodology）")
    def api_asset_patch(asset_id: str, body: PatchAssetRequest) -> dict[str, Any]:
        try:
            updated = db.update_asset(
                asset_id=asset_id,
                verification_status=body.verification_status,
                verification_note=body.verification_note,
                asset_category=body.asset_category,
                factor_subtype=body.factor_subtype,
                methodology_subtype=body.methodology_subtype,
                audit_status=body.audit_status,
                backtest_refs=body.backtest_refs,
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {"ok": True, "asset": updated}

    @router.post("/assets/{asset_id}/verify", tags=["Research Assets"], summary="提交回测验证状态与绩效指标")
    def api_asset_verify(asset_id: str, body: VerifyAssetRequest) -> dict[str, Any]:
        append_ref = None
        if body.metrics:
            append_ref = {
                "recorded_at": now_iso(),
                "status": body.status,
                "note": body.note or "",
                "metrics": body.metrics,
            }
        try:
            updated = db.update_asset(
                asset_id=asset_id,
                verification_status=body.status,
                verification_note=body.note,
                append_backtest_ref=append_ref,
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {"ok": True, "asset": updated}

    @router.get("/assets/{asset_id}/export", tags=["Research Assets"], summary="导出单条资产 JSON 迁移包")
    def api_asset_export_single(asset_id: str) -> Response:
        item = db.get_asset(asset_id)
        if item is None:
            raise HTTPException(status_code=404, detail=f"asset_id not found: {asset_id}")
        payload = db.build_export_package([asset_id])
        content = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
        fname = quote(f"{asset_id}_migration_pack.json")
        headers = {"Content-Disposition": f"attachment; filename*=UTF-8''{fname}"}
        return Response(content=content, media_type="application/json; charset=utf-8", headers=headers)

    # --- Raw Zone Search, File Serving & Local Open ---
    def _raw_search_handler(
        q: str = Query(default=""),
        source_type: str | None = Query(default=None),
        source_id: str | None = Query(default=None),
        date_from: str | None = Query(default=None),
        date_to: str | None = Query(default=None),
        file_ext: str | None = Query(default=None),
        quality_status: str | None = Query(default=None),
        parse_status: str | None = Query(default=None),
        tag: str | None = Query(default=None),
        limit: int = Query(default=30, ge=1, le=200),
        offset: int = Query(default=0, ge=0),
    ) -> dict[str, Any]:
        return active_store.search(
            q=q,
            source_type=source_type or None,
            source_id=source_id or None,
            date_from=date_from or None,
            date_to=date_to or None,
            file_ext=file_ext or None,
            quality_status=quality_status or None,
            parse_status=parse_status or None,
            tag=tag or None,
            limit=limit,
            offset=offset,
        )

    router.add_api_route("/raw", _raw_search_handler, methods=["GET"], tags=["Raw Zone"], summary="检索原始资料库（研报/政策/资讯/行情）")
    router.add_api_route("/search", _raw_search_handler, methods=["GET"], tags=["Raw Zone"], summary="检索原始资料库（/raw 别名）", include_in_schema=False)

    @router.get("/raw/{raw_id}", tags=["Raw Zone"], summary="获取单条原始资料元数据与 ETL 状态")
    def api_raw_detail(raw_id: str) -> dict[str, Any]:
        rec = active_store.get_record(raw_id)
        if rec is None:
            raise HTTPException(status_code=404, detail=f"raw_id not found: {raw_id}")
        checkpoints = active_store.catalog.get_etl_checkpoints(raw_id)
        data = rec.model_dump()
        data["etl_checkpoints"] = checkpoints
        return data

    @router.get("/raw/{raw_id}/file", tags=["Raw Zone"], summary="流式获取原始文件（支持 PDF Range 与页码定位）")
    def api_raw_file(raw_id: str) -> Response:
        rec = active_store.get_record(raw_id)
        if rec is None:
            raise HTTPException(status_code=404, detail=f"raw_id not found: {raw_id}")
        if rec.storage_mode == "jsonl_line":
            raw_bytes = active_store.read_raw_bytes(raw_id)
            return Response(content=raw_bytes, media_type="application/json; charset=utf-8")

        abs_path = active_store.resolve_abs_path(rec.raw_rel_path)
        if not abs_path.is_file():
            raise HTTPException(status_code=404, detail="Raw file missing on disk")
        encoded_name = quote(abs_path.name)
        headers = {
            "Content-Disposition": f"inline; filename*=UTF-8''{encoded_name}",
            "Accept-Ranges": "bytes",
        }
        return FileResponse(path=abs_path, media_type=rec.mime_type, headers=headers)

    @router.get("/raw/{raw_id}/preview", tags=["Raw Zone"], summary="获取原始资料结构化预览")
    def api_raw_preview(raw_id: str, max_rows: int = Query(default=100, ge=1, le=500)) -> dict[str, Any]:
        rec = active_store.get_record(raw_id)
        if rec is None:
            raise HTTPException(status_code=404, detail=f"raw_id not found: {raw_id}")

        ext = rec.file_ext.lower()
        if ext == "pdf":
            return {"kind": "pdf", "file_url": f"/api/v1/raw/{raw_id}/file"}

        if ext in ("jpg", "jpeg", "png", "webp", "gif"):
            return {"kind": "image", "file_url": f"/api/v1/raw/{raw_id}/file"}

        if rec.storage_mode == "jsonl_line":
            raw_bytes = active_store.read_raw_bytes(raw_id)
            try:
                parsed = json.loads(raw_bytes.decode("utf-8", errors="replace"))
                pretty = json.dumps(parsed, ensure_ascii=False, indent=2)
            except Exception:
                pretty = raw_bytes.decode("utf-8", errors="replace")
            return {"kind": "json", "content": pretty}

        if ext == "csv":
            abs_path = active_store.resolve_abs_path(rec.raw_rel_path)
            if not abs_path.is_file():
                raise HTTPException(status_code=404, detail="CSV file missing on disk")
            rows: list[list[str]] = []
            headers_row: list[str] = []
            truncated = False
            with abs_path.open("r", encoding="utf-8-sig", errors="replace", newline="") as f:
                reader = csv.reader(f)
                headers_row = next(reader, [])
                for i, r in enumerate(reader):
                    if i >= max_rows:
                        truncated = True
                        break
                    rows.append(r)
            return {
                "kind": "csv",
                "headers": headers_row,
                "rows": rows,
                "truncated": truncated,
            }

        if ext in ("html", "htm"):
            raw_bytes = active_store.read_raw_bytes(raw_id)
            return {"kind": "html", "content": raw_bytes.decode("utf-8", errors="replace")[:300_000]}

        if ext in ("json", "jsonl"):
            raw_bytes = active_store.read_raw_bytes(raw_id)
            text = raw_bytes.decode("utf-8", errors="replace")[:200_000]
            if ext == "json":
                try:
                    text = json.dumps(json.loads(text), ensure_ascii=False, indent=2)[:200_000]
                except Exception:
                    pass
            return {"kind": "json", "content": text}

        if ext in ("md", "markdown", "txt", "srt", "vtt", "yaml", "yml", "xml"):
            raw_bytes = active_store.read_raw_bytes(raw_id)
            text = raw_bytes.decode("utf-8", errors="replace")
            return {
                "kind": "text",
                "content": text[:120_000],
                "truncated": len(text) > 120_000,
            }

        return {
            "kind": "binary",
            "file_url": f"/api/v1/raw/{raw_id}/file",
            "message": f"Binary artifact ({rec.mime_type}, {rec.byte_length} bytes). Click Open to view locally.",
        }

    @router.get("/attachment/{raw_id}/{attachment_id}", tags=["Raw Zone"], summary="获取原始资料关联附件")
    def api_attachment_file(raw_id: str, attachment_id: str) -> FileResponse:
        atts = active_store.list_attachments(raw_id)
        match = next((a for a in atts if a.attachment_id == attachment_id), None)
        if match is None:
            raise HTTPException(status_code=404, detail="Attachment not found")
        abs_path = active_store.resolve_abs_path(match.rel_path)
        if not abs_path.is_file():
            raise HTTPException(status_code=404, detail="Attachment file missing on disk")
        return FileResponse(path=abs_path, media_type=match.mime_type)

    @router.post("/raw/{raw_id}/open", tags=["Raw Zone"], summary="在本机默认应用打开原始文件")
    def api_open_raw(raw_id: str) -> dict[str, Any]:
        rec = active_store.get_record(raw_id)
        if rec is None:
            raise HTTPException(status_code=404, detail=f"raw_id not found: {raw_id}")
        abs_path = active_store.resolve_abs_path(rec.raw_rel_path)
        _open_local_path(abs_path, reveal=False)
        return {"ok": True, "action": "open", "rel_path": rec.raw_rel_path}

    @router.post("/raw/{raw_id}/reveal", tags=["Raw Zone"], summary="在本机访达/资源管理器中定位原始文件")
    def api_reveal_raw(raw_id: str) -> dict[str, Any]:
        rec = active_store.get_record(raw_id)
        if rec is None:
            raise HTTPException(status_code=404, detail=f"raw_id not found: {raw_id}")
        abs_path = active_store.resolve_abs_path(rec.raw_rel_path)
        _open_local_path(abs_path, reveal=True)
        return {"ok": True, "action": "reveal", "rel_path": rec.raw_rel_path}

    # --- Telemetry, Runs, Quarantine, Sources Matrix, Charts ---
    @router.get("/stats", tags=["Telemetry & Charts"], summary="原始资料库多维统计")
    def api_stats() -> dict[str, Any]:
        return active_store.stats()

    @router.get("/runs", tags=["Telemetry & Charts"], summary="采集与入库批次运行日志")
    def api_runs(limit: int = Query(default=50, ge=1, le=200)) -> list[dict[str, Any]]:
        return active_store.catalog.list_runs(limit=limit)

    @router.get("/quarantine", tags=["Telemetry & Charts"], summary="质检隔离区日志查询")
    def api_quarantine(
        reason_code: str | None = Query(default=None),
        resolved_status: str | None = Query(default=None),
        limit: int = Query(default=100, ge=1, le=500),
    ) -> list[dict[str, Any]]:
        return active_store.catalog.list_quarantine(
            reason_code=reason_code or None,
            resolved_status=resolved_status or None,
            limit=limit,
        )

    @router.post("/quarantine/{quarantine_id}/resolve", tags=["Telemetry & Charts"], summary="处置隔离区记录")
    def api_resolve_quarantine(quarantine_id: str, body: ResolveQuarantineRequest) -> dict[str, Any]:
        try:
            ok = active_store.catalog.resolve_quarantine(quarantine_id, body.resolved_status)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        if not ok:
            raise HTTPException(status_code=404, detail="quarantine_id not found")
        return {"ok": True, "quarantine_id": quarantine_id, "resolved_status": body.resolved_status}

    @router.get("/sources/matrix", tags=["Telemetry & Charts"], summary="全渠道采集信源配置矩阵与实时状态")
    def api_sources_matrix() -> dict[str, Any]:
        return build_sources_matrix(active_store)

    @router.get("/charts/market-curves", tags=["Telemetry & Charts"], summary="真实市场与宏观政策曲线序列")
    def api_charts_market_curves() -> dict[str, Any]:
        return build_market_curves(active_store)

    @router.get("/charts/overview", tags=["Telemetry & Charts"], summary="近12月入库趋势与分领域就绪度概览")
    def api_charts_overview() -> dict[str, Any]:
        return build_charts_overview(active_store)

    # --- Secure Curated File Server (Empirical Figure PNGs, etc.) ---
    @router.get("/curated/file/{rel_path:path}", tags=["Research Assets"], summary="只读获取 curated/ 下实证图表 PNG（防路径穿越）")
    def api_curated_file(rel_path: str) -> FileResponse:
        decoded = unquote(rel_path or "")
        cleaned = decoded.strip().replace("\\", "/")
        if not cleaned or cleaned.startswith("/") or ".." in cleaned.split("/"):
            raise HTTPException(status_code=400, detail="Invalid curated relative path")
        if cleaned.startswith("curated/"):
            cleaned = cleaned[len("curated/") :]
        if not cleaned or ".." in cleaned.split("/"):
            raise HTTPException(status_code=400, detail="Invalid curated relative path")
        curated_root = active_store.config.curated_dir.resolve()
        target = (curated_root / cleaned).resolve()
        if target != curated_root and curated_root not in target.parents:
            raise HTTPException(status_code=403, detail="Path escapes curated_dir")
        if not target.is_file():
            raise HTTPException(status_code=404, detail="Curated file not found")
        mime = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
        headers = {"Cache-Control": "public, max-age=3600"}
        return FileResponse(path=target, media_type=mime, headers=headers)

    # --- Prompt Registry & Maintenance ---
    @router.get("/prompts", tags=["Prompts & Maintenance"], summary="读取本地大模型 Prompt 注册表与批次运行审计")
    def api_prompts() -> dict[str, Any]:
        return db.load_prompt_registry_payload()

    @router.post("/catalog/rebuild", tags=["Prompts & Maintenance"], summary="重建静态 Markdown 目录视图")
    def api_rebuild_views() -> JSONResponse:
        outputs = generate_views(active_store)
        return JSONResponse(
            {
                "ok": True,
                "generated_files": len(outputs),
                "index": "catalog/views/INDEX.md",
                "hypotheses": "catalog/views/HYPOTHESES.md",
            }
        )

    @router.post("/db/sync", tags=["Prompts & Maintenance"], summary="从 curated JSONL/Parquet 幂等同步至统一 SQLite 库")
    def api_db_sync() -> dict[str, Any]:
        return db.sync_from_curated()

    # Mount primary v1 API and backward-compatible /api aliases
    app.include_router(router, prefix="/api/v1")
    app.include_router(router, prefix="/api", include_in_schema=False)

    # =========================================================================
    # Self-Describing Markdown Discovery Entrypoints (must precede `/` StaticFiles)
    # =========================================================================
    def _markdown_schema_response(request: Request) -> Response:
        base_url = str(request.base_url).rstrip("/")
        payload = build_schema_payload(active_store, db, base_url=base_url)
        md_text = render_schema_markdown(payload)
        return Response(content=md_text, media_type="text/markdown; charset=utf-8")

    @app.get(
        "/llms.txt",
        tags=["Discovery & Schema"],
        summary="AI Agent 与外部渠道自描述 Markdown 说明书",
        response_class=Response,
    )
    def llms_txt(request: Request) -> Response:
        return _markdown_schema_response(request)

    @app.get(
        "/api-docs.md",
        tags=["Discovery & Schema"],
        summary="实时渲染的完整 Markdown API 与数据库结构文档",
        response_class=Response,
    )
    def api_docs_markdown(request: Request) -> Response:
        return _markdown_schema_response(request)

    # =========================================================================
    # Optional Decoupled Static Frontend Mount
    # =========================================================================
    if frontend_mounted:
        katex_vendor = frontend_dir / "vendor" / "katex"
        legacy_katex = LEGACY_STATIC_DIR / "katex"
        if katex_vendor.is_dir():
            app.mount("/static/katex", StaticFiles(directory=str(katex_vendor)), name="katex_static")
        elif legacy_katex.is_dir():
            app.mount("/static/katex", StaticFiles(directory=str(legacy_katex)), name="katex_static")
        app.mount("/", StaticFiles(directory=str(frontend_dir), html=True), name="frontend")
    elif serve_frontend:
        if LEGACY_STATIC_DIR.is_dir():
            app.mount("/static", StaticFiles(directory=str(LEGACY_STATIC_DIR)), name="static")
    else:
        @app.get("/")
        def api_only_root(request: Request) -> dict[str, Any]:
            base = str(request.base_url).rstrip("/")
            return {
                "service": "research-hub-api",
                "version": "0.6.0",
                "mode": "api_only",
                "llms_txt": f"{base}/llms.txt",
                "markdown_docs": f"{base}/api-docs.md",
                "schema": f"{base}/api/v1/schema",
                "docs": f"{base}/docs",
                "openapi": f"{base}/openapi.json",
                "health": f"{base}/api/v1/health",
            }

    return app
