"""Tier 1-C: 7x24 High-Frequency Financial News Flash connectors (5 live-verified sources).

All 5 connectors honestly emit second-precision PIT timestamps (`publish_precision="second"`).
"""

from __future__ import annotations

import hashlib
import json
import re
import time
from datetime import date, datetime, timedelta, timezone
from typing import Any, Iterator

from research_hub.collectors.core.base import BaseConnector, CandidateRef
from research_hub.common.contracts import RawEnvelope
from research_hub.common.utils import canonicalize_url, now_iso, sha256_text

CST = timezone(timedelta(hours=8))
_TAG_RE = re.compile(r"<[^>]+>")


def _ts_to_iso(ts: int | float) -> tuple[str, str]:
    dt = datetime.fromtimestamp(float(ts), tz=CST)
    return dt.isoformat(timespec="seconds"), dt.date().isoformat()


def _parse_cn_datetime(raw: str) -> tuple[str, str]:
    s = (raw or "").strip()
    m = re.match(r"(\d{4}-\d{2}-\d{2})[T\s](\d{2}:\d{2}:\d{2})", s)
    if m:
        return f"{m.group(1)}T{m.group(2)}+08:00", m.group(1)
    m2 = re.match(r"(\d{4}-\d{2}-\d{2})", s)
    if m2:
        return m2.group(1), m2.group(1)
    return "", ""


def _strip_tags(text: str) -> str:
    return _TAG_RE.sub("", str(text or "")).strip()


def cls_sign(params: dict[str, Any]) -> str:
    """Compute public CLS web query signature: md5(sha1(sorted_querystring))."""
    qs = "&".join(f"{k}={params[k]}" for k in sorted(params))
    return hashlib.md5(hashlib.sha1(qs.encode("utf-8")).hexdigest().encode("utf-8")).hexdigest()


class _BaseNewsFlashConnector(BaseConnector):
    source_type = "news"

    def fetch_one(self, candidate: CandidateRef) -> RawEnvelope:
        item = candidate.extra.get("raw_item") or {}
        content_text = str(candidate.extra.get("content_text") or "").strip()
        tags = ["news", self.source_id]
        extra_tags = candidate.extra.get("tags") or []
        for t in extra_tags:
            if t and t not in tags:
                tags.append(str(t))

        return RawEnvelope(
            source_type=self.source_type,
            source_id=self.source_id,
            source_name=self.source_name,
            title=candidate.title or content_text[:80],
            payload=json.dumps(item, ensure_ascii=False, indent=2).encode("utf-8"),
            mime_type="application/json",
            file_ext="json",
            external_id=candidate.external_id,
            dedup_key=candidate.dedup_key,
            canonical_url=candidate.canonical_url,
            original_url=candidate.original_url,
            author_or_org=candidate.author_or_org or self.source_name,
            publish_datetime=candidate.publish_datetime,
            publish_date=candidate.publish_date,
            publish_precision=candidate.publish_precision,
            available_datetime=candidate.publish_datetime or now_iso(),
            crawl_datetime=now_iso(),
            search_text=f"{candidate.title}\n{content_text}".strip(),
            tags=tags,
            source_meta={"channel": candidate.extra.get("channel", "")},
            connector_id=self.connector_id,
            auth_mode=self.auth_mode,
            fetch_route=self.http.fetch_route(),
            http_status=200,
        )


class ClsTelegraphConnector(_BaseNewsFlashConnector):
    """CLS (财联社) 7x24 Telegraph via /v1/roll/get_roll_list."""

    connector_id = "cls_telegraph"

    def discover(
        self,
        *,
        since: date | None = None,
        until: date | None = None,
        limit: int | None = None,
        **params: Any,
    ) -> Iterator[CandidateRef]:
        endpoint = str(self.cfg["endpoint"])
        rn = min(int(self.cfg.get("page_size", 20)), max(limit or 20, 5))
        q = {"app": "CailianpressWeb", "os": "web", "rn": str(rn), "sv": "8.4.6"}
        q["sign"] = cls_sign(q)
        data = self.http.get_json(endpoint, params=q)
        rows = (data.get("data") or {}).get("roll_data") or []
        yielded = 0
        for row in rows:
            cid = str(row.get("id") or "")
            ctime = row.get("ctime")
            pub_dt, pub_date = _ts_to_iso(ctime) if ctime else ("", "")
            if since and pub_date and pub_date < since.isoformat():
                return
            if until and pub_date and pub_date > until.isoformat():
                continue
            content = _strip_tags(row.get("content") or row.get("brief") or "")
            title = _strip_tags(row.get("title") or "") or content[:60]
            share_url = str(row.get("shareurl") or f"https://www.cls.cn/detail/{cid}")
            subjects = [s.get("subject_name", "") for s in (row.get("subjects") or []) if isinstance(s, dict)]
            yield CandidateRef(
                external_id=cid or sha256_text(content)[:16],
                title=title,
                canonical_url=canonicalize_url(share_url),
                original_url=share_url,
                publish_datetime=pub_dt,
                publish_date=pub_date,
                publish_precision="second" if pub_dt else "unknown",
                author_or_org="财联社",
                extra={"content_text": content, "raw_item": row, "tags": subjects},
            )
            yielded += 1
            if limit and yielded >= limit:
                return


