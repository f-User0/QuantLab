"""Fxbaogao (发现报告 fxbaogao.com) browser-based VIP research report connector.

Strictly compliant — NEVER bypasses CAPTCHA, login walls, or access controls.
Supports three smooth integration modes:
  1. CDP attach (`--cdp-url http://127.0.0.1:9222`) reusing the user's already-logged-in VIP Chrome.
  2. Dedicated persistent Chrome profile (`data/state/fxbaogao_chrome_profile`) via `login_fxbaogao()`.
  3. Safe read-only Downloads harvester (`sync_downloads`) copying `~/Downloads/*发现报告*.pdf`
     into Pillar 2 RawStore with SHA-256 deduplication (never deletes user originals).

Supports both page reading (TOC/summary/visible body -> Markdown) and VIP PDF download post-processing.
All DOM/API/filename parsing is implemented as pure functions for 100% offline unit testability.
"""

from __future__ import annotations

import json
import logging
import re
import tempfile
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterator
from urllib.parse import quote, urljoin

import requests
from bs4 import BeautifulSoup

from research_hub.collectors.core.auth import (
    find_chrome_executable,
    fxbaogao_storage_state_path,
    inspect_storage_state,
)
from research_hub.collectors.core.base import BaseConnector, CandidateRef, HealthStatus, RunSummary
from research_hub.collectors.core.http import AuthRequiredError, HttpClientError
from research_hub.common.config import HubConfig
from research_hub.common.contracts import AttachmentInput, IngestResult, PublishPrecision, RawEnvelope, RawStorePort
from research_hub.common.utils import canonicalize_url, now_iso, sha256_bytes, sha256_file, sha256_text

CST = timezone(timedelta(hours=8))
FXBAOGAO_HOME = "https://www.fxbaogao.com/"
DEFAULT_CDP_URL = "http://127.0.0.1:9222"

log = logging.getLogger("research_hub.collectors.fxbaogao")

_FXBAOGAO_MARKER_RE = re.compile(r"(?:发现报告|fxbaogao)", re.IGNORECASE)
_DIRTY_SUFFIX_RE = re.compile(
    r"(?:_?【[^】]*(?:发现报告|fxbaogao)[^】]*】|_副本|\s*\(\d+\)|\s*-\s*副本)+",
    re.IGNORECASE,
)
_DATE_RE = re.compile(r"(20\d{2})[-_./年]?(\d{1,2})[-_./月]?(\d{1,2})日?")
_REPORT_HREF_RE = re.compile(r"(?:/view\?(?:[^#]*&)?id=(\d+)|/(?:detail|view|doc|report)/([A-Za-z0-9_-]+))")
_CAPTCHA_HINTS = ("滑动验证", "请完成安全验证", "人机验证", "图形验证码", "拖动下方滑块", "captcha")
_LOGIN_WALL_HINTS = ("登录后查看全文", "请先登录", "扫码登录", "立即登录查看")

DEFAULT_QUANT_POSITIVE_KEYWORDS: tuple[str, ...] = (
    "因子", "量化", "金工", "金融工程", "高频", "微观结构", "微结构",
    "订单簿", "订单流", "逐笔", "撤单", "盘口", "技术分析", "技术形态",
    "k线", "缠论", "均线", "择时", "cta", "动量", "反转", "波动率",
    "跳跃", "偏度", "峰度", "资金流", "集合竞价", "筹码", "量价",
    "机器学习", "深度学习", "选股", "alpha", "多因子", "基差", "流动性",
    "隔夜", "日内", "分钟", "突破", "支撑", "阻力", "指数增强", "特征工程",
    "特征筛选", "套利", "趋势跟踪", "神经网络", "遗传规划", "波动率曲面",
    "期权", "期货", "可转债", "etf", "交易策略", "回测",
)

DEFAULT_QUANT_EXCLUDE_KEYWORDS: tuple[str, ...] = (
    "房地产", "地产", "楼市", "晶圆", "用工", "就业", "招聘", "白酒",
    "食品饮料", "餐饮", "零食", "美妆", "宠物", "旅游", "新能源车",
    "医药", "创新药", "煤炭", "钢铁", "养殖", "生猪", "猪周期", "家电", "纺织",
    "服装", "农业", "建材", "水泥", "光伏", "锂电", "风电", "传媒",
    "游戏", "教育", "美容护理", "社会服务", "商贸零售", "轻工制造",
    "公用事业", "交通运输", "环保", "白皮书", "消费趋势", "量价齐升",
    "高频数据跟踪", "高频跟踪", "高频数据周报", "中观高频", "经济高频",
    "宏观高频数据", "高频指标", "高频景气", "行业高频", "高频观察",
    "高频周报", "周度高频", "消费高频", "地产高频",
    "轻量化", "晨报", "早评", "日报", "早参", "原油现货", "玻璃", "纯碱",
    "铁矿石现货", "软商品", "农林产品", "黑色系", "pdf智能阅读器", "每日早盘观察",
)


def _split_kw_list(raw: list[str] | tuple[str, ...] | str | None) -> list[str]:
    if not raw:
        return []
    if isinstance(raw, str):
        return [k.strip() for k in re.split(r"[,，]+", raw) if k.strip()]
    return [str(k).strip() for k in raw if str(k).strip()]


def filter_fxbaogao_candidate(
    cand: CandidateRef,
    *,
    require_quant: bool = False,
    exclude_keywords: list[str] | tuple[str, ...] | str | None = None,
    include_keywords: list[str] | tuple[str, ...] | str | None = None,
) -> tuple[bool, str]:
    """High-SNR title/industry filter to drop non-quant industry/macro noise before VIP detail fetch."""
    title = (cand.title or "").strip()
    industry = str(cand.extra.get("industry") or "").strip()
    haystack = f"{title} {industry}".lower()

    excl = list(DEFAULT_QUANT_EXCLUDE_KEYWORDS) if require_quant else []
    excl.extend(_split_kw_list(exclude_keywords))
    for kw in excl:
        if kw.lower() in haystack:
            return False, f"excluded:{kw}"

    pos = _split_kw_list(include_keywords)
    if require_quant and not pos:
        pos = list(DEFAULT_QUANT_POSITIVE_KEYWORDS)
    if pos:
        if not any(kw.lower() in haystack for kw in pos):
            return False, "missing_quant_signal"

    return True, ""


# =============================================================================
# Pure Functions (100% offline fixture-testable, zero Playwright dependency)
# =============================================================================


