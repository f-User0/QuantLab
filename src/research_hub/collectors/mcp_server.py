"""Lightweight, non-blocking FastMCP server exposing Pillar 1 ingestion tools.

No Wind RPA, no Pillar 3 text-cleaning coupling; long runs are executed via background threads
with polling via `get_ingest_job_status`.
"""

from __future__ import annotations

import os
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Annotated, Any

from mcp.server.fastmcp import FastMCP
from pydantic import Field

from research_hub.collectors.connectors.fxbaogao import (
    DEFAULT_CDP_URL,
    FxbaogaoBrowserConnector,
    doctor_fxbaogao,
)
from research_hub.collectors.core.auth import doctor_environment
from research_hub.collectors.core.base import InMemoryRawStore
from research_hub.collectors.core.registry import load_registry
from research_hub.collectors.core.status_matrix import build_status_matrix
from research_hub.common.config import HubConfig, load_config
from research_hub.common.contracts import RawStorePort
from research_hub.common.utils import new_ulid, now_iso

_EXECUTOR = ThreadPoolExecutor(max_workers=2, thread_name_prefix="rhub-ingest")
_JOBS_LOCK = threading.Lock()
_JOBS: dict[str, dict[str, Any]] = {}


def _get_store(cfg: HubConfig, *, dry_run: bool) -> RawStorePort:
    if dry_run:
        return InMemoryRawStore()
    try:
        from research_hub.raw_store import RawStore

        return RawStore(cfg)
    except Exception:
        return InMemoryRawStore()


