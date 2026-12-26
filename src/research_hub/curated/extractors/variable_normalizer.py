"""Financial/EDB variable normalization & indicator-catalog readiness scoring.

Upgraded from `factor-lab/.../variable_utils.py` to support both Wind EDB bond/macro
indicators and technical-analysis / high-frequency market variables, while computing
`data_readiness_score` against Layer 4 IndicatorCatalog.
"""

from __future__ import annotations

import re
from typing import Any, Mapping

from research_hub.curated.schemas import IndicatorMeta, LocalAvailability, ReproductionDataReq, RequiredInput

_CN_TENOR_MAP = {
    "一年": "1Y",
    "二年": "2Y",
    "两年": "2Y",
    "三年": "3Y",
    "五年": "5Y",
    "七年": "7Y",
    "十年": "10Y",
    "二十年": "20Y",
    "三十年": "30Y",
    "五十年": "50Y",
}

# Built-in canonical aliases for high-frequency / treasury / policy series
_BUILTIN_CANONICAL_CODES: dict[str, tuple[str, str]] = {
    "中国1年期国债收益率": ("TB1YWI0C", "daily"),
    "中国3年期国债收益率": ("TB3YWI0C", "daily"),
    "中国5年期国债收益率": ("TB5YWI0C", "daily"),
    "中国7年期国债收益率": ("TB7YWI0C", "daily"),
    "中国10年期国债收益率": ("TB0YWI0C", "daily"),
    "10年期国债到期收益率": ("TB0YWI0C", "daily"),
    "10年期国债收益率": ("TB0YWI0C", "daily"),
    "中国DR007": ("DR007", "daily"),
    "中国DR001": ("DR001", "daily"),
    "中国R007": ("R007", "daily"),
    "政策语调因子": ("POLICY__tone", "event"),
    "货币政策基调档位": ("POLICY__mon_stance", "event"),
}


def _compact(value: Any) -> str:
    return re.sub(r"\s+", "", str(value or "")).strip()


def _display(value: Any) -> str:
    return re.sub(r"[ \t]+", " ", str(value or "")).strip()


def normalize_tenor(token: str) -> str:
    t = _compact(token).upper()
    for cn, en in _CN_TENOR_MAP.items():
        t = t.replace(cn, en)
    t = t.replace("年期", "Y").replace("年", "Y").replace("个月", "M").replace("月", "M")
    if re.fullmatch(r"\d+(?:\.\d+)?", t):
        t = f"{t}Y"
    return t


def _tenor_years(token: str) -> float:
    m = re.match(r"(\d+(?:\.\d+)?)(Y|M)$", normalize_tenor(token))
    if not m:
        return -1.0
    v = float(m.group(1))
    return v if m.group(2) == "Y" else v / 12.0


def normalize_tenor_pair(text: str) -> str:
    t = _compact(text).upper().replace("年期", "年")
    patterns = [
        r"(\d+(?:\.\d+)?)[-—–~](\d+(?:\.\d+)?)(?=.*(?:利差|期限|收益率))",
        r"(\d+(?:\.\d+)?(?:Y|年|M|个月|月))[-—–~至与和](\d+(?:\.\d+)?(?:Y|年|M|个月|月))",
        r"(\d+(?:\.\d+)?)Y(?:与|和|-|—|–|至)(\d+(?:\.\d+)?)Y",
    ]
    for pat in patterns:
        m = re.search(pat, t)
        if m:
            left = normalize_tenor(m.group(1))
            right = normalize_tenor(m.group(2))
            if _tenor_years(left) >= 0 and _tenor_years(right) >= 0 and _tenor_years(left) < _tenor_years(right):
                left, right = right, left
            return f"{left}-{right}"
    return ""


def _infer_asset(text: str) -> str:
    c = _compact(text)
    if any(k in c for k in ("美债", "美国国债", "美国10", "美国30", "10Y美国")):
        return "美债"
    if "股份行" in c and "存单" in c:
        return "股份行同业存单"
    if "AAA" in c.upper() and "存单" in c:
        return "AAA同业存单"
    if "同业存单" in c or "存单" in c:
        return "同业存单"
    if "国开债" in c or "国开" in c:
        return "国开债"
    if "地方债" in c:
        return "地方债"
    if any(k in c for k in ("国债期货", "期债", "TL合约", "T合约", "TF合约", "TS合约")):
        return "国债期货"
    if "国债" in c or "中债" in c:
        return "国债"
    return "通用"


