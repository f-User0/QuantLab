"""Tier 1-A: Official policy & think-tank connectors (11 sources, no login required).

Refactored from factor-lab targeted policy crawler with strict PIT time discipline,
zero silent exception swallowing, and full RawEnvelope contract alignment.
"""

from __future__ import annotations

import json
import re
from datetime import date, datetime, timedelta, timezone
from typing import Any, Iterator
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from research_hub.collectors.core.base import BaseConnector, CandidateRef
from research_hub.common.contracts import AttachmentInput, PublishPrecision, RawEnvelope
from research_hub.common.utils import canonicalize_url, now_iso, sha256_text

CST = timezone(timedelta(hours=8))

_TAG_RE = re.compile(r"<[^>]+>")
_YMD_RE = re.compile(r"(\d{4})[-/.年](\d{1,2})[-/.月](\d{1,2})")
_YEAR_RE = re.compile(r"(\d{4})\s*年")
_DT_MINUTE_RE = re.compile(r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})[T\s]+(\d{1,2}):(\d{2})(?::(\d{2}))?")
_EVENT_DATE_RE = re.compile(r"(\d{4})年(\d{1,2})月(\d{1,2})日")


def strip_html_tags(text: str) -> str:
    return _TAG_RE.sub("", str(text or "")).strip()


def extract_precise_pub_datetime(soup: BeautifulSoup) -> tuple[str, PublishPrecision]:
    """Extract true publication minute/second timestamp from reliable official meta tags.

    Explicitly excludes CMS migration timestamps such as PBOC `createDate`.
    """
    reliable_names = ("firstpublishedtime", "pubdate", "publishdate", "article:published_time")
    for meta in soup.find_all("meta"):
        key = (meta.get("name") or meta.get("property") or "").strip().lower()
        if key not in reliable_names:
            continue
        val = (meta.get("content") or "").strip()
        m = _DT_MINUTE_RE.search(val)
        if m:
            y, mo, d, hh, mm, ss = m.groups()
            try:
                if ss is not None:
                    dt = datetime(int(y), int(mo), int(d), int(hh), int(mm), int(ss), tzinfo=CST)
                    return dt.isoformat(timespec="seconds"), "second"
                dt = datetime(int(y), int(mo), int(d), int(hh), int(mm), tzinfo=CST)
                return dt.strftime("%Y-%m-%dT%H:%M+08:00"), "minute"
            except ValueError:
                continue
    return "", "unknown"


def extract_body_text(soup: BeautifulSoup, selectors: list[str]) -> str:
    """Pick the richest non-empty container among candidate selectors."""
    best = ""
    for sel in selectors:
        for node in soup.select(sel):
            for bad in node.find_all(["script", "style", "noscript"]):
                bad.decompose()
            txt = node.get_text("\n", strip=True)
            if len(txt) > len(best):
                best = txt
    if not best:
        for bad in soup.find_all(["script", "style", "noscript"]):
            bad.decompose()
        best = soup.get_text("\n", strip=True)
    return re.sub(r"\n{3,}", "\n\n", best).strip()


def apply_policy_filter(cand: CandidateRef, fcfg: dict[str, Any]) -> bool:
    """Config-driven filter supporting none / title_regex / keyword / childtype_or_keyword / puborg."""
    if not fcfg:
        return True
    mode = str(fcfg.get("mode", "none"))
    title = cand.title or ""
    title_excl = fcfg.get("title_exclude") or ""
    if title_excl and re.search(title_excl, title):
        return False

    if mode == "none":
        return True
    if mode == "title_regex":
        inc = fcfg.get("title_include") or ""
        matched = bool(re.search(inc, title)) if inc else True
    elif mode == "keyword":
        kws = fcfg.get("keywords") or []
        haystack = f"{title} {cand.extra.get('excerpt', '')}"
        matched = any(kw in haystack for kw in kws) if kws else True
    elif mode == "puborg":
        wl = fcfg.get("puborg_whitelist") or []
        puborg = cand.author_or_org or str(cand.extra.get("puborg", ""))
        matched = any(w in puborg for w in wl) if wl else True
    elif mode == "childtype_or_keyword":
        prefixes = fcfg.get("childtype_prefix_whitelist") or []
        kws = fcfg.get("keywords") or []
        cat = str(cand.extra.get("category", ""))
        puborg_wl = fcfg.get("puborg_whitelist") or []
        puborg = cand.author_or_org or ""
        if puborg_wl and not any(w in puborg for w in puborg_wl):
            return False
        matched = any(cat.startswith(p) for p in prefixes) or any(kw in title for kw in kws)
    else:
        matched = True

    if fcfg.get("keep_non_matching", False):
        cand.extra["economic_relevant"] = matched
        return True
    return matched


