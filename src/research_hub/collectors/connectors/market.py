"""Tier 1-D: High-frequency market timeseries & public macro/rate datasets (5 live-verified sources).

All connectors emit `source_type="market_data"`, `write_mode="snapshot_replace"`,
and clean `dataset_name` so Module 2 organizes them deterministically.
"""

from __future__ import annotations

import csv
import io
import json
import re
from datetime import date
from typing import Any, Iterator

from research_hub.collectors.core.base import BaseConnector, CandidateRef
from research_hub.common.contracts import PublishPrecision, RawEnvelope
from research_hub.common.utils import canonicalize_url, now_iso

_KLT_MAP = {
    "1m": "1",
    "5m": "5",
    "15m": "15",
    "30m": "30",
    "60m": "60",
    "1d": "101",
    "1w": "102",
    "1M": "103",
}


def parse_eastmoney_klines_to_csv(klines: list[str]) -> tuple[str, str, str]:
    """Convert Eastmoney kline strings into clean CSV + (first_ts, last_ts)."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["datetime", "open", "close", "high", "low", "volume", "amount"])
    first_ts = ""
    last_ts = ""
    for line in klines:
        parts = [p.strip() for p in str(line).split(",")]
        if len(parts) < 7:
            continue
        if not first_ts:
            first_ts = parts[0]
        last_ts = parts[0]
        writer.writerow(parts[:7])
    return buf.getvalue(), first_ts, last_ts


def parse_sina_jsonp_bars_to_csv(jsonp_text: str) -> tuple[str, int, str]:
    """Strip Sina JSONP wrapper and convert minute OHLCV bars to clean CSV."""
    m = re.search(r"(\[\s*\{.*\}\s*\])", jsonp_text, re.DOTALL)
    if not m:
        return "", 0, ""
    rows = json.loads(m.group(1))
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["datetime", "open", "high", "low", "close", "volume", "position"])
    last_ts = ""
    for row in rows:
        dt = str(row.get("d") or "")
        last_ts = dt or last_ts
        writer.writerow(
            [
                dt,
                row.get("o", ""),
                row.get("h", ""),
                row.get("l", ""),
                row.get("c", ""),
                row.get("v", ""),
                row.get("p", ""),
            ]
        )
    return buf.getvalue(), len(rows), last_ts


def _normalize_bar_pub(ts: str) -> tuple[str, str, PublishPrecision]:
    s = (ts or "").strip()
    if len(s) >= 19 and s[10] in (" ", "T"):
        return f"{s[:10]}T{s[11:19]}+08:00", s[:10], "second"
    if len(s) == 16 and s[10] in (" ", "T"):
        return f"{s[:10]}T{s[11:16]}:00+08:00", s[:10], "minute"
    if len(s) >= 10:
        return s[:10], s[:10], "day"
    return "", "", "unknown"


class EastmoneyKlineConnector(BaseConnector):
    """Eastmoney push2his high-frequency (1m/5m/1d) K-line for CFFEX Treasury Futures, Bond ETFs, Indices."""

    connector_id = "eastmoney_kline"
    source_type = "market_data"
    incremental_mode = "snapshot_replace"

    def discover(
        self,
        *,
        since: date | None = None,
        until: date | None = None,
        limit: int | None = None,
        **params: Any,
    ) -> Iterator[CandidateRef]:
        instruments = self.cfg.get("instruments") or []
        req_freq = params.get("freq")
        req_symbol = params.get("symbol")
        today_s = date.today().isoformat()

        yielded = 0
        for inst in instruments:
            secid = str(inst["secid"])
            sym = str(inst["symbol"])
            name = str(inst.get("name") or sym)
            if req_symbol and sym != req_symbol and secid != req_symbol:
                continue
            for freq in inst.get("freqs") or ["5m"]:
                if req_freq and freq != req_freq:
                    continue
                yield CandidateRef(
                    external_id=f"{sym}_{freq}_{today_s}",
                    dedup_key=f"{self.source_id}:{secid}:{freq}:{today_s}",
                    title=f"{name} ({sym}) {freq} K线快照",
                    canonical_url=f"{self.cfg['endpoint']}?secid={secid}&klt={_KLT_MAP.get(freq, '5')}",
                    publish_datetime=today_s,
                    publish_date=today_s,
                    publish_precision="day",
                    author_or_org="东方财富行情",
                    extra={"secid": secid, "symbol": sym, "name": name, "freq": freq},
                )
                yielded += 1
                if limit and yielded >= limit:
                    return

    def fetch_one(self, candidate: CandidateRef) -> RawEnvelope:
        secid = str(candidate.extra["secid"])
        sym = str(candidate.extra["symbol"])
        freq = str(candidate.extra["freq"])
        klt = _KLT_MAP.get(freq, "5")
        bar_limit = int(self.cfg.get("bar_limit", 500))

        data = self.http.get_json(
            str(self.cfg["endpoint"]),
            params={
                "secid": secid,
                "fields1": "f1,f2,f3,f4,f5,f6",
                "fields2": "f51,f52,f53,f54,f55,f56,f57",
                "klt": klt,
                "fqt": "1",
                "end": "20500101",
                "lmt": str(bar_limit),
            },
            check_robots=False,
        )
        d = data.get("data") or {}
        klines = d.get("klines") or []
        csv_text, first_ts, last_ts = parse_eastmoney_klines_to_csv(klines)
        pub_dt, pub_date, pub_prec = _normalize_bar_pub(last_ts)
        if not pub_date:
            pub_date = candidate.publish_date
            pub_dt = candidate.publish_datetime
            pub_prec = "day"

        return RawEnvelope(
            source_type=self.source_type,
            source_id=self.source_id,
            source_name=self.source_name,
            title=candidate.title,
            payload=csv_text.encode("utf-8"),
            mime_type="text/csv",
            file_ext="csv",
            external_id=candidate.external_id,
            dedup_key=f"{self.source_id}:{secid}:{freq}:{pub_date}",
            canonical_url=canonicalize_url(candidate.canonical_url),
            original_url=candidate.canonical_url,
            author_or_org="东方财富行情",
            publish_datetime=pub_dt,
            publish_date=pub_date,
            publish_precision=pub_prec,
            available_datetime=pub_dt or now_iso(),
            crawl_datetime=now_iso(),
            dataset_name=f"kline_{freq}",
            write_mode="snapshot_replace",
            search_text=f"{candidate.title} {sym} {secid} {first_ts}..{last_ts} rows={len(klines)}",
            tags=["market_data", "kline", freq, sym],
            source_meta={
                "secid": secid,
                "symbol": sym,
                "instrument_name": d.get("name") or candidate.extra.get("name"),
                "bar_freq": freq,
                "first_bar": first_ts,
                "last_bar": last_ts,
                "row_count": len(klines),
            },
            connector_id=self.connector_id,
            auth_mode=self.auth_mode,
            fetch_route=self.http.fetch_route(),
            http_status=200,
        )


class SinaFuturesConnector(BaseConnector):
    """Sina Finance CFFEX Treasury Futures 5-minute bar backup source."""

    connector_id = "sina_futures"
    source_type = "market_data"
    incremental_mode = "snapshot_replace"

    def discover(
        self,
        *,
        since: date | None = None,
        until: date | None = None,
        limit: int | None = None,
        **params: Any,
    ) -> Iterator[CandidateRef]:
        today_s = date.today().isoformat()
        bar_type = str(self.cfg.get("bar_type", "5"))
        yielded = 0
        for item in self.cfg.get("symbols") or []:
            code = str(item["code"])
            name = str(item.get("name") or code)
            yield CandidateRef(
                external_id=f"{code}_{bar_type}m_{today_s}",
                dedup_key=f"{self.source_id}:{code}:{bar_type}m:{today_s}",
                title=f"新浪 {name} ({code}) {bar_type}分钟线",
                canonical_url=f"{self.cfg['endpoint']}?symbol={code}&type={bar_type}",
                publish_datetime=today_s,
                publish_date=today_s,
                publish_precision="day",
                author_or_org="新浪期货",
                extra={"code": code, "name": name, "bar_type": bar_type},
            )
            yielded += 1
            if limit and yielded >= limit:
                return

    def fetch_one(self, candidate: CandidateRef) -> RawEnvelope:
        code = str(candidate.extra["code"])
        bar_type = str(candidate.extra["bar_type"])
        resp = self.http.get(
            str(self.cfg["endpoint"]),
            params={"symbol": code, "type": bar_type},
            headers={"Referer": "https://finance.sina.com.cn/"},
            check_robots=False,
        )
        csv_text, row_count, last_ts = parse_sina_jsonp_bars_to_csv(resp.text)
        pub_dt, pub_date, pub_prec = _normalize_bar_pub(last_ts)
        if not pub_date:
            pub_date = candidate.publish_date
            pub_dt = candidate.publish_datetime
            pub_prec = "day"

        return RawEnvelope(
            source_type=self.source_type,
            source_id=self.source_id,
            source_name=self.source_name,
            title=candidate.title,
            payload=csv_text.encode("utf-8"),
            mime_type="text/csv",
            file_ext="csv",
            external_id=candidate.external_id,
            dedup_key=f"{self.source_id}:{code}:{bar_type}m:{pub_date}",
            canonical_url=canonicalize_url(candidate.canonical_url),
            original_url=candidate.canonical_url,
            author_or_org="新浪期货",
            publish_datetime=pub_dt,
            publish_date=pub_date,
            publish_precision=pub_prec,
            available_datetime=pub_dt or now_iso(),
            crawl_datetime=now_iso(),
            dataset_name=f"sina_futures_{bar_type}m",
            write_mode="snapshot_replace",
            search_text=f"{candidate.title} rows={row_count} last={last_ts}",
            tags=["market_data", "futures", f"{bar_type}m", code],
            source_meta={"symbol": code, "bar_freq": f"{bar_type}m", "row_count": row_count, "last_bar": last_ts},
            connector_id=self.connector_id,
            auth_mode=self.auth_mode,
            fetch_route=self.http.fetch_route(),
            http_status=resp.status_code,
        )


class EastmoneyMacroConnector(BaseConnector):
    """Eastmoney datacenter-web macro & CN/US Treasury yield curve / LPR / CPI tables."""

    connector_id = "eastmoney_macro"
    source_type = "market_data"
    incremental_mode = "snapshot_replace"

    def discover(
        self,
        *,
        since: date | None = None,
        until: date | None = None,
        limit: int | None = None,
        **params: Any,
    ) -> Iterator[CandidateRef]:
        today_s = date.today().isoformat()
        yielded = 0
        for ds in self.cfg.get("datasets") or []:
            ds_name = str(ds["dataset"])
            rpt = str(ds["report_name"])
            yield CandidateRef(
                external_id=f"{ds_name}_{today_s}",
                dedup_key=f"{self.source_id}:{ds_name}:{today_s}",
                title=str(ds.get("title") or ds_name),
                canonical_url=f"{self.cfg['endpoint']}?reportName={rpt}",
                publish_datetime=today_s,
                publish_date=today_s,
                publish_precision="day",
                author_or_org="东方财富数据中心",
                extra=dict(ds),
            )
            yielded += 1
            if limit and yielded >= limit:
                return

    def fetch_one(self, candidate: CandidateRef) -> RawEnvelope:
        ds_name = str(candidate.extra["dataset"])
        rpt = str(candidate.extra["report_name"])
        sort_col = str(candidate.extra.get("sort_col") or "")
        page_size = int(candidate.extra.get("page_size", 200))

        data = self.http.get_json(
            str(self.cfg["endpoint"]),
            params={
                "reportName": rpt,
                "columns": "ALL",
                "pageNumber": 1,
                "pageSize": page_size,
                "sortColumns": sort_col,
                "sortTypes": -1,
            },
            check_robots=False,
        )
        rows = (data.get("result") or {}).get("data") or []
        latest_date = candidate.publish_date
        if rows and sort_col and rows[0].get(sort_col):
            latest_date = str(rows[0][sort_col])[:10]

        return RawEnvelope(
            source_type=self.source_type,
            source_id=self.source_id,
            source_name=self.source_name,
            title=candidate.title,
            payload=json.dumps(rows, ensure_ascii=False, indent=2).encode("utf-8"),
            mime_type="application/json",
            file_ext="json",
            external_id=f"{ds_name}_{latest_date}",
            dedup_key=f"{self.source_id}:{ds_name}:{latest_date}",
            canonical_url=canonicalize_url(candidate.canonical_url),
            original_url=candidate.canonical_url,
            author_or_org="东方财富数据中心",
            publish_datetime=latest_date,
            publish_date=latest_date,
            publish_precision="day",
            available_datetime=latest_date or now_iso(),
            crawl_datetime=now_iso(),
            dataset_name=ds_name,
            write_mode="snapshot_replace",
            search_text=f"{candidate.title} report={rpt} rows={len(rows)} latest={latest_date}",
            tags=["market_data", "macro", ds_name],
            source_meta={"report_name": rpt, "row_count": len(rows), "latest_date": latest_date},
            connector_id=self.connector_id,
            auth_mode=self.auth_mode,
            fetch_route=self.http.fetch_route(),
            http_status=200,
        )


class CfetsRatesConnector(BaseConnector):
    """CFETS (中国外汇交易中心) public Shibor & FRR repo fixing rates JSON."""

    connector_id = "cfets_rates"
    source_type = "market_data"
    incremental_mode = "snapshot_replace"

    def discover(
        self,
        *,
        since: date | None = None,
        until: date | None = None,
        limit: int | None = None,
        **params: Any,
    ) -> Iterator[CandidateRef]:
        today_s = date.today().isoformat()
        endpoints: dict[str, str] = self.cfg.get("endpoints") or {}
        yielded = 0
        for key, url in endpoints.items():
            yield CandidateRef(
                external_id=f"cfets_{key}_{today_s}",
                dedup_key=f"{self.source_id}:{key}:{today_s}",
                title=f"CFETS {key.upper()} 资金利率快照",
                canonical_url=url,
                original_url=url,
                publish_datetime=today_s,
                publish_date=today_s,
                publish_precision="day",
                author_or_org="中国外汇交易中心",
                extra={"rate_key": key},
            )
            yielded += 1
            if limit and yielded >= limit:
                return

    def fetch_one(self, candidate: CandidateRef) -> RawEnvelope:
        key = str(candidate.extra["rate_key"])
        resp = self.http.get(candidate.original_url, check_robots=False)
        data = resp.json()
        pub_date = candidate.publish_date
        show_date = str((data.get("data") or {}).get("showDateCN") or "")
        if len(show_date) >= 10:
            pub_date = show_date[:10]

        return RawEnvelope(
            source_type=self.source_type,
            source_id=self.source_id,
            source_name=self.source_name,
            title=candidate.title,
            payload=json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8"),
            mime_type="application/json",
            file_ext="json",
            external_id=f"cfets_{key}_{pub_date}",
            dedup_key=f"{self.source_id}:{key}:{pub_date}",
            canonical_url=canonicalize_url(candidate.canonical_url),
            original_url=candidate.original_url,
            author_or_org="中国外汇交易中心",
            publish_datetime=pub_date,
            publish_date=pub_date,
            publish_precision="day",
            available_datetime=pub_date or now_iso(),
            crawl_datetime=now_iso(),
            dataset_name=f"cfets_{key}",
            write_mode="snapshot_replace",
            search_text=f"{candidate.title} date={pub_date}",
            tags=["market_data", "cfets", key],
            source_meta={"rate_key": key, "show_date": show_date},
            connector_id=self.connector_id,
            auth_mode=self.auth_mode,
            fetch_route=self.http.fetch_route(),
            http_status=resp.status_code,
        )


class ChinaBondYieldConnector(BaseConnector):
    """ChinaBond (中债信息网) official Treasury yield curve snapshot page."""

    connector_id = "chinabond_yield"
    source_type = "market_data"
    incremental_mode = "snapshot_replace"

    def discover(
        self,
        *,
        since: date | None = None,
        until: date | None = None,
        limit: int | None = None,
        **params: Any,
    ) -> Iterator[CandidateRef]:
        today_s = date.today().isoformat()
        url = str(self.cfg["endpoint"])
        yield CandidateRef(
            external_id=f"chinabond_yield_{today_s}",
            dedup_key=f"{self.source_id}:{today_s}",
            title=f"中债国债收益率曲线快照 ({today_s})",
            canonical_url=url,
            original_url=url,
            publish_datetime=today_s,
            publish_date=today_s,
            publish_precision="day",
            author_or_org="中央国债登记结算有限责任公司",
        )

    def fetch_one(self, candidate: CandidateRef) -> RawEnvelope:
        resp = self.http.get(candidate.original_url, check_robots=False)
        return RawEnvelope(
            source_type=self.source_type,
            source_id=self.source_id,
            source_name=self.source_name,
            title=candidate.title,
            payload=resp.content,
            mime_type="text/html",
            file_ext="html",
            external_id=candidate.external_id,
            dedup_key=candidate.dedup_key,
            canonical_url=canonicalize_url(candidate.canonical_url),
            original_url=candidate.original_url,
            author_or_org=candidate.author_or_org,
            publish_datetime=candidate.publish_datetime,
            publish_date=candidate.publish_date,
            publish_precision="day",
            available_datetime=candidate.publish_datetime or now_iso(),
            crawl_datetime=now_iso(),
            dataset_name="chinabond_yield",
            write_mode="snapshot_replace",
            search_text=candidate.title,
            tags=["market_data", "chinabond", "yield_curve"],
            connector_id=self.connector_id,
            auth_mode=self.auth_mode,
            fetch_route=self.http.fetch_route(),
            http_status=resp.status_code,
        )