def _edb_tenor_label(tenor: str) -> str:
    t = normalize_tenor(tenor)
    m = re.match(r"(\d+(?:\.\d+)?)(Y|M)$", t)
    if not m:
        return t
    val, unit = m.groups()
    if val.endswith(".0"):
        val = val[:-2]
    return f"{val}年期" if unit == "Y" else f"{val}个月"


def to_edb_query_variable(variable: str) -> str:
    """Normalize raw variable phrase into Wind EDB / canonical query-friendly name."""
    text = _display(variable)
    compact = _compact(text)
    if not compact:
        return ""

    for pat in (r"DR\d{3}", r"FR\d{3}", r"(?<![A-Z])R\d{3}", r"OMO", r"MLF", r"IRS"):
        m = re.search(pat, text, flags=re.I)
        if m:
            return f"中国{m.group(0).upper()}"

    for pat in (r"Repo\s*(\d+)Y", r"SHIBOR\s*(\d+)([MY])"):
        m = re.search(pat, text, flags=re.I)
        if m:
            return f"中国{_compact(m.group(0)).upper()}"

    for term in ("PMI", "CPI", "PPI", "M2", "LPR", "GDP"):
        if re.search(rf"(?<![A-Za-z]){re.escape(term)}(?![A-Za-z])", text, flags=re.I) and "国债" not in compact:
            return f"中国{term}"
    if "社融" in compact or "社会融资规模" in compact:
        return "中国社会融资规模"

    tenor_m = re.search(
        r"(十年|二年|两年|五年|七年|三十年|一年|\d+(?:\.\d+)?\s*(?:Y|年期|年|M|个月|月))",
        text,
        flags=re.I,
    )
    if tenor_m and any(k in compact for k in ("国债", "美债", "国开", "地方债", "存单")):
        asset = _infer_asset(text)
        tenor = normalize_tenor(tenor_m.group(1))
        prefix = "美国" if asset == "美债" else "中国"
        label = _edb_tenor_label(tenor)
        inst = asset if asset in {"国开债", "地方债", "股份行同业存单", "AAA同业存单", "同业存单"} else "国债"
        if "非活跃券" in compact:
            return f"{prefix}{label}{inst}非活跃券收益率"
        if "活跃券" in compact:
            return f"{prefix}{label}{inst}活跃券收益率"
        return f"{prefix}{label}{inst}收益率"

    return text.upper() if re.search(r"(?:TL|T|TF|TS)\d{3,4}", text, flags=re.I) else text


class CatalogLookup:
    """Fast in-memory lookup index built from Layer 4 IndicatorMeta records."""

    def __init__(self, metas: list[IndicatorMeta] | None = None) -> None:
        self.by_code: dict[str, IndicatorMeta] = {}
        self.by_name: dict[str, IndicatorMeta] = {}
        self._all_names: list[tuple[str, IndicatorMeta]] = []
        for m in metas or []:
            self.by_code[m.series_id.upper()] = m
            for n in [m.canonical_name, *m.aliases]:
                cn = _compact(n).lower()
                if cn and cn not in self.by_name:
                    self.by_name[cn] = m
                    self._all_names.append((cn, m))

    def match(self, raw_name: str, canonical_name: str) -> IndicatorMeta | None:
        # 1. Direct code match
        for cand in (raw_name, canonical_name):
            cu = _compact(cand).upper()
            if cu in self.by_code:
                return self.by_code[cu]
        # 2. Exact normalized name/alias match
        for cand in (canonical_name, raw_name):
            cn = _compact(cand).lower()
            if cn in self.by_name:
                return self.by_name[cn]
        # 3. Built-in mapping fallback -> check code in catalog
        for cand in (canonical_name, raw_name):
            if cand in _BUILTIN_CANONICAL_CODES:
                code, freq = _BUILTIN_CANONICAL_CODES[cand]
                if code.upper() in self.by_code:
                    return self.by_code[code.upper()]
                return IndicatorMeta(
                    series_id=code,
                    canonical_name=cand,
                    frequency=freq,
                    source_system="builtin",
                )
        # 4. Safe substring match for descriptive Wind indicator names (>=5 chars)
        cn = _compact(canonical_name).lower()
        if len(cn) >= 5:
            for k, meta in self._all_names:
                if cn in k or (len(k) >= 5 and k in cn):
                    return meta
        return None