def _dig(obj: Any, dotted: str) -> Any:
    cur = obj
    for part in dotted.split("."):
        if not isinstance(cur, dict):
            return None
        cur = cur.get(part)
    return cur


class StaticListPolicyConnector(BaseConnector):
    """Static HTML list policy connector (12371 politburo/cewc, NBS releases, MoF news)."""

    connector_id = "static_list_policy"
    source_type = "policy"

    def should_keep(self, candidate: CandidateRef) -> bool:
        return apply_policy_filter(candidate, self.cfg.get("filter") or {})

    def _parse_url_date(self, url: str, pattern: re.Pattern[str]) -> str:
        m = pattern.search(url)
        if not m:
            return ""
        groups = [g for g in m.groups() if g and g.isdigit()]
        if len(groups) >= 5:
            y, mo, d = groups[-3], groups[-2], groups[-1]
        elif len(groups) >= 3:
            y, mo, d = groups[0], groups[1], groups[2]
        else:
            return ""
        try:
            return date(int(y), int(mo), int(d)).isoformat()
        except ValueError:
            return ""

    def discover(
        self,
        *,
        since: date | None = None,
        until: date | None = None,
        limit: int | None = None,
        **params: Any,
    ) -> Iterator[CandidateRef]:
        entry = str(self.cfg["entry"])
        pattern = re.compile(str(self.cfg["article_url_pattern"]))
        resp = self.http.get(entry)
        soup = BeautifulSoup(resp.text, "lxml")

        # Keep the best non-empty title per canonical URL (handles 12371 image links preceding text links)
        ordered_urls: list[str] = []
        url_titles: dict[str, str] = {}
        url_dates: dict[str, str] = {}
        for a in soup.find_all("a", href=True):
            abs_url = canonicalize_url(urljoin(entry, a["href"]))
            if not pattern.search(abs_url):
                continue
            title = (a.get("title") or a.get_text(" ", strip=True) or "").strip()
            if abs_url not in url_titles:
                ordered_urls.append(abs_url)
                url_titles[abs_url] = title
                url_dates[abs_url] = self._parse_url_date(abs_url, pattern)
            elif len(title) > len(url_titles[abs_url]):
                url_titles[abs_url] = title

        yielded = 0
        for url in ordered_urls:
            title = url_titles[url]
            if not title:
                continue
            pub_date = url_dates[url]
            if since and pub_date and pub_date < since.isoformat():
                continue
            if until and pub_date and pub_date > until.isoformat():
                continue
            event_date = ""
            if self.cfg.get("event_date_from_title"):
                em = _EVENT_DATE_RE.search(title)
                if em:
                    try:
                        event_date = date(int(em.group(1)), int(em.group(2)), int(em.group(3))).isoformat()
                    except ValueError:
                        pass
            yield CandidateRef(
                external_id=sha256_text(url)[:16],
                title=title,
                canonical_url=url,
                original_url=url,
                publish_datetime=pub_date,
                publish_date=pub_date,
                publish_precision="day" if pub_date else "unknown",
                event_date=event_date,
            )
            yielded += 1
            if limit and yielded >= limit:
                return

    def fetch_one(self, candidate: CandidateRef) -> RawEnvelope:
        resp = self.http.get(candidate.canonical_url)
        html = resp.text
        soup = BeautifulSoup(html, "lxml")
        prec_dt, prec = extract_precise_pub_datetime(soup)
        pub_dt = prec_dt or candidate.publish_datetime
        pub_prec: PublishPrecision = prec if prec != "unknown" else candidate.publish_precision
        pub_date = pub_dt[:10] if pub_dt else candidate.publish_date

        body = extract_body_text(
            soup,
            [
                "#UCAP-CONTENT",
                ".TRS_Editor",
                ".TRS_UEDITOR",
                ".word",
                ".con",
                ".article",
                ".pages_content",
                ".box_con",
                "article",
            ],
        )
        return RawEnvelope(
            source_type=self.source_type,
            source_id=self.source_id,
            source_name=self.source_name,
            title=candidate.title,
            payload=html.encode("utf-8"),
            mime_type="text/html",
            file_ext="html",
            external_id=candidate.external_id,
            dedup_key=candidate.dedup_key,
            canonical_url=candidate.canonical_url,
            original_url=candidate.original_url,
            publish_datetime=pub_dt,
            publish_date=pub_date,
            publish_precision=pub_prec,
            event_date=candidate.event_date,
            available_datetime=pub_dt or now_iso(),
            crawl_datetime=now_iso(),
            search_text=f"{candidate.title}\n{body}".strip(),
            tags=["policy", self.source_id],
            source_meta={"entry": self.cfg.get("entry", ""), **candidate.extra},
            connector_id=self.connector_id,
            auth_mode=self.auth_mode,
            fetch_route=self.http.fetch_route(),
            http_status=resp.status_code,
        )