def create_mcp() -> FastMCP:
    mcp = FastMCP("research-hub-ingest")

    @mcp.tool(description="列出所有已配置的数据采集源（含分组、鉴权模式、已禁用源的原因与替代方案）。")
    def list_sources(
        group: Annotated[str, Field(description="可选分组过滤：policy|reports|news|market|social|media|dm")] = "",
        include_disabled: Annotated[bool, Field(description="是否包含受限/禁用的数据源")] = True,
    ) -> dict[str, Any]:
        reg = load_registry()
        items = reg.list_sources(group=group or None, enabled_only=not include_disabled)
        return {"count": len(items), "sources": items}

    @mcp.tool(description="只读探活指定数据源或分组，不写入存储。")
    def health_check_sources(
        sources: Annotated[list[str] | None, Field(description="源 ID 列表；留空则按 group 探活")] = None,
        group: Annotated[str, Field(description="分组名称")] = "",
    ) -> dict[str, Any]:
        reg = load_registry()
        sids = reg.resolve_source_ids(sources=sources, group=group or None, enabled_only=True)
        results = [reg.build(sid).health_check().model_dump() for sid in sids]
        return {"checked": len(results), "results": results}

    @mcp.tool(description="提交异步非阻塞数据采集任务，立即返回 job_id，可通过 get_ingest_job_status 查询进度。")
    def start_ingest_job(
        sources: Annotated[list[str] | None, Field(description="源 ID 列表")] = None,
        group: Annotated[str, Field(description="分组名称")] = "",
        limit: Annotated[int, Field(ge=1, le=200, description="每源最多新增条数")] = 10,
        dry_run: Annotated[bool, Field(description="true 时仅使用内存 Store 不写盘")] = False,
    ) -> dict[str, Any]:
        cfg = load_config()
        reg = load_registry(hub_cfg=cfg)
        sids = reg.resolve_source_ids(sources=sources, group=group or None, enabled_only=True)
        job_id = new_ulid("job")
        with _JOBS_LOCK:
            _JOBS[job_id] = {
                "job_id": job_id,
                "status": "queued",
                "sources": sids,
                "created_at": now_iso(),
                "results": [],
                "error": "",
            }

        def _worker() -> None:
            with _JOBS_LOCK:
                _JOBS[job_id]["status"] = "running"
            try:
                store = _get_store(cfg, dry_run=dry_run)
                out = []
                for sid in sids:
                    conn = reg.build(sid)
                    out.append(conn.run(store, mode="incremental", limit=limit).model_dump())
                with _JOBS_LOCK:
                    _JOBS[job_id]["status"] = "completed"
                    _JOBS[job_id]["results"] = out
                    _JOBS[job_id]["finished_at"] = now_iso()
            except Exception as exc:
                with _JOBS_LOCK:
                    _JOBS[job_id]["status"] = "failed"
                    _JOBS[job_id]["error"] = f"{type(exc).__name__}: {exc}"
                    _JOBS[job_id]["finished_at"] = now_iso()

        _EXECUTOR.submit(_worker)
        return {"job_id": job_id, "status": "queued", "sources": sids}

    @mcp.tool(description="查询异步采集任务状态与汇总结果。")
    def get_ingest_job_status(
        job_id: Annotated[str, Field(description="start_ingest_job 返回的 job_id")],
    ) -> dict[str, Any]:
        with _JOBS_LOCK:
            job = _JOBS.get(job_id)
            if job is None:
                return {"found": False, "job_id": job_id}
            return {"found": True, **job}

    @mcp.tool(description="扫描本地研报收件箱目录（默认 data/inbox），自动清洗文件名并去重入库。")
    def scan_local_inbox(
        path: Annotated[str, Field(description="可选自定义目录路径")] = "",
        limit: Annotated[int, Field(ge=1, le=500)] = 50,
        dry_run: Annotated[bool, Field(description="是否仅预览不落盘")] = False,
    ) -> dict[str, Any]:
        cfg = load_config()
        reg = load_registry(hub_cfg=cfg)
        conn = reg.build("local_inbox")
        store = _get_store(cfg, dry_run=dry_run)
        summary = conn.run(
            store,
            mode="incremental",
            limit=limit,
            inbox_path=Path(path) if path else None,
        )
        return summary.model_dump()

    @mcp.tool(description="检查本机 macOS 采集依赖（Chrome/Playwright/yt-dlp/ffmpeg）与登录会话状态。")
    def doctor_status() -> dict[str, Any]:
        cfg = load_config()
        rep = doctor_environment(cfg)
        rep["fxbaogao"] = doctor_fxbaogao(cfg.state_dir)
        return rep

    @mcp.tool(description="返回全基建渠道启动状态矩阵（🟢已启动有数 / 🔵就绪未启动 / 🟡需登录配置 / 🔴受限已替代）。")
    def status_matrix(
        group: Annotated[str, Field(description="可选分组过滤")] = "",
    ) -> dict[str, Any]:
        return build_status_matrix(load_config(), group=group or None)

    @mcp.tool(description="检查发现报告 (fxbaogao.com) 三种接入模式（CDP 9222 / 专属 Profile / Downloads 同步）就绪状态。")
    def fxbaogao_doctor(
        cdp_url: Annotated[str, Field(description="Chrome CDP 调试地址")] = DEFAULT_CDP_URL,
    ) -> dict[str, Any]:
        return doctor_fxbaogao(load_config().state_dir, cdp_url=cdp_url)

    @mcp.tool(description="安全复制同步 ~/Downloads 中的【发现报告 fxbaogao.com】*.pdf 入库（绝不删除原文件）。")
    def fxbaogao_sync_downloads(
        downloads_dir: Annotated[str, Field(description="可选自定义目录，留空则扫描 ~/Downloads")] = "",
        limit: Annotated[int, Field(ge=1, le=500)] = 100,
        dry_run: Annotated[bool, Field(description="是否仅预览不落盘")] = False,
    ) -> dict[str, Any]:
        cfg = load_config()
        reg = load_registry(hub_cfg=cfg)
        conn = reg.build("fxbaogao")
        assert isinstance(conn, FxbaogaoBrowserConnector)
        store = _get_store(cfg, dry_run=dry_run)
        summary = conn.sync_downloads(
            store,
            downloads_dir=Path(downloads_dir) if downloads_dir else None,
            limit=limit,
        )
        return summary.model_dump()

    return mcp


def main() -> None:
    create_mcp().run(transport=os.getenv("MCP_TRANSPORT", "stdio"))


if __name__ == "__main__":
    main()
