"""Dual/Triple-mode ResearchAsset extractor (local_mlx + cloud llm + deterministic rule fallback).

Every extracted asset answers 5 core research transfer questions:
  1. What phenomenon or factor (`phenomenon_or_factor`)
  2. Verifiable hypothesis & validation method (`core_hypothesis`, `validation_method`)
  3. Exact provenance & verbatim quote check (`evidence_quotes`, `pdf_page`, `report_page`)
  4. Target asset specificity vs asset-agnostic generality (`is_asset_agnostic`, `asset_applicability_note`, `target_assets`)
  5. Concrete data requirements with Hub availability audit (`reproduction_data_spec`)
"""

from __future__ import annotations

import hashlib
import re
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal, Protocol, runtime_checkable

import yaml

from research_hub.common.utils import now_iso
from research_hub.curated.extractors.llm_client import LLMError
from research_hub.curated.extractors.variable_normalizer import (
    CatalogLookup,
    build_reproduction_data_spec,
    compute_data_readiness,
    normalize_inputs,
    normalize_tenor_pair,
)
from research_hub.curated.schemas import (
    DocumentChunk,
    EvidenceQuote,
    ExtractorMeta,
    ResearchAsset,
)

_SENT_SPLIT = re.compile(r"(?<=[。！？；;])")
_NOISE_RE = re.compile(r"(?:免责声明|法律声明|执业证书|SAC|请务必阅读|目录\.{2,})")
_TOC_LEADER_RE = re.compile(r"\.{5,}\s*\d+")
_STATIC_POINT_NOISE = re.compile(
    r"^(?:\d+年期?国债(?:收益率)?(?:收报|报|下行|上行)\s*\d+(?:\.\d+)?(?:%|bp|BP))$"
)
_FORMULA_RULE_RE = re.compile(r"([^\n。；;]{2,30})\s*[=＝]\s*([^\n。；;]{3,90})")
_HYPOTHESIS_COND_RE = re.compile(
    r"(?:当|如果|若|一旦)([^，,。；;]{4,50})(?:时|则)?[，,]?\s*([^。；;]{0,40}(?:做多|做空|看多|看空|买入|卖出|上行|下行|走阔|收窄|利多|利空|择时|信号|触发|配置|超额收益|买点|卖点|反转|突破)[^。；;]{0,40})"
)
_INDICATOR_HINT_RE = re.compile(
    r"(?:MA\d+|EMA\d+|MACD|RSI|布林带|缠论中枢|顶背驰|底背驰|背驰|一买|二买|三买|分型|"
    r"DR00[17]|R00[17]|OMO|MLF|SHIBOR|PMI|CPI|PPI|社融|"
    r"\d+年(?:期)?(?:国债|国开债|美债)(?:到期)?收益率|期限利差|净基差|基差|IRR|CTD|定价偏差|溢价幅度|成交量|换手率|买卖力量|TKN|GVN)"
)
_ASSET_SPECIFIC_CUES = (
    "CTD",
    "最廉交割券",
    "转换因子",
    "国债期货",
    "IRR",
    "净基差",
    "基差",
    "国开",
    "税收溢价",
    "DR007",
    "OMO",
    "MLF",
    "存单",
    "信用利差",
    "2年国债",
    "10年国债",
    "30年国债",
)
_ASSET_AGNOSTIC_CUES = (
    "均线",
    "MA",
    "EMA",
    "MACD",
    "RSI",
    "布林带",
    "缠论",
    "中枢",
    "背驰",
    "分型",
    "买卖点",
    "量价",
    "动量",
    "反转",
    "突破",
    "主成分",
    "PCA",
    "CSR",
    "全子集回归",
    "动态因子",
    "因子打分",
    "风险平价",
    "均值回归",
)

_VALID_ASSET_TYPES = {
    "hypothesis",
    "factor",
    "methodology",
    "signal_rule",
    "strategy",
    "view",
    "transmission_chain",
}
_VALID_GRANULARITIES = {"micro_heuristic", "single_factor", "composite_model", "full_strategy"}
_VALID_DOMAINS = {
    "technical_analysis",
    "high_freq",
    "rates_bond",
    "credit_bond",
    "macro",
    "equity",
    "futures",
    "multi_asset",
    "other",
}
_VALID_FREQS = {"tick", "1m", "5m", "15m", "1h", "daily", "weekly", "monthly", "quarterly", "event", "unknown"}
_VALID_DIRS = {"positive", "negative", "mean_reverting", "momentum", "nonlinear", "regime_dependent", "neutral", "unknown"}


