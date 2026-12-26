"""BaseConnector abstraction, structured run models, and InMemoryRawStore for dry-runs/tests."""

from __future__ import annotations

import logging
import time
from abc import ABC, abstractmethod
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Iterable, Iterator, Literal

from pydantic import BaseModel, Field

from research_hub.common.config import HubConfig
from research_hub.common.contracts import (
    AttachmentRecord,
    BatchIngestReport,
    EtlStatus,
    IngestResult,
    PublishPrecision,
    RawEnvelope,
    RawRecord,
    RawStorePort,
    SourceType,
)
from research_hub.common.utils import canonicalize_url, new_ulid, now_iso, sha256_bytes, sha256_file
from research_hub.collectors.core.http import (
    DEFAULT_BOT_UA,
    DEFAULT_BROWSER_UA,
    HttpClient,
    HttpClientError,
    ProxyMode,
)

AuthMode = Literal["none", "cookie", "browser_sso", "api_key", "local_fs"]
IncrementalMode = Literal["stop_on_seen", "full_scan", "snapshot_replace"]

log = logging.getLogger("research_hub.collectors.base")


class CandidateRef(BaseModel):
    """Lightweight discovered item prior to full raw payload fetch."""

    external_id: str
    title: str = ""
    canonical_url: str = ""
    original_url: str = ""
    dedup_key: str = ""
    publish_datetime: str = ""
    publish_date: str = ""
    publish_precision: PublishPrecision = "unknown"
    event_date: str = ""
    author_or_org: str = ""
    extra: dict[str, Any] = Field(default_factory=dict)


class HealthStatus(BaseModel):
    """Non-destructive probe result for a connector/source."""

    source_id: str
    connector_id: str
    ok: bool
    auth_mode: AuthMode = "none"
    sample_title: str = ""
    sample_date: str = ""
    sample_url: str = ""
    latency_ms: int = 0
    message: str = ""
    error_code: str = ""


class FetchIssue(BaseModel):
    """Structured acquisition error record — never swallow exceptions silently."""

    source_id: str
    url: str = ""
    external_id: str = ""
    error_code: str = "fetch_error"
    message: str = ""
    retryable: bool = False


class RunSummary(BaseModel):
    """Structured execution report for one connector run."""

    run_id: str
    source_id: str
    connector_id: str
    status: Literal["success", "partial", "failed"] = "success"
    discovered: int = 0
    filtered_out: int = 0
    created: int = 0
    deduplicated: int = 0
    updated_version: int = 0
    quarantined: int = 0
    errors: int = 0
    elapsed_sec: float = 0.0
    issues: list[FetchIssue] = Field(default_factory=list)


def _parse_iso_date(value: str | date | datetime | None) -> date | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    s = str(value).strip()
    if not s:
        return None
    try:
        return date.fromisoformat(s[:10])
    except ValueError:
        return None


