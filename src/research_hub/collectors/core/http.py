"""Unified HTTP client with source-level proxy control, tiered retry, jittered rate limiting, and robots checks."""

from __future__ import annotations

import logging
import random
import time
import urllib.robotparser as robotparser
from typing import Any, Literal
from urllib.parse import urlparse

import requests
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

ProxyMode = Literal["inherit", "direct", "custom"]

DEFAULT_BROWSER_UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)
DEFAULT_BOT_UA = "ResearchHubBot/0.1 (macro-bond-research; macOS)"

log = logging.getLogger("research_hub.collectors.http")


class HttpClientError(Exception):
    """Base error for HTTP acquisition failures."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        error_code: str = "http_error",
        retryable: bool = False,
        url: str = "",
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.error_code = error_code
        self.retryable = retryable
        self.url = url


class TransientHttpError(HttpClientError):
    """Transient HTTP/network error eligible for exponential backoff retry."""


class AuthRequiredError(HttpClientError):
    """HTTP 401 or business-level login/session expiry (never retry blindly)."""


class BlockedOrWafError(HttpClientError):
    """HTTP 403 WAF/anti-bot block (fail fast, never bypass or blindly retry)."""


class EndpointNotFoundError(HttpClientError):
    """HTTP 404/405 indicating endpoint change or removed resource."""


class RobotsDisallowedError(HttpClientError):
    """Target URL is disallowed by robots.txt while respect_robots=True."""


class RateLimiter:
    """Thread-safe-friendly polite rate limiter with optional random jitter."""

    def __init__(self, min_interval_sec: float = 1.0, jitter_sec: float = 0.0) -> None:
        self.min_interval_sec = max(0.0, float(min_interval_sec))
        self.jitter_sec = max(0.0, float(jitter_sec))
        self._last_ts: float = 0.0

    def wait(self) -> None:
        if self.min_interval_sec <= 0 and self.jitter_sec <= 0:
            return
        now = time.monotonic()
        if self._last_ts > 0:
            target = self.min_interval_sec + (
                random.uniform(0.0, self.jitter_sec) if self.jitter_sec > 0 else 0.0
            )
            remaining = target - (now - self._last_ts)
            if remaining > 0:
                time.sleep(remaining)
        self._last_ts = time.monotonic()


def classify_http_status(status_code: int, url: str) -> HttpClientError | None:
    """Classify non-2xx HTTP status codes into fail-fast vs retryable errors."""
    if 200 <= status_code < 300:
        return None
    if status_code == 401:
        return AuthRequiredError(
            f"HTTP 401 Unauthorized: {url}",
            status_code=status_code,
            error_code="auth_required",
            retryable=False,
            url=url,
        )
    if status_code == 403:
        return BlockedOrWafError(
            f"HTTP 403 Forbidden/WAF: {url}",
            status_code=status_code,
            error_code="blocked_403",
            retryable=False,
            url=url,
        )
    if status_code in (404, 405, 410):
        return EndpointNotFoundError(
            f"HTTP {status_code} Endpoint/Resource unavailable: {url}",
            status_code=status_code,
            error_code=f"http_{status_code}",
            retryable=False,
            url=url,
        )
    if status_code == 429 or status_code >= 500:
        return TransientHttpError(
            f"HTTP {status_code} Transient error: {url}",
            status_code=status_code,
            error_code=f"http_{status_code}",
            retryable=True,
            url=url,
        )
    return HttpClientError(
        f"HTTP {status_code} Client error: {url}",
        status_code=status_code,
        error_code=f"http_{status_code}",
        retryable=False,
        url=url,
    )


class HttpClient:
    """Unified HTTP client for all Pillar 1 connectors."""

    def __init__(
        self,
        *,
        user_agent: str = DEFAULT_BROWSER_UA,
        proxy_mode: ProxyMode = "inherit",
        proxy_url: str | None = None,
        rate_limit_sec: float = 1.0,
        jitter_sec: float = 0.2,
        max_retries: int = 3,
        backoff_base_sec: float = 1.5,
        timeout_sec: float = 20.0,
        respect_robots: bool = True,
        default_headers: dict[str, str] | None = None,
    ) -> None:
        self.user_agent = user_agent
        self.proxy_mode: ProxyMode = proxy_mode
        self.proxy_url = proxy_url
        self.max_retries = max(1, int(max_retries))
        self.backoff_base_sec = max(0.2, float(backoff_base_sec))
        self.timeout_sec = max(1.0, float(timeout_sec))
        self.respect_robots = bool(respect_robots)
        self.limiter = RateLimiter(rate_limit_sec, jitter_sec)

        self.session = requests.Session()
        if proxy_mode == "direct":
            self.session.trust_env = False
        elif proxy_mode == "custom" and proxy_url:
            self.session.trust_env = False
            self.session.proxies = {"http": proxy_url, "https": proxy_url}
        else:
            self.session.trust_env = True

        headers = {
            "User-Agent": user_agent,
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        }
        if default_headers:
            headers.update(default_headers)
        self.session.headers.update(headers)
        self._robots_cache: dict[str, robotparser.RobotFileParser | None] = {}

    def fetch_route(self) -> str:
        return f"http_{self.proxy_mode}"

    def robots_allowed(self, url: str) -> bool:
        if not self.respect_robots:
            return True
        parsed = urlparse(url)
        if parsed.scheme not in ("http", "https"):
            return True
        base = f"{parsed.scheme}://{parsed.netloc}"
        if base not in self._robots_cache:
            rules: robotparser.RobotFileParser | None = None
            try:
                r = self.session.get(f"{base}/robots.txt", timeout=min(self.timeout_sec, 10.0))
                body = r.text or ""
                looks_like_robots = "<html" not in body[:400].lower() and (
                    "user-agent" in body.lower() or "disallow" in body.lower()
                )
                if r.status_code == 200 and looks_like_robots:
                    rp = robotparser.RobotFileParser()
                    rp.parse(body.splitlines())
                    rules = rp
            except Exception as exc:
                log.debug("robots.txt fetch skipped for %s: %s", base, exc)
                rules = None
            self._robots_cache[base] = rules
        cached = self._robots_cache[base]
        return True if cached is None else cached.can_fetch(self.user_agent, url)

    def request(
        self,
        method: str,
        url: str,
        *,
        params: dict[str, Any] | None = None,
        data: Any = None,
        json_body: Any = None,
        headers: dict[str, str] | None = None,
        timeout: float | None = None,
        check_robots: bool = True,
    ) -> requests.Response:
        if check_robots and not self.robots_allowed(url):
            raise RobotsDisallowedError(
                f"Disallowed by robots.txt: {url}",
                error_code="robots_disallowed",
                retryable=False,
                url=url,
            )

        effective_timeout = timeout or self.timeout_sec

        @retry(
            stop=stop_after_attempt(self.max_retries),
            wait=wait_exponential(multiplier=self.backoff_base_sec, max=30),
            retry=retry_if_exception_type((TransientHttpError, requests.Timeout, requests.ConnectionError)),
            reraise=True,
        )
        def _send() -> requests.Response:
            self.limiter.wait()
            resp = self.session.request(
                method=method.upper(),
                url=url,
                params=params,
                data=data,
                json=json_body,
                headers=headers,
                timeout=effective_timeout,
            )
            err = classify_http_status(resp.status_code, url)
            if err is not None:
                raise err
            ctype = (resp.headers.get("Content-Type") or "").lower()
            if (
                "charset" not in ctype
                and "application/json" not in ctype
                and "application/pdf" not in ctype
                and not ctype.startswith("image/")
                and not ctype.startswith("application/octet-stream")
            ):
                if resp.apparent_encoding:
                    resp.encoding = resp.apparent_encoding
            return resp

        try:
            return _send()
        except (requests.Timeout, requests.ConnectionError) as exc:
            raise TransientHttpError(
                f"Network error ({type(exc).__name__}): {exc}",
                error_code="network_error",
                retryable=True,
                url=url,
            ) from exc

    def get(
        self,
        url: str,
        *,
        params: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
        timeout: float | None = None,
        check_robots: bool = True,
    ) -> requests.Response:
        return self.request(
            "GET",
            url,
            params=params,
            headers=headers,
            timeout=timeout,
            check_robots=check_robots,
        )

    def get_json(
        self,
        url: str,
        *,
        params: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
        timeout: float | None = None,
        check_robots: bool = True,
    ) -> Any:
        resp = self.get(url, params=params, headers=headers, timeout=timeout, check_robots=check_robots)
        return resp.json()

    def post(
        self,
        url: str,
        *,
        data: Any = None,
        json_body: Any = None,
        headers: dict[str, str] | None = None,
        timeout: float | None = None,
        check_robots: bool = True,
    ) -> requests.Response:
        return self.request(
            "POST",
            url,
            data=data,
            json_body=json_body,
            headers=headers,
            timeout=timeout,
            check_robots=check_robots,
        )

    def post_json(
        self,
        url: str,
        *,
        data: Any = None,
        json_body: Any = None,
        headers: dict[str, str] | None = None,
        timeout: float | None = None,
        check_robots: bool = True,
    ) -> Any:
        resp = self.post(
            url,
            data=data,
            json_body=json_body,
            headers=headers,
            timeout=timeout,
            check_robots=check_robots,
        )
        return resp.json()

    def close(self) -> None:
        self.session.close()