@runtime_checkable
class JsonLLMProtocol(Protocol):
    model: str

    def call_json(
        self,
        task: str,
        system: str,
        user: str,
        *,
        max_tokens: int = 1600,
    ) -> tuple[dict[str, Any], str]: ...


@dataclass
class PromptSpec:
    version: str
    domain: str
    description: str
    domain_terms: list[str]
    signal_terms: list[str]
    off_topic_terms: list[str]
    system_prompt: str


def load_prompt_spec(path: Path) -> PromptSpec:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    rec = data.get("recall") or {}
    return PromptSpec(
        version=str(data.get("version", path.stem)),
        domain=str(data.get("domain", "rates_bond")),
        description=str(data.get("description", "")),
        domain_terms=list(rec.get("domain_terms") or []),
        signal_terms=list(rec.get("signal_terms") or []),
        off_topic_terms=list(rec.get("off_topic_terms") or []),
        system_prompt=str(data.get("system_prompt", "")),
    )


def _norm_ws(s: str) -> str:
    return re.sub(r"\s+", "", s or "")


def verify_quote_in_text(quote: str, source_text: str) -> bool:
    """Hard faithfulness check: quote must be a normalized contiguous substring of source_text."""
    nq = _norm_ws(quote)
    ns = _norm_ws(source_text)
    if not nq or len(nq) < 4:
        return False
    if nq in ns:
        return True
    # Allow minor fullwidth/halfwidth punctuation variance from OCR/LLM copy
    trans = str.maketrans("，。；：（）“”‘’", ",.;:()\"\"''")
    return nq.translate(trans) in ns.translate(trans)


def _infer_direction(text: str) -> str:
    if any(k in text for k in ("均值回归", "收敛", "背驰", "反转", "偏离中枢", "高估")):
        return "mean_reverting"
    if any(k in text for k in ("突破", "趋势", "动量", "均线", "MA5", "上穿", "下穿")):
        return "momentum"
    if any(k in text for k in ("负相关", "压制", "利空", "做空", "下行")):
        return "negative"
    if any(k in text for k in ("正相关", "利多", "做多", "上行", "推动")):
        return "positive"
    return "unknown"


def _infer_freq(text: str, domain: str) -> str:
    if any(k in text for k in ("逐笔", "tick", "盘口", "TKN", "GVN", "订单流")):
        return "tick"
    if any(k in text for k in ("5分钟", "5m", "5min")):
        return "5m"
    if any(k in text for k in ("1分钟", "1m", "1min")):
        return "1m"
    if any(k in text for k in ("15分钟", "15m")):
        return "15m"
    if any(k in text for k in ("小时线", "60分钟", "1h")):
        return "1h"
    if any(k in text for k in ("周频", "周度", "每周")):
        return "weekly"
    if any(k in text for k in ("月度", "月频", "当月同比", "累计同比", "PMI", "CPI", "PPI", "社融")):
        return "monthly"
    if any(k in text for k in ("季度", "季频", "货政报告", "政治局")):
        return "quarterly"
    if domain == "high_freq":
        return "5m"
    return "daily"


def _infer_targets(text: str) -> list[str]:
    targets: list[str] = []
    pairs = [
        ("10年国债", "10Y_CGB"),
        ("十年国债", "10Y_CGB"),
        ("10Y国债", "10Y_CGB"),
        ("30年国债", "30Y_CGB"),
        ("2年国债", "2Y_CGB"),
        ("国债期货", "T_futures"),
        ("TL合约", "TL_futures"),
        ("T合约", "T_futures"),
        ("国开债", "CDB_bond"),
        ("沪深300", "CSI300"),
        ("中证500", "CSI500"),
        ("中证1000", "CSI1000"),
        ("A股", "CN_EQUITY"),
        ("商品期货", "CN_COMMODITY"),
    ]
    for k, code in pairs:
        if k in text and code not in targets:
            targets.append(code)
    if not targets and any(k in text for k in ("国债", "利率债", "收益率曲线")):
        targets.append("CGB_curve")
    return targets


