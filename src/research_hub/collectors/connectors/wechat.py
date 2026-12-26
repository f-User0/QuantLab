"""Tier 2: WeChat Official Accounts via WeRead dual-channel connector (refactored).

Fixes critical bugs from legacy `weread_crawl.py`:
  - Uses BeautifulSoup + lxml to parse full `<div id="js_content">` DOM subtree
    (eliminates nested-`<div>` regex truncation).
  - Downloads article images as `AttachmentInput(kind="image")` for Pillar 2 archival
    and downstream Pillar 3 OCR.
  - Streams each article directly into `RawEnvelope` instead of hoarding in memory.
  - Explicitly diagnoses WeRead `-2041` (re-follow required) & `-2012` (session expired).
"""

from __future__ import annotations

import logging
import mimetypes
import re
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterator
from urllib.parse import quote, urlparse

from bs4 import BeautifulSoup

from research_hub.collectors.core.auth import (
    cookie_dict_to_header,
    find_chrome_executable,
    load_cookie_dict,
    save_json_secret,
    weread_session_path,
)
from research_hub.collectors.core.base import BaseConnector, CandidateRef, HealthStatus
from research_hub.collectors.core.http import AuthRequiredError, HttpClientError
from research_hub.common.contracts import AttachmentInput, RawEnvelope
from research_hub.common.utils import canonicalize_url, now_iso, sha256_text

CST = timezone(timedelta(hours=8))
WEREAD_HOST = "https://weread.qq.com"
log = logging.getLogger("research_hub.collectors.wechat")

_DECORATIVE_IMG_HINTS = ("qrcode", "avatar", "logo", "icon", "emoji", "headimg")


def parse_wechat_article_html(html_text: str) -> dict[str, Any]:
    """Parse WeChat / WeRead article HTML via lxml DOM without truncating nested divs."""
    soup = BeautifulSoup(html_text or "", "lxml")

    title = ""
    og_title = soup.find("meta", attrs={"property": "og:title"})
    if og_title and og_title.get("content"):
        title = str(og_title["content"]).strip()
    if not title:
        h1 = soup.select_one("#activity-name") or soup.find("h1")
        if h1:
            title = h1.get_text(" ", strip=True)

    author = ""
    author_el = soup.select_one("#js_name") or soup.find("meta", attrs={"name": "author"})
    if author_el:
        author = str(author_el.get("content") or author_el.get_text(" ", strip=True)).strip()

    content_node = (
        soup.select_one("#js_content")
        or soup.select_one(".rich_media_content")
        or soup.select_one("article")
        or soup.body
    )

    image_urls: list[str] = []
    seen_imgs: set[str] = set()
    body_text = ""

    if content_node is not None:
        # Collect images before decomposing script/style
        for img in content_node.find_all("img"):
            src = (img.get("data-src") or img.get("src") or "").strip()
            if not src or src.startswith("data:"):
                continue
            if src.startswith("//"):
                src = "https:" + src
            low = src.lower()
            if any(hint in low for hint in _DECORATIVE_IMG_HINTS):
                continue
            if src not in seen_imgs:
                seen_imgs.add(src)
                image_urls.append(src)

        for bad in content_node.find_all(["script", "style", "noscript"]):
            bad.decompose()

        lines: list[str] = []
        for raw_line in content_node.get_text("\n", strip=True).splitlines():
            clean_line = raw_line.strip()
            if clean_line:
                lines.append(clean_line)
        body_text = "\n".join(lines)

    return {
        "title": title,
        "author": author,
        "body_text": body_text,
        "image_urls": image_urls,
    }


