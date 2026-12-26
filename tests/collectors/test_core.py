"""Unit tests for Pillar 1 core: HttpClient, BaseConnector, InMemoryRawStore, and ConnectorRegistry."""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any, Iterator

import pytest
import requests

from research_hub.collectors.core.auth import (
    cookie_dict_to_header,
    load_cookie_dict,
    parse_netscape_cookies,
)
from research_hub.collectors.core.base import (
    BaseConnector,
    CandidateRef,
    InMemoryRawStore,
)
from research_hub.collectors.core.http import (
    AuthRequiredError,
    BlockedOrWafError,
    EndpointNotFoundError,
    HttpClient,
    TransientHttpError,
    classify_http_status,
)
from research_hub.collectors.core.registry import load_registry
from research_hub.common.config import HubConfig, load_config
from research_hub.common.contracts import RawEnvelope


class _FakeResponse:
    def __init__(self, status_code: int, text: str = "", content: bytes | None = None, headers: dict | None = None):
        self.status_code = status_code
        self.text = text
        self.content = content if content is not None else text.encode("utf-8")
        self.headers = headers or {"Content-Type": "text/plain; charset=utf-8"}
        self.encoding = "utf-8"
        self.apparent_encoding = "utf-8"

    def json(self) -> Any:
        import json

        return json.loads(self.text)


def test_http_status_classification_tiered():
    assert classify_http_status(200, "https://x") is None
    assert isinstance(classify_http_status(401, "https://x"), AuthRequiredError)
    assert isinstance(classify_http_status(403, "https://x"), BlockedOrWafError)
    assert isinstance(classify_http_status(404, "https://x"), EndpointNotFoundError)
    assert isinstance(classify_http_status(405, "https://x"), EndpointNotFoundError)
    err429 = classify_http_status(429, "https://x")
    assert isinstance(err429, TransientHttpError) and err429.retryable is True
    err503 = classify_http_status(503, "https://x")
    assert isinstance(err503, TransientHttpError) and err503.retryable is True


def test_http_client_fail_fast_on_403_no_retry(monkeypatch):
    calls = 0

    def fake_request(**kwargs):
        nonlocal calls
        calls += 1
        return _FakeResponse(403, "Access Denied")

    client = HttpClient(rate_limit_sec=0.0, jitter_sec=0.0, max_retries=4, respect_robots=False)
    monkeypatch.setattr(client.session, "request", fake_request)

    with pytest.raises(BlockedOrWafError):
        client.get("https://example.com/blocked")
    assert calls == 1  # MUST fail fast without retrying 403


def test_http_client_retries_on_503_then_succeeds(monkeypatch):
    calls = 0

    def fake_request(**kwargs):
        nonlocal calls
        calls += 1
        if calls < 3:
            return _FakeResponse(503, "busy")
        return _FakeResponse(200, '{"ok": true}', headers={"Content-Type": "application/json"})

    client = HttpClient(rate_limit_sec=0.0, jitter_sec=0.0, max_retries=3, backoff_base_sec=0.01, respect_robots=False)
    monkeypatch.setattr(client.session, "request", fake_request)

    data = client.get_json("https://example.com/flaky")
    assert data == {"ok": True}
    assert calls == 3


def test_http_client_proxy_modes():
    c_direct = HttpClient(proxy_mode="direct")
    assert c_direct.session.trust_env is False
    assert c_direct.fetch_route() == "http_direct"

    c_inherit = HttpClient(proxy_mode="inherit")
    assert c_inherit.session.trust_env is True
    assert c_inherit.fetch_route() == "http_inherit"

    c_custom = HttpClient(proxy_mode="custom", proxy_url="http://127.0.0.1:9999")
    assert c_custom.session.trust_env is False
    assert c_custom.session.proxies["https"] == "http://127.0.0.1:9999"


