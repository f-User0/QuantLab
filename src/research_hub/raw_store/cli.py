"""CLI subcommands for Pillar 2 (`rhub raw ...`)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Optional

import typer
import uvicorn
from rich.console import Console
from rich.table import Table

from research_hub.common.config import load_config
from research_hub.raw_store.backfill import (
    backfill_market_file,
    backfill_policy_raw,
    backfill_wechat_json,
)
from research_hub.raw_store.store import RawStore
from research_hub.raw_store.views import _human_bytes, generate_views
from research_hub.raw_store.web.app import create_app

app = typer.Typer(name="raw", help="Pillar 2: Raw storage, catalog, search, backfill & local Web UI", no_args_is_help=True)
catalog_app = typer.Typer(help="Static Markdown catalog view management", no_args_is_help=True)
quarantine_app = typer.Typer(help="Quality Gate quarantine management", no_args_is_help=True)
backfill_app = typer.Typer(help="Idempotent streaming backfill commands", no_args_is_help=True)

app.add_typer(catalog_app, name="catalog")
app.add_typer(quarantine_app, name="quarantine")
app.add_typer(backfill_app, name="backfill")

console = Console()


def _get_store(data_root: Path | None = None) -> RawStore:
    cfg = load_config(data_root=data_root)
    return RawStore(config=cfg)


@app.command("stats")
def cmd_stats(
    by: str = typer.Option("type", "--by", help="Breakdown dimension: type | source | month"),
    data_root: Optional[Path] = typer.Option(None, "--data-root", help="Override DATA_ROOT"),
    as_json: bool = typer.Option(False, "--json", help="Output raw JSON"),
) -> None:
    """Show Raw Zone overview and storage statistics."""
    store = _get_store(data_root)
    st = store.stats()
    if as_json:
        typer.echo(json.dumps(st, ensure_ascii=False, indent=2))
        return

    console.print(
        f"[bold]Raw Zone Totals:[/bold] {st['total_items']:,} items | "
        f"{_human_bytes(st['total_bytes'])} | "
        f"parsed={st['parsed_items']:,} | warn={st['warn_items']:,} | "
        f"quarantine_open={st['quarantine_open']:,} | "
        f"range={st['min_date'] or '—'}..{st['max_date'] or '—'}"
    )

    if by == "source":
        tbl = Table(title="By Source")
        for col in ("Type", "Source ID", "Name", "Count", "Size", "Parsed", "Date Span"):
            tbl.add_column(col)
        for r in st["by_source"]:
            tbl.add_row(
                r["source_type"],
                r["source_id"],
                r["source_name"],
                f"{r['count']:,}",
                _human_bytes(r["bytes"]),
                f"{r['parsed']:,}",
                f"{r['min_date'] or '—'}..{r['max_date'] or '—'}",
            )
        console.print(tbl)
    elif by == "month":
        tbl = Table(title="By Month (latest 24)")
        for col in ("Month", "Count", "Size"):
            tbl.add_column(col)
        for r in st["by_month"][:24]:
            tbl.add_row(r["month"], f"{r['count']:,}", _human_bytes(r["bytes"]))
        console.print(tbl)
    else:
        tbl = Table(title="By Source Type")
        for col in ("Source Type", "Count", "Size", "Parsed", "Date Span"):
            tbl.add_column(col)
        for r in st["by_type"]:
            tbl.add_row(
                r["source_type"],
                f"{r['count']:,}",
                _human_bytes(r["bytes"]),
                f"{r['parsed']:,}",
                f"{r['min_date'] or '—'}..{r['max_date'] or '—'}",
            )
        console.print(tbl)


@app.command("search")
def cmd_search(
    query: str = typer.Argument("", help="Search keywords (supports 1-char CJK and long phrases)"),
    source_type: Optional[str] = typer.Option(None, "--type", "-t", help="Filter by source_type"),
    source_id: Optional[str] = typer.Option(None, "--source", "-s", help="Filter by source_id"),
    date_from: Optional[str] = typer.Option(None, "--from", help="Start publish_date YYYY-MM-DD"),
    date_to: Optional[str] = typer.Option(None, "--to", help="End publish_date YYYY-MM-DD"),
    limit: int = typer.Option(20, "--limit", "-n", help="Max results"),
    as_json: bool = typer.Option(False, "--json", help="Output JSON"),
    data_root: Optional[Path] = typer.Option(None, "--data-root", help="Override DATA_ROOT"),
) -> None:
    """Search raw artifacts using FTS5 trigram + short-CJK fallback."""
    store = _get_store(data_root)
    res = store.search(
        q=query,
        source_type=source_type,
        source_id=source_id,
        date_from=date_from,
        date_to=date_to,
        limit=limit,
    )
    if as_json:
        typer.echo(json.dumps(res, ensure_ascii=False, indent=2))
        return

    console.print(f"[bold]Matched {res['total']:,} items[/bold] (mode={res['mode']}, showing {len(res['items'])})")
    tbl = Table(show_lines=False)
    for col in ("raw_id", "Date", "Type", "Source", "Title", "Rel Path"):
        tbl.add_column(col, overflow="fold")
    for it in res["items"]:
        tbl.add_row(
            it["raw_id"],
            it["publish_date"] or "—",
            it["source_type"],
            it["source_id"],
            it["title"][:48],
            it["raw_rel_path"],
        )
    console.print(tbl)


@app.command("browse")
def cmd_browse(
    raw_id: str = typer.Argument(..., help="Target raw_id"),
    head: int = typer.Option(40, "--head", help="Number of preview lines for text files"),
    open_file: bool = typer.Option(False, "--open", help="Open artifact with system default app"),
    reveal: bool = typer.Option(False, "--reveal", help="Reveal artifact in Finder"),
    data_root: Optional[Path] = typer.Option(None, "--data-root", help="Override DATA_ROOT"),
) -> None:
    """Inspect metadata and preview/open a single raw artifact."""
    store = _get_store(data_root)
    rec = store.get_record(raw_id)
    if rec is None:
        console.print(f"[red]raw_id not found:[/red] {raw_id}")
        raise typer.Exit(code=1)

    console.print_json(data=rec.model_dump())
    abs_path = store.resolve_abs_path(rec.raw_rel_path)

    if open_file or reveal:
        if sys.platform == "darwin":
            cmd = ["open", "-R", str(abs_path)] if reveal else ["open", str(abs_path)]
            subprocess.Popen(cmd)
            console.print(f"[green]Triggered {'Finder reveal' if reveal else 'open'}:[/green] {abs_path}")
        return

    if rec.file_ext in ("md", "txt", "html", "json", "jsonl", "csv", "srt", "vtt") or rec.storage_mode == "jsonl_line":
        raw_bytes = store.read_raw_bytes(raw_id)
        lines = raw_bytes.decode("utf-8", errors="replace").splitlines()
        console.print("\n[bold]--- Content Preview ---[/bold]")
        for ln in lines[:head]:
            typer.echo(ln)
        if len(lines) > head:
            console.print(f"[dim]... ({len(lines) - head} more lines)[/dim]")


@app.command("serve")
def cmd_serve(
    host: str = typer.Option("127.0.0.1", "--host", help="Bind host (local-only recommended)"),
    port: int = typer.Option(8765, "--port", help="Bind port"),
    data_root: Optional[Path] = typer.Option(None, "--data-root", help="Override DATA_ROOT"),
) -> None:
    """Start the local FastAPI Raw Zone web dashboard."""
    store = _get_store(data_root)
    web_app = create_app(store=store)
    console.print(f"[green]Starting Research Hub Raw Zone UI at http://{host}:{port}[/green]")
    uvicorn.run(web_app, host=host, port=port, log_level="info")


@catalog_app.command("rebuild")
def cmd_catalog_rebuild(
    data_root: Optional[Path] = typer.Option(None, "--data-root", help="Override DATA_ROOT"),
) -> None:
    """Regenerate all static Markdown views under data/catalog/views/."""
    store = _get_store(data_root)
    outputs = generate_views(store)
    console.print(f"[green]Regenerated {len(outputs)} Markdown view files at {store.config.catalog_views_dir}[/green]")


@quarantine_app.command("list")
def cmd_quarantine_list(
    reason: Optional[str] = typer.Option(None, "--reason", help="Filter by reason_code"),
    status: Optional[str] = typer.Option(None, "--status", help="open | reprocessed | discarded"),
    limit: int = typer.Option(50, "--limit", "-n", help="Max rows"),
    as_json: bool = typer.Option(False, "--json", help="Output raw JSON"),
    data_root: Optional[Path] = typer.Option(None, "--data-root", help="Override DATA_ROOT"),
) -> None:
    """List quarantined artifacts and rejection reasons."""
    store = _get_store(data_root)
    rows = store.catalog.list_quarantine(reason_code=reason, resolved_status=status, limit=limit)
    if as_json:
        typer.echo(json.dumps(rows, ensure_ascii=False, indent=2))
        return
    tbl = Table(title=f"Quarantine Log (showing {len(rows)})")
    for col in ("ID", "Detected", "Source", "Reason", "Size", "Status", "Detail"):
        tbl.add_column(col, overflow="fold")
    for r in rows:
        tbl.add_row(
            r["quarantine_id"],
            r["detected_at"][:16],
            f"{r['source_type']}/{r['source_id']}",
            r["reason_code"],
            _human_bytes(r["byte_size"]),
            r["resolved_status"],
            r["reason_detail"][:60],
        )
    console.print(tbl)


@backfill_app.command("wechat-json")
def cmd_backfill_wechat_json(
    json_path: Path = typer.Argument(..., help="Path to large articles_full.json"),
    refresh_views: bool = typer.Option(True, "--refresh-views/--no-refresh-views"),
    data_root: Optional[Path] = typer.Option(None, "--data-root", help="Override DATA_ROOT"),
) -> None:
    """Stream-ingest a large WeChat articles_full.json idempotently using ijson."""
    store = _get_store(data_root)
    report = backfill_wechat_json(store, json_path)
    console.print_json(data=report.model_dump())
    if refresh_views:
        generate_views(store)


@backfill_app.command("policy-raw")
def cmd_backfill_policy_raw(
    raw_dir: Path = typer.Argument(..., help="Path to recovered policy raw/ directory"),
    refresh_views: bool = typer.Option(True, "--refresh-views/--no-refresh-views"),
    data_root: Optional[Path] = typer.Option(None, "--data-root", help="Override DATA_ROOT"),
) -> None:
    """Attach recovered as-reported policy HTML/PDF originals to catalog records."""
    store = _get_store(data_root)
    summary = backfill_policy_raw(store, raw_dir)
    console.print_json(data=summary)
    if refresh_views:
        generate_views(store)


@backfill_app.command("market-file")
def cmd_backfill_market_file(
    file_path: Path = typer.Argument(..., help="Path to CSV/Parquet/XLSX/JSON snapshot"),
    source_id: str = typer.Option(..., "--source", help="Source ID, e.g., wind_legacy"),
    dataset: str = typer.Option(..., "--dataset", help="Dataset name, e.g., daily_long"),
    publish_date: str = typer.Option("", "--date", help="Snapshot date YYYY-MM-DD"),
    refresh_views: bool = typer.Option(True, "--refresh-views/--no-refresh-views"),
    data_root: Optional[Path] = typer.Option(None, "--data-root", help="Override DATA_ROOT"),
) -> None:
    """Validate and archive a large market data snapshot file idempotently."""
    store = _get_store(data_root)
    res = backfill_market_file(store, file_path=file_path, source_id=source_id, dataset_name=dataset, publish_date=publish_date)
    console.print_json(data=res.model_dump())
    if refresh_views:
        generate_views(store)