class BaseConnector(ABC):
    """Unified Pillar 1 connector interface aligned with shared contracts.py."""

    connector_id: str = "base"
    source_type: SourceType = "report"
    auth_mode: AuthMode = "none"
    incremental_mode: IncrementalMode = "stop_on_seen"

    def __init__(
        self,
        *,
        source_id: str,
        source_cfg: dict[str, Any],
        hub_cfg: HubConfig,
        http: HttpClient | None = None,
    ) -> None:
        self.source_id = source_id
        self.cfg = source_cfg
        self.hub_cfg = hub_cfg
        self.source_name = str(source_cfg.get("name") or source_id)
        if "auth_mode" in source_cfg:
            self.auth_mode = source_cfg["auth_mode"]
        if "incremental_mode" in source_cfg:
            self.incremental_mode = source_cfg["incremental_mode"]
        self.http = http or self._build_default_http(source_cfg)

    @staticmethod
    def _build_default_http(scfg: dict[str, Any]) -> HttpClient:
        use_bot = bool(scfg.get("use_bot_ua", False))
        ua = str(
            scfg.get("bot_user_agent", DEFAULT_BOT_UA)
            if use_bot
            else scfg.get("user_agent", DEFAULT_BROWSER_UA)
        )
        proxy_mode: ProxyMode = scfg.get("proxy_mode", "inherit")
        return HttpClient(
            user_agent=ua,
            proxy_mode=proxy_mode,
            proxy_url=scfg.get("proxy_url"),
            rate_limit_sec=float(scfg.get("rate_limit_sec", 1.0)),
            jitter_sec=float(scfg.get("jitter_sec", 0.2)),
            max_retries=int(scfg.get("max_retries", 3)),
            backoff_base_sec=float(scfg.get("backoff_base_sec", 1.5)),
            timeout_sec=float(scfg.get("request_timeout_sec", 20.0)),
            respect_robots=bool(scfg.get("respect_robots", True)),
        )

    @abstractmethod
    def discover(
        self,
        *,
        since: date | None = None,
        until: date | None = None,
        limit: int | None = None,
        **params: Any,
    ) -> Iterator[CandidateRef]:
        """Yield discovered items (ideally newest-first)."""

    @abstractmethod
    def fetch_one(self, candidate: CandidateRef) -> RawEnvelope:
        """Fetch raw payload and build a contract-compliant RawEnvelope."""

    def should_keep(self, candidate: CandidateRef) -> bool:
        """Optional pre-fetch filter hook (overridable by config-driven connectors)."""
        return True

    def make_dedup_key(self, candidate: CandidateRef) -> str:
        if candidate.dedup_key:
            return candidate.dedup_key
        key_id = candidate.external_id or canonicalize_url(candidate.canonical_url)
        return f"{self.source_id}:{key_id}"

    def health_check(self) -> HealthStatus:
        """Lightweight read-only probe: discover at most 1 item, never writes to store."""
        t0 = time.monotonic()
        try:
            for item in self.discover(limit=1):
                return HealthStatus(
                    source_id=self.source_id,
                    connector_id=self.connector_id,
                    ok=True,
                    auth_mode=self.auth_mode,
                    sample_title=item.title[:100],
                    sample_date=item.publish_datetime or item.publish_date,
                    sample_url=item.canonical_url,
                    latency_ms=int((time.monotonic() - t0) * 1000),
                    message="ok",
                )
            return HealthStatus(
                source_id=self.source_id,
                connector_id=self.connector_id,
                ok=False,
                auth_mode=self.auth_mode,
                latency_ms=int((time.monotonic() - t0) * 1000),
                message="discover() yielded 0 items",
                error_code="empty_discovery",
            )
        except HttpClientError as exc:
            return HealthStatus(
                source_id=self.source_id,
                connector_id=self.connector_id,
                ok=False,
                auth_mode=self.auth_mode,
                latency_ms=int((time.monotonic() - t0) * 1000),
                message=str(exc)[:240],
                error_code=exc.error_code,
            )
        except Exception as exc:
            return HealthStatus(
                source_id=self.source_id,
                connector_id=self.connector_id,
                ok=False,
                auth_mode=self.auth_mode,
                latency_ms=int((time.monotonic() - t0) * 1000),
                message=f"{type(exc).__name__}: {exc}"[:240],
                error_code="health_check_error",
            )

    def run(
        self,
        store: RawStorePort,
        *,
        mode: Literal["incremental", "backfill", "latest_one"] = "incremental",
        since: str | date | None = None,
        until: str | date | None = None,
        limit: int | None = None,
        **params: Any,
    ) -> RunSummary:
        """Template method: watermark -> discover -> filter -> dedup -> fetch_one -> store.ingest."""
        t0 = time.monotonic()
        run_type: Literal["crawl", "backfill", "manual_import"] = (
            "manual_import"
            if self.connector_id == "local_inbox"
            else ("backfill" if mode == "backfill" else "crawl")
        )
        run_id = store.start_run(
            run_type=run_type,
            source_type=self.source_type,
            source_id=self.source_id,
            params={"mode": mode, "since": str(since or ""), "limit": limit, **params},
        )
        summary = RunSummary(
            run_id=run_id,
            source_id=self.source_id,
            connector_id=self.connector_id,
        )

        since_date = _parse_iso_date(since)
        until_date = _parse_iso_date(until)
        effective_limit = 1 if mode == "latest_one" else limit

        if mode == "incremental" and since_date is None and self.incremental_mode != "snapshot_replace":
            wm = store.get_watermark(self.source_id)
            wm_date = _parse_iso_date(wm)
            if wm_date is not None:
                buf_days = int(self.cfg.get("incremental_buffer_days", 3))
                since_date = wm_date - timedelta(days=buf_days)
        elif mode == "backfill" and since_date is None:
            since_date = _parse_iso_date(self.cfg.get("backfill_since"))

        has_runtime_keywords = bool(params.get("keywords"))
        stop_on_seen = (
            mode == "incremental"
            and self.incremental_mode == "stop_on_seen"
            and not has_runtime_keywords
        )
        processed_new = 0

        try:
            for cand in self.discover(
                since=since_date,
                until=until_date,
                limit=(
                    effective_limit
                    if (stop_on_seen or self.incremental_mode == "snapshot_replace")
                    and not has_runtime_keywords
                    else None
                ),
                **params,
            ):
                summary.discovered += 1
                if not self.should_keep(cand):
                    summary.filtered_out += 1
                    continue

                dkey = self.make_dedup_key(cand)
                cand.dedup_key = dkey
                norm_url = canonicalize_url(cand.canonical_url)

                if self.incremental_mode != "snapshot_replace":
                    already_seen = store.exists_dedup_key(dkey) or (
                        bool(norm_url) and store.exists_url(self.source_id, norm_url)
                    )
                    if already_seen:
                        summary.deduplicated += 1
                        if stop_on_seen:
                            log.info("[%s] hit existing record %s, stopping incremental scan", self.source_id, dkey)
                            break
                        continue

                try:
                    env = self.fetch_one(cand)
                    if not env.dedup_key:
                        env.dedup_key = dkey
                    if not env.connector_id:
                        env.connector_id = self.connector_id
                    if not env.auth_mode:
                        env.auth_mode = self.auth_mode
                    if not env.crawl_datetime:
                        env.crawl_datetime = now_iso()
                    if not env.publish_date and env.publish_datetime:
                        env.publish_date = env.publish_datetime[:10]
                    if not env.available_datetime and env.publish_datetime:
                        env.available_datetime = env.publish_datetime

                    res = store.ingest(env, run_id=run_id)
                    if res.status == "created":
                        summary.created += 1
                        processed_new += 1
                    elif res.status == "deduplicated":
                        summary.deduplicated += 1
                    elif res.status == "updated_version":
                        summary.updated_version += 1
                        processed_new += 1
                    elif res.status == "quarantined":
                        summary.quarantined += 1
                        summary.issues.append(
                            FetchIssue(
                                source_id=self.source_id,
                                url=cand.canonical_url,
                                external_id=cand.external_id,
                                error_code="quarantined",
                                message=res.reason or "quarantined by raw_store quality gate",
                                retryable=False,
                            )
                        )
                except HttpClientError as exc:
                    summary.errors += 1
                    log.warning("[%s] fetch HTTP error (%s) on %s: %s", self.source_id, exc.error_code, cand.canonical_url, exc)
                    summary.issues.append(
                        FetchIssue(
                            source_id=self.source_id,
                            url=cand.canonical_url,
                            external_id=cand.external_id,
                            error_code=exc.error_code,
                            message=str(exc)[:240],
                            retryable=exc.retryable,
                        )
                    )
                except Exception as exc:
                    summary.errors += 1
                    log.warning("[%s] fetch error (%s) on %s: %s", self.source_id, type(exc).__name__, cand.canonical_url, exc)
                    summary.issues.append(
                        FetchIssue(
                            source_id=self.source_id,
                            url=cand.canonical_url,
                            external_id=cand.external_id,
                            error_code=type(exc).__name__,
                            message=str(exc)[:240],
                            retryable=False,
                        )
                    )

                if effective_limit is not None and processed_new >= effective_limit:
                    break
        except HttpClientError as exc:
            summary.errors += 1
            log.error("[%s] discovery HTTP error (%s): %s", self.source_id, exc.error_code, exc)
            summary.issues.append(
                FetchIssue(
                    source_id=self.source_id,
                    url=exc.url,
                    error_code=exc.error_code,
                    message=str(exc)[:240],
                    retryable=exc.retryable,
                )
            )
        except Exception as exc:
            summary.errors += 1
            log.error("[%s] discovery error (%s): %s", self.source_id, type(exc).__name__, exc)
            summary.issues.append(
                FetchIssue(
                    source_id=self.source_id,
                    error_code=type(exc).__name__,
                    message=str(exc)[:240],
                    retryable=False,
                )
            )

        summary.elapsed_sec = round(time.monotonic() - t0, 3)
        if summary.errors == 0:
            summary.status = "success"
        elif summary.created > 0 or summary.updated_version > 0 or summary.deduplicated > 0:
            summary.status = "partial"
        else:
            summary.status = "failed"

        store.finish_run(
            run_id=run_id,
            status=summary.status,
            summary=summary.model_dump(exclude={"issues"}),
        )
        return summary