def _check_weread_errcode(payload: dict[str, Any], url: str) -> None:
    errcode = payload.get("errcode")
    if errcode in (None, 0):
        return
    errmsg = str(payload.get("errmsg") or "")
    if errcode == -2041:
        raise AuthRequiredError(
            "WeRead -2041: 新登录后必须在手机微信读书 App 对目标公众号【取消关注 → 再关注】一次！",
            error_code="weread_refollow_required",
            retryable=False,
            url=url,
        )
    if errcode == -2012:
        raise AuthRequiredError(
            "WeRead -2012: 微信读书登录态已过期，请运行 `rhub ingest login wechat` 重新扫码登录。",
            error_code="weread_session_expired",
            retryable=False,
            url=url,
        )
    raise HttpClientError(
        f"WeRead API error {errcode}: {errmsg}",
        error_code=f"weread_err_{errcode}",
        retryable=False,
        url=url,
    )


def login_weread(state_dir: Path, timeout_sec: int = 180) -> Path:
    """Launch visible macOS Chrome via Playwright for WeRead QR login and persist cookies."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise RuntimeError("Playwright 未安装，请安装 playwright 后重试") from exc

    session_file = weread_session_path(state_dir)
    profile_dir = state_dir / "weread-chrome-profile"
    profile_dir.mkdir(parents=True, exist_ok=True)
    chrome_exe = find_chrome_executable()

    with sync_playwright() as p:
        launch_kwargs: dict[str, Any] = {
            "user_data_dir": str(profile_dir),
            "headless": False,
            "viewport": {"width": 1280, "height": 900},
        }
        if chrome_exe:
            launch_kwargs["executable_path"] = str(chrome_exe)
        else:
            launch_kwargs["channel"] = "chrome"

        ctx = p.chromium.launch_persistent_context(**launch_kwargs)
        try:
            page = ctx.pages[0] if ctx.pages else ctx.new_page()
            page.goto(f"{WEREAD_HOST}/", timeout=60000)
            deadline = time.time() + timeout_sec
            while time.time() < deadline:
                cookies = {c["name"]: c["value"] for c in ctx.cookies()}
                if cookies.get("wr_skey"):
                    save_json_secret(session_file, cookies)
                    return session_file
                time.sleep(2)
            raise TimeoutError(f"超过 {timeout_sec}s 未完成微信读书扫码登录")
        finally:
            ctx.close()


class WechatWereadConnector(BaseConnector):
    """WeChat Official Accounts via WeRead shelf sync + dual-channel article fetch + image archival."""

    connector_id = "wechat_weread"
    source_type = "wechat"
    auth_mode = "cookie"
    incremental_mode = "full_scan"

    def _cookie_header(self) -> str:
        session_file = weread_session_path(self.hub_cfg.state_dir)
        cookies = load_cookie_dict(cookie_file=session_file, env_var="WEREAD_COOKIE")
        if not cookies or not cookies.get("wr_skey"):
            raise AuthRequiredError(
                f"未找到有效微信读书登录态（{session_file} 或 WEREAD_COOKIE）。"
                "请运行 `rhub ingest login wechat` 完成扫码。",
                error_code="weread_not_logged_in",
                retryable=False,
                url=WEREAD_HOST,
            )
        return cookie_dict_to_header(cookies)

    def _weread_get_json(self, path: str, params: dict[str, Any], cookie_header: str) -> dict[str, Any]:
        url = f"{WEREAD_HOST}{path}"
        data = self.http.get_json(
            url,
            params=params,
            headers={
                "Cookie": cookie_header,
                "Accept": "application/json, text/plain, */*",
                "Referer": f"{WEREAD_HOST}/",
            },
            check_robots=False,
        )
        if isinstance(data, dict):
            _check_weread_errcode(data, url)
            return data
        return {}

    def list_followed_accounts(self) -> list[dict[str, Any]]:
        cookie_header = self._cookie_header()
        data = self._weread_get_json("/web/shelf/sync", {"userVid": "", "synckey": 0}, cookie_header)
        return [
            b for b in (data.get("books") or []) if str(b.get("bookId") or "").startswith("MP_WXS_")
        ]

    def health_check(self) -> HealthStatus:
        t0 = time.monotonic()
        try:
            accounts = self.list_followed_accounts()
            if not accounts:
                return HealthStatus(
                    source_id=self.source_id,
                    connector_id=self.connector_id,
                    ok=False,
                    auth_mode=self.auth_mode,
                    latency_ms=int((time.monotonic() - t0) * 1000),
                    message="已登录但未检测到关注的公众号（请在手机微信读书 App 关注目标号）",
                    error_code="no_followed_mp",
                )
            sample = accounts[0]
            return HealthStatus(
                source_id=self.source_id,
                connector_id=self.connector_id,
                ok=True,
                auth_mode=self.auth_mode,
                sample_title=f"已关注 {len(accounts)} 个公众号，示例：{sample.get('title', '')}",
                latency_ms=int((time.monotonic() - t0) * 1000),
                message="session_ok",
            )
        except HttpClientError as exc:
            return HealthStatus(
                source_id=self.source_id,
                connector_id=self.connector_id,
                ok=False,
                auth_mode=self.auth_mode,
                latency_ms=int((time.monotonic() - t0) * 1000),
                message=str(exc),
                error_code=exc.error_code,
            )

    def discover(
        self,
        *,
        since: date | None = None,
        until: date | None = None,
        limit: int | None = None,
        **params: Any,
    ) -> Iterator[CandidateRef]:
        cookie_header = self._cookie_header()
        book_id_filter = params.get("book_id")
        if book_id_filter:
            accounts = [{"bookId": str(book_id_filter), "title": str(book_id_filter)}]
        else:
            accounts = self.list_followed_accounts()

        yielded = 0
        for acc in accounts:
            book_id = str(acc["bookId"])
            mp_fallback = str(acc.get("title") or book_id)
            offset = 0
            while True:
                data = self._weread_get_json(
                    "/web/mp/articles",
                    {"bookId": book_id, "offset": offset},
                    cookie_header,
                )
                reviews = data.get("reviews") or []
                if not reviews:
                    break
                for rev in reviews:
                    for sub in rev.get("subReviews") or []:
                        info = (sub.get("review") or {}).get("mpInfo") or {}
                        title = str(info.get("title") or "").strip()
                        orig_id = str(info.get("originalId") or "").strip()
                        if not title or not orig_id:
                            continue
                        ts = int(info.get("time") or 0)
                        pub_dt, pub_date = "", ""
                        if ts > 0:
                            dt = datetime.fromtimestamp(ts, tz=CST)
                            pub_dt = dt.isoformat(timespec="seconds")
                            pub_date = dt.date().isoformat()
                        if since and pub_date and pub_date < since.isoformat():
                            continue
                        if until and pub_date and pub_date > until.isoformat():
                            continue
                        url = f"https://mp.weixin.qq.com/s/{orig_id}"
                        mp_name = str(info.get("mp_name") or mp_fallback).strip()
                        yield CandidateRef(
                            external_id=orig_id,
                            dedup_key=f"{self.source_id}:{orig_id}",
                            title=title,
                            canonical_url=canonicalize_url(url),
                            original_url=url,
                            publish_datetime=pub_dt,
                            publish_date=pub_date,
                            publish_precision="second" if pub_dt else "unknown",
                            author_or_org=mp_name,
                            extra={
                                "book_id": book_id,
                                "review_id": str(sub.get("reviewId") or ""),
                                "mp_name": mp_name,
                                "read_num": info.get("readNum", 0),
                                "like_num": info.get("likeNum", 0),
                            },
                        )
                        yielded += 1
                        if limit and yielded >= limit:
                            return
                if data.get("clearAll") or len(reviews) < 10:
                    break
                offset = min(int(r.get("createTime") or 0) for r in reviews)
                if offset <= 0:
                    break

    def _download_images(self, image_urls: list[str], referer: str) -> list[AttachmentInput]:
        attachments: list[AttachmentInput] = []
        max_images = int(self.cfg.get("max_images_per_article", 30))
        for idx, img_url in enumerate(image_urls[:max_images], start=1):
            try:
                resp = self.http.get(
                    img_url,
                    headers={"Referer": referer},
                    timeout=15.0,
                    check_robots=False,
                )
                content = resp.content
                if len(content) < 512:
                    continue
                ctype = (resp.headers.get("Content-Type") or "image/jpeg").split(";")[0].strip()
                ext = mimetypes.guess_extension(ctype) or Path(urlparse(img_url).path).suffix or ".jpg"
                ext = ext.lstrip(".")
                attachments.append(
                    AttachmentInput(
                        kind="image",
                        filename=f"img_{idx:03d}.{ext}",
                        mime_type=ctype,
                        payload=content,
                        source_url=img_url,
                    )
                )
            except Exception as exc:
                log.debug("[%s] skip image %s: %s", self.source_id, img_url, exc)
        return attachments

    def fetch_one(self, candidate: CandidateRef) -> RawEnvelope:
        cookie_header = self._cookie_header()
        raw_html = ""
        parsed: dict[str, Any] = {"title": "", "author": "", "body_text": "", "image_urls": []}
        route = ""
        status_code: int | None = None

        # Channel 1: direct mp.weixin.qq.com/s/{originalId} (no login required)
        try:
            r1 = self.http.get(
                candidate.original_url,
                headers={"Referer": "https://mp.weixin.qq.com/"},
                check_robots=False,
            )
            status_code = r1.status_code
            p1 = parse_wechat_article_html(r1.text)
            if p1["body_text"]:
                raw_html = r1.text
                parsed = p1
                route = "mp_direct"
        except Exception as exc:
            log.debug("[%s] mp_direct failed for %s: %s", self.source_id, candidate.original_url, exc)

        # Channel 2: WeRead /web/mp/content?reviewId (requires WeRead cookie)
        if not parsed["body_text"] and candidate.extra.get("review_id"):
            rev_id = quote(str(candidate.extra["review_id"]), safe="")
            c_url = f"{WEREAD_HOST}/web/mp/content?reviewId={rev_id}"
            r2 = self.http.get(
                c_url,
                headers={"Cookie": cookie_header, "Referer": f"{WEREAD_HOST}/"},
                check_robots=False,
            )
            status_code = r2.status_code
            p2 = parse_wechat_article_html(r2.text)
            if p2["body_text"]:
                raw_html = r2.text
                parsed = p2
                route = "weread_content"

        if not raw_html:
            raise HttpClientError(
                f"Both mp_direct and weread_content returned empty body for {candidate.original_url}",
                error_code="empty_wechat_body",
                retryable=False,
                url=candidate.original_url,
            )

        attachments: list[AttachmentInput] = []
        if self.cfg.get("download_images", True) and parsed["image_urls"]:
            attachments = self._download_images(parsed["image_urls"], referer=candidate.original_url)

        mp_name = str(candidate.extra.get("mp_name") or parsed["author"] or candidate.author_or_org)
        final_title = parsed["title"] or candidate.title
        return RawEnvelope(
            source_type=self.source_type,
            source_id=self.source_id,
            source_name=self.source_name,
            title=final_title,
            payload=raw_html.encode("utf-8"),
            mime_type="text/html",
            file_ext="html",
            external_id=candidate.external_id,
            dedup_key=candidate.dedup_key,
            canonical_url=candidate.canonical_url,
            original_url=candidate.original_url,
            author_or_org=mp_name,
            publish_datetime=candidate.publish_datetime,
            publish_date=candidate.publish_date,
            publish_precision=candidate.publish_precision,
            available_datetime=candidate.publish_datetime or now_iso(),
            crawl_datetime=now_iso(),
            account_or_channel=mp_name,
            search_text=f"{final_title}\n{parsed['body_text']}".strip(),
            tags=["wechat", mp_name] if mp_name else ["wechat"],
            attachments=attachments,
            source_meta={
                "book_id": candidate.extra.get("book_id", ""),
                "review_id": candidate.extra.get("review_id", ""),
                "image_count": len(attachments),
                "read_num": candidate.extra.get("read_num", 0),
                "like_num": candidate.extra.get("like_num", 0),
            },
            connector_id=self.connector_id,
            auth_mode=self.auth_mode,
            fetch_route=route,
            http_status=status_code,
        )