def normalize_inputs(
    raw_vars: list[str],
    catalog: CatalogLookup | Mapping[str, IndicatorMeta] | None = None,
) -> list[RequiredInput]:
    """Normalize raw variable strings and link them to Layer 4 IndicatorCatalog."""
    if isinstance(catalog, Mapping):
        lookup = CatalogLookup(list(catalog.values()))
    else:
        lookup = catalog or CatalogLookup()

    out: list[RequiredInput] = []
    seen: set[str] = set()
    for raw in raw_vars:
        disp = _display(raw)
        if not disp:
            continue
        canon = to_edb_query_variable(disp)
        key = _compact(canon or disp).lower()
        if key in seen:
            continue
        seen.add(key)

        matched = lookup.match(disp, canon)
        out.append(
            RequiredInput(
                raw_name=disp,
                canonical_name=canon or disp,
                indicator_code=matched.series_id if matched else "",
                frequency=matched.frequency if matched else "",
                matched_in_catalog=matched is not None,
                source_hint=matched.source_system if matched else "",
            )
        )
    return out


def compute_data_readiness(inputs: list[RequiredInput]) -> float:
    """Compute [0.0, 1.0] fraction of required inputs available in the Layer 4 catalog."""
    if not inputs:
        return 0.0
    matched = sum(1 for item in inputs if item.matched_in_catalog)
    return round(matched / len(inputs), 4)


# Hub built-in market_data / curated data availability hints
_HUB_NATIVE_CATEGORIES = {"rates_yield", "policy_text"}
_HUB_PARTIAL_CATEGORIES = {"market_ohlcv", "macro_indicator", "high_freq_tick"}


def _infer_category_from_name(name: str, domain: str) -> str:
    c = _compact(name).lower()
    if any(k in c for k in ("逐笔", "盘口", "订单流", "tkn", "gvn", "买卖力量", "tick", "level2")):
        return "high_freq_tick"
    if any(k in c for k in ("国债", "国开", "收益率", "曲线", "利差", "dr00", "r007", "shibor", "omo", "mlf", "存单")):
        return "rates_yield"
    if any(k in c for k in ("政策", "会议", "语调", "央行", "政治局")):
        return "policy_text"
    if any(k in c for k in ("gdp", "pmi", "cpi", "ppi", "社融", "工业", "通胀", "出口", "宏观")):
        return "macro_indicator"
    if any(k in c for k in ("k线", "均线", "ma", "ema", "macd", "rsi", "成交量", "换手", "收盘价", "开盘价", "缠论", "中枢", "背驰")):
        return "market_ohlcv"
    if domain in ("technical_analysis", "equity", "futures"):
        return "market_ohlcv"
    if domain == "high_freq":
        return "high_freq_tick"
    if domain == "macro":
        return "macro_indicator"
    return "rates_yield"


def _infer_default_fields(category: str) -> list[str]:
    return {
        "market_ohlcv": ["open", "high", "low", "close", "volume"],
        "high_freq_tick": ["timestamp", "price", "volume", "bid1", "ask1"],
        "rates_yield": ["date", "ytm", "clean_price"],
        "macro_indicator": ["obs_date", "available_datetime", "value"],
        "policy_text": ["publish_datetime", "title", "body_markdown"],
        "orderbook": ["event_ts", "bid_levels", "ask_levels", "trade_dir"],
        "fundamental": ["report_date", "available_datetime", "metric_value"],
    }.get(category, ["date", "value"])