class InMemoryRawStore:
    """In-memory RawStorePort implementation for dry-run, live smoke tests, and unit tests."""

    def __init__(self) -> None:
        self.envelopes: list[RawEnvelope] = []
        self._dedup_keys: dict[str, tuple[str, int]] = {}  # dedup_key -> (sha256, version)
        self._urls: set[tuple[str, str]] = set()
        self._watermarks: dict[str, str] = {}
        self.runs: dict[str, dict[str, Any]] = {}

    def start_run(
        self,
        run_type: Literal["crawl", "migrate", "backfill", "manual_import"],
        source_type: str | None = None,
        source_id: str | None = None,
        params: dict[str, Any] | None = None,
    ) -> str:
        rid = new_ulid("run")
        self.runs[rid] = {
            "run_type": run_type,
            "source_type": source_type,
            "source_id": source_id,
            "params": params or {},
            "status": "running",
        }
        return rid

    def finish_run(
        self,
        run_id: str,
        status: Literal["success", "partial", "failed"] = "success",
        summary: dict[str, Any] | None = None,
    ) -> None:
        if run_id in self.runs:
            self.runs[run_id]["status"] = status
            self.runs[run_id]["summary"] = summary or {}

    def exists_dedup_key(self, dedup_key: str) -> bool:
        return dedup_key in self._dedup_keys

    def exists_url(self, source_id: str, canonical_url: str) -> bool:
        return (source_id, canonicalize_url(canonical_url)) in self._urls

    def get_watermark(self, source_id: str) -> str | None:
        return self._watermarks.get(source_id)

    def _hash_payload(self, payload: bytes | str | Path) -> str:
        if isinstance(payload, bytes):
            return sha256_bytes(payload)
        if isinstance(payload, Path):
            return sha256_file(payload)
        return sha256_bytes(payload.encode("utf-8"))

    def ingest(self, envelope: RawEnvelope, run_id: str | None = None) -> IngestResult:
        dkey = envelope.dedup_key or f"{envelope.source_id}:{envelope.external_id}"
        sha = self._hash_payload(envelope.payload)
        existing = self._dedup_keys.get(dkey)

        if existing is not None:
            prev_sha, prev_ver = existing
            if prev_sha == sha and envelope.write_mode != "snapshot_replace":
                return IngestResult(
                    status="deduplicated",
                    content_sha256=sha,
                    version_no=prev_ver,
                )
            new_ver = prev_ver + 1
            self._dedup_keys[dkey] = (sha, new_ver)
            self.envelopes.append(envelope)
            return IngestResult(
                status="updated_version",
                raw_id=new_ulid("raw"),
                content_sha256=sha,
                version_no=new_ver,
            )

        self._dedup_keys[dkey] = (sha, 1)
        if envelope.canonical_url:
            self._urls.add((envelope.source_id, canonicalize_url(envelope.canonical_url)))
        pub = envelope.publish_datetime or envelope.publish_date
        if pub:
            cur_wm = self._watermarks.get(envelope.source_id, "")
            if pub > cur_wm:
                self._watermarks[envelope.source_id] = pub
        self.envelopes.append(envelope)
        return IngestResult(
            status="created",
            raw_id=new_ulid("raw"),
            content_sha256=sha,
            version_no=1,
        )

    def ingest_batch(
        self,
        envelopes: Iterable[RawEnvelope],
        run_id: str | None = None,
        commit_every: int = 500,
    ) -> BatchIngestReport:
        report = BatchIngestReport(run_id=run_id or new_ulid("run"))
        for env in envelopes:
            report.total_seen += 1
            res = self.ingest(env, run_id=report.run_id)
            if res.status == "created":
                report.created += 1
            elif res.status == "deduplicated":
                report.deduplicated += 1
            elif res.status == "updated_version":
                report.updated_version += 1
            elif res.status == "quarantined":
                report.quarantined += 1
        return report

    # Read-only Pillar 3 stubs to satisfy Protocol completeness
    def iter_pending_for_etl(self, *args: Any, **kwargs: Any) -> Iterator[RawRecord]:
        return iter(())

    def get_record(self, raw_id: str) -> RawRecord | None:
        return None

    def read_raw_bytes(self, raw_id: str) -> bytes:
        raise KeyError(raw_id)

    def resolve_abs_path(self, rel_path: str) -> Path:
        return Path(rel_path)

    def list_attachments(self, raw_id: str) -> list[AttachmentRecord]:
        return []

    def mark_etl_status(
        self,
        raw_id: str,
        consumer_name: str,
        consumer_version: str,
        status: EtlStatus,
        curated_rel_path: str | None = None,
        extracted_search_text: str | None = None,
        error_message: str = "",
    ) -> None:
        return None