def _infer_asset_agnostic(text: str, targets: list[str]) -> tuple[bool, str]:
    has_generic = any(k in text for k in _ASSET_AGNOSTIC_CUES)
    has_specific = any(k in text for k in _ASSET_SPECIFIC_CUES)
    if has_generic and not has_specific:
        return True, "通用技术分析/量化方法论，不绑定特定品种，可跨股票、期货、利率债迁移验证"
    if has_generic and has_specific:
        tstr = ", ".join(targets) if targets else "国债/利率债"
        return True, f"原研报应用于 {tstr}，但核心算法/形态属通用方法，可经参数重估后迁移至其他高流动性资产"
    tstr = ", ".join(targets) if targets else "特定利率/债市标的"
    return False, f"强绑定 {tstr} 的品种结构或定价机制（如久期/利差/交割规则），跨品种迁移需重构定价底座"


def _default_validation_method(asset_type: str, freq: str, formula: str) -> str:
    if asset_type in ("signal_rule", "strategy"):
        return f"按 {freq} 频防前视对齐数据构造信号，分训练/验证/OOS 样本测试胜率、盈亏比、年化夏普、最大回撤及交易成本敏感性。"
    if asset_type == "factor":
        return f"按 {freq} 频防前视计算因子值，检验与目标下期收益/收益率变动的 IC、RankIC、ICIR、分组单调性及剥离基准后的增量贡献。"
    return f"基于 {freq} 频历史样本做事件研究或条件分布检验（对比触发条件内外均值/胜率差异及 t 统计量），并在 OOS 区间验证稳健性。"


def _make_asset_id(domain: str, title: str, doc_id: str) -> str:
    h = hashlib.sha256(f"{domain}|{re.sub(r'\\s+', '', title)}|{doc_id}".encode("utf-8")).hexdigest()[:12]
    return f"ast_{h}"


