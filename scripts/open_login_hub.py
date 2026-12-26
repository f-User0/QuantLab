#!/usr/bin/env python3
"""Open one clean macOS Chrome window with tabs for all interactive Research Hub platforms.

Automatically persists cookies & Playwright storage_state every few seconds while the user
signs in manually (strictly compliant — never bypasses any login wall or CAPTCHA):
  - Tab 1: 发现报告 (fxbaogao.com)       -> data/state/fxbaogao_storage_state.json
  - Tab 2: 微信读书 (weread.qq.com)      -> data/state/weread_session.json
  - Tab 3: DealingMatrix (innodealing)   -> data/state/dm_storage_state.json
  - Tab 4: Bilibili (bilibili.com, opt)  -> data/state/bilibili_cookies.json
Also preserves the persistent Chrome profile at data/state/hub_login_chrome_profile.
"""

from __future__ import annotations

import json
import os
import signal
import sys
import time
from pathlib import Path
from typing import Any

from playwright.sync_api import sync_playwright

from research_hub.collectors.core.auth import find_chrome_executable, save_json_secret
from research_hub.common.config import load_config
from research_hub.common.utils import now_iso

TABS: list[tuple[str, str, str]] = [
    ("fxbaogao", "发现报告 VIP", "https://www.fxbaogao.com/"),
    ("wechat", "微信读书 (公众号)", "https://weread.qq.com/"),
    ("dm", "DealingMatrix", "https://web.innodealing.com/dashboard/"),
    ("bilibili", "B站 (可选)", "https://www.bilibili.com/"),
]


def _filter_state(full_state: dict[str, Any], domain_keywords: tuple[str, ...]) -> dict[str, Any]:
    cookies = [
        c
        for c in full_state.get("cookies", [])
        if any(k in str(c.get("domain", "")).lower() for k in domain_keywords)
    ]
    origins = [
        o
        for o in full_state.get("origins", [])
        if any(k in str(o.get("origin", "")).lower() for k in domain_keywords)
    ]
    return {"cookies": cookies, "origins": origins, "saved_at": now_iso()}


def _persist_all(ctx: Any, state_dir: Path) -> dict[str, Any]:
    full_state = ctx.storage_state()
    cookies = full_state.get("cookies", [])

    # 1. Fxbaogao storage_state
    fx_state = _filter_state(full_state, ("fxbaogao",))
    fx_names = {c.get("name", "").lower() for c in fx_state["cookies"]}
    fx_logged_in = bool(
        fx_state["cookies"]
        and (
            any(k in n for n in fx_names for k in ("token", "auth", "user", "session", "uid", "vip"))
            or any(
                "token" in str(item.get("name", "")).lower() or "user" in str(item.get("name", "")).lower()
                for o in fx_state["origins"]
                for item in o.get("localStorage", [])
            )
        )
    )
    if fx_state["cookies"] or fx_state["origins"]:
        save_json_secret(state_dir / "fxbaogao_storage_state.json", fx_state)

    # 2. WeRead / WeChat session JSON (compatible with WechatWereadConnector)
    wr_cookies = {
        c["name"]: c["value"]
        for c in cookies
        if "weread.qq.com" in str(c.get("domain", "")).lower()
    }
    wr_logged_in = bool(wr_cookies.get("wr_skey") and wr_cookies.get("wr_vid"))
    if wr_cookies:
        save_json_secret(
            state_dir / "weread_session.json",
            {
                "cookies": wr_cookies,
                "saved_at": now_iso(),
                "logged_in": wr_logged_in,
            },
        )

    # 3. DealingMatrix storage_state
    dm_state = _filter_state(full_state, ("innodealing",))
    dm_names = {c.get("name", "").lower() for c in dm_state["cookies"]}
    dm_logged_in = bool(
        dm_state["cookies"]
        and any(k in n for n in dm_names for k in ("token", "session", "jsession", "auth", "uid", "sso"))
    )
    if dm_state["cookies"] or dm_state["origins"]:
        save_json_secret(state_dir / "dm_storage_state.json", dm_state)

    # 4. Bilibili cookies (optional)
    bili_cookies = {
        c["name"]: c["value"]
        for c in cookies
        if "bilibili.com" in str(c.get("domain", "")).lower()
    }
    bili_logged_in = bool(bili_cookies.get("SESSDATA"))
    if bili_logged_in:
        save_json_secret(
            state_dir / "bilibili_cookies.json",
            {"cookies": bili_cookies, "saved_at": now_iso()},
        )

    status = {
        "updated_at": now_iso(),
        "profile_dir": str(state_dir / "hub_login_chrome_profile"),
        "platforms": {
            "fxbaogao": {
                "cookie_count": len(fx_state["cookies"]),
                "origin_count": len(fx_state["origins"]),
                "logged_in_hint": fx_logged_in,
                "state_file": "state/fxbaogao_storage_state.json",
            },
            "wechat": {
                "cookie_count": len(wr_cookies),
                "logged_in_hint": wr_logged_in,
                "state_file": "state/weread_session.json",
            },
            "dm": {
                "cookie_count": len(dm_state["cookies"]),
                "origin_count": len(dm_state["origins"]),
                "logged_in_hint": dm_logged_in,
                "state_file": "state/dm_storage_state.json",
            },
            "bilibili": {
                "cookie_count": len(bili_cookies),
                "logged_in_hint": bili_logged_in,
                "state_file": "state/bilibili_cookies.json",
            },
        },
    }
    save_json_secret(state_dir / "login_hub_status.json", status)
    return status


