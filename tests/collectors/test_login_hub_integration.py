"""Unit tests for Iteration v3 unified login-hub persistence (storage_state + cookie fallback + status-matrix)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from research_hub.collectors.connectors.dm import DmMarketConnector, doctor_dm
from research_hub.collectors.connectors.fxbaogao import (
    FxbaogaoBrowserConnector,
    doctor_fxbaogao,
)
from research_hub.collectors.connectors.media import BilibiliMediaConnector
from research_hub.collectors.core.auth import (
    inspect_storage_state,
    load_cookie_dict,
    parse_netscape_cookies,
)
from research_hub.collectors.core.status_matrix import build_status_matrix
from research_hub.common.config import HubConfig


def _write_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def test_load_cookie_dict_unwraps_login_hub_nested_cookies(tmp_path: Path):
    weread_file = tmp_path / "weread_session.json"
    _write_json(
        weread_file,
        {
            "cookies": {"wr_skey": "secret_skey", "wr_vid": "123456"},
            "saved_at": "2026-12-25T16:45:00+08:00",
            "logged_in": True,
        },
    )
    loaded = load_cookie_dict(cookie_file=weread_file)
    assert loaded == {"wr_skey": "secret_skey", "wr_vid": "123456"}


def test_fxbaogao_storage_state_doctor_and_context_selection(tmp_path: Path, monkeypatch):
    cfg = HubConfig(project_root=tmp_path, data_root=tmp_path / "data")
    state_file = cfg.state_dir / "fxbaogao_storage_state.json"
    _write_json(
        state_file,
        {
            "cookies": [
                {"name": "fx_token", "value": "vip_tok_123", "domain": ".fxbaogao.com"},
                {"name": "uid", "value": "u888", "domain": ".fxbaogao.com"},
            ],
            "origins": [],
            "saved_at": "2026-12-25T16:46:00+08:00",
        },
    )

    diag = doctor_fxbaogao(cfg.state_dir, cdp_url="http://127.0.0.1:19999", downloads_dir=tmp_path)
    assert diag["storage_state_exists"] is True
    assert diag["storage_state_cookie_count"] == 2
    assert diag["storage_state_logged_in"] is True

    conn = FxbaogaoBrowserConnector(
        source_id="fxbaogao",
        source_cfg={"name": "发现报告", "cdp_url": "http://127.0.0.1:19999"},
        hub_cfg=cfg,
    )
    hs = conn.health_check()
    assert hs.ok is True
    assert "StorageState=READY(2)" in hs.message

    # Verify _open_browser_context picks storage_state mode (lock-free) over uninit profile
    captured: dict[str, Any] = {}

    class _FakeBrowser:
        def new_context(self, **kwargs):
            captured["new_context_kwargs"] = kwargs
            return object()

    class _FakeChromium:
        def launch(self, **kwargs):
            captured["launch_kwargs"] = kwargs
            return _FakeBrowser()

    class _FakePW:
        chromium = _FakeChromium()

    browser, ctx, owns_ctx, route = conn._open_browser_context(_FakePW(), cdp_url="http://127.0.0.1:19999")
    assert browser is not None
    assert owns_ctx is True
    assert route == "fxbaogao_storage_state"
    assert captured["launch_kwargs"]["headless"] is True
    assert "--no-proxy-server" in captured["launch_kwargs"]["args"]
    assert captured["new_context_kwargs"]["storage_state"] == str(state_file)


def test_dm_storage_state_readiness_and_discover(tmp_path: Path):
    cfg = HubConfig(project_root=tmp_path, data_root=tmp_path / "data")
    dm_state = cfg.state_dir / "dm_storage_state.json"
    _write_json(
        dm_state,
        {
            "cookies": [
                {"name": "JSESSIONID", "value": "dm_sess_xyz", "domain": ".innodealing.com"},
            ],
            "origins": [],
            "saved_at": "2026-12-25T16:46:00+08:00",
        },
    )

    diag = doctor_dm(cfg.state_dir)
    assert diag["storage_state_exists"] is True
    assert diag["storage_state_cookie_count"] == 1
    assert diag["storage_state_logged_in"] is True
    assert diag["session_ready"] is True

    conn = DmMarketConnector(source_id="dm_market", source_cfg={"name": "DM", "targets": ["matrix"]}, hub_cfg=cfg)
    cands = list(conn.discover(limit=1))
    assert len(cands) == 1
    assert cands[0].extra["target"] == "matrix"


def test_bilibili_falls_back_to_state_cookies_json_and_netscape(tmp_path: Path, monkeypatch):
    monkeypatch.delenv("BILIBILI_COOKIE_FILE", raising=False)
    monkeypatch.delenv("BILIBILI_COOKIE", raising=False)

    cfg = HubConfig(project_root=tmp_path, data_root=tmp_path / "data")
    bili_file = cfg.state_dir / "bilibili_cookies.json"
    _write_json(
        bili_file,
        {
            "cookies": {"SESSDATA": "bili_sess_999", "bili_jct": "jct_111", "DedeUserID": "42"},
            "saved_at": "2026-12-25T16:46:00+08:00",
        },
    )

    conn = BilibiliMediaConnector(source_id="bilibili_media", source_cfg={"name": "B站"}, hub_cfg=cfg)
    assert conn._cookie_source_path() == bili_file
    assert "SESSDATA=bili_sess_999" in conn._cookie_header()

    ns_file = conn._netscape_cookie_file_for_ytdlp(tmp_path)
    assert ns_file is not None
    parsed = parse_netscape_cookies(Path(ns_file).read_text(encoding="utf-8"))
    assert parsed["SESSDATA"] == "bili_sess_999"
    assert parsed["DedeUserID"] == "42"


def test_status_matrix_reflects_persisted_login_hub_sessions(tmp_path: Path, monkeypatch):
    monkeypatch.delenv("BILIBILI_COOKIE_FILE", raising=False)
    monkeypatch.delenv("BILIBILI_COOKIE", raising=False)
    monkeypatch.delenv("WEREAD_COOKIE", raising=False)

    cfg = HubConfig(project_root=tmp_path, data_root=tmp_path / "data")
    _write_json(
        cfg.state_dir / "fxbaogao_storage_state.json",
        {"cookies": [{"name": "vip_token", "value": "abc", "domain": ".fxbaogao.com"}], "origins": []},
    )
    _write_json(
        cfg.state_dir / "weread_session.json",
        {"cookies": {"wr_skey": "sk", "wr_vid": "vid"}, "logged_in": True},
    )
    _write_json(
        cfg.state_dir / "dm_storage_state.json",
        {"cookies": [{"name": "sso_token", "value": "dm1", "domain": ".innodealing.com"}], "origins": []},
    )
    _write_json(
        cfg.state_dir / "bilibili_cookies.json",
        {"cookies": {"SESSDATA": "ss1"}},
    )

    real_sources_yaml = Path(__file__).resolve().parents[2] / "configs" / "sources.yaml"
    matrix = build_status_matrix(cfg, sources_yaml=real_sources_yaml)
    by_id = {e["source_id"]: e for e in matrix["entries"]}

    assert by_id["fxbaogao"]["bucket"] == "ready_not_started"
    assert "fxbaogao_storage_state.json" in by_id["fxbaogao"]["note"]
    assert by_id["wechat_weread"]["bucket"] == "ready_not_started"
    assert "weread_session.json" in by_id["wechat_weread"]["note"]
    assert by_id["dm_market"]["bucket"] == "ready_not_started"
    assert "dm_storage_state.json" in by_id["dm_market"]["note"]
    # bilibili_media ready if ffmpeg is on machine; either way cookie count is detected
    assert "未配" not in by_id["bilibili_media"]["note"]

    # Also validate inspect_storage_state on localStorage-only auth
    ls_file = tmp_path / "ls_only.json"
    _write_json(
        ls_file,
        {"cookies": [], "origins": [{"origin": "https://www.fxbaogao.com", "localStorage": [{"name": "user_token", "value": "xyz"}]}]},
    )
    assert inspect_storage_state(ls_file)["logged_in_hint"] is True
