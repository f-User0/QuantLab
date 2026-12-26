"""Credential, cookie, storage_state, macOS Chrome discovery, and environment doctor utilities."""

from __future__ import annotations

import json
import os
import shutil
from pathlib import Path
from typing import Any

from research_hub.common.config import HubConfig

MACOS_CHROME_CANDIDATES = (
    Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"),
    Path("/Applications/Chromium.app/Contents/MacOS/Chromium"),
    Path.home() / "Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
)


def find_chrome_executable() -> Path | None:
    """Locate Chrome/Chromium binary on macOS (or via DM_CHROME_PATH / PATH)."""
    override = os.environ.get("DM_CHROME_PATH", "").strip()
    if override:
        p = Path(override).expanduser()
        if p.is_file():
            return p
    for candidate in MACOS_CHROME_CANDIDATES:
        if candidate.is_file():
            return candidate
    for name in ("google-chrome", "chromium", "chrome"):
        found = shutil.which(name)
        if found:
            return Path(found)
    return None


def find_cli_binary(name: str) -> str | None:
    """Locate external CLI binary in PATH or standard Homebrew paths."""
    found = shutil.which(name)
    if found:
        return found
    for prefix in ("/opt/homebrew/bin", "/usr/local/bin"):
        candidate = Path(prefix) / name
        if candidate.is_file():
            return str(candidate)
    return None


def parse_netscape_cookies(text: str) -> dict[str, str]:
    """Parse Netscape cookies.txt format into {name: value}."""
    cookies: dict[str, str] = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split("\t")
        if len(parts) >= 7:
            cookies[parts[5].strip()] = parts[6].strip()
    return cookies


def write_netscape_cookie_file(cookies: dict[str, str], domain: str, dest: Path) -> Path:
    """Serialize {name: value} cookie dict into a Netscape cookies.txt file for yt-dlp."""
    lines = ["# Netscape HTTP Cookie File"]
    for name, val in cookies.items():
        if name:
            lines.append(f"{domain}\tTRUE\t/\tTRUE\t0\t{name}\t{val}")
    dest.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return dest


def load_cookie_dict(
    *,
    cookie_file: Path | str | None = None,
    env_var: str | None = None,
) -> dict[str, str]:
    """Load cookies from env var or file (supports nested {'cookies': {...}}, flat JSON, Netscape txt, or header)."""
    raw = ""
    if env_var:
        raw = os.environ.get(env_var, "").strip()
    if not raw and cookie_file:
        p = Path(cookie_file).expanduser()
        if p.is_file():
            raw = p.read_text(encoding="utf-8", errors="ignore").strip()
    if not raw:
        return {}

    # JSON object (supports both flat {k: v} and login-hub {"cookies": {k: v}, "saved_at": ...})
    if raw.startswith("{"):
        try:
            data = json.loads(raw)
            if isinstance(data, dict):
                inner = data.get("cookies")
                if isinstance(inner, dict):
                    return {str(k): str(v) for k, v in inner.items()}
                if isinstance(inner, list):
                    return {
                        str(c["name"]): str(c.get("value", ""))
                        for c in inner
                        if isinstance(c, dict) and c.get("name")
                    }
                return {str(k): str(v) for k, v in data.items() if not isinstance(v, (dict, list))}
        except json.JSONDecodeError:
            pass

    # Netscape file
    if "# Netscape HTTP Cookie File" in raw or "\t" in raw:
        parsed = parse_netscape_cookies(raw)
        if parsed:
            return parsed

    # Header string "k1=v1; k2=v2"
    result: dict[str, str] = {}
    for pair in raw.split(";"):
        pair = pair.strip()
        if "=" in pair:
            k, v = pair.split("=", 1)
            result[k.strip()] = v.strip()
    return result


def cookie_dict_to_header(cookies: dict[str, str]) -> str:
    return "; ".join(f"{k}={v}" for k, v in cookies.items() if k)


def load_cookie_header(
    *,
    cookie_file: Path | str | None = None,
    env_var: str | None = None,
) -> str:
    return cookie_dict_to_header(load_cookie_dict(cookie_file=cookie_file, env_var=env_var))


def weread_session_path(state_dir: Path) -> Path:
    return state_dir / "weread_session.json"


def fxbaogao_storage_state_path(state_dir: Path) -> Path:
    return state_dir / "fxbaogao_storage_state.json"


def dm_storage_state_path(state_dir: Path) -> Path:
    return state_dir / "dm_storage_state.json"


def bilibili_cookies_path(state_dir: Path) -> Path:
    return state_dir / "bilibili_cookies.json"


def dm_profile_dir(state_dir: Path) -> Path:
    override = os.environ.get("DM_BROWSER_PROFILE_DIR", "").strip()
    if override:
        return Path(override).expanduser().resolve()
    return state_dir / "dm-chrome-profile"