def build_reproduction_data_spec(
    raw_specs: list[dict[str, Any]] | None,
    normalized_inputs: list[RequiredInput],
    *,
    domain: str = "rates_bond",
    default_freq: str = "daily",
    catalog: CatalogLookup | None = None,
    available_hf_datasets: set[str] | None = None,
) -> list[ReproductionDataReq]:
    """Build & annotate `reproduction_data_spec` with `local_availability` against Layer 4 & Hub capabilities."""
    lookup = catalog or CatalogLookup()
    hf_sets = available_hf_datasets or set()
    specs_out: list[ReproductionDataReq] = []

    def _assess_availability(
        data_name: str,
        category: str,
        req_fields: list[str],
    ) -> tuple[LocalAvailability, str]:
        # Check direct catalog match on data_name or required fields
        hit_codes: list[str] = []
        m_main = lookup.match(data_name, to_edb_query_variable(data_name))
        if m_main is not None:
            hit_codes.append(m_main.series_id)
        for f in req_fields:
            mf = lookup.match(f, to_edb_query_variable(f))
            if mf is not None and mf.series_id not in hit_codes:
                hit_codes.append(mf.series_id)
        # Also check normalized_inputs already matched for this asset
        inp_hits = [i.indicator_code for i in normalized_inputs if i.matched_in_catalog and i.indicator_code]

        if hit_codes:
            return "available_in_hub", f"本地指标库已匹配: {', '.join(hit_codes[:4])}"
        if category == "high_freq_tick" and hf_sets:
            return "partial", f"本地已有高频数据集({', '.join(sorted(hf_sets)[:3])})，需核对标的范围"
        if category in _HUB_NATIVE_CATEGORIES and inp_hits:
            return "available_in_hub", f"本地枢纽已覆盖关联指标: {', '.join(inp_hits[:4])}"
        if category == "policy_text":
            return "available_in_hub", "本地政策语料与 POLICY__* 信号引擎已内置"
        if category == "market_ohlcv":
            return "available_in_hub", "可通过本枢纽内置行情采集器(em_kline/futures)按需拉取日/分钟K线"
        if category in _HUB_PARTIAL_CATEGORIES and inp_hits:
            return "partial", f"部分变量已入库({', '.join(inp_hits[:3])})，其余需外部补充"
        return "need_external", "本地尚未入库，复现前需从外部行情/Wind/数据库补充"

    # 1. Process explicit specs returned by LLM/local_mlx
    for item in raw_specs or []:
        if not isinstance(item, dict):
            continue
        dname = _display(item.get("data_name") or item.get("name") or "")
        if not dname:
            continue
        cat = _display(item.get("category") or "") or _infer_category_from_name(dname, domain)
        freq = _display(item.get("frequency") or "") or default_freq
        raw_fields = item.get("required_fields") or []
        if isinstance(raw_fields, str):
            raw_fields = [x.strip() for x in re.split(r"[,，、;；]", raw_fields) if x.strip()]
        req_fields = [str(x).strip() for x in raw_fields if str(x).strip()] or _infer_default_fields(cat)
        min_hist = _display(item.get("min_history") or "") or ("3年+" if freq in ("daily", "weekly") else "1年+")
        avail, auto_note = _assess_availability(dname, cat, req_fields)
        user_note = _display(item.get("notes") or "")
        notes = f"{user_note}；{auto_note}".strip("；") if user_note else auto_note
        specs_out.append(
            ReproductionDataReq(
                data_name=dname,
                category=cat,
                frequency=freq,
                required_fields=req_fields,
                min_history=min_hist,
                local_availability=avail,
                notes=notes,
            )
        )

    # 2. Fallback synthesis from normalized_inputs (ensures rule mode & sparse LLM outputs are NEVER empty)
    if not specs_out:
        if normalized_inputs:
            grouped: dict[str, list[RequiredInput]] = {}
            for inp in normalized_inputs:
                cat = _infer_category_from_name(inp.canonical_name or inp.raw_name, domain)
                grouped.setdefault(cat, []).append(inp)
            for cat, inps in grouped.items():
                fields = [i.canonical_name or i.raw_name for i in inps]
                matched_cnt = sum(1 for i in inps if i.matched_in_catalog)
                if matched_cnt == len(inps):
                    avail: LocalAvailability = "available_in_hub"
                    codes = [i.indicator_code for i in inps if i.indicator_code]
                    note = f"全部所需变量已命中本地指标库({', '.join(codes[:4])})"
                elif matched_cnt > 0:
                    avail = "partial"
                    codes = [i.indicator_code for i in inps if i.indicator_code]
                    note = f"已命中 {matched_cnt}/{len(inps)} 个变量({', '.join(codes[:4])})，缺失项需外部补充"
                else:
                    avail, note = _assess_availability(fields[0], cat, fields)
                specs_out.append(
                    ReproductionDataReq(
                        data_name=f"{cat} 所需数据 ({' / '.join(fields[:3])})",
                        category=cat,
                        frequency=inps[0].frequency or default_freq,
                        required_fields=fields,
                        min_history="3-5年（覆盖完整牛熊周期）" if default_freq in ("daily", "weekly", "monthly") else "6-12个月高频连续样本",
                        local_availability=avail,
                        notes=note,
                    )
                )
        else:
            cat = _infer_category_from_name("", domain)
            avail, note = _assess_availability(domain, cat, [])
            specs_out.append(
                ReproductionDataReq(
                    data_name=f"{domain} 标的量价/利率历史序列",
                    category=cat,
                    frequency=default_freq,
                    required_fields=_infer_default_fields(cat),
                    min_history="3年+",
                    local_availability=avail,
                    notes=note,
                )
            )

    return specs_out