class _DummyConnector(BaseConnector):
    connector_id = "dummy"
    source_type = "news"

    def __init__(self, items: list[CandidateRef], fail_ids: set[str] | None = None, **kwargs):
        super().__init__(**kwargs)
        self._items = items
        self._fail_ids = fail_ids or set()

    def discover(self, *, since: date | None = None, until: date | None = None, limit: int | None = None, **params: Any) -> Iterator[CandidateRef]:
        for it in self._items:
            yield it

    def fetch_one(self, candidate: CandidateRef) -> RawEnvelope:
        if candidate.external_id in self._fail_ids:
            raise RuntimeError(f"boom on {candidate.external_id}")
        return RawEnvelope(
            source_type="news",
            source_id=self.source_id,
            source_name=self.source_name,
            title=candidate.title,
            payload=f"body-{candidate.external_id}".encode("utf-8"),
            mime_type="text/plain",
            file_ext="txt",
            external_id=candidate.external_id,
            canonical_url=candidate.canonical_url,
            publish_datetime=candidate.publish_datetime,
            publish_precision="second",
        )


def test_base_connector_stop_on_seen_and_structured_issues(tmp_path: Path):
    cfg = HubConfig(project_root=tmp_path, data_root=tmp_path / "data")
    items = [
        CandidateRef(external_id="3", title="t3", canonical_url="https://x/3", publish_datetime="2026-12-25T10:00:00+08:00"),
        CandidateRef(external_id="2", title="t2", canonical_url="https://x/2", publish_datetime="2026-12-25T09:00:00+08:00"),
        CandidateRef(external_id="1", title="t1", canonical_url="https://x/1", publish_datetime="2026-12-25T08:00:00+08:00"),
    ]
    store = InMemoryRawStore()
    conn = _DummyConnector(items, fail_ids={"2"}, source_id="demo_news", source_cfg={"name": "Demo"}, hub_cfg=cfg)
    s1 = conn.run(store, mode="incremental")
    assert s1.status == "partial"
    assert s1.created == 2
    assert s1.errors == 1
    assert len(s1.issues) == 1
    assert s1.issues[0].external_id == "2"
    assert "boom on 2" in s1.issues[0].message

    # Re-run with stop_on_seen: immediately hits id="3" and breaks without scanning rest
    conn2 = _DummyConnector(items, source_id="demo_news", source_cfg={"name": "Demo"}, hub_cfg=cfg)
    s2 = conn2.run(store, mode="incremental")
    assert s2.status == "success"
    assert s2.discovered == 1
    assert s2.deduplicated == 1
    assert s2.created == 0


def test_registry_loads_all_sources_and_blocked_transparency():
    cfg = load_config()
    reg = load_registry(hub_cfg=cfg)
    all_sources = reg.list_sources(enabled_only=False)
    enabled = [s for s in all_sources if s["enabled"]]
    disabled = [s for s in all_sources if not s["enabled"]]

    # Expect >= 37 enabled sources across Tier 1 + Tier 2 (including fxbaogao & em_quant_tech_reports)
    # and 5 transparently disabled sources
    assert len(enabled) >= 37
    enabled_ids = {s["source_id"] for s in enabled}
    assert {"fxbaogao", "em_quant_tech_reports"}.issubset(enabled_ids)
    disabled_ids = {s["source_id"] for s in disabled}
    assert {"hibor", "datayes", "imf_rss", "nbs_numeric_api", "cfets_yield_json"}.issubset(disabled_ids)

    valid_types = {"report", "policy", "wechat", "news", "media", "market_data"}
    for s in enabled:
        conn = reg.build(s["source_id"])
        assert conn.source_type in valid_types

    for s in disabled:
        assert s["blocked_reason"]
        assert s["alternative"]
        with pytest.raises(ValueError, match="disabled"):
            reg.build(s["source_id"])


def test_cookie_parsers(tmp_path: Path):
    netscape = "# Netscape HTTP Cookie File\n.bilibili.com\tTRUE\t/\tTRUE\t0\tSESSDATA\tabc123\n.bilibili.com\tTRUE\t/\tFALSE\t0\tbili_jct\txyz\n"
    parsed = parse_netscape_cookies(netscape)
    assert parsed == {"SESSDATA": "abc123", "bili_jct": "xyz"}
    f = tmp_path / "cookies.txt"
    f.write_text(netscape, encoding="utf-8")
    loaded = load_cookie_dict(cookie_file=f)
    assert "SESSDATA=abc123" in cookie_dict_to_header(loaded)
