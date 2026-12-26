"""CLI sub-application (`rhub ingest ...`) for Pillar 1 multi-source acquisition."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Literal, Optional

import typer
from rich.console import Console
from rich.table import Table

from research_hub.collectors.connectors.dm import login_dm
from research_hub.collectors.connectors.fxbaogao import (
    DEFAULT_CDP_URL,
    FxbaogaoBrowserConnector,
    doctor_fxbaogao,
    login_fxbaogao,
)
from research_hub.collectors.connectors.wechat import login_weread
from research_hub.collectors.core.auth import doctor_environment
from research_hub.collectors.core.base import InMemoryRawStore
from research_hub.collectors.core.registry import load_registry
from research_hub.collectors.core.status_matrix import build_status_matrix
from research_hub.common.config import HubConfig, load_config
from research_hub.common.contracts import RawStorePort

app = typer.Typer(
    name="ingest",
    help="Pillar 1: Multi-source crawlers, health checks, local inbox, fxbaogao VIP, and status matrix.",
    no_args_is_help=True,
)
fxbaogao_app = typer.Typer(
    name="fxbaogao",
    help="Fxbaogao (发现报告) VIP browser connector: CDP attach, dedicated Chrome profile, and Downloads sync.",
    no_args_is_help=True,
)
app.add_typer(fxbaogao_app, name="fxbaogao")
console = Console()


def _resolve_store(cfg: HubConfig, *, dry_run: bool) -> RawStorePort:
    if dry_run:
        return InMemoryRawStore()
    try:
        from research_hub.raw_store import RawStore

        return RawStore(cfg)
    except Exception as exc:
        console.print(
            f"[yellow]Warning: RawStore unavailable ({type(exc).__name__}: {exc}); falling back to InMemoryRawStore.[/yellow]"
        )
        return InMemoryRawStore()


@app.command("list-sources")
def list_sources(
    group: Optional[str] = typer.Option(None, "--group", "-g", help="Filter by group: policy|reports|news|market|social|media|dm"),
    include_disabled: bool = typer.Option(True, "--all/--enabled-only", help="Show disabled/blocked sources with reasons"),
    sources_yaml: Optional[Path] = typer.Option(None, "--config", help="Override sources.yaml path"),
) -> None:
    """List all configured sources, auth modes, and blocked/alternative notes."""
    reg = load_registry(sources_yaml=sources_yaml)
    items = reg.list_sources(group=group, enabled_only=not include_disabled)

    table = Table(title=f"Research Hub Ingestion Sources ({len(items)})")
    table.add_column("Source ID", style="cyan", no_wrap=True)
    table.add_column("Group", style="magenta")
    table.add_column("Type")
    table.add_column("Auth")
    table.add_column("Status")
    table.add_column("Name / Blocked Reason & Alternative")

    for it in items:
        status = "[green]ENABLED[/green]" if it["enabled"] else "[red]DISABLED[/red]"
        desc = it["name"]
        if not it["enabled"] and it["blocked_reason"]:
            desc += f"\n  [red]Blocked:[/red] {it['blocked_reason']}"
            if it["alternative"]:
                desc += f"\n  [yellow]Alt:[/yellow] {it['alternative']}"
        elif it["notes"]:
            desc += f"\n  [dim]{it['notes']}[/dim]"
        table.add_row(it["source_id"], it["group"], it["source_type"], it["auth_mode"], status, desc)

    console.print(table)


@app.command("status-matrix")
def status_matrix(
    group: Optional[str] = typer.Option(None, "--group", "-g", help="Optional group filter"),
    as_json: bool = typer.Option(False, "--json", help="Emit JSON output"),
    sources_yaml: Optional[Path] = typer.Option(None, "--config", help="Override sources.yaml path"),
) -> None:
    """Show live launch status matrix across all sources (sources.yaml + catalog.db + doctor)."""
    cfg = load_config()
    matrix = build_status_matrix(cfg, sources_yaml=sources_yaml, group=group)
    if as_json:
        typer.echo(json.dumps(matrix, ensure_ascii=False, indent=2))
        return

    s = matrix["summary"]
    title = (
        f"全基建启动状态矩阵 | 总入库 {matrix['total_catalog_records']} 条 | "
        f"🟢已启动有数:{s['active_with_data']}  🔵就绪未启动:{s['ready_not_started']}  "
        f"🟡需登录/配置:{s['needs_auth_or_setup']}  🔴受限已替代:{s['blocked_or_replaced']}"
    )
    table = Table(title=title)
    table.add_column("状态", no_wrap=True)
    table.add_column("Source ID", style="cyan", no_wrap=True)
    table.add_column("分组", style="magenta")
    table.add_column("入库数", justify="right")
    table.add_column("最新日期", no_wrap=True)
    table.add_column("渠道名称与状态说明")

    bucket_labels = {
        "active_with_data": "[green]🟢 已启动有数[/green]",
        "ready_not_started": "[blue]🔵 就绪未启动[/blue]",
        "needs_auth_or_setup": "[yellow]🟡 需登录/配置[/yellow]",
        "blocked_or_replaced": "[red]🔴 受限已替代[/red]",
    }

    for row in matrix["entries"]:
        desc = row["name"]
        if row["note"]:
            desc += f"\n  [dim]{row['note']}[/dim]"
        table.add_row(
            bucket_labels[row["bucket"]],
            row["source_id"],
            row["group"],
            str(row["records_count"]),
            row["latest_publish_date"] or "-",
            desc,
        )
    console.print(table)


@app.command("health-check")
def health_check(
    source: Optional[list[str]] = typer.Option(None, "--source", "-s", help="Source ID(s) to probe"),
    group: Optional[str] = typer.Option(None, "--group", "-g", help="Group to probe"),
    as_json: bool = typer.Option(False, "--json", help="Emit JSON output"),
    sources_yaml: Optional[Path] = typer.Option(None, "--config", help="Override sources.yaml path"),
) -> None:
    """Non-destructive live probe of enabled connectors."""
    reg = load_registry(sources_yaml=sources_yaml)
    sids = reg.resolve_source_ids(sources=source, group=group, enabled_only=True)
    results = []
    for sid in sids:
        conn = reg.build(sid)
        st = conn.health_check()
        results.append(st.model_dump())

    if as_json:
        typer.echo(json.dumps(results, ensure_ascii=False, indent=2))
        return

    table = Table(title="Connector Health Check")
    table.add_column("Source ID", style="cyan")
    table.add_column("OK")
    table.add_column("Latency")
    table.add_column("Sample / Message")
    for r in results:
        flag = "[green]OK[/green]" if r["ok"] else f"[red]FAIL ({r['error_code']})[/red]"
        detail = r["sample_title"] or r["message"]
        if r["sample_date"]:
            detail = f"[{r['sample_date']}] {detail}"
        table.add_row(r["source_id"], flag, f"{r['latency_ms']}ms", detail[:90])
    console.print(table)


@app.command("run")
def run_ingest(
    source: Optional[list[str]] = typer.Option(None, "--source", "-s", help="Source ID(s), comma-separated or repeatable"),
    group: Optional[str] = typer.Option(None, "--group", "-g", help="Source group: policy|reports|news|market|social|media|dm"),
    mode: Literal["incremental", "backfill", "latest_one"] = typer.Option("incremental", "--mode", "-m"),
    since: Optional[str] = typer.Option(None, "--since", help="Lower bound date YYYY-MM-DD"),
    limit: Optional[int] = typer.Option(None, "--limit", "-n", help="Max new records per source"),
    keywords: Optional[str] = typer.Option(None, "--keywords", "-k", help="Comma-separated keyword filter (e.g. 高频,量价,缠论,技术分析)"),
    exclude_keywords: Optional[str] = typer.Option(None, "--exclude-keywords", help="Comma-separated negative noise keywords to exclude"),
    max_pages: Optional[int] = typer.Option(None, "--max-pages", help="Max discovery pages to sweep"),
    url: Optional[list[str]] = typer.Option(None, "--url", help="Target URL(s) for media connectors (bilibili/youtube)"),
    dry_run: bool = typer.Option(False, "--dry-run", help="Use InMemoryRawStore instead of writing to data/"),
    as_json: bool = typer.Option(False, "--json", help="Emit JSON output"),
    sources_yaml: Optional[Path] = typer.Option(None, "--config", help="Override sources.yaml path"),
) -> None:
    """Run one or more connectors and ingest RawEnvelopes into Pillar 2 RawStore."""
    cfg = load_config()
    reg = load_registry(sources_yaml=sources_yaml, hub_cfg=cfg)
    sids = reg.resolve_source_ids(sources=source, group=group, enabled_only=True)
    store = _resolve_store(cfg, dry_run=dry_run)

    summaries = []
    extra_params: dict[str, object] = {}
    if url:
        extra_params["urls"] = url
    if keywords:
        extra_params["keywords"] = keywords
    if exclude_keywords:
        extra_params["exclude_keywords"] = exclude_keywords
    if max_pages is not None:
        extra_params["max_pages"] = max_pages

    for sid in sids:
        conn = reg.build(sid)
        summary = conn.run(store, mode=mode, since=since, limit=limit, **extra_params)
        summaries.append(summary.model_dump())

    if as_json:
        typer.echo(json.dumps(summaries, ensure_ascii=False, indent=2))
        return

    table = Table(title=f"Ingestion Run Summary ({'DRY-RUN' if dry_run else 'LIVE'})")
    table.add_column("Source ID", style="cyan")
    table.add_column("Status")
    table.add_column("Disc.", justify="right")
    table.add_column("Created", justify="right", style="green")
    table.add_column("Dedup", justify="right")
    table.add_column("Upd.", justify="right")
    table.add_column("Err", justify="right", style="red")
    table.add_column("Time", justify="right")
    for s in summaries:
        st_color = "green" if s["status"] == "success" else ("yellow" if s["status"] == "partial" else "red")
        table.add_row(
            s["source_id"],
            f"[{st_color}]{s['status']}[/{st_color}]",
            str(s["discovered"]),
            str(s["created"]),
            str(s["deduplicated"]),
            str(s["updated_version"]),
            str(s["errors"]),
            f"{s['elapsed_sec']}s",
        )
    console.print(table)


@app.command("inbox")
def scan_inbox(
    path: Optional[Path] = typer.Option(None, "--path", "-p", help="Directory to scan (defaults to data/inbox)"),
    limit: Optional[int] = typer.Option(None, "--limit", "-n", help="Max files to import"),
    dry_run: bool = typer.Option(False, "--dry-run", help="Preview without persisting to RawStore"),
) -> None:
    """Scan local PDF/MD/TXT/XLSX/CSV research drop-box and ingest new files."""
    cfg = load_config()
    reg = load_registry(hub_cfg=cfg)
    conn = reg.build("local_inbox")
    store = _resolve_store(cfg, dry_run=dry_run)
    summary = conn.run(store, mode="incremental", limit=limit, inbox_path=path)
    typer.echo(json.dumps(summary.model_dump(), ensure_ascii=False, indent=2))


@app.command("login")
def interactive_login(
    target: Literal["wechat", "dm", "fxbaogao"] = typer.Argument(..., help="Interactive browser login target: wechat | dm | fxbaogao"),
    timeout_sec: int = typer.Option(240, "--timeout", help="Login wait timeout in seconds"),
) -> None:
    """Launch visible macOS Chrome to initialize WeRead, DealingMatrix, or Fxbaogao login session."""
    cfg = load_config()
    cfg.ensure_dirs()
    if target == "wechat":
        console.print("[cyan]正在打开 Chrome 访问微信读书，请扫码登录...[/cyan]")
        out = login_weread(cfg.state_dir, timeout_sec=timeout_sec)
        console.print(f"[green]登录成功，会话已保存至：{out}[/green]")
        console.print("[yellow]重要提示：新登录后请在手机微信读书 App 对目标公众号【取消关注 → 再关注】一次，否则枚举会报 -2041。[/yellow]")
    elif target == "dm":
        console.print("[cyan]正在打开 Chrome 访问 DealingMatrix，请手动完成单点登录...[/cyan]")
        prof = login_dm(cfg.state_dir, timeout_sec=timeout_sec)
        console.print(f"[green]DM 登录态已保存在持久化 Chrome Profile：{prof}[/green]")
    elif target == "fxbaogao":
        console.print("[cyan]正在打开专属 Chrome 访问发现报告 (fxbaogao.com)，请完成 VIP 登录...[/cyan]")
        prof = login_fxbaogao(cfg.state_dir, timeout_sec=timeout_sec)
        console.print(f"[green]发现报告专属 Chrome Profile 已保存：{prof}[/green]")


@app.command("doctor")
def doctor(
    as_json: bool = typer.Option(False, "--json", help="Emit JSON output"),
) -> None:
    """Inspect macOS binaries (Chrome/yt-dlp/ffmpeg), optional packages, and saved sessions."""
    cfg = load_config()
    report = doctor_environment(cfg)
    report["fxbaogao"] = doctor_fxbaogao(cfg.state_dir)
    if as_json:
        typer.echo(json.dumps(report, ensure_ascii=False, indent=2))
        return

    table = Table(title="Pillar 1 Environment Doctor (macOS)")
    table.add_column("Check", style="cyan")
    table.add_column("Value")
    for key in (
        "chrome_executable",
        "playwright_installed",
        "yt_dlp_python_installed",
        "yt_dlp_cli",
        "ffmpeg_cli",
        "mcp_installed",
        "feedparser_installed",
    ):
        val = report[key]
        color = "green" if val else "yellow"
        table.add_row(key, f"[{color}]{val}[/{color}]")
    for sname, sinfo in report["sessions"].items():
        table.add_row(f"session.{sname}", json.dumps(sinfo, ensure_ascii=False))
    table.add_row("fxbaogao", json.dumps(report["fxbaogao"], ensure_ascii=False))
    table.add_row("proxy", json.dumps(report["proxy"], ensure_ascii=False))
    console.print(table)


# =============================================================================
# Fxbaogao Sub-Application (`rhub ingest fxbaogao ...`)
# =============================================================================


@fxbaogao_app.command("doctor")
def fxbaogao_doctor(
    cdp_url: str = typer.Option(DEFAULT_CDP_URL, "--cdp-url", help="Chrome remote debugging endpoint"),
    downloads_dir: Optional[Path] = typer.Option(None, "--downloads-dir", help="Custom Downloads folder to check"),
    as_json: bool = typer.Option(False, "--json", help="Emit JSON output"),
) -> None:
    """Inspect all 3 Fxbaogao access modes (CDP 9222 / Dedicated Chrome Profile / Downloads sync)."""
    cfg = load_config()
    diag = doctor_fxbaogao(cfg.state_dir, cdp_url=cdp_url, downloads_dir=downloads_dir)
    if as_json:
        typer.echo(json.dumps(diag, ensure_ascii=False, indent=2))
        return

    table = Table(title="发现报告 (fxbaogao.com) 三模式就绪诊断")
    table.add_column("检查项", style="cyan")
    table.add_column("状态/详情")
    table.add_row("Chrome 路径", str(diag["chrome_executable"]))
    table.add_row("Playwright", str(diag["playwright_installed"]))
    table.add_row("模式1: CDP 直连", json.dumps(diag["mode_1_cdp"], ensure_ascii=False))
    table.add_row("模式2a: storage_state (并发无锁)", json.dumps(diag["mode_2_storage_state"], ensure_ascii=False))
    table.add_row("模式2b: 专属 Profile", json.dumps(diag["mode_2_persistent_profile"], ensure_ascii=False))
    table.add_row("模式3: Downloads 同步", json.dumps(diag["mode_3_downloads_sync"], ensure_ascii=False))
    table.add_row("推荐下一步", f"[green]{diag['recommended_next_step']}[/green]")
    console.print(table)


@fxbaogao_app.command("login")
def fxbaogao_login_cmd(
    timeout_sec: int = typer.Option(300, "--timeout", help="Manual VIP login wait timeout in seconds"),
) -> None:
    """Launch dedicated macOS Chrome profile for one-time Fxbaogao VIP login."""
    cfg = load_config()
    cfg.ensure_dirs()
    console.print("[cyan]正在打开专属 Chrome 访问 https://www.fxbaogao.com/，请完成 VIP 登录...[/cyan]")
    prof = login_fxbaogao(cfg.state_dir, timeout_sec=timeout_sec)
    console.print(f"[green]登录成功！持久化 Profile 已保存至：{prof}[/green]")


@fxbaogao_app.command("topics")
def fxbaogao_topics_cmd(
    as_json: bool = typer.Option(False, "--json", help="Emit JSON output"),
) -> None:
    """List recommended Fxbaogao topic search presets defined in sources.yaml."""
    cfg = load_config()
    reg = load_registry(hub_cfg=cfg)
    conn = reg.build("fxbaogao")
    assert isinstance(conn, FxbaogaoBrowserConnector)
    presets = conn.list_topics()
    if as_json:
        typer.echo(json.dumps(presets, ensure_ascii=False, indent=2))
        return
    table = Table(title=f"发现报告推荐主题预设组 ({len(presets)})")
    table.add_column("主题名 (--topic)", style="cyan", no_wrap=True)
    table.add_column("检索词 (query)")
    table.add_column("默认条数", justify="right")
    table.add_column("标签 (tags)")
    for name, spec in presets.items():
        table.add_row(name, spec["query"], str(spec["limit"]), ", ".join(spec["tags"]))
    console.print(table)


@fxbaogao_app.command("search")
def fxbaogao_search_cmd(
    keywords: Optional[str] = typer.Argument(None, help="Search query or comma-separated keywords (omit when using --topic)"),
    topic: Optional[str] = typer.Option(None, "--topic", "-t", help="Preset topic name from sources.yaml (see `fxbaogao topics`)"),
    limit: Optional[int] = typer.Option(None, "--limit", "-n", help="Max new reports to ingest (defaults to preset limit or 10)"),
    download_pdf: bool = typer.Option(True, "--download-pdf/--no-download-pdf", help="Download VIP PDF files"),
    read_page: bool = typer.Option(True, "--read-page/--no-read-page", help="Extract detail page text & outline"),
    require_quant: bool = typer.Option(False, "--require-quant", help="Strict quant/microstructure/technical title filter (excludes industry/macro noise)"),
    exclude_keywords: Optional[str] = typer.Option(None, "--exclude-keywords", help="Comma-separated negative noise keywords to exclude"),
    cdp_url: Optional[str] = typer.Option(None, "--cdp-url", help="Chrome remote debugging URL (e.g. http://127.0.0.1:9222)"),
    dry_run: bool = typer.Option(False, "--dry-run", help="Use InMemoryRawStore without writing to data/"),
) -> None:
    """Search Fxbaogao via headless storage_state / CDP, read pages & download VIP PDFs."""
    cfg = load_config()
    reg = load_registry(hub_cfg=cfg)
    conn = reg.build("fxbaogao")
    assert isinstance(conn, FxbaogaoBrowserConnector)
    store = _resolve_store(cfg, dry_run=dry_run)
    summary = conn.search_and_ingest(
        store,
        keywords=keywords,
        topic=topic,
        limit=limit,
        download_pdf=download_pdf,
        read_page=read_page,
        cdp_url=cdp_url,
        require_quant=require_quant,
        exclude_keywords=exclude_keywords,
    )
    typer.echo(json.dumps(summary.model_dump(), ensure_ascii=False, indent=2))


@fxbaogao_app.command("read")
def fxbaogao_read_cmd(
    report_url: str = typer.Argument(..., help="Single Fxbaogao report URL"),
    download_pdf: bool = typer.Option(True, "--download-pdf/--no-download-pdf", help="Also download VIP PDF"),
    read_page: bool = typer.Option(True, "--read-page/--no-read-page", help="Extract detail page readable text"),
    cdp_url: Optional[str] = typer.Option(None, "--cdp-url", help="Chrome remote debugging URL"),
    dry_run: bool = typer.Option(False, "--dry-run", help="Use InMemoryRawStore without writing to data/"),
) -> None:
    """Read a single Fxbaogao report URL and optionally download its VIP PDF into RawStore."""
    cfg = load_config()
    reg = load_registry(hub_cfg=cfg)
    conn = reg.build("fxbaogao")
    assert isinstance(conn, FxbaogaoBrowserConnector)
    store = _resolve_store(cfg, dry_run=dry_run)
    res = conn.fetch_url_and_ingest(
        store,
        report_url=report_url,
        download_pdf=download_pdf,
        read_page=read_page,
        cdp_url=cdp_url,
    )
    typer.echo(json.dumps(res.model_dump(), ensure_ascii=False, indent=2))


@fxbaogao_app.command("sync-downloads")
def fxbaogao_sync_downloads_cmd(
    downloads_dir: Optional[Path] = typer.Option(None, "--downloads-dir", "-d", help="Directory to scan (defaults to ~/Downloads)"),
    limit: Optional[int] = typer.Option(None, "--limit", "-n", help="Max PDFs to import"),
    dry_run: bool = typer.Option(False, "--dry-run", help="Preview without persisting to RawStore"),
) -> None:
    """Safely copy-sync `【发现报告 fxbaogao.com】*.pdf` from Downloads into RawStore (never deletes originals)."""
    cfg = load_config()
    reg = load_registry(hub_cfg=cfg)
    conn = reg.build("fxbaogao")
    assert isinstance(conn, FxbaogaoBrowserConnector)
    store = _resolve_store(cfg, dry_run=dry_run)
    summary = conn.sync_downloads(store, downloads_dir=downloads_dir, limit=limit)
    typer.echo(json.dumps(summary.model_dump(), ensure_ascii=False, indent=2))