def is_fxbaogao_download(path: Path) -> bool:
    """Return True if path looks like a PDF downloaded from fxbaogao.com."""
    return path.is_file() and path.suffix.lower() == ".pdf" and bool(_FXBAOGAO_MARKER_RE.search(path.name))


def resolve_fxbaogao_topic_presets(cfg: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Normalize configured fxbaogao topic presets into {topic_name: {query, limit, tags}}."""
    raw = cfg.get("fxbaogao_topics") or cfg.get("topics") or {}
    if not isinstance(raw, dict):
        return {}
    out: dict[str, dict[str, Any]] = {}
    for name, spec in raw.items():
        key = str(name).strip()
        if not key:
            continue
        if isinstance(spec, str):
            out[key] = {"query": spec.strip(), "limit": 5, "tags": [key]}
        elif isinstance(spec, dict):
            query = str(spec.get("query") or spec.get("keywords") or "").strip()
            if not query:
                continue
            raw_tags = spec.get("tags") or [key]
            tags = [str(t).strip() for t in raw_tags if str(t).strip()]
            out[key] = {
                "query": query,
                "limit": int(spec.get("limit") or 5),
                "tags": tags,
            }
    return out


def resolve_fxbaogao_topic(cfg: dict[str, Any], topic_name: str) -> dict[str, Any]:
    """Look up a single topic preset by name; raises KeyError with available topics if missing."""
    presets = resolve_fxbaogao_topic_presets(cfg)
    if topic_name not in presets:
        avail = ", ".join(presets.keys()) or "(none)"
        raise KeyError(f"未知的 fxbaogao 主题预设 '{topic_name}'，可用主题：{avail}")
    return presets[topic_name]


def parse_fxbaogao_filename(filename: str) -> dict[str, str]:
    """Strip fxbaogao dirty suffixes and extract clean title, org, and date hints."""
    stem = Path(filename).stem
    cleaned = _DIRTY_SUFFIX_RE.sub("", stem).strip(" _-")
    cleaned = re.sub(r"\s+", " ", cleaned)

    pub_date = ""
    dm = _DATE_RE.search(cleaned)
    if dm:
        try:
            pub_date = date(int(dm.group(1)), int(dm.group(2)), int(dm.group(3))).isoformat()
        except ValueError:
            pass

    org = ""
    title = cleaned
    if "_" in cleaned:
        parts = [p.strip() for p in cleaned.split("_", 1)]
        if parts[0] and len(parts[0]) <= 24 and parts[1]:
            org, title = parts[0], parts[1]
    elif "-" in cleaned:
        parts = [p.strip() for p in cleaned.split("-", 1)]
        if parts[0] and len(parts[0]) <= 20 and parts[1] and not parts[0].isdigit():
            org, title = parts[0], parts[1]

    # Strip trailing standalone date suffix left after removing marker
    title = re.sub(r"[-_\s]*20\d{2}[-_.]?\d{2}[-_.]?\d{2}$", "", title).strip(" _-") or title
    return {
        "title": title or stem,
        "author_or_org": org,
        "publish_date": pub_date,
    }


def _normalize_date_str(raw: Any) -> tuple[str, str, PublishPrecision]:
    if raw is None:
        return "", "", "unknown"
    if isinstance(raw, (int, float)) and raw > 1_000_000_000:
        ts = float(raw) / 1000.0 if raw > 10_000_000_000 else float(raw)
        dt = datetime.fromtimestamp(ts, tz=CST)
        if dt.hour == 0 and dt.minute == 0 and dt.second == 0:
            d = dt.date().isoformat()
            return d, d, "day"
        return dt.isoformat(timespec="seconds"), dt.date().isoformat(), "second"
    s = str(raw).strip()
    if not s:
        return "", "", "unknown"
    m_full = re.match(r"(\d{4}-\d{2}-\d{2})[T\s](\d{2}:\d{2}:\d{2})", s)
    if m_full:
        if m_full.group(2) == "00:00:00":
            return m_full.group(1), m_full.group(1), "day"
        return f"{m_full.group(1)}T{m_full.group(2)}+08:00", m_full.group(1), "second"
    m = _DATE_RE.search(s)
    if m:
        try:
            d = date(int(m.group(1)), int(m.group(2)), int(m.group(3))).isoformat()
            return d, d, "day"
        except ValueError:
            pass
    return "", "", "unknown"


def parse_fxbaogao_search_api(payload: Any, base_url: str = FXBAOGAO_HOME) -> list[CandidateRef]:
    """Pure parser for intercepted fxbaogao search JSON responses."""
    rows: list[dict[str, Any]] = []
    if isinstance(payload, list):
        rows = [r for r in payload if isinstance(r, dict)]
    elif isinstance(payload, dict):
        for path in (
            ("data", "dataList"),
            ("data", "list"),
            ("data", "records"),
            ("data", "items"),
            ("dataList",),
            ("list",),
            ("items",),
        ):
            cur: Any = payload
            for k in path:
                cur = cur.get(k) if isinstance(cur, dict) else None
            if isinstance(cur, list) and cur:
                rows = [r for r in cur if isinstance(r, dict)]
                break

    out: list[CandidateRef] = []
    seen: set[str] = set()
    for row in rows:
        doc_id = str(row.get("docId") or row.get("reportId") or row.get("id") or "").strip()
        title = re.sub(r"<[^>]+>", "", str(row.get("title") or row.get("reportTitle") or "")).strip()
        if not title:
            continue
        raw_url = str(row.get("url") or row.get("detailUrl") or "").strip()
        if not raw_url and doc_id:
            raw_url = urljoin(base_url, f"/view?id={doc_id}")
        elif raw_url.startswith("/"):
            raw_url = urljoin(base_url, raw_url)
        ext_id = doc_id or sha256_text(raw_url or title)[:16]
        if ext_id in seen:
            continue
        seen.add(ext_id)
        pub_dt, pub_date, pub_prec = _normalize_date_str(
            row.get("pubTime") or row.get("publishDate") or row.get("pubDate") or row.get("createTime")
        )
        org = str(row.get("orgName") or row.get("org") or row.get("institution") or "").strip()
        out.append(
            CandidateRef(
                external_id=ext_id,
                dedup_key=f"fxbaogao:{ext_id}",
                title=title,
                canonical_url=canonicalize_url(raw_url),
                original_url=raw_url,
                publish_datetime=pub_dt,
                publish_date=pub_date,
                publish_precision=pub_prec,
                author_or_org=org,
                extra={
                    "page_num": row.get("pageNum") or row.get("pages"),
                    "industry": row.get("industryName") or row.get("industry") or "",
                    "authors": row.get("authors") or row.get("author") or "",
                    "raw_item": row,
                },
            )
        )
    return out


def parse_fxbaogao_search_dom(html_text: str, base_url: str = FXBAOGAO_HOME) -> list[CandidateRef]:
    """Pure DOM fallback parser for fxbaogao rendered search result pages."""
    soup = BeautifulSoup(html_text or "", "lxml")
    out: list[CandidateRef] = []
    seen: set[str] = set()
    for a in soup.find_all("a", href=True):
        href = str(a["href"]).strip()
        m = _REPORT_HREF_RE.search(href)
        if not m:
            continue
        doc_id = m.group(1) or m.group(2)
        if doc_id in seen:
            continue
        title = (a.get("title") or a.get_text(" ", strip=True) or "").strip()
        if len(title) < 4:
            continue
        seen.add(doc_id)
        full_url = urljoin(base_url, href)

        # Look for nearby org & date metadata inside parent card
        card = a.find_parent(["li", "tr", "article", "div"])
        card_text = card.get_text(" | ", strip=True) if card else ""
        pub_dt, pub_date, pub_prec = _normalize_date_str(card_text)
        org = ""
        if card:
            org_el = card.select_one("[class*='org'], [class*='inst'], [class*='source'], [class*='broker']")
            if org_el:
                org = org_el.get_text(" ", strip=True)

        out.append(
            CandidateRef(
                external_id=doc_id,
                dedup_key=f"fxbaogao:{doc_id}",
                title=title,
                canonical_url=canonicalize_url(full_url),
                original_url=full_url,
                publish_datetime=pub_dt,
                publish_date=pub_date,
                publish_precision=pub_prec,
                author_or_org=org,
            )
        )
    return out


def detect_fxbaogao_access_gate(page_text: str) -> str:
    """Detect CAPTCHA or login wall text on page without ever attempting to bypass."""
    text = page_text or ""
    low = text.lower()
    for hint in _CAPTCHA_HINTS:
        if hint in low:
            return "captcha_required"
    for hint in _LOGIN_WALL_HINTS:
        if hint in text:
            return "login_required"
    return ""


def parse_fxbaogao_detail_page(html_text: str, page_url: str = "") -> dict[str, Any]:
    """Pure parser for fxbaogao report detail page: metadata, outline/TOC, and readable text."""
    soup = BeautifulSoup(html_text or "", "lxml")
    for bad in soup.find_all(["script", "style", "noscript"]):
        bad.decompose()

    title = ""
    h1 = soup.find("h1") or soup.select_one("[class*='report-title'], [class*='doc-title']")
    if h1:
        title = h1.get_text(" ", strip=True)
    if not title:
        og = soup.find("meta", attrs={"property": "og:title"})
        if og and og.get("content"):
            title = str(og["content"]).strip()
    if not title and soup.title:
        title = soup.title.get_text(" ", strip=True)

    org = ""
    org_el = soup.select_one("[class*='org'], [class*='institution'], [class*='broker']")
    if org_el:
        org = org_el.get_text(" ", strip=True)

    meta_text = ""
    meta_box = soup.select_one("[class*='meta'], [class*='info'], header")
    if meta_box:
        meta_text = meta_box.get_text(" ", strip=True)
    pub_dt, pub_date, pub_prec = _normalize_date_str(meta_text or soup.get_text(" ", strip=True)[:600])

    outline: list[str] = []
    for node in soup.select("[class*='catalog'] li, [class*='outline'] li, [class*='toc'] li, nav h2, nav h3"):
        txt = node.get_text(" ", strip=True)
        if txt and txt not in outline:
            outline.append(txt)

    summary = ""
    sum_el = soup.select_one("[class*='summary'], [class*='abstract'], [class*='digest']")
    if sum_el:
        summary = sum_el.get_text("\n", strip=True)

    body_blocks: list[str] = []
    for sel in (
        "[class*='pdf-text']",
        "[class*='ocr-text']",
        "[class*='article-content']",
        "[class*='report-content']",
        "[class*='detail-content']",
        "article",
        "main",
    ):
        node = soup.select_one(sel)
        if node:
            txt = node.get_text("\n", strip=True)
            if len(txt) > len("\n".join(body_blocks)):
                body_blocks = [line.strip() for line in txt.splitlines() if line.strip()]

    readable_text = "\n".join(body_blocks)
    if not readable_text and summary:
        readable_text = summary

    pdf_hint_url = ""
    for a in soup.find_all("a", href=True):
        href = str(a["href"]).strip()
        if ".pdf" in href.lower():
            pdf_hint_url = urljoin(page_url or FXBAOGAO_HOME, href)
            break

    return {
        "title": title,
        "author_or_org": org,
        "publish_datetime": pub_dt,
        "publish_date": pub_date,
        "publish_precision": pub_prec,
        "outline": outline,
        "summary": summary,
        "readable_text": readable_text,
        "pdf_hint_url": pdf_hint_url,
        "page_url": page_url,
    }


def render_detail_markdown(detail: dict[str, Any]) -> str:
    """Render parsed fxbaogao detail dict into clean Markdown for page-read preservation."""
    parts: list[str] = []
    if detail.get("title"):
        parts.append(f"# {detail['title']}")
    meta_lines = []
    if detail.get("author_or_org"):
        meta_lines.append(f"- 机构：{detail['author_or_org']}")
    if detail.get("publish_date"):
        meta_lines.append(f"- 日期：{detail['publish_date']}")
    if detail.get("page_url"):
        meta_lines.append(f"- 来源：{detail['page_url']}")
    if meta_lines:
        parts.append("\n".join(meta_lines))
    if detail.get("summary"):
        parts.append(f"## 摘要\n\n{detail['summary']}")
    if detail.get("outline"):
        toc = "\n".join(f"- {item}" for item in detail["outline"])
        parts.append(f"## 目录大纲\n\n{toc}")
    if detail.get("readable_text"):
        parts.append(f"## 页面正文\n\n{detail['readable_text']}")
    return "\n\n".join(parts).strip() + "\n"


def build_fxbaogao_envelope(
    *,
    source_id: str,
    source_name: str,
    candidate: CandidateRef,
    detail: dict[str, Any] | None = None,
    pdf_bytes: bytes | None = None,
    pdf_path: Path | None = None,
    keywords: list[str] | None = None,
    fetch_route: str = "fxbaogao_browser",
    auth_mode: str = "browser_sso",
) -> RawEnvelope:
    """Pure builder producing a contract-compliant RawEnvelope for both PDF & page-read modes."""
    detail = detail or {}
    title = (detail.get("title") or candidate.title or candidate.external_id).strip()
    org = (detail.get("author_or_org") or candidate.author_or_org or "").strip()
    pub_dt = detail.get("publish_datetime") or candidate.publish_datetime or ""
    pub_date = detail.get("publish_date") or candidate.publish_date or (pub_dt[:10] if pub_dt else "")
    pub_prec: PublishPrecision = (
        detail.get("publish_precision")
        if detail.get("publish_precision") and detail.get("publish_precision") != "unknown"
        else candidate.publish_precision
    )

    page_md = render_detail_markdown(detail) if detail and (detail.get("readable_text") or detail.get("summary") or detail.get("outline")) else ""
    tags = ["report", "fxbaogao"]
    if org:
        tags.append(org)
    for kw in keywords or []:
        if kw and kw not in tags:
            tags.append(kw)

    meta_obj = {
        "external_id": candidate.external_id,
        "org_name": org,
        "publish_date": pub_date,
        "page_url": candidate.original_url or candidate.canonical_url,
        "outline": detail.get("outline") or [],
        "keywords": keywords or [],
        **{k: v for k, v in candidate.extra.items() if k != "raw_item"},
    }
    meta_bytes = json.dumps(meta_obj, ensure_ascii=False, indent=2).encode("utf-8")

    search_parts = [title, org]
    if detail.get("summary"):
        search_parts.append(str(detail["summary"])[:2000])
    if detail.get("readable_text"):
        search_parts.append(str(detail["readable_text"])[:6000])
    search_text = "\n".join(p for p in search_parts if p).strip()

    has_pdf = pdf_bytes is not None or (pdf_path is not None and pdf_path.is_file())
    if has_pdf:
        payload: bytes | Path = pdf_bytes if pdf_bytes is not None else pdf_path  # type: ignore[assignment]
        attachments: list[AttachmentInput] = [
            AttachmentInput(
                kind="metadata",
                filename=f"{candidate.external_id}.meta.json",
                mime_type="application/json",
                payload=meta_bytes,
                source_url=candidate.original_url,
            )
        ]
        if page_md:
            attachments.append(
                AttachmentInput(
                    kind="supplement",
                    filename=f"{candidate.external_id}.page.md",
                    mime_type="text/markdown",
                    payload=page_md.encode("utf-8"),
                    source_url=candidate.original_url,
                    caption="发现报告详情页可读文本与目录大纲",
                )
            )
        return RawEnvelope(
            source_type="report",
            source_id=source_id,
            source_name=source_name,
            title=title,
            payload=payload,
            mime_type="application/pdf",
            file_ext="pdf",
            external_id=candidate.external_id,
            dedup_key=candidate.dedup_key or f"{source_id}:{candidate.external_id}",
            canonical_url=candidate.canonical_url or canonicalize_url(candidate.original_url),
            original_url=candidate.original_url,
            author_or_org=org,
            publish_datetime=pub_dt,
            publish_date=pub_date,
            publish_precision=pub_prec,
            available_datetime=pub_dt or now_iso(),
            crawl_datetime=now_iso(),
            search_text=search_text,
            tags=tags,
            attachments=attachments,
            source_meta=meta_obj,
            connector_id="fxbaogao_browser",
            auth_mode=auth_mode,
            fetch_route=fetch_route,
        )

    # Page-read-only envelope (Markdown primary payload)
    md_payload = page_md or f"# {title}\n\n来源：{candidate.original_url}\n"
    return RawEnvelope(
        source_type="report",
        source_id=source_id,
        source_name=source_name,
        title=title,
        payload=md_payload.encode("utf-8"),
        mime_type="text/markdown",
        file_ext="md",
        external_id=candidate.external_id,
        dedup_key=candidate.dedup_key or f"{source_id}:{candidate.external_id}",
        canonical_url=candidate.canonical_url or canonicalize_url(candidate.original_url),
        original_url=candidate.original_url,
        author_or_org=org,
        publish_datetime=pub_dt,
        publish_date=pub_date,
        publish_precision=pub_prec,
        available_datetime=pub_dt or now_iso(),
        crawl_datetime=now_iso(),
        search_text=search_text,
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
        source_meta=meta_obj,
        connector_id="fxbaogao_browser",
        auth_mode=auth_mode,
        fetch_route=fetch_route,
        warnings=["page_read_only_no_pdf"],
    )


# =============================================================================
# Environment / Session Diagnostics & Interactive Login
# =============================================================================


def fxbaogao_profile_dir(state_dir: Path) -> Path:
    return state_dir / "fxbaogao_chrome_profile"


def probe_cdp_endpoint(cdp_url: str = DEFAULT_CDP_URL, timeout_sec: float = 2.0) -> dict[str, Any]:
    """Check whether a local Chrome remote-debugging CDP port is reachable."""
    base = cdp_url.rstrip("/")
    try:
        s = requests.Session()
        s.trust_env = False
        r = s.get(f"{base}/json/version", timeout=timeout_sec)
        if r.status_code == 200:
            info = r.json()
            return {
                "reachable": True,
                "cdp_url": base,
                "browser": info.get("Browser", ""),
                "ws_url": info.get("webSocketDebuggerUrl", ""),
            }
        return {"reachable": False, "cdp_url": base, "reason": f"HTTP {r.status_code}"}
    except Exception as exc:
        return {"reachable": False, "cdp_url": base, "reason": f"{type(exc).__name__}: {exc}"}


def doctor_fxbaogao(
    state_dir: Path,
    *,
    cdp_url: str = DEFAULT_CDP_URL,
    downloads_dir: Path | None = None,
) -> dict[str, Any]:
    """Inspect all Fxbaogao integration modes (CDP, storage_state, persistent profile, Downloads sync)."""
    chrome = find_chrome_executable()
    profile = fxbaogao_profile_dir(state_dir)
    profile_ready = profile.is_dir() and any(profile.iterdir())
    sstate = inspect_storage_state(fxbaogao_storage_state_path(state_dir))
    cdp = probe_cdp_endpoint(cdp_url)
    dl_dir = (downloads_dir or (Path.home() / "Downloads")).expanduser()
    dl_matches = [p for p in dl_dir.glob("*.pdf") if is_fxbaogao_download(p)] if dl_dir.is_dir() else []

    try:
        import playwright  # noqa: F401

        pw_ok = True
    except ImportError:
        pw_ok = False

    if cdp["reachable"]:
        next_step = "CDP 已就绪，可直接运行 `rhub ingest fxbaogao search 高频,量价 --cdp-url " + cdp_url + "`"
    elif sstate["logged_in_hint"]:
        next_step = "统一登录 storage_state 已就绪（支持并发无锁），可直接运行 `rhub ingest fxbaogao search 高频,量价`"
    elif profile_ready:
        next_step = "持久化 Profile 已就绪，可直接运行 `rhub ingest fxbaogao search 高频,量价`"
    else:
        next_step = "三选一：① 运行 `rhub ingest fxbaogao login` 登录专属 Chrome；② Chrome 开启远程调试 9222 端口后加 `--cdp-url`；③ 浏览器下载 PDF 后运行 `rhub ingest fxbaogao sync-downloads`"

    return {
        "chrome_executable": str(chrome) if chrome else None,
        "playwright_installed": pw_ok,
        "storage_state_exists": sstate["exists"],
        "storage_state_cookie_count": sstate["cookie_count"],
        "storage_state_logged_in": sstate["logged_in_hint"],
        "mode_1_cdp": cdp,
        "mode_2_storage_state": sstate,
        "mode_2_persistent_profile": {
            "initialized": profile_ready,
            "path": str(profile),
        },
        "mode_3_downloads_sync": {
            "downloads_dir": str(dl_dir),
            "exists": dl_dir.is_dir(),
            "matching_pdf_count": len(dl_matches),
            "sample_files": [p.name for p in dl_matches[:5]],
        },
        "recommended_next_step": next_step,
    }


def login_fxbaogao(state_dir: Path, timeout_sec: int = 300) -> Path:
    """Launch visible real macOS Chrome with dedicated profile for one-time manual VIP login."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise RuntimeError("Playwright 未安装，无法打开发现报告登录窗口") from exc

    chrome = find_chrome_executable()
    profile = fxbaogao_profile_dir(state_dir)
    profile.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as p:
        kwargs: dict[str, Any] = {
            "user_data_dir": str(profile),
            "headless": False,
            "viewport": {"width": 1440, "height": 900},
        }
        if chrome:
            kwargs["executable_path"] = str(chrome)
        else:
            kwargs["channel"] = "chrome"

        ctx = p.chromium.launch_persistent_context(**kwargs)
        try:
            page = ctx.pages[0] if ctx.pages else ctx.new_page()
            page.goto(FXBAOGAO_HOME, wait_until="domcontentloaded", timeout=60000)
            deadline = time.time() + timeout_sec
            while time.time() < deadline:
                cookies = {c["name"].lower(): c["value"] for c in ctx.cookies() if "fxbaogao" in (c.get("domain") or "")}
                # Wait for real session/token cookie or VIP user avatar
                has_token = any(k in cookies and cookies[k] for k in ("token", "satoken", "fx_token", "sessionid", "authorization", "user_token"))
                if has_token:
                    return profile
                try:
                    # Also detect logged-in VIP/user menu text without touching any controls
                    user_el = page.locator("text=/VIP|个人中心|我的收藏|退出登录/").first
                    if user_el.is_visible(timeout=500):
                        return profile
                except Exception:
                    pass
                time.sleep(2)
            raise TimeoutError(f"超过 {timeout_sec}s 未检测到发现报告登录完成")
        finally:
            ctx.close()


# =============================================================================
# Connector Implementation
# =============================================================================


class FxbaogaoBrowserConnector(BaseConnector):
    """Fxbaogao VIP connector supporting CDP attach, dedicated Chrome profile, and Downloads sync."""

    connector_id = "fxbaogao_browser"
    source_type = "report"
    auth_mode = "browser_sso"
    incremental_mode = "full_scan"

    def _cdp_url(self, override: str | None = None) -> str:
        return (override or str(self.cfg.get("cdp_url") or DEFAULT_CDP_URL)).strip()

    def _downloads_dir(self, override: Path | str | None = None) -> Path:
        raw = override or self.cfg.get("downloads_dir") or (Path.home() / "Downloads")
        return Path(raw).expanduser().resolve()

    def list_topics(self) -> dict[str, dict[str, Any]]:
        """Return configured recommended topic search presets from sources.yaml."""
        return resolve_fxbaogao_topic_presets(self.cfg)

    def health_check(self) -> HealthStatus:
        t0 = time.monotonic()
        diag = doctor_fxbaogao(
            self.hub_cfg.state_dir,
            cdp_url=self._cdp_url(),
            downloads_dir=self._downloads_dir(),
        )
        cdp_ok = bool(diag["mode_1_cdp"]["reachable"])
        ss_ok = bool(diag["storage_state_logged_in"])
        prof_ok = bool(diag["mode_2_persistent_profile"]["initialized"])
        dl_cnt = int(diag["mode_3_downloads_sync"]["matching_pdf_count"])
        ok = cdp_ok or ss_ok or prof_ok
        msg = (
            f"CDP={'ON' if cdp_ok else 'OFF'}, StorageState={'READY' if ss_ok else 'UNINIT'}({diag['storage_state_cookie_count']}), "
            f"Profile={'READY' if prof_ok else 'UNINIT'}, Downloads匹配PDF={dl_cnt}篇 | {diag['recommended_next_step']}"
        )
        return HealthStatus(
            source_id=self.source_id,
            connector_id=self.connector_id,
            ok=ok,
            auth_mode=self.auth_mode,
            sample_title=f"CDP={cdp_ok} StorageState={ss_ok} Profile={prof_ok} DownloadsPDF={dl_cnt}",
            sample_url=FXBAOGAO_HOME,
            latency_ms=int((time.monotonic() - t0) * 1000),
            message=msg,
            error_code="" if ok else "fxbaogao_login_or_cdp_required",
        )

    def discover(
        self,
        *,
        since: date | None = None,
        until: date | None = None,
        limit: int | None = None,
        **params: Any,
    ) -> Iterator[CandidateRef]:
        """Default discover() scans local Downloads for fxbaogao PDFs (copy-only, safe)."""
        dl_dir = self._downloads_dir(params.get("downloads_dir"))
        if not dl_dir.is_dir():
            return
        pdfs = sorted(
            (p for p in dl_dir.iterdir() if is_fxbaogao_download(p)),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        yielded = 0
        for fp in pdfs:
            sha = sha256_file(fp)
            meta = parse_fxbaogao_filename(fp.name)
            pub_date = meta["publish_date"]
            if since and pub_date and pub_date < since.isoformat():
                continue
            if until and pub_date and pub_date > until.isoformat():
                continue
            yield CandidateRef(
                external_id=sha[:16],
                dedup_key=f"{self.source_id}:pdf:{sha}",
                title=meta["title"],
                canonical_url=f"file://sha256/{sha}",
                original_url=str(fp),
                publish_datetime=pub_date,
                publish_date=pub_date,
                publish_precision="day" if pub_date else "unknown",
                author_or_org=meta["author_or_org"],
                extra={
                    "file_path": str(fp),
                    "original_filename": fp.name,
                    "source_dir": str(dl_dir),
                    "sha256": sha,
                },
            )
            yielded += 1
            if limit and yielded >= limit:
                return

    def fetch_one(self, candidate: CandidateRef) -> RawEnvelope:
        fp = Path(candidate.extra["file_path"])
        # Copy-only via Path (RawStore copies to data/raw without modifying or deleting user's file)
        return build_fxbaogao_envelope(
            source_id=self.source_id,
            source_name=self.source_name,
            candidate=candidate,
            pdf_path=fp,
            fetch_route="fxbaogao_downloads_sync",
            auth_mode="local_fs",
        )

    def sync_downloads(
        self,
        store: RawStorePort,
        *,
        downloads_dir: Path | str | None = None,
        limit: int | None = None,
    ) -> RunSummary:
        """Mode 3: Safely harvest `~/Downloads/*发现报告*.pdf` into RawStore without deleting originals."""
        return self.run(
            store,
            mode="incremental",
            limit=limit,
            downloads_dir=downloads_dir,
        )

    def _open_browser_context(
        self,
        playwright: Any,
        *,
        cdp_url: str | None = None,
    ) -> tuple[Any, Any, bool, str]:
        """Connect via Mode 1 (CDP) if active, else Mode 2 (dedicated persistent Chrome profile).

        Returns (browser_or_none, context, owns_context, fetch_route).
        """
        eff_cdp = self._cdp_url(cdp_url)
        cdp_probe = probe_cdp_endpoint(eff_cdp)
        if cdp_probe["reachable"]:
            browser = playwright.chromium.connect_over_cdp(eff_cdp)
            ctx = browser.contexts[0] if browser.contexts else browser.new_context(accept_downloads=True)
            return browser, ctx, False, "fxbaogao_cdp"

        chrome = find_chrome_executable()
        state_path = fxbaogao_storage_state_path(self.hub_cfg.state_dir)
        sstate = inspect_storage_state(state_path)
        if sstate["exists"] and (sstate["cookie_count"] > 0 or sstate["origin_count"] > 0):
            # ALWAYS headless=True with --no-proxy-server so domestic direct access never hangs or pops windows
            launch_kwargs: dict[str, Any] = {
                "headless": True,
                "args": ["--no-proxy-server"],
            }
            if chrome:
                launch_kwargs["executable_path"] = str(chrome)
            else:
                launch_kwargs["channel"] = "chrome"
            browser = playwright.chromium.launch(**launch_kwargs)
            ctx = browser.new_context(
                storage_state=str(state_path),
                accept_downloads=True,
                viewport={"width": 1440, "height": 900},
            )
            return browser, ctx, True, "fxbaogao_storage_state"

        profile = fxbaogao_profile_dir(self.hub_cfg.state_dir)
        if not (profile.is_dir() and any(profile.iterdir())):
            raise AuthRequiredError(
                f"未检测到可用的发现报告浏览器会话（CDP {eff_cdp} 未开启，且专属 Profile {profile} 未登录）。"
                "请选择：① 运行 `rhub ingest fxbaogao login` 登录专属 Chrome；"
                "② 在现有 Chrome 开启 9222 远程调试端口并传 `--cdp-url`；"
                "③ 在浏览器下载 PDF 后运行 `rhub ingest fxbaog sync-downloads`。",
                error_code="fxbaogao_login_or_cdp_required",
                retryable=False,
                url=FXBAOGAO_HOME,
            )

        kwargs: dict[str, Any] = {
            "user_data_dir": str(profile),
            "headless": True,
            "args": ["--no-proxy-server"],
            "accept_downloads": True,
            "viewport": {"width": 1440, "height": 900},
        }
        if chrome:
            kwargs["executable_path"] = str(chrome)
        else:
            kwargs["channel"] = "chrome"

        ctx = playwright.chromium.launch_persistent_context(**kwargs)
        return None, ctx, True, "fxbaogao_persistent_profile"

    def _read_and_download_detail(
        self,
        page: Any,
        candidate: CandidateRef,
        *,
        download_pdf: bool,
        read_page: bool,
        staging_dir: Path,
    ) -> tuple[dict[str, Any], bytes | None]:
        """Open a single fxbaogao `/view?id=...` page headlessly, read metadata/text, and capture VIP PDF."""
        captured_detail: dict[str, Any] = {}
        captured_catalog: list[str] = []
        captured_pdf_bytes: list[bytes] = []
        captured_pdf_urls: list[str] = []

        def _on_detail_resp(resp: Any) -> None:
            try:
                url = resp.url
                ct = (resp.headers.get("content-type") or "").lower()
                if resp.status == 200 and ("application/pdf" in ct or ".pdf" in url.lower()):
                    captured_pdf_urls.append(url)
                    if download_pdf and not captured_pdf_bytes:
                        body = resp.body()
                        if body[:5] == b"%PDF-":
                            captured_pdf_bytes.append(body)
                elif resp.status == 200 and "json" in ct:
                    if "/mofoun/report/searchReport/detail/catalog" in url:
                        j = resp.json()
                        data = j.get("data")
                        if isinstance(data, list):
                            for item in data:
                                label = str(item.get("title") or item.get("name") or item) if isinstance(item, dict) else str(item)
                                if label.strip():
                                    captured_catalog.append(label.strip())
                    elif url.split("?")[0].endswith("/mofoun/report/searchReport/detail"):
                        j = resp.json()
                        if isinstance(j.get("data"), dict):
                            captured_detail.update(j["data"])
            except Exception as exc:
                log.debug("[%s] detail response inspect note: %s", self.source_id, exc)

        page.on("response", _on_detail_resp)
        try:
            page.goto(candidate.original_url, wait_until="domcontentloaded", timeout=45000)
            # Wait briefly for PDF stream & detail API to complete
            deadline = time.time() + 10.0
            while time.time() < deadline:
                if (not download_pdf or captured_pdf_bytes) and captured_detail:
                    break
                page.wait_for_timeout(400)
        finally:
            try:
                page.remove_listener("response", _on_detail_resp)
            except Exception:
                pass

        visible_text = ""
        try:
            visible_text = page.inner_text("body")[:4000]
        except Exception:
            pass
        gate = detect_fxbaogao_access_gate(visible_text)
        if gate:
            raise AuthRequiredError(
                f"发现报告页面触发访问门控（{gate}），已合规中止（不绕过任何验证码或登录墙）：{candidate.original_url}",
                error_code=f"fxbaogao_{gate}",
                retryable=False,
                url=candidate.original_url,
            )

        detail: dict[str, Any] = {}
        if read_page:
            detail = parse_fxbaogao_detail_page(page.content(), page_url=page.url)
            if captured_detail:
                pub_dt, pub_date, pub_prec = _normalize_date_str(captured_detail.get("pubTime"))
                if captured_detail.get("title"):
                    detail["title"] = re.sub(r"<[^>]+>", "", str(captured_detail["title"])).strip()
                if captured_detail.get("orgName"):
                    detail["author_or_org"] = str(captured_detail["orgName"]).strip()
                if pub_date:
                    detail["publish_datetime"] = pub_dt
                    detail["publish_date"] = pub_date
                    detail["publish_precision"] = pub_prec
            if captured_catalog and not detail.get("outline"):
                detail["outline"] = captured_catalog
            # Enrich readable text with matched search snippets if DOM text is sparse
            raw_item = candidate.extra.get("raw_item") or {}
            para_objs = raw_item.get("paragraphObjs") or []
            if para_objs and len(detail.get("readable_text") or "") < 200:
                snippets = [
                    re.sub(r"<[^>]+>", "", str(p.get("content") or "")).strip()
                    for p in para_objs
                    if isinstance(p, dict) and p.get("content")
                ]
                if snippets:
                    detail["readable_text"] = "\n\n".join(snippets)

        pdf_bytes: bytes | None = captured_pdf_bytes[0] if captured_pdf_bytes else None

        # Direct fallback using captured signed PDF URL (direct no-proxy request)
        if download_pdf and pdf_bytes is None and captured_pdf_urls:
            try:
                s = requests.Session()
                s.trust_env = False
                r_pdf = s.get(captured_pdf_urls[0], timeout=30)
                if r_pdf.status_code == 200 and r_pdf.content[:5] == b"%PDF-":
                    pdf_bytes = r_pdf.content
            except Exception as exc:
                log.debug("[%s] signed PDF URL fetch note: %s", self.source_id, exc)

        # Secondary UI button fallback if viewer did not auto-stream PDF
        if download_pdf and pdf_bytes is None:
            download_selectors = (
                "button:has-text('下载PDF')",
                "button:has-text('下载报告')",
                "a:has-text('下载PDF')",
                "a:has-text('下载报告')",
                "button:has-text('下载')",
            )
            for sel in download_selectors:
                loc = page.locator(sel).first
                try:
                    if not loc.is_visible(timeout=1000):
                        continue
                    with page.expect_download(timeout=20000) as dl_info:
                        loc.click(timeout=5000)
                    dl = dl_info.value
                    dest = staging_dir / (dl.suggested_filename or f"{candidate.external_id}.pdf")
                    dl.save_as(str(dest))
                    data = dest.read_bytes()
                    if data[:5] == b"%PDF-":
                        pdf_bytes = data
                        break
                except Exception as exc:
                    log.debug("[%s] download selector %s skipped: %s", self.source_id, sel, exc)
                    continue

        return detail, pdf_bytes

    def search_and_ingest(
        self,
        store: RawStorePort,
        keywords: list[str] | str | None = None,
        *,
        topic: str | None = None,
        limit: int | None = None,
        download_pdf: bool = True,
        read_page: bool = True,
        cdp_url: str | None = None,
        rate_limit_sec: float | None = None,
        require_quant: bool = False,
        exclude_keywords: list[str] | str | None = None,
    ) -> RunSummary:
        """Mode 1/2: Search fxbaogao by keywords or preset topic in headless Chrome, read detail + download VIP PDF."""
        from research_hub.collectors.core.base import FetchIssue

        topic_tags: list[str] = []
        if topic:
            preset = resolve_fxbaogao_topic(self.cfg, topic)
            if not keywords:
                keywords = preset["query"]
            if limit is None:
                limit = int(preset.get("limit") or 5)
            topic_tags = [topic, *list(preset.get("tags") or [])]

        eff_limit = int(limit if limit is not None else 10)
        eff_rate_limit = float(
            rate_limit_sec if rate_limit_sec is not None else self.cfg.get("rate_limit_sec", 1.5)
        )

        if not keywords:
            raise ValueError("必须至少提供一个搜索关键词或指定有效的 --topic 预设主题")
        kw_list = [k.strip() for k in (keywords.split(",") if isinstance(keywords, str) else keywords) if k.strip()]
        if not kw_list:
            raise ValueError("必须至少提供一个搜索关键词")

        t0 = time.monotonic()
        run_id = store.start_run(
            run_type="crawl",
            source_type=self.source_type,
            source_id=self.source_id,
            params={
                "topic": topic or "",
                "keywords": kw_list,
                "limit": eff_limit,
                "download_pdf": download_pdf,
                "read_page": read_page,
                "require_quant": require_quant,
            },
        )
        summary = RunSummary(run_id=run_id, source_id=self.source_id, connector_id=self.connector_id)

        try:
            from playwright.sync_api import sync_playwright
        except ImportError as exc:
            summary.errors = 1
            summary.status = "failed"
            summary.issues.append(FetchIssue(source_id=self.source_id, error_code="playwright_missing", message=str(exc)))
            store.finish_run(run_id, status="failed", summary=summary.model_dump(exclude={"issues"}))
            return summary

        try:
            with sync_playwright() as p, tempfile.TemporaryDirectory(prefix="rhub_fxb_") as tmp_dir:
                staging = Path(tmp_dir)
                browser, ctx, owns_ctx, route = self._open_browser_context(p, cdp_url=cdp_url)
                page = ctx.new_page()
                try:
                    captured_api: list[Any] = []

                    def _on_resp(resp: Any) -> None:
                        if (
                            resp.status == 200
                            and "/mofoun/report/searchReport/search" in resp.url
                            and "json" in (resp.headers.get("content-type") or "").lower()
                        ):
                            try:
                                captured_api.append(resp.json())
                            except Exception:
                                pass

                    page.on("response", _on_resp)

                    all_candidates: list[CandidateRef] = []
                    seen_ids: set[str] = set()
                    for kw in kw_list:
                        captured_api.clear()
                        search_url = f"https://www.fxbaogao.com/rp?keywords={quote(kw)}"
                        page.goto(search_url, wait_until="domcontentloaded", timeout=45000)
                        deadline = time.time() + 10.0
                        while time.time() < deadline and not captured_api:
                            page.wait_for_timeout(400)

                        gate = detect_fxbaogao_access_gate(page.inner_text("body")[:4000])
                        if gate:
                            raise AuthRequiredError(
                                f"发现报告搜索页触发门控（{gate}），已合规中止（不绕过验证/登录墙）",
                                error_code=f"fxbaogao_{gate}",
                                retryable=False,
                                url=search_url,
                            )

                        cands: list[CandidateRef] = []
                        for payload in captured_api:
                            cands.extend(parse_fxbaogao_search_api(payload))
                        if not cands:
                            cands = parse_fxbaogao_search_dom(page.content())
                        for c in cands:
                            if c.external_id not in seen_ids:
                                seen_ids.add(c.external_id)
                                c.extra["matched_keyword"] = kw
                                all_candidates.append(c)

                    processed = 0
                    for cand in all_candidates:
                        if require_quant or exclude_keywords:
                            keep, reason = filter_fxbaogao_candidate(
                                cand,
                                require_quant=require_quant,
                                exclude_keywords=exclude_keywords,
                            )
                            if not keep:
                                log.debug("[%s] filtered out (%s): %s", self.source_id, reason, cand.title)
                                continue
                        summary.discovered += 1
                        dkey = cand.dedup_key or f"{self.source_id}:{cand.external_id}"
                        if store.exists_dedup_key(dkey):
                            summary.deduplicated += 1
                            continue
                        try:
                            detail, pdf_bytes = self._read_and_download_detail(
                                page,
                                cand,
                                download_pdf=download_pdf,
                                read_page=read_page,
                                staging_dir=staging,
                            )
                            kw_tags = list(dict.fromkeys([t for t in [cand.extra.get("matched_keyword", ""), *topic_tags] if t]))
                            env = build_fxbaogao_envelope(
                                source_id=self.source_id,
                                source_name=self.source_name,
                                candidate=cand,
                                detail=detail,
                                pdf_bytes=pdf_bytes,
                                keywords=kw_tags,
                                fetch_route=route,
                                auth_mode=self.auth_mode,
                            )
                            res = store.ingest(env, run_id=run_id)
                            if res.status == "created":
                                summary.created += 1
                                processed += 1
                            elif res.status == "deduplicated":
                                summary.deduplicated += 1
                            elif res.status == "updated_version":
                                summary.updated_version += 1
                                processed += 1
                            elif res.status == "quarantined":
                                summary.quarantined += 1
                            if eff_rate_limit > 0 and (not eff_limit or processed < eff_limit):
                                time.sleep(eff_rate_limit)
                        except HttpClientError as exc:
                            summary.errors += 1
                            summary.issues.append(
                                FetchIssue(
                                    source_id=self.source_id,
                                    url=cand.original_url,
                                    external_id=cand.external_id,
                                    error_code=exc.error_code,
                                    message=str(exc)[:240],
                                    retryable=False,
                                )
                            )
                            if "captcha" in exc.error_code or "login" in exc.error_code:
                                break
                        except Exception as exc:
                            summary.errors += 1
                            summary.issues.append(
                                FetchIssue(
                                    source_id=self.source_id,
                                    url=cand.original_url,
                                    external_id=cand.external_id,
                                    error_code=type(exc).__name__,
                                    message=str(exc)[:240],
                                )
                            )
                        if eff_limit and processed >= eff_limit:
                            break
                finally:
                    try:
                        page.close()
                    except Exception:
                        pass
                    if owns_ctx:
                        ctx.close()
                    if browser is not None:
                        browser.close()
        except HttpClientError as exc:
            summary.errors += 1
            summary.issues.append(
                FetchIssue(source_id=self.source_id, url=exc.url, error_code=exc.error_code, message=str(exc)[:240])
            )
        except Exception as exc:
            summary.errors += 1
            summary.issues.append(
                FetchIssue(source_id=self.source_id, error_code=type(exc).__name__, message=str(exc)[:240])
            )

        summary.elapsed_sec = round(time.monotonic() - t0, 3)
        summary.status = "success" if summary.errors == 0 else ("partial" if summary.created > 0 else "failed")
        store.finish_run(run_id, status=summary.status, summary=summary.model_dump(exclude={"issues"}))
        return summary

    def fetch_url_and_ingest(
        self,
        store: RawStorePort,
        report_url: str,
        *,
        download_pdf: bool = True,
        read_page: bool = True,
        cdp_url: str | None = None,
    ) -> IngestResult:
        """Mode 1/2: Read a single fxbaogao report URL and optionally download its VIP PDF."""
        from playwright.sync_api import sync_playwright

        m = _REPORT_HREF_RE.search(report_url)
        ext_id = (m.group(1) or m.group(2)) if m else sha256_text(report_url)[:16]
        cand = CandidateRef(
            external_id=ext_id,
            dedup_key=f"{self.source_id}:{ext_id}",
            title=ext_id,
            canonical_url=canonicalize_url(report_url),
            original_url=report_url,
        )
        run_id = store.start_run(run_type="crawl", source_type=self.source_type, source_id=self.source_id, params={"url": report_url})
        try:
            with sync_playwright() as p, tempfile.TemporaryDirectory(prefix="rhub_fxb_one_") as tmp_dir:
                browser, ctx, owns_ctx, route = self._open_browser_context(p, cdp_url=cdp_url)
                page = ctx.new_page()
                try:
                    detail, pdf_bytes = self._read_and_download_detail(
                        page,
                        cand,
                        download_pdf=download_pdf,
                        read_page=read_page,
                        staging_dir=Path(tmp_dir),
                    )
                    env = build_fxbaogao_envelope(
                        source_id=self.source_id,
                        source_name=self.source_name,
                        candidate=cand,
                        detail=detail,
                        pdf_bytes=pdf_bytes,
                        fetch_route=route,
                        auth_mode=self.auth_mode,
                    )
                    res = store.ingest(env, run_id=run_id)
                    store.finish_run(run_id, status="success", summary={"status": res.status, "raw_id": res.raw_id})
                    return res
                finally:
                    try:
                        page.close()
                    except Exception:
                        pass
                    if owns_ctx:
                        ctx.close()
                    if browser is not None:
                        browser.close()
        except Exception:
            store.finish_run(run_id, status="failed")
            raise
