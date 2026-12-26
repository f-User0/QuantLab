"""Tier 2: DealingMatrix (DM) macOS-native bond-market data connector.

Fixes legacy Windows-only Chrome assumptions (`chrome.exe`) for macOS
(`/Applications/Google Chrome.app/Contents/MacOS/Google Chrome`), preserves
the strict separation between browser interaction and pure-function parsing,
and enforces single-sign-on (SSO) session safety.
"""

from __future__ import annotations

import json
import time
from datetime import date
from pathlib import Path
from typing import Any, Iterator

from research_hub.collectors.core.auth import (
    dm_profile_dir,
    dm_storage_state_path,
    find_chrome_executable,
    inspect_storage_state,
)
from research_hub.collectors.core.base import BaseConnector, CandidateRef, HealthStatus
from research_hub.collectors.core.http import AuthRequiredError
from research_hub.common.contracts import RawEnvelope
from research_hub.common.utils import now_iso

DM_LOGIN_URL = "https://web.innodealing.com/dashboard/"
DM_TARGETS: tuple[str, ...] = (
    "issuance",
    "rate-daily",
    "credit-daily",
    "convertible-daily",
    "matrix",
    "bs-force",
    "trade-stat",
    "capital",
)


def parse_dm_matrix_payload(raw_grid: dict[str, Any]) -> dict[str, dict[str, dict[str, Any]]]:
    """Pure-function parser: normalize raw DM matrix grid cells into {rating: {tenor: metrics}}."""
    normalized: dict[str, dict[str, dict[str, Any]]] = {}
    for rating, row in (raw_grid or {}).items():
        if not isinstance(row, dict):
            continue
        rating_key = str(rating).strip()
        normalized[rating_key] = {}
        for tenor, cell in row.items():
            if not isinstance(cell, dict):
                continue
            normalized[rating_key][str(tenor).strip()] = {
                "bond": str(cell.get("bond") or "").strip(),
                "yield": cell.get("yield"),
                "change_bp": cell.get("change_bp"),
                "trades": cell.get("trades"),
                "remaining_tenor": str(cell.get("remaining_tenor") or "").strip(),
            }
    return normalized


def doctor_dm(state_dir: Path) -> dict[str, Any]:
    """Inspect macOS Chrome, Playwright, persistent DM SSO profile, and dm_storage_state.json readiness."""
    chrome = find_chrome_executable()
    profile = dm_profile_dir(state_dir)
    sstate = inspect_storage_state(dm_storage_state_path(state_dir))
    try:
        import playwright  # noqa: F401

        pw_ok = True
    except ImportError:
        pw_ok = False
    profile_ready = profile.is_dir() and any(profile.iterdir())
    session_ready = profile_ready or bool(sstate["logged_in_hint"])
    return {
        "chrome_executable": str(chrome) if chrome else None,
        "playwright_installed": pw_ok,
        "profile_dir": str(profile),
        "profile_initialized": profile_ready,
        "storage_state_exists": sstate["exists"],
        "storage_state_cookie_count": sstate["cookie_count"],
        "storage_state_logged_in": sstate["logged_in_hint"],
        "storage_state": sstate,
        "session_ready": session_ready,
        "targets": list(DM_TARGETS),
        "sso_note": "DM 为单点登录，切勿在其他设备同时登录同账号以免互踢。",
    }