class WscnLivesConnector(_BaseNewsFlashConnector):
    """WallstreetCN (华尔街见闻) 7x24 live flash across global / bond / a-stock channels (direct)."""

    connector_id = "wscn_lives"
    incremental_mode = "full_scan"

    def discover(
        self,
        *,
        since: date | None = None,
        until: date | None = None,
        limit: int | None = None,
        **params: Any,
    ) -> Iterator[CandidateRef]:
        endpoint = str(self.cfg["endpoint"])
        channels = self.cfg.get("channels") or ["global-channel", "bond-channel", "a-stock-channel"]
        page_size = min(int(self.cfg.get("page_size", 20)), max(limit or 20, 5))
        seen: set[str] = set()
        yielded = 0
        for ch in channels:
            data = self.http.get_json(endpoint, params={"channel": ch, "client": "pc", "limit": page_size})
            items = (data.get("data") or {}).get("items") or []
            for item in items:
                iid = str(item.get("id") or "")
                if not iid or iid in seen:
                    continue
                seen.add(iid)
                ts = item.get("display_time")
                pub_dt, pub_date = _ts_to_iso(ts) if ts else ("", "")
                if since and pub_date and pub_date < since.isoformat():
                    continue
                if until and pub_date and pub_date > until.isoformat():
                    continue
                content = _strip_tags(item.get("content_text") or item.get("content") or "")
                title = _strip_tags(item.get("title") or "") or content[:60]
                uri = str(item.get("uri") or f"https://wallstreetcn.com/livenews/{iid}")
                yield CandidateRef(
                    external_id=iid,
                    title=title,
                    canonical_url=canonicalize_url(uri),
                    original_url=uri,
                    publish_datetime=pub_dt,
                    publish_date=pub_date,
                    publish_precision="second" if pub_dt else "unknown",
                    author_or_org="华尔街见闻",
                    extra={"content_text": content, "raw_item": item, "channel": ch, "tags": [ch]},
                )
                yielded += 1
                if limit and yielded >= limit:
                    return


class Jin10FlashConnector(_BaseNewsFlashConnector):
    """Jin10 (金十数据) 7x24 macro/bond/FX flash."""

    connector_id = "jin10_flash"
    _HEADERS = {
        "x-app-id": "bVBF4FyRTn5NJF5n",
        "x-version": "1.0.0",
        "Origin": "https://www.jin10.com",
        "Referer": "https://www.jin10.com/",
    }

    def discover(
        self,
        *,
        since: date | None = None,
        until: date | None = None,
        limit: int | None = None,
        **params: Any,
    ) -> Iterator[CandidateRef]:
        endpoint = str(self.cfg["endpoint"])
        ch = str(self.cfg.get("channel", "-8200"))
        data = self.http.get_json(endpoint, params={"channel": ch, "vip": "1"}, headers=self._HEADERS)
        rows = data.get("data") or []
        yielded = 0
        for row in rows:
            fid = str(row.get("id") or "")
            d_obj = row.get("data") or {}
            content = _strip_tags(d_obj.get("content") or d_obj.get("title") or "")
            if not content:
                continue
            pub_dt, pub_date = _parse_cn_datetime(str(row.get("time") or ""))
            if since and pub_date and pub_date < since.isoformat():
                return
            if until and pub_date and pub_date > until.isoformat():
                continue
            title = _strip_tags(d_obj.get("title") or "") or content[:60]
            url = f"https://flash.jin10.com/detail/{fid}" if fid else endpoint
            yield CandidateRef(
                external_id=fid or sha256_text(content)[:16],
                title=title,
                canonical_url=canonicalize_url(url),
                original_url=url,
                publish_datetime=pub_dt,
                publish_date=pub_date,
                publish_precision="second" if len(pub_dt) > 10 else ("day" if pub_dt else "unknown"),
                author_or_org="金十数据",
                extra={"content_text": content, "raw_item": row, "tags": row.get("tags") or []},
            )
            yielded += 1
            if limit and yielded >= limit:
                return