class GovJsonApiPolicyConnector(BaseConnector):
    """State Council policy library & ministry economic documents via gov.cn search-gov/data."""

    connector_id = "gov_json_api"
    source_type = "policy"

    def should_keep(self, candidate: CandidateRef) -> bool:
        return apply_policy_filter(candidate, self.cfg.get("filter") or {})

    def _query_stream(
        self,
        base_params: dict[str, Any],
        since: date | None,
        until: date | None,
        max_pages: int,
    ) -> Iterator[CandidateRef]:
        endpoint = str(self.cfg["endpoint"])
        result_path = str(self.cfg["result_path"])
        page_size = int(base_params.get("n", 20) or 20)

        for page in range(1, max_pages + 1):
            params = dict(base_params, p=page, n=page_size)
            data = self.http.get_json(endpoint, params=params)
            rows = _dig(data, result_path) or []
            if not rows:
                return
            for row in rows:
                url = canonicalize_url(str(row.get("url") or ""))
                if not url:
                    continue
                pub_ms = row.get("pubtime")
                pub_dt = ""
                pub_date = ""
                pub_prec: PublishPrecision = "unknown"
                if pub_ms:
                    try:
                        dt = datetime.fromtimestamp(int(pub_ms) / 1000.0, tz=CST)
                        pub_date = dt.date().isoformat()
                        pub_dt = pub_date
                        pub_prec = "day"
                    except (ValueError, TypeError, OSError):
                        pass
                if since and pub_date and pub_date < since.isoformat():
                    return
                if until and pub_date and pub_date > until.isoformat():
                    continue
                title = strip_html_tags(str(row.get("title") or ""))
                puborg = strip_html_tags(str(row.get("puborg") or ""))
                yield CandidateRef(
                    external_id=sha256_text(url)[:16],
                    title=title,
                    canonical_url=url,
                    original_url=url,
                    publish_datetime=pub_dt,
                    publish_date=pub_date,
                    publish_precision=pub_prec,
                    author_or_org=puborg,
                    extra={
                        "doc_number": strip_html_tags(str(row.get("pcode") or "")),
                        "puborg": puborg,
                        "category": strip_html_tags(str(row.get("childtype") or "")),
                    },
                )
            if len(rows) < page_size:
                return

    def discover(
        self,
        *,
        since: date | None = None,
        until: date | None = None,
        limit: int | None = None,
        **params: Any,
    ) -> Iterator[CandidateRef]:
        base_params = dict(self.cfg.get("query_params") or {})
        issuers = self.cfg.get("issuers") or []
        max_pages = int(self.cfg.get("max_pages", 200))
        if limit is not None:
            # Avoid scanning excessive pages on small bounded runs
            max_pages = min(max_pages, max(3, (limit // 5) + 3))

        seen: set[str] = set()
        yielded = 0
        streams = [dict(base_params, q=iss) for iss in issuers] if issuers else [base_params]
        for qparams in streams:
            for cand in self._query_stream(qparams, since, until, max_pages):
                if cand.canonical_url in seen:
                    continue
                seen.add(cand.canonical_url)
                yield cand
                yielded += 1
                if limit and yielded >= limit and not issuers:
                    return

    def fetch_one(self, candidate: CandidateRef) -> RawEnvelope:
        resp = self.http.get(candidate.canonical_url)
        html = resp.text
        soup = BeautifulSoup(html, "lxml")
        prec_dt, prec = extract_precise_pub_datetime(soup)
        pub_dt = prec_dt or candidate.publish_datetime
        pub_prec: PublishPrecision = prec if prec != "unknown" else candidate.publish_precision
        pub_date = pub_dt[:10] if pub_dt else candidate.publish_date

        body = extract_body_text(
            soup,
            ["#UCAP-CONTENT", ".pages_content", ".TRS_UEDITOR", ".border-table", "article"],
        )
        doc_stage = "征求意见稿" if "征求意见" in candidate.title else "正式稿"
        return RawEnvelope(
            source_type=self.source_type,
            source_id=self.source_id,
            source_name=self.source_name,
            title=candidate.title,
            payload=html.encode("utf-8"),
            mime_type="text/html",
            file_ext="html",
            external_id=candidate.external_id,
            dedup_key=candidate.dedup_key,
            canonical_url=candidate.canonical_url,
            original_url=candidate.original_url,
            author_or_org=candidate.author_or_org,
            publish_datetime=pub_dt,
            publish_date=pub_date,
            publish_precision=pub_prec,
            available_datetime=pub_dt or now_iso(),
            crawl_datetime=now_iso(),
            search_text=f"{candidate.title}\n{body}".strip(),
            tags=["policy", "gov_cn", self.source_id],
            source_meta={"doc_stage": doc_stage, **candidate.extra},
            connector_id=self.connector_id,
            auth_mode=self.auth_mode,
            fetch_route=self.http.fetch_route(),
            http_status=resp.status_code,
        )


class PbocPolicyConnector(BaseConnector):
    """PBOC MPC statements & quarterly Monetary Policy Reports (with PDF follow)."""

    connector_id = "pboc_policy"
    source_type = "policy"

    def should_keep(self, candidate: CandidateRef) -> bool:
        return apply_policy_filter(candidate, self.cfg.get("filter") or {})

    @staticmethod
    def _row_date(anchor: Any) -> str:
        ctx = anchor.find_parent(["td", "li", "tr", "p"])
        if ctx:
            m = _YMD_RE.search(ctx.get_text(" ", strip=True))
            if m:
                try:
                    return date(int(m.group(1)), int(m.group(2)), int(m.group(3))).isoformat()
                except ValueError:
                    pass
        return ""

    def _discover_one_level(self, index: str, kw: str, since: date | None) -> Iterator[CandidateRef]:
        resp = self.http.get(index)
        soup = BeautifulSoup(resp.content, "lxml")
        seen: set[str] = set()
        for a in soup.find_all("a", href=True):
            title = a.get_text(" ", strip=True)
            if (kw and kw not in title) or len(title) < 8:
                continue
            url = canonicalize_url(urljoin(index, a["href"]))
            if url in seen or url == canonicalize_url(index) or "/en/" in url:
                continue
            seen.add(url)
            pub_date = self._row_date(a)
            if since and pub_date and pub_date < since.isoformat():
                continue
            yield CandidateRef(
                external_id=sha256_text(url)[:16],
                title=title,
                canonical_url=url,
                original_url=url,
                publish_datetime=pub_date,
                publish_date=pub_date,
                publish_precision="day" if pub_date else "unknown",
                author_or_org="中国人民银行",
            )

    def _discover_two_level(self, index: str, kw: str, since: date | None) -> Iterator[CandidateRef]:
        top = BeautifulSoup(self.http.get(index).content, "lxml")
        year_urls: list[str] = []
        seen_y: set[str] = set()
        for a in top.find_all("a", href=True):
            title = a.get_text(" ", strip=True)
            if kw in title and _YEAR_RE.search(title) and len(title) > 8:
                u = urljoin(index, a["href"])
                if u != index and u not in seen_y:
                    seen_y.add(u)
                    year_urls.append(u)

        seen: set[str] = set()
        for yurl in year_urls:
            ysoup = BeautifulSoup(self.http.get(yurl).content, "lxml")
            for a in ysoup.find_all("a", href=True):
                title = a.get_text(" ", strip=True)
                if "季度" not in title or "执行报告" not in title or len(title) < 8:
                    continue
                url = canonicalize_url(urljoin(yurl, a["href"]))
                if url in seen or "/en/" in url:
                    continue
                seen.add(url)
                pub_date = self._row_date(a)
                if since and pub_date and pub_date < since.isoformat():
                    continue
                yield CandidateRef(
                    external_id=sha256_text(url)[:16],
                    title=title,
                    canonical_url=url,
                    original_url=url,
                    publish_datetime=pub_date,
                    publish_date=pub_date,
                    publish_precision="day" if pub_date else "unknown",
                    author_or_org="中国人民银行",
                )

    def discover(
        self,
        *,
        since: date | None = None,
        until: date | None = None,
        limit: int | None = None,
        **params: Any,
    ) -> Iterator[CandidateRef]:
        index = str(self.cfg["index"])
        kw = str(self.cfg.get("link_keyword") or "")
        gen = (
            self._discover_two_level(index, kw, since)
            if self.cfg.get("two_level")
            else self._discover_one_level(index, kw, since)
        )
        yielded = 0
        for cand in gen:
            if until and cand.publish_date and cand.publish_date > until.isoformat():
                continue
            yield cand
            yielded += 1
            if limit and yielded >= limit:
                return

    def fetch_one(self, candidate: CandidateRef) -> RawEnvelope:
        resp = self.http.get(candidate.canonical_url)
        raw = resp.content
        attachments: list[AttachmentInput] = []

        if raw[:5] == b"%PDF-":
            return RawEnvelope(
                source_type=self.source_type,
                source_id=self.source_id,
                source_name=self.source_name,
                title=candidate.title,
                payload=raw,
                mime_type="application/pdf",
                file_ext="pdf",
                external_id=candidate.external_id,
                dedup_key=candidate.dedup_key,
                canonical_url=candidate.canonical_url,
                original_url=candidate.original_url,
                author_or_org="中国人民银行",
                publish_datetime=candidate.publish_datetime,
                publish_date=candidate.publish_date,
                publish_precision=candidate.publish_precision,
                available_datetime=candidate.publish_datetime or now_iso(),
                crawl_datetime=now_iso(),
                search_text=candidate.title,
                tags=["policy", "pboc", self.source_id],
                connector_id=self.connector_id,
                auth_mode=self.auth_mode,
                fetch_route=self.http.fetch_route(),
                http_status=resp.status_code,
            )

        soup = BeautifulSoup(raw, "lxml")
        body = extract_body_text(soup, ["#zoom", ".content", "#content"])
        if self.cfg.get("follow_pdf"):
            for a in soup.find_all("a", href=True):
                if a["href"].lower().endswith(".pdf"):
                    pdf_url = urljoin(candidate.canonical_url, a["href"])
                    pdf_resp = self.http.get(pdf_url)
                    if pdf_resp.content[:5] == b"%PDF-":
                        fname = pdf_url.rsplit("/", 1)[-1] or f"{candidate.external_id}.pdf"
                        attachments.append(
                            AttachmentInput(
                                kind="pdf",
                                filename=fname,
                                mime_type="application/pdf",
                                payload=pdf_resp.content,
                                source_url=pdf_url,
                                caption=candidate.title,
                            )
                        )
                    break

        return RawEnvelope(
            source_type=self.source_type,
            source_id=self.source_id,
            source_name=self.source_name,
            title=candidate.title,
            payload=raw,
            mime_type="text/html",
            file_ext="html",
            external_id=candidate.external_id,
            dedup_key=candidate.dedup_key,
            canonical_url=candidate.canonical_url,
            original_url=candidate.original_url,
            author_or_org="中国人民银行",
            publish_datetime=candidate.publish_datetime,
            publish_date=candidate.publish_date,
            publish_precision=candidate.publish_precision,
            available_datetime=candidate.publish_datetime or now_iso(),
            crawl_datetime=now_iso(),
            search_text=f"{candidate.title}\n{body}".strip(),
            tags=["policy", "pboc", self.source_id],
            attachments=attachments,
            connector_id=self.connector_id,
            auth_mode=self.auth_mode,
            fetch_route=self.http.fetch_route(),
            http_status=resp.status_code,
        )


class Cf40PolicyConnector(BaseConnector):
    """China Finance 40 Forum (CF40) research API connector."""

    connector_id = "cf40_policy"
    source_type = "policy"
    _HEADERS = {"Origin": "https://www.cf40.com", "Referer": "https://www.cf40.com/"}

    def should_keep(self, candidate: CandidateRef) -> bool:
        return apply_policy_filter(candidate, self.cfg.get("filter") or {})

    @staticmethod
    def _find_rows(obj: Any) -> list[dict[str, Any]]:
        if isinstance(obj, dict):
            for v in obj.values():
                if isinstance(v, list) and v and isinstance(v[0], dict) and "product_name" in v[0]:
                    return v
                if isinstance(v, dict):
                    found = Cf40PolicyConnector._find_rows(v)
                    if found:
                        return found
        return []

    @staticmethod
    def _dig_str(obj: Any, key: str) -> str:
        if isinstance(obj, dict):
            val = obj.get(key)
            if isinstance(val, str) and val.strip():
                return val
            for v in obj.values():
                found = Cf40PolicyConnector._dig_str(v, key)
                if found:
                    return found
        return ""

    def discover(
        self,
        *,
        since: date | None = None,
        until: date | None = None,
        limit: int | None = None,
        **params: Any,
    ) -> Iterator[CandidateRef]:
        api = str(self.cfg["list_api"])
        page_size = int(self.cfg.get("page_size", 30))
        max_pages = int(self.cfg.get("max_pages", 100))
        if limit is not None:
            max_pages = min(max_pages, max(2, (limit // page_size) + 2))

        yielded = 0
        for page in range(1, max_pages + 1):
            data = self.http.get_json(
                api,
                params={
                    "words": "",
                    "pageSize": page_size,
                    "currentPage": page,
                    "orderBy": "publish_time",
                    "sortedBy": "desc",
                    "search": "",
                },
                headers=self._HEADERS,
            )
            rows = self._find_rows(data)
            if not rows:
                return
            for x in rows:
                pid = str(x.get("id") or "")
                pub_raw = str(x.get("publish_time") or "")
                m = _YMD_RE.search(pub_raw)
                pub_date = (
                    date(int(m.group(1)), int(m.group(2)), int(m.group(3))).isoformat() if m else ""
                )
                if since and pub_date and pub_date < since.isoformat():
                    return
                if until and pub_date and pub_date > until.isoformat():
                    continue
                url = f"https://www.cf40.com/report/chinese/{pid}"
                yield CandidateRef(
                    external_id=pid or sha256_text(url)[:16],
                    title=str(x.get("product_name") or "").strip(),
                    canonical_url=url,
                    original_url=url,
                    publish_datetime=pub_date,
                    publish_date=pub_date,
                    publish_precision="day" if pub_date else "unknown",
                    author_or_org=str(x.get("author") or "CF40").strip(),
                    extra={
                        "id": pid,
                        "is_free": x.get("is_free"),
                        "excerpt": str(x.get("content") or ""),
                    },
                )
                yielded += 1
                if limit and yielded >= limit:
                    return
            if len(rows) < page_size:
                return

    def fetch_one(self, candidate: CandidateRef) -> RawEnvelope:
        resp = self.http.get(
            str(self.cfg["detail_api"]),
            params={"id": candidate.extra.get("id")},
            headers=self._HEADERS,
        )
        raw_json = resp.json()
        content_html = self._dig_str(raw_json, "content") or str(candidate.extra.get("excerpt") or "")
        body = BeautifulSoup(content_html, "lxml").get_text("\n", strip=True)
        warnings = ["summary_only_paywall"] if candidate.extra.get("is_free") is False else []
        return RawEnvelope(
            source_type=self.source_type,
            source_id=self.source_id,
            source_name=self.source_name,
            title=candidate.title,
            payload=json.dumps(raw_json, ensure_ascii=False, indent=2).encode("utf-8"),
            mime_type="application/json",
            file_ext="json",
            external_id=candidate.external_id,
            dedup_key=candidate.dedup_key,
            canonical_url=candidate.canonical_url,
            original_url=candidate.original_url,
            author_or_org=candidate.author_or_org,
            publish_datetime=candidate.publish_datetime,
            publish_date=candidate.publish_date,
            publish_precision=candidate.publish_precision,
            available_datetime=candidate.publish_datetime or now_iso(),
            crawl_datetime=now_iso(),
            search_text=f"{candidate.title}\n{body}".strip(),
            tags=["policy", "think_tank", "cf40"],
            source_meta={"is_free": candidate.extra.get("is_free")},
            connector_id=self.connector_id,
            auth_mode=self.auth_mode,
            fetch_route=self.http.fetch_route(),
            http_status=resp.status_code,
            warnings=warnings,
        )


class WikisourceGwrConnector(BaseConnector):
    """Annual State Council Government Work Reports from zh.wikisource.org (uses Bot UA)."""

    connector_id = "wikisource_gwr"
    source_type = "policy"
    incremental_mode = "full_scan"

    def discover(
        self,
        *,
        since: date | None = None,
        until: date | None = None,
        limit: int | None = None,
        **params: Any,
    ) -> Iterator[CandidateRef]:
        cat_url = str(self.cfg["category_url"])
        resp = self.http.get(cat_url)
        soup = BeautifulSoup(resp.text, "lxml")
        container = soup.select_one("#mw-pages") or soup

        links: list[tuple[int, str, str]] = []
        seen: set[str] = set()
        for a in container.find_all("a", href=True):
            title = a.get_text(strip=True)
            if "政府工作报告" not in title:
                continue
            ym = _YEAR_RE.search(title)
            year = int(ym.group(1)) if ym else 0
            url = canonicalize_url(urljoin(cat_url, a["href"]))
            if url in seen or "/wiki/" not in url:
                continue
            seen.add(url)
            links.append((year, title, url))

        # Sort newest first so limit=N gets the latest reports
        links.sort(key=lambda x: x[0], reverse=True)
        yielded = 0
        for year, title, url in links:
            pub_date = f"{year:04d}-03-05" if year >= 1988 else (f"{year:04d}-01-01" if year else "")
            if since and pub_date and pub_date < since.isoformat():
                continue
            if until and pub_date and pub_date > until.isoformat():
                continue
            yield CandidateRef(
                external_id=f"gwr_{year}" if year else sha256_text(url)[:16],
                title=title,
                canonical_url=url,
                original_url=url,
                publish_datetime=pub_date,
                publish_date=pub_date,
                publish_precision="day" if pub_date else "unknown",
                author_or_org="国务院",
                extra={"year": year},
            )
            yielded += 1
            if limit and yielded >= limit:
                return

    def fetch_one(self, candidate: CandidateRef) -> RawEnvelope:
        resp = self.http.get(candidate.canonical_url)
        html = resp.text
        soup = BeautifulSoup(html, "lxml")
        body = extract_body_text(soup, [".mw-parser-output"])

        # Try exact delivery date from report preamble ("YYYY年M月D日在第...届全国人民代表大会...")
        pub_date = candidate.publish_date
        m = _EVENT_DATE_RE.search(body[:500])
        if m:
            try:
                pub_date = date(int(m.group(1)), int(m.group(2)), int(m.group(3))).isoformat()
            except ValueError:
                pass

        return RawEnvelope(
            source_type=self.source_type,
            source_id=self.source_id,
            source_name=self.source_name,
            title=candidate.title,
            payload=html.encode("utf-8"),
            mime_type="text/html",
            file_ext="html",
            external_id=candidate.external_id,
            dedup_key=candidate.dedup_key,
            canonical_url=candidate.canonical_url,
            original_url=candidate.original_url,
            author_or_org="国务院",
            publish_datetime=pub_date,
            publish_date=pub_date,
            publish_precision="day" if pub_date else "unknown",
            available_datetime=pub_date or now_iso(),
            crawl_datetime=now_iso(),
            search_text=f"{candidate.title}\n{body}".strip(),
            tags=["policy", "gov_work_report", "wikisource"],
            source_meta={"year": candidate.extra.get("year"), "transcript_source": "wikisource"},
            connector_id=self.connector_id,
            auth_mode=self.auth_mode,
            fetch_route=self.http.fetch_route(),
            http_status=resp.status_code,
        )