def login_dm(state_dir: Path, timeout_sec: int = 300) -> Path:
    """Open visible macOS Chrome with persistent profile for manual DealingMatrix SSO login."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise RuntimeError("Playwright 未安装，无法打开 DM 登录窗口") from exc

    chrome = find_chrome_executable()
    profile = dm_profile_dir(state_dir)
    profile.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as p:
        kwargs: dict[str, Any] = {
            "user_data_dir": str(profile),
            "headless": False,
            "viewport": {"width": 1440, "height": 900},
        }
        if chrome:
            kwargs["executable_path"] = str(chrome)
        else:
            kwargs["channel"] = "chrome"

        ctx = p.chromium.launch_persistent_context(**kwargs)
        try:
            page = ctx.pages[0] if ctx.pages else ctx.new_page()
            page.goto(DM_LOGIN_URL, wait_until="domcontentloaded", timeout=60000)
            deadline = time.time() + timeout_sec
            while time.time() < deadline:
                if page.locator("#new-dashboard-frame").count() > 0:
                    return profile
                time.sleep(2)
            raise TimeoutError(f"超过 {timeout_sec}s 未检测到 DM 登录完成（#new-dashboard-frame）")
        finally:
            ctx.close()


class DmMarketConnector(BaseConnector):
    """DealingMatrix bond-market collector (macOS Chrome SSO + 8 post-market targets)."""

    connector_id = "dm_market"
    source_type = "market_data"
    auth_mode = "browser_sso"
    incremental_mode = "snapshot_replace"

    def health_check(self) -> HealthStatus:
        t0 = time.monotonic()
        diag = doctor_dm(self.hub_cfg.state_dir)
        try:
            resp = self.http.get(DM_LOGIN_URL, check_robots=False)
            reachable = resp.status_code == 200
        except Exception as exc:
            return HealthStatus(
                source_id=self.source_id,
                connector_id=self.connector_id,
                ok=False,
                auth_mode=self.auth_mode,
                latency_ms=int((time.monotonic() - t0) * 1000),
                message=f"DM dashboard unreachable: {exc}",
                error_code="network_error",
            )

        ok = bool(reachable and diag["chrome_executable"] and diag["playwright_installed"] and diag["session_ready"])
        msg = (
            "ready"
            if ok
            else "环境可达，但需先执行 `rhub ingest login dm` 或通过统一登录中心初始化 DM 单点登录态"
        )
        return HealthStatus(
            source_id=self.source_id,
            connector_id=self.connector_id,
            ok=ok,
            auth_mode=self.auth_mode,
            sample_title=(
                f"Chrome={bool(diag['chrome_executable'])}, "
                f"StorageState={diag['storage_state_logged_in']}({diag['storage_state_cookie_count']}), "
                f"Profile={diag['profile_initialized']}"
            ),
            sample_url=DM_LOGIN_URL,
            latency_ms=int((time.monotonic() - t0) * 1000),
            message=msg,
            error_code="" if ok else "dm_login_required",
        )

    def discover(
        self,
        *,
        since: date | None = None,
        until: date | None = None,
        limit: int | None = None,
        **params: Any,
    ) -> Iterator[CandidateRef]:
        diag = doctor_dm(self.hub_cfg.state_dir)
        if not diag["session_ready"]:
            raise AuthRequiredError(
                "DealingMatrix 会话尚未登录（dm_storage_state.json 与 dm-chrome-profile 均未就绪），请先运行 `rhub ingest login dm`。",
                error_code="dm_login_required",
                retryable=False,
                url=DM_LOGIN_URL,
            )

        requested = params.get("targets") or self.cfg.get("targets") or list(DM_TARGETS)
        report_date = str(params.get("report_date") or date.today().isoformat())
        yielded = 0
        for target in requested:
            if target not in DM_TARGETS:
                continue
            yield CandidateRef(
                external_id=f"dm_{target}_{report_date}",
                dedup_key=f"{self.source_id}:{target}:{report_date}",
                title=f"DealingMatrix {target} ({report_date})",
                canonical_url=f"{DM_LOGIN_URL}#target={target}&date={report_date}",
                original_url=DM_LOGIN_URL,
                publish_datetime=report_date,
                publish_date=report_date,
                publish_precision="day",
                author_or_org="DealingMatrix",
                extra={"target": target, "report_date": report_date},
            )
            yielded += 1
            if limit and yielded >= limit:
                return

    def _capture_target_via_browser(self, target: str, report_date: str) -> dict[str, Any]:
        """Verify live SSO session via Playwright (persistent profile or dm_storage_state.json) and capture snapshot."""
        from playwright.sync_api import sync_playwright

        chrome = find_chrome_executable()
        profile = dm_profile_dir(self.hub_cfg.state_dir)
        profile_ready = profile.is_dir() and any(profile.iterdir())
        state_path = dm_storage_state_path(self.hub_cfg.state_dir)
        sstate = inspect_storage_state(state_path)
        captured_responses: list[dict[str, Any]] = []

        with sync_playwright() as p:
            browser = None
            if not profile_ready and sstate["exists"] and (sstate["cookie_count"] > 0 or sstate["origin_count"] > 0):
                launch_kwargs: dict[str, Any] = {"headless": bool(self.cfg.get("headless", True))}
                if chrome:
                    launch_kwargs["executable_path"] = str(chrome)
                else:
                    launch_kwargs["channel"] = "chrome"
                browser = p.chromium.launch(**launch_kwargs)
                ctx = browser.new_context(
                    storage_state=str(state_path),
                    viewport={"width": 1440, "height": 900},
                )
            else:
                kwargs: dict[str, Any] = {
                    "user_data_dir": str(profile),
                    "headless": False,
                    "viewport": {"width": 1440, "height": 900},
                }
                if chrome:
                    kwargs["executable_path"] = str(chrome)
                else:
                    kwargs["channel"] = "chrome"
                ctx = p.chromium.launch_persistent_context(**kwargs)
            try:
                page = ctx.pages[0] if ctx.pages else ctx.new_page()

                def _on_response(resp: Any) -> None:
                    ctype = resp.headers.get("content-type", "")
                    if "application/json" in ctype and resp.status == 200:
                        try:
                            captured_responses.append({"url": resp.url, "body": resp.json()})
                        except Exception:
                            pass

                page.on("response", _on_response)
                page.goto(DM_LOGIN_URL, wait_until="domcontentloaded", timeout=60000)
                page.wait_for_timeout(3000)
                if page.locator("#new-dashboard-frame").count() == 0:
                    raise AuthRequiredError(
                        "DM 单点登录态已失效或被异地账号踢下线，请重新执行 `rhub ingest login dm`。",
                        error_code="dm_session_kicked",
                        retryable=False,
                        url=DM_LOGIN_URL,
                    )
                return {
                    "target": target,
                    "report_date": report_date,
                    "dashboard_url": page.url,
                    "captured_api_count": len(captured_responses),
                    "captured_apis": captured_responses[:20],
                }
            finally:
                ctx.close()
                if browser is not None:
                    browser.close()

    def fetch_one(self, candidate: CandidateRef) -> RawEnvelope:
        target = str(candidate.extra["target"])
        report_date = str(candidate.extra["report_date"])
        payload_data = self._capture_target_via_browser(target, report_date)
        return RawEnvelope(
            source_type=self.source_type,
            source_id=self.source_id,
            source_name=self.source_name,
            title=candidate.title,
            payload=json.dumps(payload_data, ensure_ascii=False, indent=2).encode("utf-8"),
            mime_type="application/json",
            file_ext="json",
            external_id=candidate.external_id,
            dedup_key=candidate.dedup_key,
            canonical_url=candidate.canonical_url,
            original_url=candidate.original_url,
            author_or_org="DealingMatrix",
            publish_datetime=report_date,
            publish_date=report_date,
            publish_precision="day",
            available_datetime=report_date or now_iso(),
            crawl_datetime=now_iso(),
            dataset_name=f"dm_{target}",
            write_mode="snapshot_replace",
            search_text=f"{candidate.title} apis={payload_data.get('captured_api_count', 0)}",
            tags=["market_data", "dm", target],
            source_meta={"dm_target": target, "report_date": report_date},
            connector_id=self.connector_id,
            auth_mode=self.auth_mode,
            fetch_route="playwright_chrome_sso",
        )
