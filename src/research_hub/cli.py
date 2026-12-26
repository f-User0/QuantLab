"""Unified CLI entrypoint (`rhub`) mounting Module 1, Module 2, and Module 3 sub-apps."""

from __future__ import annotations

import typer

app = typer.Typer(
    name="rhub",
    help="Research Hub: Multi-source ingestion, clean raw storage, and curated research output.",
    no_args_is_help=True,
)


@app.callback()
def main() -> None:
    """Research Hub unified CLI."""


def _mount_subapps() -> None:
    try:
        from research_hub.collectors.cli import app as ingest_app

        app.add_typer(ingest_app, name="ingest", help="Pillar 1: Multi-source crawlers & data acquisition")
    except Exception:
        pass

    try:
        from research_hub.raw_store.cli import app as raw_app

        app.add_typer(raw_app, name="raw", help="Pillar 2: Raw storage, catalog, search & local Web UI")
    except Exception:
        pass

    try:
        from research_hub.curated.cli import app as curated_app

        app.add_typer(curated_app, name="curated", help="Pillar 3: Cleaning, hypothesis/factor extraction & exports")
    except Exception:
        pass


_mount_subapps()


@app.command("info")
def info() -> None:
    """Show active Research Hub paths and configuration."""
    from research_hub.common.config import load_config

    cfg = load_config()
    typer.echo(f"project_root: {cfg.project_root}")
    typer.echo(f"data_root:    {cfg.data_root}")
    typer.echo(f"catalog_db:   {cfg.catalog_db_path}")
    typer.echo(f"curated_dir:  {cfg.curated_dir}")


@app.command("serve")
def serve(
    host: str = typer.Option("127.0.0.1", "--host", help="Bind host"),
    port: int = typer.Option(8765, "--port", help="Bind port"),
    api_only: bool = typer.Option(False, "--api-only", help="Run pure REST API backend without mounting frontend/"),
    data_root: str = typer.Option("", "--data-root", help="Optional DATA_ROOT override"),
) -> None:
    """Start the decoupled Research Hub REST API backend (and optionally serve frontend/)."""
    import uvicorn
    from research_hub.api.app import create_app
    from research_hub.common.config import load_config

    cfg = load_config(data_root=data_root or None)
    application = create_app(cfg, serve_frontend=not api_only)
    mode = "API-only" if api_only else "API + Frontend SPA"
    typer.echo(f"Starting Research Hub ({mode}) at http://{host}:{port}")
    uvicorn.run(application, host=host, port=port, log_level="info")


if __name__ == "__main__":
    app()