class Eastmoney724Connector(_BaseNewsFlashConnector):
    """Eastmoney 7x24 fast financial news."""

    connector_id = "eastmoney_724"

    def discover(
        self,
        *,
        since: date | None = None,
        until: date | None = None,
        limit: int | None = None,
        **params: Any,
    ) -> Iterator[CandidateRef]:
        endpoint = str(self.cfg["endpoint"])
        page_size = min(int(self.cfg.get("page_size", 20)), max(limit or 20, 5))
        data = self.http.get_json(
            endpoint,
            params={
                "client": "web",
                "biz": "web_724",
                "fastColumn": str(self.cfg.get("fast_column", "102")),
                "sortEnd": "",
                "pageSize": page_size,
                "req_trace": int(time.time() * 1000),
            },
        )
        rows = (data.get("data") or {}).get("fastNewsList") or []
        yielded = 0
        for row in rows:
            code = str(row.get("code") or "")
            pub_dt, pub_date = _parse_cn_datetime(str(row.get("showTime") or ""))
            if since and pub_date and pub_date < since.isoformat():
                return
            if until and pub_date and pub_date > until.isoformat():
                continue
            title = _strip_tags(row.get("title") or "")
            summary = _strip_tags(row.get("summary") or title)
            url = f"https://finance.eastmoney.com/a/{code}.html" if code else endpoint
            yield CandidateRef(
                external_id=code or sha256_text(summary)[:16],
                title=title or summary[:60],
                canonical_url=canonicalize_url(url),
                original_url=url,
                publish_datetime=pub_dt,
                publish_date=pub_date,
                publish_precision="second" if len(pub_dt) > 10 else ("day" if pub_dt else "unknown"),
                author_or_org="东方财富",
                extra={"content_text": summary, "raw_item": row},
            )
            yielded += 1
            if limit and yielded >= limit:
                return


class Sina724Connector(_BaseNewsFlashConnector):
    """Sina Finance 7x24 live feed (zhibo_id=152)."""

    connector_id = "sina_724"

    def discover(
        self,
        *,
        since: date | None = None,
        until: date | None = None,
        limit: int | None = None,
        **params: Any,
    ) -> Iterator[CandidateRef]:
        endpoint = str(self.cfg["endpoint"])
        page_size = min(int(self.cfg.get("page_size", 20)), max(limit or 20, 5))
        data = self.http.get_json(
            endpoint,
            params={
                "page": 1,
                "page_size": page_size,
                "zhibo_id": int(self.cfg.get("zhibo_id", 152)),
                "tag_id": 0,
                "dire": "f",
                "dpc": 1,
            },
        )
        rows = (((data.get("result") or {}).get("data") or {}).get("feed") or {}).get("list") or []
        yielded = 0
        for row in rows:
            sid = str(row.get("id") or "")
            pub_dt, pub_date = _parse_cn_datetime(str(row.get("create_time") or ""))
            if since and pub_date and pub_date < since.isoformat():
                return
            if until and pub_date and pub_date > until.isoformat():
                continue
            content = _strip_tags(row.get("rich_text") or "")
            url = str(row.get("docurl") or f"https://finance.sina.com.cn/7x24/{sid}")
            tags = [t.get("name", "") for t in (row.get("tag") or []) if isinstance(t, dict)]
            yield CandidateRef(
                external_id=sid or sha256_text(content)[:16],
                title=content[:60],
                canonical_url=canonicalize_url(url),
                original_url=url,
                publish_datetime=pub_dt,
                publish_date=pub_date,
                publish_precision="second" if len(pub_dt) > 10 else ("day" if pub_dt else "unknown"),
                author_or_org="新浪财经",
                extra={"content_text": content, "raw_item": row, "tags": tags},
            )
            yielded += 1
            if limit and yielded >= limit:
                return