class ResearchAssetExtractor:
    """Extract verifiable ResearchAssets from DocumentChunks in local_mlx, llm, rule, or hybrid mode."""

    def __init__(
        self,
        prompt_spec: PromptSpec,
        *,
        catalog: CatalogLookup | None = None,
        llm_client: JsonLLMProtocol | None = None,
        available_hf_datasets: set[str] | None = None,
    ) -> None:
        self.spec = prompt_spec
        self.catalog = catalog or CatalogLookup()
        self.llm = llm_client
        self.available_hf_datasets = available_hf_datasets or set()

    def chunk_matches_recall(self, chunk: DocumentChunk) -> bool:
        txt = chunk.text or ""
        if len(txt) < 20 or _NOISE_RE.search(txt):
            return False
        # Skip Table-of-Contents / Figure-Index chunks containing repeated dot-leaders
        if len(_TOC_LEADER_RE.findall(txt)) >= 2:
            return False
        dom_hit = not self.spec.domain_terms or any(t in txt for t in self.spec.domain_terms)
        sig_hit = not self.spec.signal_terms or any(t in txt for t in self.spec.signal_terms)
        if not (dom_hit and sig_hit):
            return False
        if self.spec.off_topic_terms:
            dom_cnt = sum(txt.count(t) for t in self.spec.domain_terms)
            off_cnt = sum(txt.count(t) for t in self.spec.off_topic_terms)
            if off_cnt > dom_cnt and dom_cnt < 2:
                return False
        return True

    def _finalize_asset(
        self,
        *,
        chunk: DocumentChunk,
        asset_type: str,
        granularity: str,
        domain: str,
        horizon_and_freq: str,
        target_assets: list[str],
        title: str,
        phenomenon_or_factor: str,
        summary: str,
        core_hypothesis: str,
        validation_method: str,
        is_asset_agnostic: bool | None,
        asset_applicability_note: str,
        raw_inputs: list[str],
        raw_repro_spec: list[dict[str, Any]] | None,
        formula_or_logic: str,
        missing_params: list[str],
        expected_direction: str,
        applicable_regime: str,
        failure_conditions: str,
        quote: str,
        confidence: float,
        extractor_meta: ExtractorMeta,
    ) -> ResearchAsset:
        ts = now_iso()
        safe_type = asset_type if asset_type in _VALID_ASSET_TYPES else "hypothesis"
        safe_gran = granularity if granularity in _VALID_GRANULARITIES else "micro_heuristic"
        safe_dom = domain if domain in _VALID_DOMAINS else self.spec.domain
        safe_freq = horizon_and_freq if horizon_and_freq in _VALID_FREQS else _infer_freq(chunk.text, safe_dom)
        safe_dir = expected_direction if expected_direction in _VALID_DIRS else "unknown"

        quote_ok = verify_quote_in_text(quote, chunk.text)
        inputs = normalize_inputs(raw_inputs, self.catalog)
        readiness = compute_data_readiness(inputs)

        repro_spec = build_reproduction_data_spec(
            raw_repro_spec,
            inputs,
            domain=safe_dom,
            default_freq=safe_freq,
            catalog=self.catalog,
            available_hf_datasets=self.available_hf_datasets,
        )

        # Ensure the 5 core user-required fields are ALWAYS thoughtfully populated
        phenom = phenomenon_or_factor.strip() or f"{title}（{safe_type}）"
        val_method = validation_method.strip() or _default_validation_method(safe_type, safe_freq, formula_or_logic)
        auto_agnostic, auto_app_note = _infer_asset_agnostic(
            f"{title} {phenom} {core_hypothesis} {formula_or_logic}", target_assets
        )
        final_agnostic = auto_agnostic if is_asset_agnostic is None else bool(is_asset_agnostic)
        final_app_note = asset_applicability_note.strip() or auto_app_note

        if _STATIC_POINT_NOISE.match(title.strip()):
            audit_status = "review_queue"
            faith_status = "n/a"
            reject_reason = "static_point_noise"
        elif quote_ok:
            audit_status = "main"
            faith_status = "rule_verified" if extractor_meta.extractor_type == "rule" else "code_verified"
            reject_reason = ""
        else:
            audit_status = "pending_human"
            faith_status = "pending_human"
            reject_reason = "quote_not_substring"

        ver_status = "ready_for_test" if (audit_status == "main" and readiness >= 0.8 and inputs) else "untested"

        c_start = chunk.char_start
        c_end = chunk.char_end
        if quote_ok and quote in chunk.text:
            rel_idx = chunk.text.find(quote)
            c_start = chunk.char_start + rel_idx
            c_end = c_start + len(quote)

        ev = EvidenceQuote(
            doc_id=chunk.doc_id,
            raw_id=chunk.raw_id,
            chunk_id=chunk.chunk_id,
            title=chunk.title,
            source_id=chunk.source_id,
            publish_datetime=chunk.publish_datetime,
            pdf_page=chunk.pdf_page,
            report_page=chunk.report_page,
            char_start=c_start,
            char_end=c_end,
            source_modality=chunk.source_modality,
            quote=quote,
            context_text=chunk.text[:400],
        )

        aid = _make_asset_id(safe_dom, title, chunk.doc_id)
        return ResearchAsset(
            asset_id=aid,
            canonical_asset_id=aid,
            asset_type=safe_type,  # type: ignore[arg-type]
            granularity=safe_gran,  # type: ignore[arg-type]
            domain=safe_dom,  # type: ignore[arg-type]
            horizon_and_freq=safe_freq,  # type: ignore[arg-type]
            target_assets=target_assets or (["ALL_LIQUID_ASSETS"] if final_agnostic else []),
            title=title[:40],
            phenomenon_or_factor=phenom[:180],
            summary=summary[:180],
            core_hypothesis=core_hypothesis[:280],
            validation_method=val_method[:320],
            is_asset_agnostic=final_agnostic,
            asset_applicability_note=final_app_note[:220],
            reproduction_data_spec=repro_spec,
            inputs_required=inputs,
            formula_or_logic=formula_or_logic[:450],
            missing_params=missing_params,
            expected_direction=safe_dir,  # type: ignore[arg-type]
            applicable_regime=applicable_regime[:140],
            failure_conditions=failure_conditions[:180],
            evidence_quotes=[ev],
            publish_datetime=chunk.publish_datetime,
            faithfulness_status=faith_status,  # type: ignore[arg-type]
            audit_status=audit_status,  # type: ignore[arg-type]
            reject_reason=reject_reason,
            confidence=round(float(confidence), 3),
            extractor_meta=extractor_meta,
            verification_status=ver_status,  # type: ignore[arg-type]
            data_readiness_score=readiness,
            member_titles=[title[:40]],
            created_at=ts,
            updated_at=ts,
        )

    def extract_rule_from_chunk(self, chunk: DocumentChunk) -> list[ResearchAsset]:
        """Zero-API deterministic extraction populating all 5 structured transfer fields."""
        if not self.chunk_matches_recall(chunk):
            return []

        assets: list[ResearchAsset] = []
        meta = ExtractorMeta(extractor_type="rule", prompt_version=f"{self.spec.version}:rule")
        sentences = [s.strip() for s in _SENT_SPLIT.split(chunk.text) if len(s.strip()) >= 12]

        for sent in sentences:
            if _NOISE_RE.search(sent):
                continue

            m_hyp = _HYPOTHESIS_COND_RE.search(sent)
            if m_hyp:
                cond, action = m_hyp.group(1).strip(), m_hyp.group(2).strip()
                raw_vars = list(dict.fromkeys(_INDICATOR_HINT_RE.findall(sent)))
                title = f"{raw_vars[0]}信号规则" if raw_vars else f"{cond[:16]}规则"
                atype = (
                    "signal_rule"
                    if any(k in action for k in ("做多", "做空", "买入", "卖出", "择时", "买点", "卖点"))
                    else "hypothesis"
                )
                targets = _infer_targets(sent)
                freq = _infer_freq(sent, self.spec.domain)
                assets.append(
                    self._finalize_asset(
                        chunk=chunk,
                        asset_type=atype,
                        granularity="micro_heuristic",
                        domain=self.spec.domain,
                        horizon_and_freq=freq,
                        target_assets=targets,
                        title=title,
                        phenomenon_or_factor=f"条件触发信号/现象：{cond}",
                        summary=sent[:140],
                        core_hypothesis=f"当{cond}时，预期{action}",
                        validation_method=_default_validation_method(atype, freq, sent),
                        is_asset_agnostic=None,
                        asset_applicability_note="",
                        raw_inputs=raw_vars,
                        raw_repro_spec=None,
                        formula_or_logic=sent,
                        missing_params=["回测窗口与仓位/止损参数待补充"],
                        expected_direction=_infer_direction(sent),
                        applicable_regime="",
                        failure_conditions="",
                        quote=sent,
                        confidence=0.75,
                        extractor_meta=meta,
                    )
                )
                continue

            m_form = _FORMULA_RULE_RE.search(sent)
            if m_form and any(t in sent for t in self.spec.domain_terms):
                lhs = re.sub(r"^(?:此外|另外|同时|其中|即|定义|构造|公式)[，,：:\s]*", "", m_form.group(1)).strip(" ：:，,")
                rhs = m_form.group(2).strip()
                if 2 <= len(lhs) <= 24 and not lhs[0].isdigit():
                    raw_vars = list(dict.fromkeys(_INDICATOR_HINT_RE.findall(sent)))
                    targets = _infer_targets(sent)
                    freq = _infer_freq(sent, self.spec.domain)
                    assets.append(
                        self._finalize_asset(
                            chunk=chunk,
                            asset_type="factor",
                            granularity="single_factor",
                            domain=self.spec.domain,
                            horizon_and_freq=freq,
                            target_assets=targets,
                            title=lhs,
                            phenomenon_or_factor=f"量化因子：{lhs}（公式构造）",
                            summary=f"基于公式定义的量化因子：{lhs} = {rhs}",
                            core_hypothesis=f"因子 {lhs} 变动反映相关资产定价或供需偏离",
                            validation_method=_default_validation_method("factor", freq, f"{lhs} = {rhs}"),
                            is_asset_agnostic=None,
                            asset_applicability_note="",
                            raw_inputs=raw_vars or [lhs],
                            raw_repro_spec=None,
                            formula_or_logic=f"{lhs} = {rhs}",
                            missing_params=[],
                            expected_direction=_infer_direction(sent),
                            applicable_regime="",
                            failure_conditions="",
                            quote=sent,
                            confidence=0.82,
                            extractor_meta=meta,
                        )
                    )

        return assets

    def extract_llm_from_chunk(
        self,
        chunk: DocumentChunk,
        *,
        extractor_type: Literal["llm", "local_mlx"] = "llm",
    ) -> list[ResearchAsset]:
        """LLM / Local-MLX semantic extraction with hard quote verification & safe degradation."""
        if self.llm is None:
            raise ValueError("LLM / LocalMlx client 未配置")
        if not self.chunk_matches_recall(chunk):
            return []

        user_prompt = (
            f"【研报/文档标题】{chunk.title}\n"
            f"【信源】{chunk.source_id}  【发布时间】{chunk.publish_datetime}  "
            f"【章节】{chunk.section_path}  【页码】PDF第{chunk.pdf_page}页/报告第{chunk.report_page}页\n"
            f"【原文片段】\n{chunk.text[:2600]}\n\n"
            "请严格基于上述原文片段抽取可验证的方法论/因子/假设，务必从原文原样连续截取 evidence_quote，只输出 JSON。"
        )
        try:
            resp, cache_key = self.llm.call_json(
                f"research_asset_extract_{extractor_type}",
                self.spec.system_prompt,
                user_prompt,
                max_tokens=1800,
            )
        except LLMError as exc:
            fallback = self.extract_rule_from_chunk(chunk)
            for item in fallback:
                item.reject_reason = f"{extractor_type}_degraded:{exc}"
            return fallback

        raw_items = resp.get("assets") if isinstance(resp, dict) else []
        if not isinstance(raw_items, list):
            return []

        meta = ExtractorMeta(
            extractor_type=extractor_type,
            model=self.llm.model,
            prompt_version=self.spec.version,
            cache_key=cache_key,
        )
        out: list[ResearchAsset] = []
        for item in raw_items:
            if not isinstance(item, dict):
                continue
            title = str(item.get("title", "")).strip()
            quote = str(item.get("evidence_quote") or item.get("quote") or "").strip()
            if not title:
                continue

            raw_agnostic = item.get("is_asset_agnostic")
            agnostic_val: bool | None
            if isinstance(raw_agnostic, bool):
                agnostic_val = raw_agnostic
            elif isinstance(raw_agnostic, str) and raw_agnostic.strip().lower() in ("true", "false"):
                agnostic_val = raw_agnostic.strip().lower() == "true"
            else:
                agnostic_val = None

            raw_targets = item.get("target_assets")
            if isinstance(raw_targets, str):
                target_list = [x.strip() for x in re.split(r"[,，、]", raw_targets) if x.strip()]
            elif isinstance(raw_targets, list):
                target_list = [str(x).strip() for x in raw_targets if str(x).strip()]
            else:
                target_list = _infer_targets(chunk.text)

            raw_inputs = item.get("inputs_required")
            if isinstance(raw_inputs, str):
                inputs_list = [x.strip() for x in re.split(r"[,，、]", raw_inputs) if x.strip()]
            elif isinstance(raw_inputs, list):
                inputs_list = [str(x).strip() for x in raw_inputs if str(x).strip()]
            else:
                inputs_list = []

            raw_missing = item.get("missing_params")
            if isinstance(raw_missing, str):
                missing_list = [raw_missing.strip()] if raw_missing.strip() else []
            elif isinstance(raw_missing, list):
                missing_list = [str(x).strip() for x in raw_missing if str(x).strip()]
            else:
                missing_list = []

            raw_repro = item.get("reproduction_data_spec")
            repro_list = raw_repro if isinstance(raw_repro, list) else None

            out.append(
                self._finalize_asset(
                    chunk=chunk,
                    asset_type=str(item.get("asset_type", "hypothesis")),
                    granularity=str(item.get("granularity", "micro_heuristic")),
                    domain=str(item.get("domain", self.spec.domain)),
                    horizon_and_freq=str(item.get("horizon_and_freq", "daily")),
                    target_assets=target_list,
                    title=title,
                    phenomenon_or_factor=str(item.get("phenomenon_or_factor", "")),
                    summary=str(item.get("summary", "")),
                    core_hypothesis=str(item.get("core_hypothesis", "")),
                    validation_method=str(item.get("validation_method", "")),
                    is_asset_agnostic=agnostic_val,
                    asset_applicability_note=str(item.get("asset_applicability_note", "")),
                    raw_inputs=inputs_list,
                    raw_repro_spec=repro_list,
                    formula_or_logic=str(item.get("formula_or_logic", "")),
                    missing_params=missing_list,
                    expected_direction=str(item.get("expected_direction", "unknown")),
                    applicable_regime=str(item.get("applicable_regime", "")),
                    failure_conditions=str(item.get("failure_conditions", "")),
                    quote=quote,
                    confidence=float(item.get("confidence", 0.75) or 0.75),
                    extractor_meta=meta,
                )
            )
        return out

    def extract_chunks(
        self,
        chunks: list[DocumentChunk],
        *,
        mode: Literal["rule", "llm", "local_mlx", "hybrid"] = "rule",
        workers: int = 6,
        max_chunks: int | None = None,
    ) -> list[ResearchAsset]:
        """Extract across chunks and deduplicate conservatively."""
        candidates = [c for c in chunks if self.chunk_matches_recall(c)]
        if max_chunks is not None and max_chunks > 0:
            candidates = candidates[:max_chunks]

        all_assets: list[ResearchAsset] = []

        if mode == "rule" or self.llm is None:
            for c in candidates:
                all_assets.extend(self.extract_rule_from_chunk(c))
        elif mode == "local_mlx":
            # In-process MLX GPU executes sequentially under Metal lock for optimal throughput
            for c in candidates:
                all_assets.extend(self.extract_llm_from_chunk(c, extractor_type="local_mlx"))
        else:
            with ThreadPoolExecutor(max_workers=max(1, workers)) as ex:
                futs = [ex.submit(self.extract_llm_from_chunk, c, extractor_type="llm") for c in candidates]
                for fut in futs:
                    all_assets.extend(fut.result())
            if mode == "hybrid" and not all_assets:
                for c in candidates:
                    all_assets.extend(self.extract_rule_from_chunk(c))

        return deduplicate_assets(all_assets)


