"""Whole-report two-stage evidence synthesizer, PDF empirical figure extractor & anti-fluff quality gate (v4).

Pipeline:
  0. Source Document Pre-Deduplication (`deduplicate_source_documents`)
  1. Stage A (`discover_factors`): Whole-report digest (skipping covers, TOC dot-leaders,
     and legal disclaimers) -> discover 1-4 substantive factors/methodologies with page pointers.
  2. Stage B (`synthesize_candidate`): Gather cross-page definition + formula + empirical
     pages & tables -> synthesize publication-grade 4-section JSON memo via local MLX (default
     `mlx-community/Qwen2.5-14B-Instruct-4bit`).
  3. Empirical Figure Extraction (`extract_empirical_figures_from_pdf`): Extract real embedded
     charts or smart-crop vector chart canvases from empirical pages (strictly filtering
     logos, QR codes, covers, and thin banners) into `curated/assets/figures/{asset_id}/`.
  4. Hard Anti-Fluff Quality Gate (`evaluate_memo_quality`): Reject pseudo-formulas, circular
     tautologies, hollow overview slogans, and unverified quotes into `audit_status="review_queue"`.
  5. Cross-Report Multi-Signal Deduplication (`deduplicate_research_assets`).
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

import numpy as np
import pymupdf
import yaml
from PIL import Image

from research_hub.common.utils import ensure_relative_posix, now_iso
from research_hub.curated.extractors.asset_extractor import (
    JsonLLMProtocol,
    _VALID_ASSET_TYPES,
    _VALID_DIRS,
    _VALID_DOMAINS,
    _VALID_FREQS,
    _VALID_GRANULARITIES,
    verify_quote_in_text,
)
from research_hub.curated.extractors.deduplicator import (
    deduplicate_research_assets,
    deduplicate_source_documents,
)
from research_hub.curated.extractors.llm_client import LLMError
from research_hub.curated.extractors.variable_normalizer import (
    CatalogLookup,
    build_reproduction_data_spec,
    compute_data_readiness,
    normalize_inputs,
)
from research_hub.curated.schemas import (
    CleanedDocument,
    EmpiricalFigure,
    EmpiricalMetric,
    EvidenceQuote,
    ExtractorMeta,
    IndicatorExplanation,
    ResearchAsset,
)

DEFAULT_V4_MODEL = "mlx-community/Qwen2.5-14B-Instruct-4bit"

_TOC_LEADER_RE = re.compile(r"\.{5,}\s*\d+")
_DISCLAIMER_PAGE_RE = re.compile(
    r"(?:免责声明|分析师声明|投资评级说明|法律声明|特别声明|评级标准|信息披露)"
)
_EMPIRICAL_CAPTION_RE = re.compile(
    r"(?:图表?|图)\s*\d+[\s:：.\-—][^\n]{2,70}"
)
_EMPIRICAL_KEYWORD_RE = re.compile(
    r"(?:净值|收益|分层|回测|走势|IC|IR|胜率|夏普|多空|超额|溢价|衰减|中枢|背驰|相关性|回归|分布|曲线|样本)"
)

# --- Hard Anti-Fluff Quality Gate Patterns ---
_PSEUDO_FORMULA_PATTERNS = [
    re.compile(r"β\s*1\s*[*×]?\s*因子\s*1|因子\s*1\s*\+\s*.*因子\s*2", re.IGNORECASE),
    re.compile(r"factor[\s_]*1\s*\+\s*.*factor[\s_]*2", re.IGNORECASE),
    re.compile(r"^\s*[yY]\s*=\s*[fFgG]\s*\(\s*[xX]\s*\)\s*$"),
    re.compile(r"^\s*[yY]\s*=\s*[aAα]\s*[xX]\s*\+\s*[bBβ]\s*$"),
    re.compile(r"^\s*[xX]\s*=\s*[yY]\s*$"),
    re.compile(r"\\beta_?1.*因子1|因子1.*因子2"),
]
_CIRCULAR_FAILURE_RE = re.compile(
    r"^(?:因子失效时?|策略失效时?|模型失效时?|信号失效时?|当因子失效时?|市场变化时?|市场环境变化时?)[。.]?$"
)
_CIRCULAR_MISSING_PARAM_RE = re.compile(
    r"^(?:因子的具体定义|具体因子|具体指标|模型具体参数|具体公式|暂无|无)$"
)
_HOLLOW_HYPOTHESIS_RE = re.compile(
    r"(?:一些(?:平时)?关注度不高的指标.*影响.*波动|"
    r"某些指标会影响(?:市场|收益率|价格)波动|"
    r"相关指标会影响(?:市场|资产)表现)"
)

# --- v5 Category-Aware Anti-Fluff Gate Patterns ---
_BUNDLED_FACTOR_TITLE_RE = re.compile(
    r"(?:影响因子筛选|因子筛选|多因子(?:体系|模型|组合|应用|框架|策略|研究)|"
    r"(?:高频)?量价因子在.{1,16}(?:应用|表现|检验|研究)|"
    r"高频因子(?:体系|研究|综述|应用|在.{1,16}(?:应用|表现))|"
    r"因子在.{1,16}中的应用|因子库构建|大类因子(?:综述|框架|研究))"
)
_QUANT_LOGIC_TOKEN_RE = re.compile(
    r"(?:[=+\-*/÷×<>]|比值|差值|斜率|均值|标准差|分位数|收益率|bps|%|阈值|排名|rank|zscore|回归|相关|净流入|占比|偏离|面积|背驰)",
    re.IGNORECASE,
)
_GENERIC_RECOMMENDATION_RE = re.compile(
    r"(?:建议(?:超配|低配|关注|均衡配置|逢低买入)|资产配置建议|投资建议|后市展望|行情回顾)"
)
_METHODOLOGY_SUBSTANCE_RE = re.compile(
    r"(?:特征筛选|降维|正交|模型|神经网络|GRU|LSTM|Transformer|GBDT|XGBoost|LightGBM|随机森林|回归|"
    r"回测|样本外|交叉验证|消融|损失函数|目标函数|组合优化|风险平价|均值方差|缠论|分型|中枢|背驰|算法|架构|流程|步骤)",
    re.IGNORECASE,
)
_VALID_CATEGORIES = {"factor", "methodology"}

# --- v6 Deterministic Reclassification & Template-Leak Guard Patterns ---
_HARD_ML_MODEL_RE = re.compile(
    r"(?:挖掘|神经网络|GRU|Transformer|LSTM|CNN|GNN|LightGBM|XGBoost|CatBoost|深度学习|机器学习)",
    re.IGNORECASE,
)
_METHODOLOGY_RECLASSIFY_RE = re.compile(
    r"(?:挖掘|神经网络|GRU|Transformer|LSTM|CNN|GNN|LightGBM|XGBoost|CatBoost|"
    r"机器学习|深度学习|框架|流水线|低频化|合成方法|组合构建|筛选方法|回测|对比|特征筛选|模型架构)",
    re.IGNORECASE,
)
_EXPLICIT_CLOSED_FORM_FACTOR_RE = re.compile(
    r"(?:(?:^|[\s\W_])(?:SMA|WMA|HMA|TRIMA|EMA|MACD|RSI|SIGN|ACT)(?:$|[\s\W_\u4e00-\u9fff])|"
    r"撤单率|极端失衡|订单聚集度|股债比价|股债收益率比价|ERP|期限利差|资金流净流入|"
    r"加权移动平均|赫尔移动平均|三角移动平均)",
    re.IGNORECASE,
)
_UMBRELLA_GENERIC_FACTOR_TITLES = {
    "高频量价",
    "高频量价因子",
    "量价因子",
    "量价",
    "高频因子",
    "技术因子",
    "技术指标",
    "技术指标因子",
    "动量因子",
    "反转因子",
    "动量反转因子",
    "基本面因子",
    "选股因子",
    "多因子",
    "多因子组合",
    "多因子体系",
    "多因子模型",
    "大类因子",
    "常规因子",
    "量化因子",
    "阿尔法因子",
    "alpha因子",
    "风格因子",
    "宏观因子",
    "利率因子",
    "微观结构因子",
    "订单簿因子",
    "资金流因子",
    "国债影响因子筛选",
    "因子筛选",
    "因子库构建",
}
_UMBRELLA_GENERIC_FACTOR_RE = re.compile(
    r"^(?:高频)?(?:量价|技术|技术指标|动量|反转|动量反转|基本面|选股|多|大类|风格|宏观|利率|微观结构)因子"
    r"(?:体系|组合|研究|综述|汇总|筛选|集合)?$",
    re.IGNORECASE,
)
_ELLIPSIS_LEAK_RE = re.compile(r"(?:\.{3,}|…)")
_TEMPLATE_STEP_LEAK_RE = re.compile(
    r"(?:原始数据获取与清洗[（(]防前视对齐[）)]|"
    r"核心单因子公式计算与窗口设定|"
    r"截面标准化/行业市值中性化与信号生成|"
    r"输入特征工程与样本滚动切分[（(]防前视[）)]|"
    r"核心特征筛选\s*/\s*模型架构训练|"
    r"样本外预测输出、组合构建与消融评估|"
    r"<第[一二三]步：)"
)
_TEMPLATE_HYPOTHESIS_RE = re.compile(
    r"(?:当.{1,28}(?:因子|条件)发生时[，,]?\s*预期标的在(?:日度|周度|月度|分钟|高频)?周期呈(?:正向|负向)?收益特征|"
    r"当\[具体因子条件\]发生时)"
)


@dataclass
class SynthesisPromptSpec:
    version: str
    default_model: str
    stage_a_system_prompt: str
    stage_b_system_prompt: str
    stage_b_factor_system_prompt: str = ""
    stage_b_methodology_system_prompt: str = ""


def load_synthesis_prompt(path: Path | None = None) -> SynthesisPromptSpec:
    """Load SynthesisPromptSpec from unified `local_llm_prompts.yaml` or legacy v4/v5 prompt YAML."""
    from research_hub.curated.prompts import default_registry_path, load_prompt_registry

    target = path if path is not None else default_registry_path()
    data = yaml.safe_load(target.read_text(encoding="utf-8")) or {}
    if isinstance(data, dict) and isinstance(data.get("prompts"), dict):
        reg = load_prompt_registry(target)
        sa = reg.get("stage_a_split_discover")
        sbf = reg.get("stage_b_concrete_factor")
        sbm = reg.get("stage_b_methodology")
        return SynthesisPromptSpec(
            version=f"local-llm-prompts-{reg.registry_version}",
            default_model=reg.default_model or DEFAULT_V4_MODEL,
            stage_a_system_prompt=sa.system_prompt,
            stage_b_system_prompt=sbf.system_prompt,
            stage_b_factor_system_prompt=sbf.system_prompt,
            stage_b_methodology_system_prompt=sbm.system_prompt,
        )

    stage_b_default = str(data.get("stage_b_system_prompt", ""))
    stage_b_factor = str(data.get("stage_b_factor_system_prompt", "")) or stage_b_default
    stage_b_method = str(data.get("stage_b_methodology_system_prompt", "")) or stage_b_default
    return SynthesisPromptSpec(
        version=str(data.get("version", "factor-memo-synthesis-v5")),
        default_model=str(data.get("default_model", DEFAULT_V4_MODEL)),
        stage_a_system_prompt=str(data.get("stage_a_system_prompt", "")),
        stage_b_system_prompt=stage_b_default or stage_b_factor,
        stage_b_factor_system_prompt=stage_b_factor,
        stage_b_methodology_system_prompt=stage_b_method,
    )


# ---------------------------------------------------------------------------
# v6 Deterministic Classification Correction & Template-Leak Cleanliness
# ---------------------------------------------------------------------------


def _normalize_umbrella_title(title: str) -> str:
    s = re.sub(r"[\s\-—_·:：,，。.;；/\\|()（）\[\]【】\"'“”‘’]+", "", (title or "").strip()).lower()
    return s


def _infer_methodology_subtype(text: str) -> str:
    if _HARD_ML_MODEL_RE.search(text):
        return "ml_modeling"
    if re.search(r"(?:筛选|降维|正交|低频化|特征选择)", text):
        return "feature_selection"
    if re.search(r"(?:回测|评估|对比|归因|样本外检验)", text):
        return "backtest_eval"
    if re.search(r"(?:组合构建|组合优化|合成方法|权重分配|风险平价)", text):
        return "portfolio_construction"
    if re.search(r"(?:缠论|中枢|背驰|波浪|形态识别|技术分析框架)", text):
        return "technical_framework"
    return "ml_modeling"


def is_umbrella_generic_factor_title(title: str) -> bool:
    norm = _normalize_umbrella_title(title)
    if not norm:
        return True
    if norm in _UMBRELLA_GENERIC_FACTOR_TITLES:
        return True
    if _UMBRELLA_GENERIC_FACTOR_RE.match(norm):
        return True
    return False


def detect_prompt_template_leak(asset: ResearchAsset) -> bool:
    """Detect leaked prompt ellipsis placeholders or mechanical template phrasing."""
    for step in asset.construction_steps or []:
        s = (step or "").strip()
        if not s:
            continue
        if _ELLIPSIS_LEAK_RE.search(s) or _TEMPLATE_STEP_LEAK_RE.search(s):
            return True
    hyp = (asset.core_hypothesis or "").strip()
    if hyp and (_TEMPLATE_HYPOTHESIS_RE.search(hyp) or _ELLIPSIS_LEAK_RE.search(hyp)):
        return True
    return False


def enforce_category_and_cleanliness(asset: ResearchAsset) -> tuple[ResearchAsset, list[str]]:
    """Deterministic v6 classifier & cleanliness guard.

    1. Reclassifies misclassified ML/deep-learning mining models & frameworks from `factor`
       into `methodology` (setting `asset_type='methodology'`, `methodology_subtype`, clearing
       `factor_subtype`).
    2. Flags umbrella/generic pseudo-factors (`umbrella_generic_factor`).
    3. Flags leaked prompt template placeholders / mechanical hypothesis boilerplate
       (`prompt_template_leak`).
    """
    flags: list[str] = []
    title = (asset.title or "").strip()
    subtitle = (asset.subtitle or "").strip()
    title_sub = f"{title} {subtitle}".strip()

    # 1. Deterministic reclassification: ML/DL mining models & frameworks -> methodology
    if asset.asset_category == "factor":
        is_hard_ml = bool(_HARD_ML_MODEL_RE.search(title_sub))
        is_explicit_factor = bool(_EXPLICIT_CLOSED_FORM_FACTOR_RE.search(title))
        is_method_like = bool(_METHODOLOGY_RECLASSIFY_RE.search(title_sub))
        if is_hard_ml or (is_method_like and not is_explicit_factor):
            asset.asset_category = "methodology"
            asset.asset_type = "methodology"
            asset.factor_subtype = ""
            if not (asset.methodology_subtype or "").strip():
                asset.methodology_subtype = _infer_methodology_subtype(title_sub)
            if asset.granularity in ("single_factor", "micro_heuristic"):
                asset.granularity = "composite_model"
            flags.append("reclassified_to_methodology")

    # 2. Umbrella generic factor check (only for factors after reclassification)
    if asset.asset_category == "factor" and is_umbrella_generic_factor_title(title):
        flags.append("umbrella_generic_factor")

    # 3. Prompt template placeholder & mechanical boilerplate leak check
    if detect_prompt_template_leak(asset):
        flags.append("prompt_template_leak")

    return asset, flags


# ---------------------------------------------------------------------------
# v6.2 Deterministic KaTeX Hygiene, Frequency Normalization & Structured Cleanup
# ---------------------------------------------------------------------------

_JUNK_TARGET_ASSETS = {
    "",
    "未给出",
    "无",
    "暂无",
    "适用标的列表",
    "未提及",
    "不适用",
    "n/a",
    "none",
    "null",
}
_RAW_LIST_METRIC_RE = re.compile(r"^\s*\[([^\[\]]+)\]\s*$")
_TICK_FREQ_RE = re.compile(
    r"(?:level[\s\-_]?2|level[\s\-_]?3|\bl2\b|\bl3\b|\btick\b|order[\s\-_]?book|queue|"
    r"逐笔|挂单|撤单|订单簿|盘口|主笔|单笔成交|委托量|委托价|vpin|dpin|高频撤单|算法交易撤单|"
    r"限价订单簿|买卖盘|买方累计委托|卖方累计委托)",
    re.IGNORECASE,
)
_MINUTE_15M_RE = re.compile(r"(?:\b15m\b|15\s*分钟|15min)", re.IGNORECASE)
_MINUTE_5M_RE = re.compile(r"(?:\b5m\b|5\s*分钟|5min)", re.IGNORECASE)
_MINUTE_1M_RE = re.compile(
    r"(?:\b1m\b|1\s*分钟|1min|分钟线|分钟频|分钟级|分钟数据|分钟成交|分钟k线|开盘至10点15|日内分钟|"
    r"每分钟|高频资金流|日内高频|日内趋势增强|日内开盘动量|日内最高|日内换手|局部日内|聪明钱)",
    re.IGNORECASE,
)
_HOURLY_FREQ_RE = re.compile(r"(?:\b1h\b|60\s*分钟|小时级|小时线|小时频|小时数据)", re.IGNORECASE)
_QUARTERLY_FREQ_RE = re.compile(r"(?:季报|季度|季频|公募基金持仓变化|基金持仓季报)", re.IGNORECASE)
_MONTHLY_FREQ_RE = re.compile(r"(?:月度调仓|月频调仓|月度轮动|月度效应|月度换仓)", re.IGNORECASE)
_WEEKLY_FREQ_RE = re.compile(r"(?:周度调仓|周频调仓|周频换仓|周度轮动)", re.IGNORECASE)

_INLINE_LATEX_TOKEN_RE = re.compile(
    r"(\\[a-zA-Z]+(?:\{[^}]*\})*(?:_\{?[A-Za-z0-9,\u4e00-\u9fff]+\}?)?(?:\^\{?[A-Za-z0-9,]+\}?)?|"
    r"[A-Za-z][A-Za-z0-9]*(?:_\{[A-Za-z0-9,\u4e00-\u9fff]+\}|_[A-Za-z0-9]+)(?:\^\{?[A-Za-z0-9,]+\}?)?)"
)


def sanitize_katex_formula(latex: str) -> str:
    """Fix common LLM LaTeX escape/Unicode defects so KaTeX renders with zero parse errors."""
    s = (latex or "").strip()
    if not s:
        return ""
    # Recover JSON-unescaped control chars (\f -> \f, \t -> \t) inside LaTeX commands
    s = re.sub(r"\x0c(rac|orall|lat|rown)", r"\\f\1", s)
    s = re.sub(r"\x09(ext|imes|au|heta|o\b|ilde|op|riangle)", r"\\t\1", s)
    # Convert literal backslash-n (not \nabla, \nu, \neq, \norm, \not, \neg, \ni, \ne, \natural, \nless)
    s = re.sub(r"\\n(?![a-zA-Z])", "\n", s)
    # Replace Unicode combining tilde (U+0303) with KaTeX \tilde{...}
    s = re.sub(r"(\\[a-zA-Z]+|[A-Za-z])\u0303", r"\\tilde{\1}", s)
    # Fix undefined custom macro \HHI -> \text{HHI} (note: '_' is a regex word char, so avoid \b)
    s = re.sub(r"\\HHI(?![A-Za-z])", r"\\text{HHI}", s)
    # Fix KaTeX double-subscript syntax like \theta_{i,x}_j -> \theta_{i,x,j}
    s = re.sub(r"_\{([^{}]+)\}_([A-Za-z0-9])", r"_{\1,\2}", s)
    # Fix bare subscript like \text{HHI}_i,t -> \text{HHI}_{i,t}
    s = re.sub(r"_([A-Za-z0-9]+,[A-Za-z0-9]+(?:,[A-Za-z0-9]+)?)", r"_{\1}", s)
    # Escape unescaped underscores inside \text{...}
    def _esc_text_underscores(m: re.Match[str]) -> str:
        inner = m.group(1)
        inner = re.sub(r"(?<!\\)_", r"\\_", inner)
        return f"\\text{{{inner}}}"

    s = re.sub(r"\\text\{([^{}]+)\}", _esc_text_underscores, s)
    # Strip stray inline math delimiters \( ... \) inside display-mode formula_latex
    s = s.replace(r"\(", "").replace(r"\)", "")
    # Clean trailing/leading blank lines
    lines = [ln.rstrip() for ln in s.splitlines() if ln.strip()]
    return "\n".join(lines).strip()


def wrap_inline_latex_in_desc(desc: str) -> str:
    """Wrap unwrapped LaTeX expressions inside `indicator_explanations[].formula_or_desc` in `$...$`."""
    s = (desc or "").strip()
    if not s or "$" in s:
        return s
    # Replace escaped \% in pure prose when no other backslash commands exist
    if r"\%" in s and not re.search(r"\\[a-zA-Z]+", s):
        return s.replace(r"\%", "%")
    has_latex_cmd = bool(re.search(r"\\[a-zA-Z]+", s))
    has_sub_sup = bool(re.search(r"[A-Za-z][A-Za-z0-9]*[_^]\{?[A-Za-z0-9,]+\}?", s))
    if not has_latex_cmd and not has_sub_sup:
        return s

    # Check if the whole string is a formula (strip \text{...} and see if Chinese prose remains)
    stripped_no_text = re.sub(r"\\text\{[^{}]*\}", "", s)
    cjk_outside = re.findall(r"[\u4e00-\u9fff]", stripped_no_text)
    if not cjk_outside:
        fixed = sanitize_katex_formula(s)
        return f"${fixed}$"

    # Mixed Chinese prose + inline LaTeX tokens: replace \% -> % and wrap math tokens
    s = s.replace(r"\%", "%")
    s = re.sub(r"\\text\{([^{}]+)\}", r"\1", s)
    def _wrap_tok(m: re.Match[str]) -> str:
        tok = m.group(0)
        return f"${tok}$"

    return _INLINE_LATEX_TOKEN_RE.sub(_wrap_tok, s)


def normalize_data_frequency(asset: ResearchAsset) -> str:
    """Deterministically infer the true underlying data frequency for filtering (`tick`, `1m`, `5m`, `15m`, `1h`, `daily`, `weekly`, `monthly`, `quarterly`, `event`)."""
    spec_freqs = [str(sp.frequency or "").strip().lower() for sp in (asset.reproduction_data_spec or [])]
    spec_blob = " ".join(
        f"{sp.data_name} {sp.category} {sp.frequency} {' '.join(sp.required_fields)} {sp.notes}"
        for sp in (asset.reproduction_data_spec or [])
    )
    input_blob = " ".join(
        f"{inp.raw_name} {inp.canonical_name}" for inp in (asset.inputs_required or [])
    )
    ind_blob = " ".join(
        f"{ie.name} {ie.unit_or_freq} {ie.formula_or_desc}" for ie in (asset.indicator_explanations or [])
    )
    core_blob = f"{asset.title} {asset.subtitle} {asset.method_overview} {asset.formula_or_logic} {spec_blob} {input_blob}"
    full_blob = f"{core_blob} {ind_blob}"

    # Priority 1: Tick / Level-2 / Level-3 / Orderbook / Cancellation
    if any(f in ("tick", "l2", "level2", "level-2", "orderbook") for f in spec_freqs):
        return "tick"
    if _TICK_FREQ_RE.search(core_blob):
        return "tick"

    # Priority 2: Intraday Minute Bars (15m / 5m / 1m)
    if any(f in ("15m", "15min") for f in spec_freqs) or _MINUTE_15M_RE.search(core_blob):
        return "15m"
    if any(f in ("5m", "5min") for f in spec_freqs) or _MINUTE_5M_RE.search(core_blob):
        return "5m"
    if any(f in ("1m", "1min", "minute", "intraday") for f in spec_freqs) or _MINUTE_1M_RE.search(core_blob):
        return "1m"

    # Priority 3: Hourly
    if any(f in ("1h", "60m", "hourly") for f in spec_freqs) or _HOURLY_FREQ_RE.search(core_blob):
        return "1h"

    # Priority 4: Preserve explicit non-daily or infer coarser frequency cleanly
    cur = (asset.horizon_and_freq or "daily").strip().lower()
    if cur in ("weekly", "monthly", "quarterly", "event"):
        return cur
    if any(f == "quarterly" for f in spec_freqs) or _QUARTERLY_FREQ_RE.search(full_blob):
        return "quarterly"
    if any(f == "monthly" for f in spec_freqs) or _MONTHLY_FREQ_RE.search(asset.title):
        return "monthly"
    if any(f == "weekly" for f in spec_freqs) or _WEEKLY_FREQ_RE.search(asset.title):
        return "weekly"
    return cur if cur in _VALID_FREQS else "daily"


def clean_structured_asset_hygiene(asset: ResearchAsset) -> list[str]:
    """Deterministically clean KaTeX formulas, data frequency, list-string metrics, junk targets, and inline LaTeX."""
    changes: list[str] = []

    # 1. KaTeX formula sanitization
    if asset.formula_latex:
        cleaned_tex = sanitize_katex_formula(asset.formula_latex)
        if cleaned_tex != asset.formula_latex:
            asset.formula_latex = cleaned_tex
            changes.append("sanitized_formula_latex")

    # 2. Data frequency normalization
    new_freq = normalize_data_frequency(asset)
    if new_freq != asset.horizon_and_freq:
        asset.horizon_and_freq = new_freq  # type: ignore[assignment]
        changes.append(f"normalized_freq:{new_freq}")

    # 3. Clean raw Python-list empirical_metrics values (e.g. "[14.29, 6.71]" -> "14.29 / 6.71")
    for m in asset.empirical_metrics or []:
        val = (m.value or "").strip()
        mm = _RAW_LIST_METRIC_RE.match(val)
        if mm:
            items = [x.strip().strip("'\"") for x in mm.group(1).split(",") if x.strip()]
            if items:
                m.value = " / ".join(items)
                changes.append("cleaned_list_metric")

    # 4. Remove junk target_assets ("未给出", "无", "适用标的列表", etc.)
    if asset.target_assets:
        cleaned_targets = [
            t.strip()
            for t in asset.target_assets
            if t and t.strip().lower() not in _JUNK_TARGET_ASSETS and "适用标的" not in t
        ]
        if cleaned_targets != asset.target_assets:
            asset.target_assets = cleaned_targets
            changes.append("cleaned_junk_target_assets")

    # 5. Wrap raw inline LaTeX in indicator_explanations[].formula_or_desc
    for ie in asset.indicator_explanations or []:
        if ie.formula_or_desc:
            wrapped = wrap_inline_latex_in_desc(ie.formula_or_desc)
            if wrapped != ie.formula_or_desc:
                ie.formula_or_desc = wrapped
                changes.append("wrapped_indicator_latex")

    return changes


def reclassify_and_clean_asset(asset: ResearchAsset) -> tuple[ResearchAsset, dict[str, Any]]:
    """Apply v6 deterministic reclassification, hygiene cleanup & hard cleanliness rejection to an existing asset."""
    prev_cat = asset.asset_category
    prev_status = asset.audit_status
    asset, flags = enforce_category_and_cleanliness(asset)
    hygiene_changes = clean_structured_asset_hygiene(asset)

    hard_rejects = [f for f in flags if f in ("umbrella_generic_factor", "prompt_template_leak")]
    if hard_rejects:
        existing_reasons = [r for r in (asset.reject_reason or "").split(";") if r.strip()]
        for r in hard_rejects:
            if r not in existing_reasons:
                existing_reasons.append(r)
        asset.audit_status = "review_queue"
        asset.reject_reason = ";".join(existing_reasons)
        asset.verification_status = "untested"

    asset.updated_at = now_iso()
    return asset, {
        "reclassified": prev_cat != asset.asset_category,
        "prev_category": prev_cat,
        "new_category": asset.asset_category,
        "demoted_to_review": prev_status == "main" and asset.audit_status != "main",
        "flags": flags,
        "hygiene_changes": hygiene_changes,
    }


# ---------------------------------------------------------------------------
# Hard Anti-Fluff Quality Gate
# ---------------------------------------------------------------------------


def _bigram_containment(quote: str, context: str) -> float:
    q = re.sub(r"[\s\W_]+", "", quote or "")
    c = re.sub(r"[\s\W_]+", "", context or "")
    if len(q) < 6 or not c:
        return 0.0
    if q in c:
        return 1.0
    q_bi = [q[i : i + 2] for i in range(len(q) - 1)]
    hits = sum(1 for bg in q_bi if bg in c)
    return hits / len(q_bi)


def evaluate_memo_quality(
    asset: ResearchAsset,
    source_context: str,
) -> tuple[bool, list[str]]:
    """Hard anti-fluff quality gate rejecting pseudo-formulas, tautologies, hollow memos, and bad quotes."""
    reasons: list[str] = []

    # 1. Pseudo / placeholder formula check
    formula_combined = f"{asset.formula_latex}\n{asset.formula_or_logic}".strip()
    for pat in _PSEUDO_FORMULA_PATTERNS:
        if pat.search(asset.formula_latex or "") or pat.search(asset.formula_or_logic or ""):
            reasons.append("pseudo_formula_placeholder")
            break

    # 2. Circular tautologies & hollow slogans
    if asset.failure_conditions and _CIRCULAR_FAILURE_RE.match(asset.failure_conditions.strip()):
        reasons.append("circular_failure_condition")
    if any(_CIRCULAR_MISSING_PARAM_RE.match(p.strip()) for p in asset.missing_params):
        reasons.append("circular_missing_param")
    hyp_blob = f"{asset.phenomenon_or_factor} {asset.core_hypothesis}"
    if _HOLLOW_HYPOTHESIS_RE.search(hyp_blob):
        reasons.append("hollow_slogan_hypothesis")

    # 3. Substantive method / indicator definition check
    has_method = len((asset.method_overview or "").strip()) >= 35
    has_indicators = len(asset.indicator_explanations) >= 1
    valid_steps = [s for s in asset.construction_steps if len(s.strip()) >= 8]
    has_steps = len(valid_steps) >= 2
    has_real_formula = bool((asset.formula_latex or "").strip()) and "pseudo_formula_placeholder" not in reasons
    if not (has_method or has_indicators or has_steps or has_real_formula):
        reasons.append("insufficient_method_or_indicator_substance")
    elif not has_method and not has_indicators and not has_steps:
        reasons.append("insufficient_method_or_indicator_substance")

    # 3b. v5/v6 Category-specific & cleanliness anti-fluff checks (factor vs methodology)
    if detect_prompt_template_leak(asset):
        reasons.append("prompt_template_leak")

    if asset.asset_category == "factor":
        # Hard reject umbrella/generic pseudo-factor titles
        if is_umbrella_generic_factor_title(asset.title or ""):
            reasons.append("umbrella_generic_factor")

        # Reject bundled non-atomic pseudo-factor titles lacking a concrete single-factor formula
        if _BUNDLED_FACTOR_TITLE_RE.search(asset.title or ""):
            if not has_real_formula or asset.granularity in ("composite_model", "full_strategy"):
                reasons.append("bundled_non_atomic_factor")

        # Reject pure directional macro/market views that cannot be quantified into a concrete factor
        has_quant_indicator = any(
            len((ie.formula_or_desc or "").strip()) >= 6 for ie in asset.indicator_explanations
        )
        logic_blob = f"{asset.formula_or_logic}\n" + "\n".join(valid_steps)
        has_quant_logic = bool(_QUANT_LOGIC_TOKEN_RE.search(logic_blob))
        if not has_real_formula and not has_quant_indicator and not has_quant_logic:
            reasons.append("unquantified_directional_view")
    elif asset.asset_category == "methodology":
        method_blob = f"{asset.title} {asset.method_overview} {' '.join(valid_steps)}"
        has_method_substance = bool(_METHODOLOGY_SUBSTANCE_RE.search(method_blob))
        is_generic_rec = bool(_GENERIC_RECOMMENDATION_RE.search(f"{asset.title} {asset.core_hypothesis}"))
        if (not has_steps and not has_real_formula) or (is_generic_rec and not has_method_substance):
            reasons.append("insufficient_methodology_definition")

    # 4. Provenance quote verification against aggregated source context
    if not asset.evidence_quotes:
        reasons.append("missing_evidence_quotes")
    else:
        verified_any = False
        for ev in asset.evidence_quotes:
            if verify_quote_in_text(ev.quote, source_context) or _bigram_containment(ev.quote, source_context) >= 0.85:
                verified_any = True
                break
        if not verified_any:
            reasons.append("quote_not_verified_in_source")

    return (len(reasons) == 0), reasons


# ---------------------------------------------------------------------------
# Empirical Figure Extraction from Source PDF
# ---------------------------------------------------------------------------


def _is_valid_chart_image(img_bytes: bytes, width: int, height: int) -> tuple[bool, str]:
    """Strict chart image quality filter rejecting logos, QR codes, covers, and thin strips."""
    if width < 240 or height < 150:
        return False, "too_small"
    ratio = width / max(1, height)
    if ratio > 3.6 or ratio < 0.25:
        return False, "extreme_aspect_ratio"
    try:
        im = Image.open(io.BytesIO(img_bytes)).convert("RGB")
        # Downsample for instant pixel variance & monochrome check
        thumb = im.resize((64, 64))
        arr = np.asarray(thumb, dtype=np.float32)
        if float(arr.std()) < 10.0:
            return False, "near_monochrome_or_blank"
        # Reject dark solid cover banners (high saturation uniform background)
        quant = (arr // 32).astype(np.int32)
        uniq = len(set(map(tuple, quant.reshape(-1, 3).tolist())))
        if uniq <= 2:
            return False, "binary_logo_or_qr"
    except Exception:
        return False, "invalid_image"
    return True, ""


def _nearest_caption(page: pymupdf.Page, img_rect: pymupdf.Rect | None) -> str:
    txt = page.get_text("text") or ""
    caps = [m.group(0).strip() for m in _EMPIRICAL_CAPTION_RE.finditer(txt)]
    if not caps:
        return ""
    if img_rect is None:
        return caps[0]
    best_cap = caps[0]
    best_dist = 1e9
    for b in page.get_text("blocks"):
        if b[6] != 0:
            continue
        btxt = str(b[4]).strip()
        m = _EMPIRICAL_CAPTION_RE.search(btxt)
        if not m:
            continue
        by_mid = (b[1] + b[3]) / 2.0
        iy_mid = (img_rect.y0 + img_rect.y1) / 2.0
        dist = abs(by_mid - iy_mid)
        if dist < best_dist:
            best_dist = dist
            best_cap = m.group(0).strip()
    return best_cap


def _extract_report_page_label(doc: CleanedDocument, pdf_page: int) -> str:
    for pm in doc.page_map:
        if pm.pdf_page == pdf_page:
            return pm.report_page or str(pdf_page)
    return str(pdf_page)


def extract_empirical_figures_from_pdf(
    pdf_path: Path | str,
    *,
    doc: CleanedDocument,
    empirical_pages: list[int],
    data_root: Path,
    asset_id: str,
    max_figures: int = 4,
    dpi: int = 150,
) -> list[EmpiricalFigure]:
    """Extract real empirical backtest/chart PNGs from PDF empirical pages (raster + vector crop)."""
    p = Path(pdf_path)
    if not p.is_file():
        return []

    out_dir = Path(data_root) / "curated" / "assets" / "figures" / asset_id
    figures: list[EmpiricalFigure] = []
    seen_hashes: set[str] = set()

    pdf = pymupdf.open(str(p))
    try:
        total_pages = len(pdf)
        candidate_pages = [pg for pg in empirical_pages if 1 <= pg <= total_pages]
        # Fallback: scan report pages with empirical chart captions if none specified
        if not candidate_pages:
            for pg_idx in range(2, total_pages + 1):
                txt = pdf[pg_idx - 1].get_text("text") or ""
                if _EMPIRICAL_CAPTION_RE.search(txt) and _EMPIRICAL_KEYWORD_RE.search(txt):
                    candidate_pages.append(pg_idx)
                if len(candidate_pages) >= 4:
                    break

        for pg_num in candidate_pages:
            if len(figures) >= max_figures:
                break
            page = pdf[pg_num - 1]
            rpage = _extract_report_page_label(doc, pg_num)
            page_figs_added = 0

            # Path 1: Embedded raster charts on this empirical page
            for img_info in page.get_images(full=True):
                if len(figures) >= max_figures:
                    break
                xref = img_info[0]
                try:
                    base = pdf.extract_image(xref)
                except Exception:
                    continue
                img_bytes = base.get("image", b"")
                w, h = int(base.get("width", 0)), int(base.get("height", 0))
                if not img_bytes:
                    continue
                ihash = hashlib.sha256(img_bytes).hexdigest()[:16]
                if ihash in seen_hashes:
                    continue
                ok, _ = _is_valid_chart_image(img_bytes, w, h)
                if not ok:
                    continue

                seen_hashes.add(ihash)
                rects = page.get_image_rects(xref)
                img_rect = rects[0] if rects else None
                caption = _nearest_caption(page, img_rect)

                out_dir.mkdir(parents=True, exist_ok=True)
                fig_idx = len(figures) + 1
                png_path = out_dir / f"fig_p{pg_num}_{fig_idx}.png"
                im = Image.open(io.BytesIO(img_bytes)).convert("RGB")
                im.save(png_path, format="PNG")

                figures.append(
                    EmpiricalFigure(
                        rel_path=ensure_relative_posix(png_path, data_root),
                        caption=caption or f"第 {pg_num} 页实证图表",
                        pdf_page=pg_num,
                        report_page=rpage,
                        width=im.width,
                        height=im.height,
                    )
                )
                page_figs_added += 1

            # Path 2: Vector chart smart crop if no embedded raster chart was extracted on this page
            if page_figs_added == 0 and len(figures) < max_figures:
                drawings = page.get_drawings()
                if len(drawings) >= 40:
                    rect = page.rect
                    # Find first empirical chart caption block to crop the chart region near it
                    cap_blocks = []
                    for b in page.get_text("blocks"):
                        if b[6] != 0:
                            continue
                        btxt = str(b[4]).strip()
                        m = _EMPIRICAL_CAPTION_RE.search(btxt)
                        if m:
                            cap_blocks.append((b, m.group(0).strip()))

                    if cap_blocks:
                        b, cap_text = cap_blocks[0]
                        # Chart usually sits below its caption (Chinese broker style: 图表X：... above chart)
                        y0 = max(rect.y0 + 30, b[1] - 6)
                        y1 = min(rect.y1 - 40, b[3] + rect.height * 0.36)
                        if y1 - y0 < 140:
                            y0 = max(rect.y0 + 30, b[1] - rect.height * 0.34)
                            y1 = min(rect.y1 - 40, b[3] + 10)
                        clip = pymupdf.Rect(rect.x0 + 24, y0, rect.x1 - 24, y1)
                    else:
                        # Crop central chart canvas area
                        clip = pymupdf.Rect(
                            rect.x0 + 24,
                            rect.y0 + rect.height * 0.14,
                            rect.x1 - 24,
                            rect.y0 + rect.height * 0.62,
                        )
                        cap_text = f"第 {pg_num} 页矢量实证图表"

                    pix = page.get_pixmap(dpi=dpi, clip=clip)
                    png_bytes = pix.tobytes("png")
                    ok, _ = _is_valid_chart_image(png_bytes, pix.width, pix.height)
                    if ok:
                        out_dir.mkdir(parents=True, exist_ok=True)
                        fig_idx = len(figures) + 1
                        png_path = out_dir / f"fig_p{pg_num}_{fig_idx}.png"
                        png_path.write_bytes(png_bytes)
                        figures.append(
                            EmpiricalFigure(
                                rel_path=ensure_relative_posix(png_path, data_root),
                                caption=cap_text,
                                pdf_page=pg_num,
                                report_page=rpage,
                                width=pix.width,
                                height=pix.height,
                            )
                        )
    finally:
        pdf.close()

    return figures


# ---------------------------------------------------------------------------
# Whole-Report Two-Stage Synthesizer
# ---------------------------------------------------------------------------


def _split_long_text_into_pseudo_pages(body: str, *, target_chars: int = 2000) -> dict[int, str]:
    """Split a long non-PDF document (e.g. WeChat deep research article) into pseudo-pages.

    Prefers splitting on paragraph boundaries (`\\n\\n`) or line boundaries (`\\n`) so Stage A
    digest covers the whole article and Stage B can gather targeted definition + empirical
    sections by integer page number.
    """
    text = (body or "").strip()
    if not text:
        return {}
    if len(text) <= target_chars + 200:
        return {1: text}

    paragraphs = [p.strip() for p in re.split(r"\n{2,}", text) if p.strip()]
    if len(paragraphs) <= 1:
        paragraphs = [p.strip() for p in text.splitlines() if p.strip()]

    pages: dict[int, str] = {}
    buf: list[str] = []
    buf_len = 0
    page_no = 1

    def _flush() -> None:
        nonlocal buf, buf_len, page_no
        if buf:
            pages[page_no] = "\n\n".join(buf)
            page_no += 1
            buf = []
            buf_len = 0

    for para in paragraphs:
        # Handle unusually long single-paragraph blocks by slicing into chunks
        if len(para) > target_chars * 1.5:
            _flush()
            start = 0
            while start < len(para):
                end = min(len(para), start + target_chars)
                if end < len(para):
                    cut = max(para.rfind("。", start, end), para.rfind("\n", start, end))
                    if cut > start + target_chars // 2:
                        end = cut + 1
                seg = para[start:end].strip()
                if seg:
                    pages[page_no] = seg
                    page_no += 1
                start = end
            continue

        if buf and buf_len + len(para) + 2 > target_chars:
            _flush()
        buf.append(para)
        buf_len += len(para) + 2

    _flush()
    return pages or {1: text}


def _slice_doc_pages(doc: CleanedDocument) -> dict[int, str]:
    """Reconstruct per-page text slices from `CleanedDocument.page_map`, or pseudo-pages for long text docs."""
    body = doc.body_markdown or ""
    if not doc.page_map:
        return _split_long_text_into_pseudo_pages(body) or {1: body}
    pages: dict[int, str] = {}
    for pm in doc.page_map:
        seg = body[pm.char_start : pm.char_end].strip()
        if seg:
            pages[pm.pdf_page] = seg
    return pages or _split_long_text_into_pseudo_pages(body) or {1: body}


def _is_skippable_page(pdf_page: int, text: str, total_pages: int) -> bool:
    s = (text or "").strip()
    if len(s) < 60:
        return True
    if len(_TOC_LEADER_RE.findall(s)) >= 2:
        return True
    # Skip trailing disclaimer / rating pages
    if pdf_page >= max(2, total_pages - 2) and len(_DISCLAIMER_PAGE_RE.findall(s)) >= 2:
        return True
    return False


def build_stage_a_digest(doc: CleanedDocument, *, max_total_chars: int = 9000) -> str:
    """Build a compact whole-report page-by-page structural digest for Stage A discovery."""
    pages = _slice_doc_pages(doc)
    total_pages = max(doc.page_count, len(pages))
    tables_by_page: dict[int, list[str]] = {}
    for t in doc.tables:
        tables_by_page.setdefault(t.pdf_page, []).append(t.caption or t.table_id)

    parts = [
        f"【研报标题】{doc.title}",
        f"【信源】{doc.source_id}  【发布时间】{doc.publish_datetime or doc.publish_date}  【总页数】{total_pages}",
        "",
    ]
    used = sum(len(x) for x in parts)
    per_page_budget = max(240, min(650, max_total_chars // max(1, min(total_pages, 24))))

    for pg in sorted(pages.keys()):
        txt = pages[pg]
        if _is_skippable_page(pg, txt, total_pages):
            continue
        caps = [m.group(0).strip() for m in _EMPIRICAL_CAPTION_RE.finditer(txt)][:4]
        tcaps = tables_by_page.get(pg, [])[:3]
        header = f"--- PDF第{pg}页 ---"
        meta_line = ""
        if caps or tcaps:
            meta_line = f"[图表/表注: {' | '.join(dict.fromkeys([*caps, *tcaps]))}]\n"
        snippet = txt[:per_page_budget]
        block = f"{header}\n{meta_line}{snippet}\n"
        if used + len(block) > max_total_chars:
            break
        parts.append(block)
        used += len(block)

    return "\n".join(parts)


def gather_cross_page_evidence(
    doc: CleanedDocument,
    definition_pages: list[int],
    empirical_pages: list[int],
    *,
    key_terms: list[str] | None = None,
    max_chars: int = 10500,
) -> tuple[str, list[int]]:
    """Aggregate full text & Markdown tables across definition + empirical pages."""
    pages = _slice_doc_pages(doc)
    total_pages = max(doc.page_count, len(pages))
    wanted: list[int] = []
    for pg in [*definition_pages, *empirical_pages]:
        if isinstance(pg, int) and 1 <= pg <= total_pages and pg not in wanted:
            wanted.append(pg)

    # Supplement with pages matching key_terms if LLM gave sparse page numbers
    if len(wanted) < 3 and key_terms:
        scored: list[tuple[int, int]] = []
        for pg, txt in pages.items():
            if pg in wanted or _is_skippable_page(pg, txt, total_pages):
                continue
            hits = sum(txt.count(k) for k in key_terms if k)
            if hits > 0:
                scored.append((hits, pg))
        for _, pg in sorted(scored, reverse=True)[:3]:
            wanted.append(pg)

    if not wanted:
        wanted = [pg for pg in sorted(pages.keys()) if not _is_skippable_page(pg, pages[pg], total_pages)][:5]

    wanted = sorted(set(wanted))
    blocks: list[str] = []
    used = 0
    for pg in wanted:
        txt = pages.get(pg, "")
        if not txt or _is_skippable_page(pg, txt, total_pages):
            continue
        rpage = _extract_report_page_label(doc, pg)
        chunk = f"=== [PDF第{pg}页 / 报告第{rpage}页] ===\n{txt}\n"
        if used + len(chunk) > max_chars:
            remain = max(0, max_chars - used)
            if remain > 300:
                blocks.append(chunk[:remain])
            break
        blocks.append(chunk)
        used += len(chunk)

    return "\n".join(blocks), wanted


def filter_grounded_empirical_metrics(
    metrics: list[EmpiricalMetric],
    source_text: str,
) -> list[EmpiricalMetric]:
    """Keep only empirical metrics whose numeric core actually appears in the source report text.

    Prevents prompt-example leakage or LLM numeric hallucination from ever reaching the reader.
    """
    if not metrics or not source_text:
        return metrics
    norm_src = re.sub(r"[,\s]", "", source_text)
    kept: list[EmpiricalMetric] = []
    seen: set[tuple[str, str]] = set()
    for m in metrics:
        nums = re.findall(r"\d+(?:\.\d+)?", m.value.replace(",", ""))
        if not nums:
            # Non-numeric qualitative value — keep only if short and grounded
            continue
        grounded = False
        for n in nums:
            # Check exact number or stripped trailing zero variant (e.g., 12.40 -> 12.4)
            variants = {n}
            if "." in n:
                variants.add(n.rstrip("0").rstrip("."))
            if any(v and v in norm_src for v in variants):
                grounded = True
                break
        if grounded:
            key = (m.metric_name, m.value)
            if key not in seen:
                seen.add(key)
                kept.append(m)
    return kept


class ReportSynthesizer:
    """Whole-report two-stage synthesizer producing publication-grade v5 ResearchAssets."""

    def __init__(
        self,
        prompt_spec: SynthesisPromptSpec,
        llm_client: JsonLLMProtocol,
        *,
        catalog: CatalogLookup | None = None,
        data_root: Path | None = None,
        available_hf_datasets: set[str] | None = None,
        max_factors_per_doc: int = 8,
        max_methodologies_per_doc: int = 3,
    ) -> None:
        self.spec = prompt_spec
        self.llm = llm_client
        self.catalog = catalog or CatalogLookup()
        self.data_root = data_root
        self.available_hf_datasets = available_hf_datasets or set()
        self.max_factors_per_doc = max(1, int(max_factors_per_doc))
        self.max_methodologies_per_doc = max(1, int(max_methodologies_per_doc))

    def discover_factors(self, doc: CleanedDocument) -> list[dict[str, Any]]:
        """Stage A: Split discovery into concrete `methodologies` (0-3) and atomic `factors` (0-N)."""
        digest = build_stage_a_digest(doc)
        if len(digest) < 150:
            return []
        ver_low = (self.spec.version or "").lower()
        ns = (
            "v6_stage_a_discover"
            if "v6" in ver_low
            else ("v5_stage_a_discover" if "v5" in ver_low else "v4_stage_a_discover")
        )
        try:
            resp, _ = self.llm.call_json(
                ns,
                self.spec.stage_a_system_prompt,
                digest,
                max_tokens=1800,
            )
        except LLMError:
            return []
        if not isinstance(resp, dict):
            return []

        # v5 split format: {"methodologies": [...], "factors": [...]}
        if "methodologies" in resp or "factors" in resp:
            out: list[dict[str, Any]] = []
            raw_methods = resp.get("methodologies") or []
            if isinstance(raw_methods, list):
                for m in raw_methods:
                    if not isinstance(m, dict) or not str(m.get("title", "")).strip():
                        continue
                    item = dict(m)
                    item["asset_category"] = "methodology"
                    item["asset_type"] = "methodology"
                    item["methodology_subtype"] = str(
                        item.get("methodology_subtype") or item.get("subtype") or ""
                    ).strip()
                    item["factor_subtype"] = ""
                    out.append(item)
                    if sum(1 for x in out if x["asset_category"] == "methodology") >= self.max_methodologies_per_doc:
                        break

            raw_factors = resp.get("factors") or []
            if isinstance(raw_factors, list):
                factor_cnt = 0
                for f in raw_factors:
                    if not isinstance(f, dict) or not str(f.get("title", "")).strip():
                        continue
                    item = dict(f)
                    item["asset_category"] = "factor"
                    if str(item.get("asset_type") or "").strip() not in _VALID_ASSET_TYPES or item.get("asset_type") == "methodology":
                        item["asset_type"] = "factor"
                    item["factor_subtype"] = str(
                        item.get("factor_subtype") or item.get("subtype") or ""
                    ).strip()
                    item["methodology_subtype"] = ""
                    out.append(item)
                    factor_cnt += 1
                    if factor_cnt >= self.max_factors_per_doc:
                        break
            return out

        # Backward-compatible v4 format: {"candidates": [...]}
        cands = resp.get("candidates")
        if not isinstance(cands, list):
            return []
        out_v4: list[dict[str, Any]] = []
        for c in cands:
            if not isinstance(c, dict) or not str(c.get("title", "")).strip():
                continue
            item = dict(c)
            if item.get("asset_category") not in _VALID_CATEGORIES:
                item["asset_category"] = "methodology" if item.get("asset_type") == "methodology" else "factor"
            out_v4.append(item)
        return out_v4[: max(4, self.max_factors_per_doc)]

    def synthesize_candidate(
        self,
        doc: CleanedDocument,
        candidate: dict[str, Any],
        *,
        pdf_path: Path | None = None,
        extract_figures: bool = True,
    ) -> ResearchAsset | None:
        """Stage B: Aggregate cross-page evidence -> category-specific synthesis + figures + quality gate."""
        def_pages = [int(p) for p in (candidate.get("definition_pages") or []) if str(p).isdigit()]
        emp_pages = [int(p) for p in (candidate.get("empirical_pages") or []) if str(p).isdigit()]
        key_terms = [str(k) for k in (candidate.get("key_terms") or []) if str(k).strip()]

        cand_category = str(candidate.get("asset_category") or "").strip()
        if cand_category not in _VALID_CATEGORIES:
            cand_category = "methodology" if str(candidate.get("asset_type") or "").strip() == "methodology" else "factor"

        evidence_text, gathered_pages = gather_cross_page_evidence(
            doc, def_pages, emp_pages, key_terms=key_terms
        )
        if len(evidence_text) < 120:
            return None

        cat_label = "方法论 (methodology)" if cand_category == "methodology" else "单一具体因子 (factor)"
        subtype_hint = (
            candidate.get("methodology_subtype")
            if cand_category == "methodology"
            else candidate.get("factor_subtype")
        ) or ""
        user_prompt = (
            f"【研报标题】{doc.title}\n"
            f"【信源】{doc.source_id}  【发布时间】{doc.publish_datetime or doc.publish_date}\n"
            f"【目标顶层大类】{cat_label}" + (f"  【细类】{subtype_hint}" if subtype_hint else "") + "\n"
            f"【目标合成条目】{candidate.get('title', '')}\n"
            f"【Stage A 初步判断】{candidate.get('brief_reason', '')}\n\n"
            f"【跨页聚拢原文与表格】\n{evidence_text}\n\n"
            "请严格依据以上原文与表格合成完整、连贯、零注水的出版级研究笔记 JSON。"
        )
        stage_b_sys = (
            self.spec.stage_b_methodology_system_prompt
            if cand_category == "methodology"
            else self.spec.stage_b_factor_system_prompt
        ) or self.spec.stage_b_system_prompt
        ver_low = (self.spec.version or "").lower()
        is_v6 = "v6" in ver_low
        is_v5 = "v5" in ver_low
        stage_b_ns = (
            f"v6_stage_b_{cand_category}"
            if is_v6
            else (f"v5_stage_b_{cand_category}" if is_v5 else "v4_stage_b_synthesize")
        )
        try:
            resp, cache_key = self.llm.call_json(
                stage_b_ns,
                stage_b_sys,
                user_prompt,
                max_tokens=2600,
            )
        except LLMError:
            return None
        if not isinstance(resp, dict):
            return None

        title = str(resp.get("title") or candidate.get("title") or "").strip()
        if not title:
            return None

        raw_cat = str(resp.get("asset_category") or cand_category).strip()
        safe_cat = cand_category if cand_category in _VALID_CATEGORIES else (raw_cat if raw_cat in _VALID_CATEGORIES else "factor")
        raw_type = str(resp.get("asset_type") or candidate.get("asset_type") or ("methodology" if safe_cat == "methodology" else "factor")).strip()
        safe_type = "methodology" if safe_cat == "methodology" else (raw_type if raw_type in _VALID_ASSET_TYPES and raw_type != "methodology" else "factor")
        raw_gran = str(resp.get("granularity") or ("composite_model" if safe_cat == "methodology" else "single_factor")).strip()
        safe_gran = raw_gran if raw_gran in _VALID_GRANULARITIES else ("composite_model" if safe_cat == "methodology" else "single_factor")
        raw_dom = str(resp.get("domain") or candidate.get("domain") or "rates_bond").strip()
        safe_dom = raw_dom if raw_dom in _VALID_DOMAINS else "rates_bond"
        raw_freq = str(resp.get("horizon_and_freq") or candidate.get("horizon_and_freq") or "daily").strip()
        safe_freq = raw_freq if raw_freq in _VALID_FREQS else "daily"
        raw_dir = str(resp.get("expected_direction") or "unknown").strip()
        safe_dir = raw_dir if raw_dir in _VALID_DIRS else "unknown"

        method_subtype = (
            str(resp.get("methodology_subtype") or candidate.get("methodology_subtype") or "").strip()
            if safe_cat == "methodology"
            else ""
        )
        factor_subtype = (
            str(resp.get("factor_subtype") or candidate.get("factor_subtype") or "").strip()
            if safe_cat == "factor"
            else ""
        )

        # Parse structured v4 sub-models cleanly
        ind_exps: list[IndicatorExplanation] = []
        for item in resp.get("indicator_explanations") or []:
            if isinstance(item, dict) and str(item.get("name", "")).strip():
                ind_exps.append(
                    IndicatorExplanation(
                        symbol=str(item.get("symbol", "")).strip(),
                        name=str(item.get("name", "")).strip(),
                        formula_or_desc=str(item.get("formula_or_desc", "")).strip(),
                        unit_or_freq=str(item.get("unit_or_freq", "")).strip(),
                    )
                )

        raw_emp_metrics: list[EmpiricalMetric] = []
        for item in resp.get("empirical_metrics") or []:
            if isinstance(item, dict) and str(item.get("metric_name", "")).strip() and str(item.get("value", "")).strip():
                raw_emp_metrics.append(
                    EmpiricalMetric(
                        metric_name=str(item.get("metric_name", "")).strip(),
                        value=str(item.get("value", "")).strip(),
                        benchmark_or_group=str(item.get("benchmark_or_group", "")).strip(),
                        note=str(item.get("note", "")).strip(),
                    )
                )
        emp_metrics = filter_grounded_empirical_metrics(raw_emp_metrics, doc.body_markdown + "\n" + evidence_text)

        steps = [str(s).strip() for s in (resp.get("construction_steps") or []) if str(s).strip()]

        # Evidence quotes with dual page mapping
        ev_quotes: list[EvidenceQuote] = []
        raw_quotes = resp.get("evidence_quotes") or []
        if isinstance(raw_quotes, str) and raw_quotes.strip():
            raw_quotes = [{"quote": raw_quotes.strip(), "pdf_page": gathered_pages[0] if gathered_pages else 1}]
        for qitem in raw_quotes:
            if isinstance(qitem, str):
                qtext = qitem.strip()
                qpage = gathered_pages[0] if gathered_pages else 1
            elif isinstance(qitem, dict):
                qtext = str(qitem.get("quote") or "").strip()
                qpage = int(qitem.get("pdf_page") or (gathered_pages[0] if gathered_pages else 1))
            else:
                continue
            if not qtext:
                continue
            ev_quotes.append(
                EvidenceQuote(
                    doc_id=doc.doc_id,
                    raw_id=doc.raw_id,
                    title=doc.title,
                    source_id=doc.source_id,
                    canonical_url=doc.canonical_url,
                    publish_datetime=doc.publish_datetime or doc.publish_date,
                    pdf_page=qpage,
                    report_page=_extract_report_page_label(doc, qpage),
                    source_modality="prose",
                    quote=qtext,
                )
            )

        raw_inputs = [str(x).strip() for x in (resp.get("inputs_required") or []) if str(x).strip()]
        if not raw_inputs and ind_exps:
            raw_inputs = [ie.name for ie in ind_exps]
        inputs = normalize_inputs(raw_inputs, self.catalog)
        readiness = compute_data_readiness(inputs)

        repro_raw = resp.get("reproduction_data_spec") if isinstance(resp.get("reproduction_data_spec"), list) else None
        repro_spec = build_reproduction_data_spec(
            repro_raw,
            inputs,
            domain=safe_dom,
            default_freq=safe_freq,
            catalog=self.catalog,
            available_hf_datasets=self.available_hf_datasets,
        )

        ver_tag = "v6" if is_v6 else ("v5" if is_v5 else "v4")
        aid = f"ast_{hashlib.sha256(f'{ver_tag}|{safe_cat}|{safe_dom}|{title}|{doc.doc_id}'.encode('utf-8')).hexdigest()[:12]}"

        # Extract real empirical chart PNGs from PDF
        emp_figures: list[EmpiricalFigure] = []
        if extract_figures and pdf_path is not None and self.data_root is not None:
            emp_figures = extract_empirical_figures_from_pdf(
                pdf_path,
                doc=doc,
                empirical_pages=emp_pages or gathered_pages,
                data_root=self.data_root,
                asset_id=aid,
            )

        raw_targets = resp.get("target_assets") or []
        targets = [str(t).strip() for t in raw_targets if str(t).strip()] if isinstance(raw_targets, list) else []
        is_agnostic = bool(resp.get("is_asset_agnostic", False))
        ts = now_iso()

        asset = ResearchAsset(
            asset_id=aid,
            canonical_asset_id=aid,
            asset_category=safe_cat,  # type: ignore[arg-type]
            methodology_subtype=method_subtype,
            factor_subtype=factor_subtype,
            asset_type=safe_type,  # type: ignore[arg-type]
            granularity=safe_gran,  # type: ignore[arg-type]
            domain=safe_dom,  # type: ignore[arg-type]
            horizon_and_freq=safe_freq,  # type: ignore[arg-type]
            target_assets=targets,
            title=title[:48],
            subtitle=str(resp.get("subtitle") or "").strip()[:120],
            phenomenon_or_factor=str(resp.get("phenomenon_or_factor") or title).strip()[:240],
            summary=str(resp.get("summary") or "").strip()[:320],
            core_hypothesis=str(resp.get("core_hypothesis") or "").strip()[:360],
            hypothesis_rationale=str(resp.get("hypothesis_rationale") or "").strip()[:600],
            validation_method=str(resp.get("validation_method") or "").strip()[:400],
            method_overview=str(resp.get("method_overview") or "").strip()[:800],
            formula_latex=str(resp.get("formula_latex") or "").strip()[:800],
            indicator_explanations=ind_exps,
            construction_steps=steps,
            empirical_summary=str(resp.get("empirical_summary") or "").strip()[:900],
            empirical_sample_period=str(resp.get("empirical_sample_period") or "").strip()[:80],
            empirical_universe=str(resp.get("empirical_universe") or "").strip()[:160],
            empirical_metrics=emp_metrics,
            empirical_figures=emp_figures,
            applicable_markets_and_regimes=str(resp.get("applicable_markets_and_regimes") or "").strip()[:500],
            is_asset_agnostic=is_agnostic,
            asset_applicability_note=str(resp.get("asset_applicability_note") or "").strip()[:260],
            reproduction_data_spec=repro_spec,
            inputs_required=inputs,
            formula_or_logic=str(resp.get("formula_latex") or "\n".join(steps)).strip()[:500],
            missing_params=[str(x).strip() for x in (resp.get("missing_params") or []) if str(x).strip()],
            expected_direction=safe_dir,  # type: ignore[arg-type]
            applicable_regime=str(resp.get("applicable_regime") or "").strip()[:140],
            failure_conditions=str(resp.get("failure_conditions") or "").strip()[:240],
            evidence_quotes=ev_quotes,
            publish_datetime=doc.publish_datetime or doc.publish_date,
            confidence=round(float(resp.get("confidence", 0.85) or 0.85), 3),
            extractor_meta=ExtractorMeta(
                extractor_type="v6_synthesizer" if is_v6 else ("v5_synthesizer" if is_v5 else "v4_synthesizer"),
                model=self.llm.model,
                prompt_version=self.spec.version,
                cache_key=cache_key,
            ),
            data_readiness_score=readiness,
            member_titles=[title[:48]],
            source_report_count=1,
            created_at=ts,
            updated_at=ts,
        )

        # Deterministic v6 classification correction & cleanliness check before quality gate
        asset, _ = enforce_category_and_cleanliness(asset)

        # Hard Anti-Fluff Quality Gate
        passed, gate_reasons = evaluate_memo_quality(asset, f"{evidence_text}\n{doc.body_markdown}")
        if passed:
            asset.audit_status = "main"
            asset.faithfulness_status = "code_verified"
            asset.reject_reason = ""
            asset.verification_status = "ready_for_test" if (readiness >= 0.8 and inputs) else "untested"
        else:
            asset.audit_status = "review_queue"
            asset.faithfulness_status = "pending_human" if "quote_not_verified_in_source" in gate_reasons else "n/a"
            asset.reject_reason = ";".join(gate_reasons)
            asset.verification_status = "untested"

        return asset

    def synthesize_documents(
        self,
        docs: list[CleanedDocument],
        *,
        pdf_path_resolver: Callable[[CleanedDocument], Path | None] | None = None,
        extract_figures: bool = True,
        output_shard: Path | str | None = None,
    ) -> tuple[list[ResearchAsset], dict[str, Any]]:
        """Full v4 run: pre-dedup reports -> Stage A/B synthesis -> post-extraction cross-report dedup."""
        unique_docs, doc_dedup_report = deduplicate_source_documents(docs)
        raw_assets: list[ResearchAsset] = []

        for doc in unique_docs:
            pdf_path = pdf_path_resolver(doc) if pdf_path_resolver is not None else None
            cands = self.discover_factors(doc)
            for cand in cands:
                asset = self.synthesize_candidate(
                    doc,
                    cand,
                    pdf_path=pdf_path,
                    extract_figures=extract_figures,
                )
                if asset is not None:
                    raw_assets.append(asset)

        deduped_assets, asset_dedup_report = deduplicate_research_assets(raw_assets)
        if output_shard is not None:
            shard_path = Path(output_shard)
            shard_path.parent.mkdir(parents=True, exist_ok=True)
            tmp = shard_path.with_name(f".{shard_path.name}.{os.getpid()}.tmp")
            with tmp.open("w", encoding="utf-8") as f:
                for asset in deduped_assets:
                    f.write(json.dumps(asset.model_dump(), ensure_ascii=False) + "\n")
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, shard_path)
        return deduped_assets, {
            "doc_dedup": doc_dedup_report,
            "asset_dedup": asset_dedup_report,
        }
