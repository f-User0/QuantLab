"""Tier 1-B: Public broker reports, exchange announcements, global central bank RSS, and local PDF inbox."""

from __future__ import annotations

import json
import mimetypes
import re
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any, Iterator

import feedparser
from bs4 import BeautifulSoup

from research_hub.collectors.core.base import BaseConnector, CandidateRef
from research_hub.common.contracts import AttachmentInput, PublishPrecision, RawEnvelope
from research_hub.common.utils import canonicalize_url, now_iso, sha256_file, sha256_text

CST = timezone(timedelta(hours=8))

_PDF_DFCFW_RE = re.compile(r"https?://pdf\.dfcfw\.com/pdf/[^\s\"'<>]+\.pdf(?:\?[^\s\"'<>]+)?")
_DIRTY_SUFFIX_RE = re.compile(
    r"(?:_?【[^】]*(?:发现报告|fxbaogao|慧博|hibor|萝卜投研)[^】]*】|_副本|\s*\(\d+\)|\s*-\s*副本)+",
    re.IGNORECASE,
)
_DATE_IN_NAME_RE = re.compile(r"(20\d{2})[-_.]?(\d{2})[-_.]?(\d{2})")
_HTML_TAG_RE = re.compile(r"<[^>]+>")


def parse_inbox_filename(filename: str) -> dict[str, str]:
    """Clean dirty report aggregator suffixes and extract org / title / date hints."""
    stem = Path(filename).stem
    cleaned = _DIRTY_SUFFIX_RE.sub("", stem).strip(" _-")
    cleaned = re.sub(r"\s+", " ", cleaned)

    pub_date = ""
    dm = _DATE_IN_NAME_RE.search(cleaned)
    if dm:
        y, mo, d = int(dm.group(1)), int(dm.group(2)), int(dm.group(3))
        if 1 <= mo <= 12 and 1 <= d <= 31:
            try:
                pub_date = date(y, mo, d).isoformat()
            except ValueError:
                pass

    org = ""
    title = cleaned
    if "_" in cleaned:
        parts = [p.strip() for p in cleaned.split("_", 1)]
        if parts[0] and len(parts[0]) <= 20 and parts[1]:
            org, title = parts[0], parts[1]
    elif "-" in cleaned:
        parts = [p.strip() for p in cleaned.split("-", 1)]
        if parts[0] and len(parts[0]) <= 16 and parts[1] and not parts[0].isdigit():
            org, title = parts[0], parts[1]

    return {"title": title or stem, "author_or_org": org, "publish_date": pub_date}


def _parse_iso_pub(raw: str) -> tuple[str, str, PublishPrecision]:
    s = (raw or "").strip()
    if not s:
        return "", "", "unknown"
    m = re.match(r"(\d{4}-\d{2}-\d{2})[T\s](\d{2}:\d{2}:\d{2})", s)
    if m:
        d_part, t_part = m.group(1), m.group(2)
        if t_part == "00:00:00":
            return d_part, d_part, "day"
        return f"{d_part}T{t_part}+08:00", d_part, "second"
    m2 = re.match(r"(\d{4}-\d{2}-\d{2})", s)
    if m2:
        return m2.group(1), m2.group(1), "day"
    return "", "", "unknown"


def normalize_keywords(raw: Any) -> list[str]:
    """Normalize comma-separated string or list of keywords into clean non-empty tokens."""
    if not raw:
        return []
    if isinstance(raw, str):
        return [k.strip() for k in re.split(r"[,，\s]+", raw) if k.strip()]
    return [str(k).strip() for k in raw if str(k).strip()]


def match_report_keywords(row: dict[str, Any], keywords: list[str]) -> list[str]:
    """Return list of keywords matching report title, industry, or category fields."""
    if not keywords:
        return []
    haystack = " ".join(
        str(row.get(k) or "")
        for k in ("title", "industryName", "orgSName", "orgName", "researcher", "stockName")
    ).lower()
    return [kw for kw in keywords if kw.lower() in haystack]


def match_exclude_keywords(row: dict[str, Any], exclude_keywords: list[str]) -> list[str]:
    """Return list of negative/noise keywords hit in report metadata (title/industry/org)."""
    if not exclude_keywords:
        return []
    haystack = " ".join(
        str(row.get(k) or "")
        for k in ("title", "industryName", "orgSName", "orgName", "stockName")
    ).lower()
    return [kw for kw in exclude_keywords if kw.lower() in haystack]