def deduplicate_assets(assets: list[ResearchAsset]) -> list[ResearchAsset]:
    """Conservative concept deduplication preserving distinct tenor pairs & asset types."""
    merged: dict[tuple[str, str, str, str], ResearchAsset] = {}
    passthrough: list[ResearchAsset] = []

    for a in assets:
        if a.audit_status != "main":
            passthrough.append(a)
            continue
        norm_title = re.sub(r"[\s_\-—()（）]+", "", a.title).lower()
        tpair = normalize_tenor_pair(a.title)
        key = (a.asset_type, a.domain, norm_title, tpair)
        if key not in merged:
            merged[key] = a.model_copy(deep=True)
        else:
            tgt = merged[key]
            seen_q = {e.quote for e in tgt.evidence_quotes}
            for ev in a.evidence_quotes:
                if ev.quote not in seen_q:
                    tgt.evidence_quotes.append(ev)
                    seen_q.add(ev.quote)
            for mt in a.member_titles:
                if mt not in tgt.member_titles:
                    tgt.member_titles.append(mt)
            if len(a.reproduction_data_spec) > len(tgt.reproduction_data_spec):
                tgt.reproduction_data_spec = a.reproduction_data_spec
            if a.data_readiness_score > tgt.data_readiness_score:
                tgt.inputs_required = a.inputs_required
                tgt.data_readiness_score = a.data_readiness_score
                if tgt.data_readiness_score >= 0.8 and tgt.verification_status == "untested":
                    tgt.verification_status = "ready_for_test"
            if a.confidence > tgt.confidence:
                tgt.confidence = a.confidence

    out = list(merged.values()) + passthrough
    out.sort(key=lambda x: (x.audit_status != "main", -len(x.evidence_quotes), -x.data_readiness_score))
    return out