def main() -> None:
    cfg = load_config()
    cfg.ensure_dirs()
    state_dir = cfg.state_dir
    profile_dir = state_dir / "hub_login_chrome_profile"
    profile_dir.mkdir(parents=True, exist_ok=True)

    chrome = find_chrome_executable()
    stop_flag = False

    def _handle_sig(signum: int, frame: Any) -> None:
        nonlocal stop_flag
        stop_flag = True

    signal.signal(signal.SIGINT, _handle_sig)
    signal.signal(signal.SIGTERM, _handle_sig)

    print(f"[login-hub] Launching persistent Chrome profile: {profile_dir}", flush=True)
    with sync_playwright() as p:
        kwargs: dict[str, Any] = {
            "user_data_dir": str(profile_dir),
            "headless": False,
            "viewport": {"width": 1380, "height": 880},
            "args": ["--no-first-run", "--no-default-browser-check"],
        }
        if chrome:
            kwargs["executable_path"] = str(chrome)
        else:
            kwargs["channel"] = "chrome"

        ctx = p.chromium.launch_persistent_context(**kwargs)
        try:
            pages = list(ctx.pages)
            first_page = pages[0] if pages else ctx.new_page()
            for idx, (key, label, url) in enumerate(TABS):
                pg = first_page if idx == 0 else ctx.new_page()
                try:
                    pg.goto(url, wait_until="domcontentloaded", timeout=30000)
                except Exception as exc:
                    print(f"[login-hub] Tab {label} initial load note: {exc}", flush=True)
            try:
                first_page.bring_to_front()
            except Exception:
                pass

            print("[login-hub] All 4 login tabs opened. Auto-persisting sessions every 3s...", flush=True)
            while not stop_flag:
                if not ctx.pages:
                    print("[login-hub] Browser closed by user. Finalizing persistence.", flush=True)
                    break
                try:
                    _persist_all(ctx, state_dir)
                except Exception:
                    break
                time.sleep(3)
        finally:
            try:
                _persist_all(ctx, state_dir)
            except Exception:
                pass
            try:
                ctx.close()
            except Exception:
                pass
    print("[login-hub] Session persistence finished.", flush=True)


if __name__ == "__main__":
    main()