class EastmoneyReportConnector(BaseConnector):
    """Eastmoney Research Report Center (macro/strategy/morning/industry/stock + direct PDF + keyword sweep)."""

    connector_id = "eastmoney_reports"
    source_type = "report"

    def _endpoint_specs(self) -> list[dict[str, Any]]:
        if self.cfg.get("endpoints"):
            return list(self.cfg["endpoints"])
        return [
            {
                "endpoint": str(self.cfg["endpoint"]),
                "q_type": int(self.cfg.get("q_type", 3)),
                "category_tag": str(self.cfg.get("category_tag") or "研报"),
            }
        ]

    def discover(
        self,
        *,
        since: date | None = None,
        until: date | None = None,
        limit: int | None = None,
        **params: Any,
    ) -> Iterator[CandidateRef]:
        keywords = normalize_keywords(params.get("keywords") or self.cfg.get("keywords"))
        exclude_keywords = normalize_keywords(params.get("exclude_keywords") or self.cfg.get("exclude_keywords"))
        page_size = int(self.cfg.get("page_size", 50 if keywords else 20))
        begin_str = since.isoformat() if since else str(self.cfg.get("begin_time") or "2024-01-01")
        end_str = until.isoformat() if until else str(self.cfg.get("end_time") or "2026-12-31")
        default_max_pages = 40 if keywords else 50
        max_pages = int(params.get("max_pages") or self.cfg.get("max_pages", default_max_pages))
        if limit is not None and not keywords:
            page_size = min(page_size, max(limit, 5))
            max_pages = min(max_pages, max(1, (limit // page_size) + 2))

        seen_ids: set[str] = set()
        yielded = 0
        for spec in self._endpoint_specs():
            endpoint = str(spec["endpoint"])
            q_type = int(spec.get("q_type", 3))
            cat_tag = str(spec.get("category_tag") or self.cfg.get("category_tag") or "研报")

            for page in range(1, max_pages + 1):
                req_params: dict[str, Any] = {
                    "pageSize": page_size,
                    "pageNo": page,
                    "beginTime": begin_str,
                    "endTime": end_str,
                    "qType": q_type,
                    "fields": "",
                }
                if endpoint.endswith("/report/list"):
                    req_params.update(
                        {
                            "industryCode": "*",
                            "industry": "*",
                            "rating": "",
                            "ratingChange": "",
                        }
                    )
                data = self.http.get_json(
                    endpoint,
                    params=req_params,
                    headers={"Referer": "https://data.eastmoney.com/report/"},
                )
                rows = data.get("data") or []
                if not rows:
                    break
                hit_older_than_since = False
                for row in rows:
                    info_code = str(row.get("infoCode") or "")
                    encode_url = str(row.get("encodeUrl") or "")
                    rid = info_code or str(row.get("id") or "") or sha256_text(encode_url)[:16]
                    if rid in seen_ids:
                        continue
                    pub_dt, pub_date, pub_prec = _parse_iso_pub(str(row.get("publishDate") or ""))
                    if since and pub_date and pub_date < since.isoformat():
                        hit_older_than_since = True
                        break
                    if until and pub_date and pub_date > until.isoformat():
                        continue

                    if exclude_keywords and match_exclude_keywords(row, exclude_keywords):
                        continue

                    matched_kws: list[str] = []
                    if keywords:
                        matched_kws = match_report_keywords(row, keywords)
                        if not matched_kws:
                            continue

                    seen_ids.add(rid)
                    if encode_url:
                        detail_url = f"https://data.eastmoney.com/report/zw_macresearch.jshtml?encodeUrl={encode_url}"
                    elif info_code:
                        detail_url = f"https://data.eastmoney.com/report/zw_industry.jshtml?infocode={info_code}"
                    else:
                        detail_url = endpoint

                    org = str(row.get("orgSName") or row.get("orgName") or "").strip()
                    yield CandidateRef(
                        external_id=rid,
                        title=str(row.get("title") or "").strip(),
                        canonical_url=canonicalize_url(detail_url),
                        original_url=detail_url,
                        publish_datetime=pub_dt,
                        publish_date=pub_date,
                        publish_precision=pub_prec,
                        author_or_org=org,
                        extra={
                            "info_code": info_code,
                            "encode_url": encode_url,
                            "q_type": q_type,
                            "category_tag": cat_tag,
                            "matched_keywords": matched_kws,
                            "row": row,
                        },
                    )
                    yielded += 1
                    if limit and yielded >= limit and not keywords:
                        return
                if hit_older_than_since or len(rows) < page_size:
                    break

    def _resolve_pdf_url(self, candidate: CandidateRef) -> tuple[str, str]:
        """Resolve direct PDF URL from Eastmoney detail page (or infoCode pattern)."""
        info_code = str(candidate.extra.get("info_code") or "")
        detail_html = ""
        if candidate.original_url.startswith("https://data.eastmoney.com/"):
            resp = self.http.get(candidate.original_url)
            detail_html = resp.text
            matches = _PDF_DFCFW_RE.findall(detail_html)
            if matches:
                return matches[0], detail_html
        if info_code:
            return f"https://pdf.dfcfw.com/pdf/H3_{info_code}_1.pdf", detail_html
        return "", detail_html

    def fetch_one(self, candidate: CandidateRef) -> RawEnvelope:
        row = candidate.extra.get("row") or {}
        cat_tag = str(candidate.extra.get("category_tag") or self.cfg.get("category_tag") or "研报")
        matched_kws: list[str] = list(candidate.extra.get("matched_keywords") or [])
        meta_bytes = json.dumps(row, ensure_ascii=False, indent=2).encode("utf-8")
        tags = ["report", "eastmoney", cat_tag]
        ind_name = str(row.get("industryName") or "").strip()
        if ind_name:
            tags.append(ind_name)
        for kw in matched_kws:
            if kw and kw not in tags:
                tags.append(kw)

        if self.cfg.get("download_pdf", True):
            pdf_url, detail_html = self._resolve_pdf_url(candidate)
            if pdf_url:
                pdf_resp = self.http.get(pdf_url, check_robots=False)
                if pdf_resp.content[:5] == b"%PDF-":
                    return RawEnvelope(
                        source_type=self.source_type,
                        source_id=self.source_id,
                        source_name=self.source_name,
                        title=candidate.title,
                        payload=pdf_resp.content,
                        mime_type="application/pdf",
                        file_ext="pdf",
                        external_id=candidate.external_id,
                        dedup_key=candidate.dedup_key,
                        canonical_url=canonicalize_url(pdf_url),
                        original_url=candidate.original_url,
                        author_or_org=candidate.author_or_org,
                        publish_datetime=candidate.publish_datetime,
                        publish_date=candidate.publish_date,
                        publish_precision=candidate.publish_precision,
                        available_datetime=candidate.publish_datetime or now_iso(),
                        crawl_datetime=now_iso(),
                        search_text=f"{candidate.title} {candidate.author_or_org} {ind_name}".strip(),
                        tags=tags,
                        attachments=[
                            AttachmentInput(
                                kind="metadata",
                                filename=f"{candidate.external_id}.meta.json",
                                mime_type="application/json",
                                payload=meta_bytes,
                                source_url=candidate.original_url,
                            )
                        ],
                        source_meta={
                            "org_name": row.get("orgName") or candidate.author_or_org,
                            "researcher": row.get("researcher") or "",
                            "industry_name": ind_name,
                            "q_type": candidate.extra.get("q_type"),
                            "matched_keywords": matched_kws,
                            "pdf_url": pdf_url,
                        },
                        connector_id=self.connector_id,
                        auth_mode=self.auth_mode,
                        fetch_route=self.http.fetch_route(),
                        http_status=pdf_resp.status_code,
                    )

        return RawEnvelope(
            source_type=self.source_type,
            source_id=self.source_id,
            source_name=self.source_name,
            title=candidate.title,
            payload=meta_bytes,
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
            search_text=f"{candidate.title} {candidate.author_or_org}".strip(),
            tags=tags,
            source_meta=row,
            connector_id=self.connector_id,
            auth_mode=self.auth_mode,
            fetch_route=self.http.fetch_route(),
            warnings=["no_pdf_downloaded"],
        )


class CninfoAnnouncementConnector(BaseConnector):
    """CNINFO (巨潮资讯网) public bond & corporate announcements + direct PDF download."""

    connector_id = "cninfo_announcements"
    source_type = "report"

    def discover(
        self,
        *,
        since: date | None = None,
        until: date | None = None,
        limit: int | None = None,
        **params: Any,
    ) -> Iterator[CandidateRef]:
        endpoint = str(self.cfg["endpoint"])
        page_size = int(self.cfg.get("page_size", 20))
        if limit is not None:
            page_size = min(page_size, max(limit, 5))
        start_s = since.isoformat() if since else "2026-01-01"
        end_s = until.isoformat() if until else "2026-12-31"

        yielded = 0
        for page in range(1, 20):
            data = self.http.post_json(
                endpoint,
                data={
                    "pageNum": page,
                    "pageSize": page_size,
                    "column": str(self.cfg.get("column", "szse")),
                    "tabName": "fulltext",
                    "plate": "",
                    "stock": "",
                    "searchkey": str(self.cfg.get("search_key", "债券")),
                    "secid": "",
                    "category": "",
                    "trade": "",
                    "seDate": f"{start_s}~{end_s}",
                    "sortName": "",
                    "sortType": "",
                    "isHLtitle": "false",
                },
                headers={
                    "Referer": "http://www.cninfo.com.cn/new/commonUrl/pageOfSearch?url=disclosure/list/search"
                },
            )
            anns = data.get("announcements") or []
            if not anns:
                return
            for ann in anns:
                aid = str(ann.get("announcementId") or "")
                adj = str(ann.get("adjunctUrl") or "").lstrip("/")
                pdf_url = f"https://static.cninfo.com.cn/{adj}" if adj else ""
                title = _HTML_TAG_RE.sub("", str(ann.get("announcementTitle") or "")).strip()
                ts = ann.get("announcementTime")
                pub_dt, pub_date, pub_prec = "", "", "unknown"
                if ts:
                    dt = datetime.fromtimestamp(int(ts) / 1000.0, tz=CST)
                    pub_date = dt.date().isoformat()
                    if dt.hour == 0 and dt.minute == 0 and dt.second == 0:
                        pub_dt = pub_date
                        pub_prec = "day"
                    else:
                        pub_dt = dt.isoformat(timespec="seconds")
                        pub_prec = "second"
                yield CandidateRef(
                    external_id=aid or sha256_text(pdf_url)[:16],
                    title=title,
                    canonical_url=canonicalize_url(pdf_url),
                    original_url=pdf_url,
                    publish_datetime=pub_dt,
                    publish_date=pub_date,
                    publish_precision=pub_prec,
                    author_or_org=str(ann.get("secName") or "").strip(),
                    extra={"sec_code": ann.get("secCode", ""), "row": ann},
                )
                yielded += 1
                if limit and yielded >= limit:
                    return
            if len(anns) < page_size:
                return

    def fetch_one(self, candidate: CandidateRef) -> RawEnvelope:
        row = candidate.extra.get("row") or {}
        meta_bytes = json.dumps(row, ensure_ascii=False, indent=2).encode("utf-8")
        if self.cfg.get("download_pdf", True) and candidate.original_url.lower().endswith(".pdf"):
            resp = self.http.get(candidate.original_url, check_robots=False)
            if resp.content[:5] == b"%PDF-":
                return RawEnvelope(
                    source_type=self.source_type,
                    source_id=self.source_id,
                    source_name=self.source_name,
                    title=candidate.title,
                    payload=resp.content,
                    mime_type="application/pdf",
                    file_ext="pdf",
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
                    search_text=f"{candidate.author_or_org} {candidate.title}".strip(),
                    tags=["report", "announcement", "cninfo"],
                    attachments=[
                        AttachmentInput(
                            kind="metadata",
                            filename=f"{candidate.external_id}.meta.json",
                            mime_type="application/json",
                            payload=meta_bytes,
                        )
                    ],
                    source_meta={"sec_code": candidate.extra.get("sec_code", "")},
                    connector_id=self.connector_id,
                    auth_mode=self.auth_mode,
                    fetch_route=self.http.fetch_route(),
                    http_status=resp.status_code,
                )

        return RawEnvelope(
            source_type=self.source_type,
            source_id=self.source_id,
            source_name=self.source_name,
            title=candidate.title,
            payload=meta_bytes,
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
            search_text=f"{candidate.author_or_org} {candidate.title}".strip(),
            tags=["report", "announcement", "cninfo"],
            source_meta=row,
            connector_id=self.connector_id,
            auth_mode=self.auth_mode,
            fetch_route=self.http.fetch_route(),
        )


class SseBondAnnouncementConnector(BaseConnector):
    """Shanghai Stock Exchange (上交所) public bond announcements JSON API."""

    connector_id = "sse_bonds"
    source_type = "report"

    def discover(
        self,
        *,
        since: date | None = None,
        until: date | None = None,
        limit: int | None = None,
        **params: Any,
    ) -> Iterator[CandidateRef]:
        endpoint = str(self.cfg["endpoint"])
        page_size = int(self.cfg.get("page_size", 20))
        if limit is not None:
            page_size = min(page_size, max(limit, 5))

        data = self.http.get_json(
            endpoint,
            params={
                "sqlId": str(self.cfg.get("sql_id", "COMMON_SSE_ZQ_ZQLB_GG_L")),
                "isPagination": "true",
                "pageHelp.pageSize": page_size,
                "pageHelp.pageNo": 1,
            },
            headers={"Referer": "https://www.sse.com.cn/"},
        )
        rows = data.get("result") or (data.get("pageHelp") or {}).get("data") or []
        yielded = 0
        for row in rows:
            raw_url = str(row.get("URL") or row.get("url") or "")
            if raw_url and raw_url.startswith("/"):
                raw_url = f"https://www.sse.com.cn{raw_url}"
            title = str(row.get("TITLE") or row.get("title") or "").strip()
            pub_date = str(row.get("SSEDATE") or row.get("BULLETIN_DATE") or "")[:10]
            if since and pub_date and pub_date < since.isoformat():
                continue
            if until and pub_date and pub_date > until.isoformat():
                continue
            eid = str(row.get("BULLETIN_ID") or row.get("SECURITY_CODE") or sha256_text(raw_url or title)[:16])
            yield CandidateRef(
                external_id=eid,
                title=title or eid,
                canonical_url=canonicalize_url(raw_url),
                original_url=raw_url,
                publish_datetime=pub_date,
                publish_date=pub_date,
                publish_precision="day" if pub_date else "unknown",
                author_or_org="上海证券交易所",
                extra={"row": row},
            )
            yielded += 1
            if limit and yielded >= limit:
                return

    def fetch_one(self, candidate: CandidateRef) -> RawEnvelope:
        row = candidate.extra.get("row") or {}
        meta_bytes = json.dumps(row, ensure_ascii=False, indent=2).encode("utf-8")
        if candidate.original_url.lower().endswith(".pdf"):
            resp = self.http.get(
                candidate.original_url,
                headers={"Referer": "https://www.sse.com.cn/"},
                check_robots=False,
            )
            if resp.content[:5] == b"%PDF-":
                return RawEnvelope(
                    source_type=self.source_type,
                    source_id=self.source_id,
                    source_name=self.source_name,
                    title=candidate.title,
                    payload=resp.content,
                    mime_type="application/pdf",
                    file_ext="pdf",
                    external_id=candidate.external_id,
                    dedup_key=candidate.dedup_key,
                    canonical_url=candidate.canonical_url,
                    original_url=candidate.original_url,
                    author_or_org="上海证券交易所",
                    publish_datetime=candidate.publish_datetime,
                    publish_date=candidate.publish_date,
                    publish_precision=candidate.publish_precision,
                    available_datetime=candidate.publish_datetime or now_iso(),
                    crawl_datetime=now_iso(),
                    search_text=candidate.title,
                    tags=["report", "bond", "sse"],
                    attachments=[
                        AttachmentInput(
                            kind="metadata",
                            filename=f"{candidate.external_id}.meta.json",
                            mime_type="application/json",
                            payload=meta_bytes,
                        )
                    ],
                    connector_id=self.connector_id,
                    auth_mode=self.auth_mode,
                    fetch_route=self.http.fetch_route(),
                    http_status=resp.status_code,
                )

        return RawEnvelope(
            source_type=self.source_type,
            source_id=self.source_id,
            source_name=self.source_name,
            title=candidate.title,
            payload=meta_bytes,
            mime_type="application/json",
            file_ext="json",
            external_id=candidate.external_id,
            dedup_key=candidate.dedup_key,
            canonical_url=candidate.canonical_url,
            original_url=candidate.original_url,
            author_or_org="上海证券交易所",
            publish_datetime=candidate.publish_datetime,
            publish_date=candidate.publish_date,
            publish_precision=candidate.publish_precision,
            available_datetime=candidate.publish_datetime or now_iso(),
            crawl_datetime=now_iso(),
            search_text=candidate.title,
            tags=["report", "bond", "sse"],
            source_meta=row,
            connector_id=self.connector_id,
            auth_mode=self.auth_mode,
            fetch_route=self.http.fetch_route(),
        )


class GlobalCentralBankRssConnector(BaseConnector):
    """Fed / ECB / BIS research papers, speeches, and monetary press RSS connector."""

    connector_id = "global_cb_rss"
    source_type = "report"

    @staticmethod
    def _parse_entry_time(entry: Any) -> tuple[str, str, PublishPrecision]:
        for key in ("published", "updated", "dc_date"):
            raw = entry.get(key)
            if not raw:
                continue
            try:
                dt = parsedate_to_datetime(str(raw))
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
                dt_cn = dt.astimezone(CST)
                return dt_cn.isoformat(timespec="seconds"), dt_cn.date().isoformat(), "second"
            except (TypeError, ValueError):
                pass
            m = re.match(r"(\d{4}-\d{2}-\d{2})(?:[T\s](\d{2}:\d{2}:\d{2}))?", str(raw))
            if m:
                if m.group(2):
                    return f"{m.group(1)}T{m.group(2)}+00:00", m.group(1), "second"
                return m.group(1), m.group(1), "day"
        parsed_struct = entry.get("published_parsed") or entry.get("updated_parsed")
        if parsed_struct:
            dt = datetime(*parsed_struct[:6], tzinfo=timezone.utc).astimezone(CST)
            return dt.isoformat(timespec="seconds"), dt.date().isoformat(), "second"
        return "", "", "unknown"

    def discover(
        self,
        *,
        since: date | None = None,
        until: date | None = None,
        limit: int | None = None,
        **params: Any,
    ) -> Iterator[CandidateRef]:
        feeds = self.cfg.get("feeds") or []
        org_name = str(self.cfg.get("org_name") or self.source_name)
        seen: set[str] = set()
        yielded = 0
        for feed_url in feeds:
            resp = self.http.get(str(feed_url))
            parsed = feedparser.parse(resp.content)
            for entry in parsed.entries:
                link = canonicalize_url(str(entry.get("link") or ""))
                eid = str(entry.get("id") or link)
                if not eid or eid in seen:
                    continue
                seen.add(eid)
                pub_dt, pub_date, pub_prec = self._parse_entry_time(entry)
                if since and pub_date and pub_date < since.isoformat():
                    continue
                if until and pub_date and pub_date > until.isoformat():
                    continue
                title = str(entry.get("title") or "").strip()
                summary = BeautifulSoup(str(entry.get("summary") or ""), "lxml").get_text(" ", strip=True)
                yield CandidateRef(
                    external_id=sha256_text(eid)[:16],
                    title=title,
                    canonical_url=link,
                    original_url=str(entry.get("link") or ""),
                    publish_datetime=pub_dt,
                    publish_date=pub_date,
                    publish_precision=pub_prec,
                    author_or_org=str(entry.get("author") or org_name).strip(),
                    extra={
                        "feed_url": feed_url,
                        "summary": summary,
                        "raw_entry": {
                            "id": str(entry.get("id") or ""),
                            "title": title,
                            "link": str(entry.get("link") or ""),
                            "published": str(entry.get("published") or entry.get("updated") or ""),
                            "summary": summary,
                        },
                    },
                )
                yielded += 1
                if limit and yielded >= limit:
                    return

    def fetch_one(self, candidate: CandidateRef) -> RawEnvelope:
        raw_entry = candidate.extra.get("raw_entry") or {}
        summary = str(candidate.extra.get("summary") or "")
        return RawEnvelope(
            source_type=self.source_type,
            source_id=self.source_id,
            source_name=self.source_name,
            title=candidate.title,
            payload=json.dumps(raw_entry, ensure_ascii=False, indent=2).encode("utf-8"),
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
            search_text=f"{candidate.title}\n{summary}".strip(),
            tags=["report", "global_cb", self.source_id],
            source_meta={"feed_url": candidate.extra.get("feed_url", "")},
            connector_id=self.connector_id,
            auth_mode=self.auth_mode,
            fetch_route=self.http.fetch_route(),
            http_status=200,
        )


class LocalInboxConnector(BaseConnector):
    """Local research drop-box scanner (PDF/MD/TXT/XLSX/CSV) with dirty suffix cleanup & SHA-256 dedup."""

    connector_id = "local_inbox"
    source_type = "report"
    auth_mode = "local_fs"
    incremental_mode = "full_scan"

    def _inbox_path(self, override: str | Path | None = None) -> Path:
        if override:
            return Path(override).expanduser().resolve()
        return self.hub_cfg.inbox_dir

    def discover(
        self,
        *,
        since: date | None = None,
        until: date | None = None,
        limit: int | None = None,
        **params: Any,
    ) -> Iterator[CandidateRef]:
        root = self._inbox_path(params.get("inbox_path"))
        if not root.is_dir():
            return
        allowed_exts = {e.lower().lstrip(".") for e in (self.cfg.get("extensions") or ["pdf", "md", "txt", "xlsx", "csv"])}
        files = sorted(
            (p for p in root.rglob("*") if p.is_file() and not p.name.startswith(".") and p.suffix.lower().lstrip(".") in allowed_exts),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        yielded = 0
        for fp in files:
            sha = sha256_file(fp)
            parsed = parse_inbox_filename(fp.name)
            pub_date = parsed["publish_date"]
            if since and pub_date and pub_date < since.isoformat():
                continue
            if until and pub_date and pub_date > until.isoformat():
                continue
            yield CandidateRef(
                external_id=sha[:16],
                dedup_key=f"{self.source_id}:{sha}",
                title=parsed["title"],
                canonical_url=f"file://sha256/{sha}",
                original_url=str(fp),
                publish_datetime=pub_date,
                publish_date=pub_date,
                publish_precision="day" if pub_date else "unknown",
                author_or_org=parsed["author_or_org"],
                extra={
                    "file_path": str(fp),
                    "file_name": fp.name,
                    "file_ext": fp.suffix.lower().lstrip("."),
                    "sha256": sha,
                },
            )
            yielded += 1
            if limit and yielded >= limit:
                return

    def fetch_one(self, candidate: CandidateRef) -> RawEnvelope:
        fp = Path(candidate.extra["file_path"])
        ext = str(candidate.extra["file_ext"])
        mime, _ = mimetypes.guess_type(fp.name)
        mime = mime or {
            "pdf": "application/pdf",
            "md": "text/markdown",
            "txt": "text/plain",
            "csv": "text/csv",
            "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        }.get(ext, "application/octet-stream")

        search_text = f"{candidate.author_or_org} {candidate.title}".strip()
        if ext in ("md", "txt"):
            try:
                search_text = fp.read_text(encoding="utf-8", errors="ignore")[:8000]
            except OSError:
                pass

        return RawEnvelope(
            source_type=self.source_type,
            source_id=self.source_id,
            source_name=self.source_name,
            title=candidate.title,
            payload=fp,  # Zero-copy Path handoff to Module 2
            mime_type=mime,
            file_ext=ext,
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
            search_text=search_text,
            tags=["report", "local_inbox", ext],
            source_meta={"original_filename": candidate.extra.get("file_name", fp.name)},
            connector_id=self.connector_id,
            auth_mode=self.auth_mode,
            fetch_route="local_fs",
        )


def parse_arxiv_atom_feed(xml_text: str) -> list[dict[str, Any]]:
    """Pure parser for arXiv Atom API XML responses."""
    parsed = feedparser.parse(xml_text or "")
    out: list[dict[str, Any]] = []
    for entry in parsed.entries:
        raw_id = str(getattr(entry, "id", "") or "").strip()
        m = re.search(r"/abs/([^\s/?#]+)$", raw_id)
        arxiv_id = m.group(1) if m else sha256_text(raw_id or str(getattr(entry, "title", "")))[:16]
        arxiv_base_id = re.sub(r"v\d+$", "", arxiv_id)
        title = re.sub(r"\s+", " ", str(getattr(entry, "title", "") or "")).strip()
        if not title:
            continue
        summary = re.sub(r"\s+", " ", str(getattr(entry, "summary", "") or "")).strip()
        authors = [str(a.get("name") or "").strip() for a in getattr(entry, "authors", []) if a.get("name")]
        cats = [str(t.get("term") or "").strip() for t in getattr(entry, "tags", []) if t.get("term")]
        pdf_url = ""
        for lnk in getattr(entry, "links", []):
            if lnk.get("type") == "application/pdf" or str(lnk.get("title") or "").lower() == "pdf":
                pdf_url = str(lnk.get("href") or "").strip()
                break
        if not pdf_url and arxiv_id:
            pdf_url = f"https://arxiv.org/pdf/{arxiv_id}.pdf"
        pub_raw = str(getattr(entry, "published", "") or getattr(entry, "updated", "") or "")
        pub_dt, pub_date, pub_prec = _parse_iso_pub(pub_raw)
        out.append(
            {
                "arxiv_id": arxiv_id,
                "arxiv_base_id": arxiv_base_id,
                "title": title,
                "summary": summary,
                "authors": authors,
                "categories": cats,
                "abs_url": raw_id or f"https://arxiv.org/abs/{arxiv_id}",
                "pdf_url": pdf_url,
                "publish_datetime": pub_dt,
                "publish_date": pub_date,
                "publish_precision": pub_prec,
            }
        )
    return out


class ArxivPaperConnector(BaseConnector):
    """Official arXiv public Atom API connector (e.g. q-fin.TR / q-fin.ST microstructure PDFs)."""

    connector_id = "arxiv_papers"
    source_type = "report"
    auth_mode = "none"
    incremental_mode = "full_scan"

    def discover(
        self,
        *,
        since: date | None = None,
        until: date | None = None,
        limit: int | None = None,
        **params: Any,
    ) -> Iterator[CandidateRef]:
        endpoint = str(self.cfg.get("endpoint") or "https://export.arxiv.org/api/query")
        id_list = params.get("id_list")
        if isinstance(id_list, (list, tuple, set)):
            id_list = ",".join(str(x).strip() for x in id_list if str(x).strip())
        if id_list:
            req_params: dict[str, Any] = {"id_list": str(id_list)}
        else:
            search_query = str(params.get("search_query") or self.cfg.get("search_query") or "cat:q-fin.TR")
            max_results = int(limit or self.cfg.get("max_results") or 20)
            req_params = {
                "search_query": search_query,
                "start": int(params.get("start") or 0),
                "max_results": min(max_results * 2, 100),
                "sortBy": str(params.get("sort_by") or self.cfg.get("sort_by") or "submittedDate"),
                "sortOrder": "descending",
            }
        resp = self.http.get(
            endpoint,
            params=req_params,
            check_robots=False,
        )
        items = parse_arxiv_atom_feed(resp.text)
        yielded = 0
        for it in items:
            pub_date = it["publish_date"]
            if since and pub_date and pub_date < since.isoformat():
                continue
            if until and pub_date and pub_date > until.isoformat():
                continue
            yield CandidateRef(
                external_id=it["arxiv_base_id"],
                dedup_key=f"{self.source_id}:{it['arxiv_base_id']}",
                title=it["title"],
                canonical_url=canonicalize_url(it["abs_url"]),
                original_url=it["abs_url"],
                publish_datetime=it["publish_datetime"],
                publish_date=pub_date,
                publish_precision=it["publish_precision"],
                author_or_org=", ".join(it["authors"][:4]) or "arXiv",
                extra=it,
            )
            yielded += 1
            if limit and yielded >= limit:
                return

    def fetch_one(self, candidate: CandidateRef) -> RawEnvelope:
        it = candidate.extra
        pdf_url = str(it.get("pdf_url") or "")
        download_pdf = bool(self.cfg.get("download_pdf", True))
        pdf_bytes: bytes | None = None
        if download_pdf and pdf_url:
            try:
                r = self.http.get(pdf_url, check_robots=False)
                if r.content[:5] == b"%PDF-":
                    pdf_bytes = r.content
            except Exception:
                pdf_bytes = None

        md_text = (
            f"# {candidate.title}\n\n"
            f"- **arXiv ID**: {it.get('arxiv_id')}\n"
            f"- **Authors**: {', '.join(it.get('authors') or [])}\n"
            f"- **Categories**: {', '.join(it.get('categories') or [])}\n"
            f"- **Published**: {candidate.publish_date}\n"
            f"- **URL**: {candidate.original_url}\n\n"
            f"## Abstract\n\n{it.get('summary') or ''}\n"
        )
        tags = ["report", "arxiv", "microstructure", *(it.get("categories") or [])[:4]]
        search_text = f"{candidate.title}\n{candidate.author_or_org}\n{it.get('summary') or ''}"[:12000]

        if pdf_bytes:
            return RawEnvelope(
                source_type=self.source_type,
                source_id=self.source_id,
                source_name=self.source_name,
                title=candidate.title,
                payload=pdf_bytes,
                mime_type="application/pdf",
                file_ext="pdf",
                external_id=candidate.external_id,
                dedup_key=candidate.dedup_key,
                canonical_url=candidate.canonical_url,
                original_url=pdf_url or candidate.original_url,
                author_or_org=candidate.author_or_org,
                publish_datetime=candidate.publish_datetime,
                publish_date=candidate.publish_date,
                publish_precision=candidate.publish_precision,
                available_datetime=candidate.publish_datetime or now_iso(),
                crawl_datetime=now_iso(),
                search_text=search_text,
                tags=tags,
                attachments=[
                    AttachmentInput(
                        kind="supplement",
                        filename=f"{candidate.external_id}.abstract.md",
                        mime_type="text/markdown",
                        payload=md_text.encode("utf-8"),
                        source_url=candidate.original_url,
                    )
                ],
                source_meta={
                    "language": "en",
                    "arxiv_id": it.get("arxiv_id"),
                    "categories": it.get("categories") or [],
                    "authors": it.get("authors") or [],
                },
                connector_id=self.connector_id,
                auth_mode=self.auth_mode,
                fetch_route=self.http.fetch_route(),
            )

        return RawEnvelope(
            source_type=self.source_type,
            source_id=self.source_id,
            source_name=self.source_name,
            title=candidate.title,
            payload=md_text.encode("utf-8"),
            mime_type="text/markdown",
            file_ext="md",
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
            search_text=search_text,
            tags=tags,
            source_meta={"language": "en", "arxiv_id": it.get("arxiv_id"), "categories": it.get("categories") or []},
            connector_id=self.connector_id,
            auth_mode=self.auth_mode,
            fetch_route=self.http.fetch_route(),
            warnings=["pdf_unavailable_fallback_abstract"],
        )
