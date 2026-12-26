"""Backward-compatible entry point delegating to the decoupled v6 REST API (`research_hub.api.app`).

When `frontend/index.html` is not yet present on disk and `serve_frontend=True`, gracefully
falls back to serving the legacy Jinja2 workbench template so existing `tests/raw_store/`
suites continue to pass with zero regressions.
"""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from research_hub.api.app import create_app as _create_api_app
from research_hub.common.config import HubConfig
from research_hub.raw_store.store import RawStore

TEMPLATES_DIR = Path(__file__).parent / "templates"
STATIC_DIR = Path(__file__).parent / "static"


def create_app(
    store: RawStore | HubConfig | Path | str | None = None,
    *,
    serve_frontend: bool = True,
) -> FastAPI:
    """Create FastAPI app via the decoupled v6 API backend with graceful legacy template fallback."""
    app = _create_api_app(store, serve_frontend=serve_frontend)
    if serve_frontend and not getattr(app.state, "frontend_mounted", False) and TEMPLATES_DIR.is_dir():
        templates = Jinja2Templates(directory=str(TEMPLATES_DIR))
        active_store: RawStore = app.state.store

        @app.get("/", response_class=HTMLResponse, include_in_schema=False)
        def legacy_index(request: Request) -> HTMLResponse:
            return templates.TemplateResponse(
                request=request,
                name="index.html",
                context={"data_root": str(active_store.data_root)},
            )

    return app
