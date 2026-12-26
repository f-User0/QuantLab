"""Unified Indicator Catalog (24,984+ Wind indicators + Policy + DM High-Freq + Curve).

Directly solves `bond-strategy`'s missing `economic_group / availability_lag_bdays / description`
gap by materializing a single authoritative `indicator_catalog.parquet`.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Iterable

import pandas as pd

from research_hub.curated.schemas import IndicatorMeta

_FREQ_MAP = {
    "日": "daily",
    "周": "weekly",
    "月": "monthly",
    "季": "quarterly",
    "年": "yearly",
    "daily": "daily",
    "weekly": "weekly",
    "monthly": "monthly",
    "quarterly": "quarterly",
    "event": "event",
    "high_freq": "high_freq",
}

_DEFAULT_TARGETS = {"TB1YWI0C", "TB3YWI0C", "TB5YWI0C", "TB7YWI0C", "TB0YWI0C"}
_FOREIGN_CODE_RE = re.compile(r"^(?:D|J|JE|K)(?:1Y|5Y|10Y)", re.IGNORECASE)


def _infer_economic_group(name: str, code: str) -> str:
    n = name or ""
    if code.startswith("POLICY__"):
        return "政策文本信号"
    if code.startswith("CURVE__") or code in _DEFAULT_TARGETS or "国债" in n and "收益率" in n:
        return "国债收益率与曲线"
    if code.startswith("DM__") or any(k in n for k in ("DR00", "R007", "SHIBOR", "回购", "逆回购", "MLF", "OMO", "存单", "资金")):
        return "流动性与资金面"
    if any(k in n for k in ("CPI", "PPI", "通胀", "物价", "猪肉", "原油", "布伦特", "螺纹钢", "铜")):
        return "通货膨胀与商品"
    if any(k in n for k in ("GDP", "PMI", "工业增加值", "固定资产", "消费品", "出口", "进口", "地产", "房地产")):
        return "经济增长与景气"
    if any(k in n for k in ("社融", "社会融资", "M1", "M2", "贷款", "存款", "准备金", "财政")):
        return "货币信贷与财政"
    if any(k in n for k in ("美国", "美债", "美元", "欧元", "日元", "联邦基金", "全球")) or _FOREIGN_CODE_RE.search(code):
        return "海外市场与汇率"
    if any(k in n for k in ("信用债", "企业债", "城投", "利差")):
        return "信用与估值利差"
    return "宏观与市场其他"


def _infer_lag_bdays(freq: str, raw_lag: str) -> int:
    try:
        v = int(float(raw_lag))
        if v >= 0:
            return v
    except (ValueError, TypeError):
        pass
    if freq == "monthly":
        return 10  # Conservative default if release calendar not yet verified
    if freq == "quarterly":
        return 15
    return 0


def build_builtin_policy_indicators() -> list[IndicatorMeta]:
    """Built-in Layer 4 metadata for policy text signals, curve features, and DM high-freq metrics."""
    items = [
        ("POLICY__tone", "政策文本综合语调分", "event", "政策文本信号", "分/千字", 0, "四维政策词典净语调密度之和(+偏紧/利率上行, -偏松/利率下行)"),
        ("POLICY__monetary", "货币政策词典净分", "event", "政策文本信号", "分/千字", 0, "货币工具与流动性细粒度词典净密度"),
        ("POLICY__fiscal", "财政政策词典净分", "event", "政策文本信号", "分/千字", 0, "财政供给与赤字词典净密度"),
        ("POLICY__economy", "经济形势词典净分", "event", "政策文本信号", "分/千字", 0, "宏观需求与地产风险词典净密度"),
        ("POLICY__price", "物价通胀词典净分", "event", "政策文本信号", "分/千字", 0, "通胀与价格预期词典净密度"),
        ("POLICY__mon_stance", "货币政策总基调有序档位", "event", "政策文本信号", "档位", 0, "稳健=0, 适度宽松=-3, 稳健中性=+1.5 (含A5外盘/回顾主语净化)"),
        ("POLICY__fis_stance", "财政政策总基调有序档位", "event", "政策文本信号", "档位", 0, "积极=1, 更加积极=3"),
        ("POLICY__urgency", "政策紧迫度脉冲", "event", "政策文本信号", "分/千字", 0, "超常规/紧迫感/增量政策等边际紧迫度密度"),
        ("POLICY__E", "政策可执行性得分E", "event", "政策文本信号", "分/千字", 0, "动词确定性+资金+硬时点+责任主体综合可执行性"),
        ("POLICY__K", "政策约束强度K", "event", "政策文本信号", "分/千字", 0, "硬约束与防空转/隐性债务扣分密度"),
        ("POLICY__novelty", "政策文本4-gram新颖度", "event", "政策文本信号", "比例", 0, "相对同信源上一期新增字符4-gram占比"),
        ("CURVE__level", "国债收益率曲线水平因子", "daily", "国债收益率与曲线", "%", 0, "1Y/3Y/5Y/7Y/10Y 国债收益率均值"),
        ("CURVE__slope_10y_1y", "10Y-1Y国债期限利差", "daily", "国债收益率与曲线", "%", 0, "TB0YWI0C - TB1YWI0C"),
        ("CURVE__slope_10y_3y", "10Y-3Y国债期限利差", "daily", "国债收益率与曲线", "%", 0, "TB0YWI0C - TB3YWI0C"),
        ("CURVE__curvature_1_5_10", "1-5-10Y国债蝶式曲率", "daily", "国债收益率与曲线", "%", 0, "2*TB5YWI0C - TB1YWI0C - TB0YWI0C"),
        *[
            (f"CURVE__{t}_d{d}", f"{t.upper()}国债收益率{d}日变动", "daily", "国债收益率与曲线", "%", 0, f"{t.upper()}国债收益率{d}日一阶差分")
            for t in ("1y", "3y", "5y", "7y", "10y")
            for d in (1, 5)
        ],
        ("TB1YWI0C", "中国1年期国债收益率", "daily", "国债收益率与曲线", "%", 0, "1年期国债收益率收盘值(目标序列)"),
        ("TB3YWI0C", "中国3年期国债收益率", "daily", "国债收益率与曲线", "%", 0, "3年期国债收益率收盘值(目标序列)"),
        ("TB5YWI0C", "中国5年期国债收益率", "daily", "国债收益率与曲线", "%", 0, "5年期国债收益率收盘值(目标序列)"),
        ("TB7YWI0C", "中国7年期国债收益率", "daily", "国债收益率与曲线", "%", 0, "7年期国债收益率收盘值(目标序列)"),
        ("TB0YWI0C", "中国10年期国债收益率", "daily", "国债收益率与曲线", "%", 0, "10年期国债收益率收盘值(目标序列)"),
        ("DM__bsforce_net_5m", "DM国利5分钟机构净买卖力量", "high_freq", "流动性与资金面", "亿元", 0, "分机构5分钟累计净买卖力量高频序列"),
        ("DM__funds_dr007", "DM盘中DR007资金报价", "high_freq", "流动性与资金面", "%", 0, "银行间7天质押式回购盘中报价"),
    ]
    out: list[IndicatorMeta] = []
    for sid, name, freq, grp, unit, lag, desc in items:
        out.append(
            IndicatorMeta(
                series_id=sid,
                canonical_name=name,
                aliases=[name, sid],
                source_system="policy_engine" if sid.startswith("POLICY__") else ("dm" if sid.startswith("DM__") else "curated"),
                frequency=freq,
                economic_group=grp,
                unit=unit,
                availability_lag_bdays=lag,
                is_target_candidate=sid in _DEFAULT_TARGETS,
                description=desc,
            )
        )
    return out


def import_wind_indicators_csv(csv_path: Path | str) -> list[IndicatorMeta]:
    """Import 24,984+ Wind indicators from `api_wind_indicators_all.csv` into IndicatorMeta."""
    df = pd.read_csv(csv_path, encoding="utf-8-sig", low_memory=False)
    metas: list[IndicatorMeta] = []
    seen: set[str] = set()

    for row in df.to_dict(orient="records"):
        code = str(row.get("indicators_code") or row.get("wind_code") or "").strip()
        if not code or code.lower() == "nan" or code in seen:
            continue
        seen.add(code)
        name = str(row.get("indicators_name") or row.get("indicators_display_name") or code).strip()
        disp = str(row.get("indicators_display_name") or "").strip()
        wname = str(row.get("wind_name") or "").strip()
        aliases = list(dict.fromkeys([x for x in (name, disp, wname, code) if x and x.lower() != "nan"]))

        raw_freq = str(row.get("frequency") or "daily").strip()
        freq = _FREQ_MAP.get(raw_freq, raw_freq.lower() or "daily")
        grp = _infer_economic_group(name, code)
        lag = _infer_lag_bdays(freq, str(row.get("lag_length") or ""))
        tz_shift = 1 if (_FOREIGN_CODE_RE.search(code) or grp == "海外市场与汇率") else 0
        unit = str(row.get("indicators_unit") or "").strip()
        if unit.lower() == "nan":
            unit = ""
        tenor = str(row.get("bond_tenor") or "").strip()
        if tenor.lower() == "nan":
            tenor = ""
        src = str(row.get("indicators_source") or "wind").strip()
        if src.lower() == "nan" or not src:
            src = "wind"

        metas.append(
            IndicatorMeta(
                series_id=code,
                canonical_name=name,
                aliases=aliases,
                source_system=src,
                frequency=freq,
                economic_group=grp,
                bond_tenor=tenor,
                unit=unit,
                availability_lag_bdays=lag,
                timezone_shift_bdays=tz_shift,
                is_target_candidate=code in _DEFAULT_TARGETS,
                description=f"{name} ({freq}, {grp})",
            )
        )
    return metas


class IndicatorCatalogManager:
    """Persist and query `curated/features/indicator_catalog.parquet`."""

    def __init__(self, curated_dir: Path) -> None:
        self.curated_dir = Path(curated_dir)
        self.path = self.curated_dir / "features" / "indicator_catalog.parquet"

    def save(self, metas: Iterable[IndicatorMeta]) -> Path:
        by_id: dict[str, IndicatorMeta] = {}
        # Load existing first for idempotent upsert
        if self.path.is_file():
            for existing in self.load():
                by_id[existing.series_id] = existing
        for m in metas:
            by_id[m.series_id] = m

        rows = [m.model_dump() for m in by_id.values()]
        self.path.parent.mkdir(parents=True, exist_ok=True)
        pd.DataFrame(rows).to_parquet(self.path, index=False)
        return self.path

    def load(self) -> list[IndicatorMeta]:
        if not self.path.is_file():
            return []
        df = pd.read_parquet(self.path)
        out: list[IndicatorMeta] = []
        for row in df.to_dict(orient="records"):
            aliases = row.get("aliases")
            if aliases is None:
                row["aliases"] = []
            elif not isinstance(aliases, list):
                row["aliases"] = list(aliases)
            out.append(IndicatorMeta(**row))
        return out

    def load_frame(self) -> pd.DataFrame:
        if not self.path.is_file():
            return pd.DataFrame(columns=list(IndicatorMeta.model_fields.keys()))
        return pd.read_parquet(self.path)