def inspect_storage_state(
    path: Path,
    *,
    auth_cookie_hints: tuple[str, ...] = ("token", "auth", "user", "session", "uid", "vip", "sso", "jsession"),
    storage_key_hints: tuple[str, ...] = ("token", "user", "auth", "vip"),
) -> dict[str, Any]:
    """Inspect a Playwright storage_state JSON file for cookie count and login indicator."""
    if not path.is_file():
        return {
            "exists": False,
            "path": str(path),
            "cookie_count": 0,
            "origin_count": 0,
            "logged_in_hint": False,
            "saved_at": "",
        }
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {
            "exists": True,
            "path": str(path),
            "cookie_count": 0,
            "origin_count": 0,
            "logged_in_hint": False,
            "saved_at": "",
        }

    cookies = data.get("cookies") if isinstance(data.get("cookies"), list) else []
    origins = data.get("origins") if isinstance(data.get("origins"), list) else []
    cookie_names = [str(c.get("name", "")).lower() for c in cookies if isinstance(c, dict) and c.get("value")]
    ls_names = [
        str(item.get("name", "")).lower()
        for o in origins
        if isinstance(o, dict)
        for item in (o.get("localStorage") or [])
        if isinstance(item, dict) and item.get("value")
    ]
    logged_in = bool(
        any(h in n for n in cookie_names for h in auth_cookie_hints)
        or any(h in n for n in ls_names for h in storage_key_hints)
    )
    return {
        "exists": True,
        "path": str(path),
        "cookie_count": len(cookies),
        "origin_count": len(origins),
        "logged_in_hint": logged_in,
        "saved_at": str(data.get("saved_at") or ""),
    }


def save_json_secret(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass


def doctor_environment(cfg: HubConfig) -> dict[str, Any]:
    """Check local macOS binaries, optional packages, and interactive session readiness."""
    chrome = find_chrome_executable()
    ytdlp_bin = find_cli_binary("yt-dlp")
    ffmpeg_bin = find_cli_binary("ffmpeg")

    def _pkg_ok(mod: str) -> bool:
        try:
            __import__(mod)
            return True
        except ImportError:
            return False

    weread_file = weread_session_path(cfg.state_dir)
    weread_cookies = load_cookie_dict(cookie_file=weread_file, env_var="WEREAD_COOKIE")

    bili_cookie_env = os.environ.get("BILIBILI_COOKIE_FILE", "").strip() or None
    bili_state_file = bilibili_cookies_path(cfg.state_dir)
    bili_effective_file = bili_cookie_env or (bili_state_file if bili_state_file.is_file() else None)
    bili_cookies = load_cookie_dict(cookie_file=bili_effective_file, env_var="BILIBILI_COOKIE")

    yt_cookie_file = os.environ.get("YTC_COOKIE_FILE", "").strip() or None
    dm_prof = dm_profile_dir(cfg.state_dir)
    dm_state = inspect_storage_state(dm_storage_state_path(cfg.state_dir))

    return {
        "chrome_executable": str(chrome) if chrome else None,
        "playwright_installed": _pkg_ok("playwright"),
        "yt_dlp_python_installed": _pkg_ok("yt_dlp"),
        "yt_dlp_cli": ytdlp_bin,
        "ffmpeg_cli": ffmpeg_bin,
        "mcp_installed": _pkg_ok("mcp"),
        "feedparser_installed": _pkg_ok("feedparser"),
        "sessions": {
            "wechat_weread": {
                "configured": bool(weread_cookies.get("wr_skey")),
                "cookie_count": len(weread_cookies),
                "path": str(weread_file),
            },
            "dm_chrome_profile": {
                "exists": dm_prof.is_dir() and any(dm_prof.iterdir()) if dm_prof.is_dir() else False,
                "path": str(dm_prof),
            },
            "dm_storage_state": dm_state,
            "bilibili_cookie": {
                "configured": bool(bili_cookies.get("SESSDATA") or bili_cookies),
                "has_sessdata": bool(bili_cookies.get("SESSDATA")),
                "cookie_count": len(bili_cookies),
                "path": str(bili_effective_file or bili_state_file),
                "env": "BILIBILI_COOKIE_FILE / BILIBILI_COOKIE",
            },
            "youtube_cookie": {
                "configured": bool(yt_cookie_file and Path(yt_cookie_file).is_file()),
                "env": "YTC_COOKIE_FILE",
            },
        },
        "proxy": {
            "http_proxy": os.environ.get("http_proxy") or os.environ.get("HTTP_PROXY") or "",
            "https_proxy": os.environ.get("https_proxy") or os.environ.get("HTTPS_PROXY") or "",
        },
    }