def load_spot_bond_golden_items(script_or_xlsx: Path) -> list[dict[str, str]]:
    """Load the 112 golden spot-bond factors from factor-lab's workbook for benchmarking."""
    path = Path(script_or_xlsx)
    source_hint_map = {
        "东证重要因子": "基本面量化之一：国债的重要因子",
        "东证Beta": "基本面量化之二：国债的Beta",
        "国盛先行指标": "国债利率先行指标体系构建",
        "东方DFQ曲线": "DFQ市场化国债-国开利率曲线",
        "财通2年模型": "2年国债利率量化模型",
    }
    items: list[dict[str, str]] = []
    if path.suffix.lower() == ".xlsx":
        import openpyxl

        wb = openpyxl.load_workbook(str(path), data_only=True, read_only=True)
        try:
            for sname in ("提取因子_基本面指标", "提取因子_模型与信号"):
                if sname not in wb.sheetnames:
                    continue
                ws = wb[sname]
                rows = list(ws.iter_rows(values_only=True))
                if not rows:
                    continue
                headers = [str(c or "").strip() for c in rows[0]]
                for r in rows[1:]:
                    d = {headers[i]: str(r[i] or "").strip() for i in range(min(len(headers), len(r)))}
                    if not d.get("factor_name"):
                        continue
                    src = d.get("source_pdf", "")
                    d["source_hint"] = source_hint_map.get(src, src)
                    d["find"] = d["factor_name"]
                    items.append(d)
        finally:
            wb.close()
    return items
