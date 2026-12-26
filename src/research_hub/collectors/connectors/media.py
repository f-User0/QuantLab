"""Tier 2: Clean-room Bilibili & YouTube media transcript connectors.

Key architectural improvements over legacy `bond-crawler-mcp`:
  - Clean-room WBI signer & yt-dlp Python SDK calls (zero unlicensed third-party copy,
    zero global module monkey-patching).
  - Strictly decoupled from punctuation/paragraph cleaning (Pillar 3 responsibility).
  - Emits raw transcript JSON + raw subtitle AttachmentInput to Pillar 2.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterator
from urllib.parse import quote

from research_hub.collectors.core.auth import (
    bilibili_cookies_path,
    cookie_dict_to_header,
    load_cookie_dict,
    write_netscape_cookie_file,
)
from research_hub.collectors.core.base import BaseConnector, CandidateRef, HealthStatus
from research_hub.collectors.core.http import HttpClientError
from research_hub.common.contracts import AttachmentInput, RawEnvelope
from research_hub.common.utils import canonicalize_url, now_iso

CST = timezone(timedelta(hours=8))

# Standard Bilibili public WBI 64-position mixin permutation table
_WBI_MIXIN_TABLE: tuple[int, ...] = (
    46, 47, 18, 2, 53, 8, 23, 32, 15, 50, 10, 31, 58, 3, 45, 35,
    27, 43, 5, 49, 33, 9, 42, 19, 29, 28, 14, 39, 12, 38, 41, 13,
    37, 48, 7, 16, 24, 55, 40, 61, 26, 17, 0, 1, 60, 51, 30, 4,
    22, 25, 54, 21, 56, 59, 6, 63, 57, 62, 11, 36, 20, 34, 44, 52,
)
_TIMING_RE = re.compile(
    r"(?P<start>(?:\d{2}:)?\d{2}:\d{2}[.,]\d{3})\s+-->\s+(?P<end>(?:\d{2}:)?\d{2}:\d{2}[.,]\d{3})"
)
_BV_RE = re.compile(r"(BV[0-9A-Za-z]+)", re.IGNORECASE)


class WbiSigner:
    """Clean-room stateless Bilibili WBI request signer."""

    @staticmethod
    def mixin_key(img_key: str, sub_key: str) -> str:
        combined = img_key + sub_key
        return "".join(combined[idx] for idx in _WBI_MIXIN_TABLE)[:32]

    @classmethod
    def sign(
        cls,
        params: dict[str, Any],
        *,
        img_key: str,
        sub_key: str,
        timestamp: int | None = None,
    ) -> dict[str, Any]:
        signed = {
            str(k): str(v)
            for k, v in params.items()
            if v not in ("", None) and k != "w_rid"
        }
        signed["wts"] = str(int(timestamp if timestamp is not None else time.time()))
        query = "&".join(
            f"{quote(k, safe='')}={quote(v, safe='')}" for k, v in sorted(signed.items())
        )
        mkey = cls.mixin_key(img_key, sub_key)
        signed["w_rid"] = hashlib.md5((query + mkey).encode("utf-8")).hexdigest()
        return signed


def _ts_to_seconds(token: str) -> float:
    parts = token.replace(",", ".").split(":")
    if len(parts) == 2:
        parts.insert(0, "0")
    return int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2])


def parse_srt_or_vtt(text: str) -> list[dict[str, Any]]:
    """Parse SRT or WebVTT caption files into normalized segment dicts."""
    lines = text.replace("\r", "").split("\n")
    segments: list[dict[str, Any]] = []
    i = 0
    while i < len(lines):
        m = _TIMING_RE.search(lines[i])
        if not m:
            i += 1
            continue
        i += 1
        chunk: list[str] = []
        while i < len(lines) and lines[i].strip():
            cleaned = re.sub(r"<[^>]+>", "", lines[i]).strip()
            if cleaned:
                chunk.append(cleaned)
            i += 1
        joined = " ".join(chunk).strip()
        if joined and (not segments or segments[-1]["text"] != joined):
            segments.append(
                {
                    "start": round(_ts_to_seconds(m.group("start")), 3),
                    "end": round(_ts_to_seconds(m.group("end")), 3),
                    "text": joined,
                }
            )
    return segments


def parse_bilibili_json_caption(payload: dict[str, Any]) -> list[dict[str, Any]]:
    """Parse Bilibili native JSON subtitle payload into normalized segments."""
    out: list[dict[str, Any]] = []
    for item in payload.get("body") or []:
        text = str(item.get("content") or "").strip()
        if text:
            out.append(
                {
                    "start": round(float(item.get("from") or 0.0), 3),
                    "end": round(float(item.get("to") or 0.0), 3),
                    "text": text,
                }
            )
    return out


def _choose_caption_file(files: list[Path], preferred: list[str]) -> tuple[Path | None, str]:
    if not files:
        return None, "unknown"

    def _lang(p: Path) -> str:
        parts = p.name.rsplit(".", 2)
        return parts[-2] if len(parts) >= 3 else "unknown"

    def _rank(p: Path) -> tuple[int, str]:
        lang = _lang(p).lower()
        for idx, cand in enumerate(preferred):
            if lang == cand.lower():
                return idx, lang
        return len(preferred), lang

    best = min(files, key=_rank)
    return best, _lang(best)


class BilibiliMediaConnector(BaseConnector):
    """Bilibili video/playlist subtitle collector via yt-dlp + WBI API fallback."""

    connector_id = "bilibili_media"
    source_type = "media"
    auth_mode = "cookie"

    def _cookie_source_path(self) -> Path | None:
        raw = os.environ.get("BILIBILI_COOKIE_FILE", "").strip()
        if raw and Path(raw).expanduser().is_file():
            return Path(raw).expanduser()
        state_path = bilibili_cookies_path(self.hub_cfg.state_dir)
        if state_path.is_file():
            return state_path
        return None

    def _cookie_dict(self) -> dict[str, str]:
        return load_cookie_dict(cookie_file=self._cookie_source_path(), env_var="BILIBILI_COOKIE")

    def _cookie_header(self) -> str:
        return cookie_dict_to_header(self._cookie_dict())

    def _netscape_cookie_file_for_ytdlp(self, tmp_dir: Path) -> str | None:
        src = self._cookie_source_path()
        if src and src.suffix.lower() != ".json":
            return str(src)
        cookies = self._cookie_dict()
        if cookies:
            return str(write_netscape_cookie_file(cookies, ".bilibili.com", tmp_dir / "bili_cookies.txt"))
        return None

    def health_check(self) -> HealthStatus:
        t0 = time.monotonic()
        try:
            data = self.http.get_json(
                "https://api.bilibili.com/x/web-interface/nav",
                headers={"Referer": "https://www.bilibili.com/", "Origin": "https://www.bilibili.com"},
                check_robots=False,
            )
            has_wbi = bool((data.get("data") or {}).get("wbi_img"))
            return HealthStatus(
                source_id=self.source_id,
                connector_id=self.connector_id,
                ok=has_wbi,
                auth_mode=self.auth_mode,
                sample_title=f"Bilibili nav API ok (wbi_img={has_wbi})",
                latency_ms=int((time.monotonic() - t0) * 1000),
                message="ok" if has_wbi else "wbi_img missing",
            )
        except Exception as exc:
            return HealthStatus(
                source_id=self.source_id,
                connector_id=self.connector_id,
                ok=False,
                auth_mode=self.auth_mode,
                latency_ms=int((time.monotonic() - t0) * 1000),
                message=str(exc)[:240],
                error_code=type(exc).__name__,
            )

    def discover(
        self,
        *,
        since: date | None = None,
        until: date | None = None,
        limit: int | None = None,
        **params: Any,
    ) -> Iterator[CandidateRef]:
        urls = params.get("urls") or self.cfg.get("urls") or []
        if isinstance(urls, str):
            urls = [urls]
        if not urls:
            return

        import yt_dlp

        ydl_opts: dict[str, Any] = {
            "quiet": True,
            "no_warnings": True,
            "extract_flat": True,
            "skip_download": True,
        }
        with tempfile.TemporaryDirectory(prefix="rhub_bili_disc_") as tmp:
            cookie_file = self._netscape_cookie_file_for_ytdlp(Path(tmp))
            if cookie_file:
                ydl_opts["cookiefile"] = cookie_file

            yielded = 0
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                for target_url in urls:
                    info = ydl.extract_info(str(target_url), download=False)
                    entries = info.get("entries") if isinstance(info, dict) and info.get("entries") else [info]
                    for entry in entries:
                        if not isinstance(entry, dict):
                            continue
                        vid = str(entry.get("id") or "")
                        wurl = str(entry.get("webpage_url") or entry.get("url") or target_url)
                        if not vid:
                            m = _BV_RE.search(wurl)
                            vid = m.group(1) if m else ""
                        if not vid:
                            continue
                        upload_d = str(entry.get("upload_date") or "")
                        pub_date = (
                            f"{upload_d[:4]}-{upload_d[4:6]}-{upload_d[6:8]}" if len(upload_d) == 8 else ""
                        )
                        yield CandidateRef(
                            external_id=vid,
                            dedup_key=f"{self.source_id}:{vid}",
                            title=str(entry.get("title") or vid).strip(),
                            canonical_url=canonicalize_url(wurl),
                            original_url=wurl,
                            publish_datetime=pub_date,
                            publish_date=pub_date,
                            publish_precision="day" if pub_date else "unknown",
                            author_or_org=str(entry.get("uploader") or "Bilibili"),
                            extra={"duration": entry.get("duration")},
                        )
                        yielded += 1
                        if limit and yielded >= limit:
                            return

    def _fetch_wbi_subtitle(self, bvid: str, preferred_langs: list[str]) -> tuple[list[dict[str, Any]], str, bytes]:
        cookie_header = self._cookie_header()
        headers = {
            "Referer": f"https://www.bilibili.com/video/{bvid}/",
            "Origin": "https://www.bilibili.com",
        }
        if cookie_header:
            headers["Cookie"] = cookie_header

        nav = self.http.get_json("https://api.bilibili.com/x/web-interface/nav", headers=headers, check_robots=False)
        wbi_img = (nav.get("data") or {}).get("wbi_img") or {}
        view = self.http.get_json(
            "https://api.bilibili.com/x/web-interface/view",
            params={"bvid": bvid},
            headers=headers,
            check_robots=False,
        )
        vdata = view.get("data") or {}
        aid, cid = vdata.get("aid"), vdata.get("cid")
        if not (aid and cid):
            return [], "unknown", b""

        params: dict[str, Any] = {"aid": aid, "cid": cid}
        if wbi_img.get("img_url") and wbi_img.get("sub_url"):
            img_key = wbi_img["img_url"].split("/")[-1].split(".")[0]
            sub_key = wbi_img["sub_url"].split("/")[-1].split(".")[0]
            params = WbiSigner.sign(params, img_key=img_key, sub_key=sub_key)
            player_url = "https://api.bilibili.com/x/player/wbi/v2"
        else:
            player_url = "https://api.bilibili.com/x/player/v2"

        pdata = self.http.get_json(player_url, params=params, headers=headers, check_robots=False)
        subs = ((pdata.get("data") or {}).get("subtitle") or {}).get("subtitles") or []
        if not subs:
            return [], "unknown", b""

        def _rank(s: dict[str, Any]) -> int:
            lan = str(s.get("lan") or "").lower()
            for idx, p in enumerate(preferred_langs):
                if lan == p.lower():
                    return idx
            return len(preferred_langs)

        best = min(subs, key=_rank)
        sub_url = str(best.get("subtitle_url") or "")
        if sub_url.startswith("//"):
            sub_url = "https:" + sub_url
        sub_resp = self.http.get(sub_url, check_robots=False)
        segments = parse_bilibili_json_caption(sub_resp.json())
        return segments, str(best.get("lan") or "unknown"), sub_resp.content

    def fetch_one(self, candidate: CandidateRef) -> RawEnvelope:
        import yt_dlp

        preferred = list(self.cfg.get("preferred_languages") or ["ai-zh", "zh-CN", "zh", "ai-en", "en"])
        segments: list[dict[str, Any]] = []
        lang = "unknown"
        raw_sub_bytes = b""
        raw_sub_name = ""
        route = "yt_dlp"

        with tempfile.TemporaryDirectory(prefix="rhub_bili_") as tmp:
            tmp_dir = Path(tmp)
            ydl_opts: dict[str, Any] = {
                "quiet": True,
                "no_warnings": True,
                "skip_download": True,
                "writesubtitles": True,
                "writeautomaticsub": True,
                "subtitleslangs": preferred,
                "outtmpl": str(tmp_dir / "%(id)s.%(ext)s"),
            }
            cookie_file = self._netscape_cookie_file_for_ytdlp(tmp_dir)
            if cookie_file:
                ydl_opts["cookiefile"] = cookie_file
            try:
                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    ydl.download([candidate.original_url])
                sub_files = [p for p in tmp_dir.glob("*") if p.suffix.lower() in (".srt", ".vtt")]
                chosen, lang = _choose_caption_file(sub_files, preferred)
                if chosen:
                    raw_sub_bytes = chosen.read_bytes()
                    raw_sub_name = chosen.name
                    segments = parse_srt_or_vtt(chosen.read_text(encoding="utf-8-sig", errors="replace"))
            except Exception:
                pass

        if not segments:
            bvm = _BV_RE.search(candidate.external_id) or _BV_RE.search(candidate.original_url)
            if bvm:
                segments, lang, raw_sub_bytes = self._fetch_wbi_subtitle(bvm.group(1), preferred)
                if segments:
                    route = "wbi_api"
                    raw_sub_name = f"{candidate.external_id}.{lang}.json"

        if not segments:
            raise HttpClientError(
                f"视频无可用在线字幕 ({candidate.original_url})；需配置 Cookie 或走离线 ASR",
                error_code="no_subtitles",
                retryable=False,
                url=candidate.original_url,
            )

        payload_obj = {
            "platform": "bilibili",
            "video_id": candidate.external_id,
            "title": candidate.title,
            "url": candidate.original_url,
            "uploader": candidate.author_or_org,
            "language": lang,
            "caption_source": route,
            "segments": segments,
        }
        plain = "\n".join(s["text"] for s in segments)
        attachments = (
            [
                AttachmentInput(
                    kind="subtitle",
                    filename=raw_sub_name or f"{candidate.external_id}.{lang}.srt",
                    mime_type="text/plain",
                    payload=raw_sub_bytes,
                )
            ]
            if raw_sub_bytes
            else []
        )

        return RawEnvelope(
            source_type=self.source_type,
            source_id=self.source_id,
            source_name=self.source_name,
            title=candidate.title,
            payload=json.dumps(payload_obj, ensure_ascii=False, indent=2).encode("utf-8"),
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
            account_or_channel=candidate.author_or_org,
            search_text=f"{candidate.title}\n{plain}".strip(),
            tags=["media", "bilibili", lang],
            attachments=attachments,
            source_meta={"platform": "bilibili", "language": lang, "segments_count": len(segments)},
            connector_id=self.connector_id,
            auth_mode=self.auth_mode,
            fetch_route=route,
        )


class YoutubeMediaConnector(BaseConnector):
    """YouTube video/playlist/channel subtitle collector via yt-dlp with proxy support."""

    connector_id = "youtube_media"
    source_type = "media"
    auth_mode = "none"

    def _cookie_file(self) -> str | None:
        raw = os.environ.get("YTC_COOKIE_FILE", "").strip()
        if raw and Path(raw).expanduser().is_file():
            return str(Path(raw).expanduser())
        return None

    def health_check(self) -> HealthStatus:
        t0 = time.monotonic()
        try:
            data = self.http.get_json(
                "https://www.youtube.com/oembed",
                params={"url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ", "format": "json"},
                check_robots=False,
            )
            return HealthStatus(
                source_id=self.source_id,
                connector_id=self.connector_id,
                ok=bool(data.get("title")),
                auth_mode=self.auth_mode,
                sample_title=str(data.get("title") or ""),
                latency_ms=int((time.monotonic() - t0) * 1000),
                message="ok",
            )
        except Exception as exc:
            return HealthStatus(
                source_id=self.source_id,
                connector_id=self.connector_id,
                ok=False,
                auth_mode=self.auth_mode,
                latency_ms=int((time.monotonic() - t0) * 1000),
                message=str(exc)[:240],
                error_code=type(exc).__name__,
            )

    def discover(
        self,
        *,
        since: date | None = None,
        until: date | None = None,
        limit: int | None = None,
        **params: Any,
    ) -> Iterator[CandidateRef]:
        urls = params.get("urls") or self.cfg.get("urls") or []
        if isinstance(urls, str):
            urls = [urls]
        if not urls:
            return

        import yt_dlp

        ydl_opts: dict[str, Any] = {
            "quiet": True,
            "no_warnings": True,
            "extract_flat": True,
            "skip_download": True,
        }
        cookie_file = self._cookie_file()
        if cookie_file:
            ydl_opts["cookiefile"] = cookie_file

        yielded = 0
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            for target_url in urls:
                info = ydl.extract_info(str(target_url), download=False)
                entries = info.get("entries") if isinstance(info, dict) and info.get("entries") else [info]
                for entry in entries:
                    if not isinstance(entry, dict) or not entry.get("id"):
                        continue
                    vid = str(entry["id"])
                    wurl = str(entry.get("webpage_url") or f"https://www.youtube.com/watch?v={vid}")
                    upload_d = str(entry.get("upload_date") or "")
                    pub_date = (
                        f"{upload_d[:4]}-{upload_d[4:6]}-{upload_d[6:8]}" if len(upload_d) == 8 else ""
                    )
                    yield CandidateRef(
                        external_id=vid,
                        dedup_key=f"{self.source_id}:{vid}",
                        title=str(entry.get("title") or vid).strip(),
                        canonical_url=canonicalize_url(wurl),
                        original_url=wurl,
                        publish_datetime=pub_date,
                        publish_date=pub_date,
                        publish_precision="day" if pub_date else "unknown",
                        author_or_org=str(entry.get("channel") or entry.get("uploader") or "YouTube"),
                        extra={"duration": entry.get("duration")},
                    )
                    yielded += 1
                    if limit and yielded >= limit:
                        return

    def fetch_one(self, candidate: CandidateRef) -> RawEnvelope:
        import yt_dlp

        preferred = list(self.cfg.get("preferred_languages") or ["zh-Hans", "zh-CN", "zh", "en-US", "en"])
        with tempfile.TemporaryDirectory(prefix="rhub_yt_") as tmp:
            tmp_dir = Path(tmp)
            ydl_opts: dict[str, Any] = {
                "quiet": True,
                "no_warnings": True,
                "skip_download": True,
                "writesubtitles": True,
                "writeautomaticsub": True,
                "subtitleslangs": preferred,
                "subtitlesformat": "vtt/srt/best",
                "outtmpl": str(tmp_dir / "%(id)s.%(ext)s"),
            }
            cookie_file = self._cookie_file()
            if cookie_file:
                ydl_opts["cookiefile"] = cookie_file
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([candidate.original_url])

            sub_files = [p for p in tmp_dir.glob("*") if p.suffix.lower() in (".vtt", ".srt")]
            chosen, lang = _choose_caption_file(sub_files, preferred)
            if not chosen:
                raise HttpClientError(
                    f"YouTube 视频无可用在线字幕 ({candidate.original_url})",
                    error_code="no_subtitles",
                    retryable=False,
                    url=candidate.original_url,
                )
            raw_bytes = chosen.read_bytes()
            segments = parse_srt_or_vtt(chosen.read_text(encoding="utf-8-sig", errors="replace"))
            if not segments:
                raise HttpClientError(
                    f"字幕解析为空 ({chosen.name})",
                    error_code="empty_subtitles",
                    retryable=False,
                    url=candidate.original_url,
                )

        payload_obj = {
            "platform": "youtube",
            "video_id": candidate.external_id,
            "title": candidate.title,
            "url": candidate.original_url,
            "channel": candidate.author_or_org,
            "language": lang,
            "caption_source": "yt_dlp_caption",
            "segments": segments,
        }
        plain = "\n".join(s["text"] for s in segments)
        return RawEnvelope(
            source_type=self.source_type,
            source_id=self.source_id,
            source_name=self.source_name,
            title=candidate.title,
            payload=json.dumps(payload_obj, ensure_ascii=False, indent=2).encode("utf-8"),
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
            account_or_channel=candidate.author_or_org,
            search_text=f"{candidate.title}\n{plain}".strip(),
            tags=["media", "youtube", lang],
            attachments=[
                AttachmentInput(
                    kind="subtitle",
                    filename=chosen.name,
                    mime_type="text/vtt",
                    payload=raw_bytes,
                )
            ],
            source_meta={"platform": "youtube", "language": lang, "segments_count": len(segments)},
            connector_id=self.connector_id,
            auth_mode=self.auth_mode,
            fetch_route="yt_dlp",
        )
