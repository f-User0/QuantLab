"""Cross-report two-tier deduplication & lossless evidence merging engine (Iteration v4).

Tier 1 — Source Document Pre-Deduplication (`deduplicate_source_documents`):
  Detects duplicate broker reports across channels/re-uploads (e.g., 国联民生 vs 民生,
  中泰证券 duplicate uploads, 财通证券 duplicate uploads) via normalized title similarity
  + 3-gram Jaccard overlap on the first 2,000 non-whitespace chars of body text (>= 0.72).

Tier 2 — Post-Extraction Cross-Report Asset Deduplication (`deduplicate_research_assets`):
  Fuses three independent signals on `main` assets (never collapsing distinct tenor pairs):
    1. Normalized title exact / high-ratio containment match
    2. Pure-NumPy character 3-gram TF-IDF cosine similarity
       over `title + phenomenon_or_factor + core_hypothesis + formula_latex`
    3. Indicator set (`indicator_explanations` + `inputs_required`) + formula token Jaccard overlap
  Performs LOSSLESS merge into the richest canonical card, consolidating `evidence_quotes`,
  `empirical_metrics`, `empirical_figures`, `reproduction_data_spec`, `target_assets`,
  `merged_from_ids`, `member_titles`, and `source_report_count`, and emits a full audit report.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from typing import Any

import numpy as np

from research_hub.common.utils import now_iso
from research_hub.curated.extractors.variable_normalizer import (
    compute_data_readiness,
    normalize_tenor_pair,
)
from research_hub.curated.schemas import CleanedDocument, ResearchAsset

_BROKER_PREFIX_RE = re.compile(
    r"^(?:[\u4e00-\u9fff]{2,8}(?:证券|期货|基金|银行|研究|资管|投研|研究所)[\s_\-—:：]+)"
)
_TITLE_NOISE_BRACKETS_RE = re.compile(r"【[^】]*】|\[[^\]]*\]|\(副本\)|（副本）|_副本$")
_TITLE_PREFIX_RE = re.compile(r"^(?:基于|关于|研究|专题|构建|利用|通过|一种|量化|金融工程|固收|宏观)+")
_TITLE_SUFFIX_RE = re.compile(r"(?:因子|策略|模型|方法论|方法|框架|规则|指标体系|指标|信号|假设|分析|体系|研究|识别|构造|构建)+$")
_FORMULA_TOKEN_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*|[\u4e00-\u9fff]{2,}|[+\-*/=^]")

_AVAIL_RANK = {"available_in_hub": 3, "partial": 2, "need_external": 1}


def _compact_alnum_cjk(text: str) -> str:
    return re.sub(r"[^0-9A-Za-z\u4e00-\u9fff]+", "", text or "").lower()


def _char_ngrams(text: str, n: int = 3) -> set[str]:
    c = _compact_alnum_cjk(text)
    if len(c) < n:
        return {c} if c else set()
    return {c[i : i + n] for i in range(len(c) - n + 1)}


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    inter = len(a & b)
    if inter == 0:
        return 0.0
    return inter / len(a | b)


def normalize_report_title(title: str) -> str:
    """Strip broker names, download watermarks, dates, and punctuation from report titles."""
    t = (title or "").strip()
    t = _TITLE_NOISE_BRACKETS_RE.sub("", t)
    t = re.sub(r"^\d{4}[-/.]?\d{2}[-/.]?\d{2}[\s_\-]*", "", t)
    # Strip leading broker / series prefixes separated by underscore or colon
    t = _BROKER_PREFIX_RE.sub("", t)
    if "_" in t:
        parts = [p.strip() for p in t.split("_") if p.strip()]
        if len(parts) >= 2 and any(k in parts[0] for k in ("证券", "期货", "基金", "银行", "研究所")):
            t = "_".join(parts[1:])
    t = re.sub(r"(?:金融工程|固收|宏观|策略|量化|深度|专题|系列之[（(]?[一二三四五六七八九十\d]+[）)]?)[:：_\s]*", "", t)
    return _compact_alnum_cjk(t)


def normalize_asset_title(title: str) -> str:
    """Normalize factor/methodology title for duplicate comparison."""
    t = (title or "").strip()
    t = re.sub(r"[【】\[\]()（）《》“”‘’\"'·•\-—_:：,，。.\s]+", "", t)
    t = _TITLE_PREFIX_RE.sub("", t)
    t = _TITLE_SUFFIX_RE.sub("", t)
    return t.lower()


class _UnionFind:
    def __init__(self, n: int) -> None:
        self.parent = list(range(n))

    def find(self, x: int) -> int:
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a: int, b: int) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[rb] = ra


# ---------------------------------------------------------------------------
# Tier 1: Source Document Pre-Deduplication
# ---------------------------------------------------------------------------


def _doc_richness(doc: CleanedDocument) -> tuple[int, int, int]:
    return (len(doc.body_markdown or ""), len(doc.tables), doc.page_count)


def deduplicate_source_documents(
    docs: list[CleanedDocument],
    *,
    jaccard_threshold: float = 0.72,
    body_prefix_chars: int = 2000,
) -> tuple[list[CleanedDocument], dict[str, Any]]:
    """Pre-deduplicate source reports before LLM synthesis while preserving full audit trail."""
    n = len(docs)
    if n <= 1:
        return list(docs), {
            "generated_at": now_iso(),
            "input_docs": n,
            "unique_docs": n,
            "duplicates_skipped": 0,
            "clusters": [],
        }

    norm_titles = [normalize_report_title(d.title) for d in docs]
    body_grams = [
        _char_ngrams(_compact_alnum_cjk(d.body_markdown or "")[:body_prefix_chars], n=3)
        for d in docs
    ]
    uf = _UnionFind(n)
    pair_reasons: dict[tuple[int, int], str] = {}

    for i in range(n):
        for j in range(i + 1, n):
            same_fp = bool(docs[i].dedup_group_id) and docs[i].dedup_group_id == docs[j].dedup_group_id
            jacc = _jaccard(body_grams[i], body_grams[j])
            ti, tj = norm_titles[i], norm_titles[j]
            title_sim = _jaccard(_char_ngrams(ti, 2), _char_ngrams(tj, 2))
            title_hit = bool(ti and tj) and (
                ti == tj
                or (min(len(ti), len(tj)) >= 5 and (ti in tj or tj in ti))
                or title_sim >= 0.78
            )

            if same_fp:
                uf.union(i, j)
                pair_reasons[(i, j)] = f"exact_fingerprint({docs[i].dedup_group_id})"
            elif jacc >= jaccard_threshold:
                uf.union(i, j)
                pair_reasons[(i, j)] = f"body_3gram_jaccard={jacc:.3f}"
            elif title_hit and jacc >= 0.45:
                uf.union(i, j)
                pair_reasons[(i, j)] = f"title_match+body_jaccard={jacc:.3f}"

    groups: dict[int, list[int]] = {}
    for idx in range(n):
        groups.setdefault(uf.find(idx), []).append(idx)

    unique_docs: list[CleanedDocument] = []
    clusters_report: list[dict[str, Any]] = []
    for members in groups.values():
        best_idx = max(members, key=lambda idx: _doc_richness(docs[idx]))
        unique_docs.append(docs[best_idx])
        if len(members) > 1:
            dups = [idx for idx in members if idx != best_idx]
            reasons = [
                pair_reasons.get((min(best_idx, d), max(best_idx, d)), "transitive_cluster")
                for d in dups
            ]
            clusters_report.append(
                {
                    "canonical_doc_id": docs[best_idx].doc_id,
                    "canonical_title": docs[best_idx].title,
                    "duplicate_docs": [
                        {
                            "doc_id": docs[d].doc_id,
                            "title": docs[d].title,
                            "source_id": docs[d].source_id,
                            "reason": r,
                        }
                        for d, r in zip(dups, reasons)
                    ],
                }
            )

    return unique_docs, {
        "generated_at": now_iso(),
        "input_docs": n,
        "unique_docs": len(unique_docs),
        "duplicates_skipped": n - len(unique_docs),
        "clusters": clusters_report,
    }


# ---------------------------------------------------------------------------
# Tier 2: Post-Extraction Cross-Report Asset Deduplication & Lossless Merging
# ---------------------------------------------------------------------------


def _build_tfidf_matrix(texts: list[str], n: int = 3) -> np.ndarray:
    """Pure Python/NumPy character n-gram TF-IDF L2-normalized matrix."""
    doc_counters: list[Counter[str]] = []
    df: Counter[str] = Counter()
    for txt in texts:
        c = _compact_alnum_cjk(txt)
        grams = [c[i : i + n] for i in range(max(0, len(c) - n + 1))] if len(c) >= n else ([c] if c else [])
        cnt = Counter(grams)
        doc_counters.append(cnt)
        for g in cnt:
            df[g] += 1

    vocab = {g: idx for idx, g in enumerate(df.keys())}
    n_docs = len(texts)
    n_vocab = len(vocab)
    if n_docs == 0 or n_vocab == 0:
        return np.zeros((n_docs, 1), dtype=np.float32)

    mat = np.zeros((n_docs, n_vocab), dtype=np.float32)
    for row_i, cnt in enumerate(doc_counters):
        if not cnt:
            continue
        total = sum(cnt.values())
        for g, c_val in cnt.items():
            col_j = vocab[g]
            idf = math.log((n_docs + 1) / (df[g] + 1)) + 1.0
            mat[row_i, col_j] = (c_val / total) * idf

    norms = np.linalg.norm(mat, axis=1, keepdims=True)
    norms = np.where(norms == 0, 1.0, norms)
    return mat / norms


def _asset_indicator_and_formula_tokens(asset: ResearchAsset) -> set[str]:
    tokens: set[str] = set()
    for ie in asset.indicator_explanations:
        for v in (ie.name, ie.symbol):
            c = _compact_alnum_cjk(v)
            if len(c) >= 2:
                tokens.add(c)
    for inp in asset.inputs_required:
        for v in (inp.canonical_name, inp.indicator_code, inp.raw_name):
            c = _compact_alnum_cjk(v)
            if len(c) >= 2:
                tokens.add(c)
    formula_src = asset.formula_latex or asset.formula_or_logic or ""
    for tok in _FORMULA_TOKEN_RE.findall(formula_src):
        ct = tok.lower().strip()
        if len(ct) >= 2 and ct not in {"text", "frac", "sum", "left", "right", "mathrm"}:
            tokens.add(ct)
    return tokens


def _asset_richness_score(asset: ResearchAsset) -> float:
    score = 0.0
    if asset.empirical_metrics:
        score += 30.0 + min(20.0, len(asset.empirical_metrics) * 4.0)
    if asset.formula_latex.strip():
        score += 25.0
    if asset.empirical_figures:
        score += 20.0 + min(15.0, len(asset.empirical_figures) * 5.0)
    score += min(20.0, len(asset.indicator_explanations) * 5.0)
    score += min(25.0, len(asset.method_overview) / 10.0)
    score += min(25.0, len(asset.empirical_summary) / 10.0)
    score += min(15.0, len(asset.construction_steps) * 4.0)
    score += 10.0 * asset.data_readiness_score
    score += 5.0 * asset.confidence
    if asset.extractor_meta.extractor_type in ("v4_synthesizer", "v5_synthesizer", "v6_synthesizer"):
        score += 15.0
    return round(score, 3)


_SIBLING_PC_RE = re.compile(r"(?<![A-Za-z0-9])PC\s*([1-9])(?![A-Za-z0-9])", re.IGNORECASE)
_SIBLING_ALPHA_NUM_RE = re.compile(r"(?<![A-Za-z0-9])(?:alpha|factor|strategy|因子|策略)\s*[#_－\-]?\s*0*(\d{1,4})(?![A-Za-z0-9])", re.IGNORECASE)
_SIBLING_MA_RE = re.compile(
    r"(?<![A-Za-z0-9])(SMA|WMA|HMA|EMA|TRIMA|MACD|RSI|KDJ|BOLL|VPIN|DPIN|VIX|SKEW|PCR|OFI|VWAP|TWAP)(?![A-Za-z0-9])",
    re.IGNORECASE,
)
_SIBLING_WINDOW_RE = re.compile(
    r"(?<![0-9])(\d{1,3})\s*[-]?\s*(?:日|天|周|月|年|分钟|小时|min|day|week|month|year|hr|d|m|w|y)(?![A-Za-z0-9])",
    re.IGNORECASE,
)
_SIBLING_SEASON_RE = re.compile(
    r"(day-of-week|day-of-month|day-of-quarter|day-of-half-year|day-of-year|month-of-year|turn-of-month|intraday|overnight)",
    re.IGNORECASE,
)
_SIBLING_CONTRAST_GROUPS = (
    ({"短端", "短期", "short"}, {"长端", "长期", "long"}),
    ({"big", "大单", "超大单"}, {"small", "小单", "散户"}),
    ({"std", "标准差", "波动"}, {"mean", "均值", "平均"}),
    ({"开盘", "早盘", "上午", "am"}, {"尾盘", "收盘", "下午", "pm"}),
    ({"日内", "intraday"}, {"隔夜", "overnight"}),
    ({"买单", "主动买", "买方", "buy"}, {"卖单", "主动卖", "卖方", "sell"}),
    ({"low", "低", "下行", "跌"}, {"high", "高", "上行", "涨"}),
    ({"ret_", "return", "收益"}, {"price_", "vol_", "volume", "成交量"}),
)


def _are_distinct_siblings(title_a: str, title_b: str) -> bool:
    """Return True if two titles clearly denote distinct sibling variants that must NEVER be merged."""
    ta, tb = (title_a or "").strip(), (title_b or "").strip()
    if not ta or not tb:
        return False

    # 0. Distinct numbered factor/alpha IDs: Alpha#001 vs Alpha#021, Alpha51 vs Alpha53
    num_a = set(_SIBLING_ALPHA_NUM_RE.findall(ta))
    num_b = set(_SIBLING_ALPHA_NUM_RE.findall(tb))
    if num_a and num_b and num_a != num_b:
        return True

    # 1. Principal components: PC1 vs PC2 vs PC3
    pc_a = set(_SIBLING_PC_RE.findall(ta))
    pc_b = set(_SIBLING_PC_RE.findall(tb))
    if pc_a and pc_b and pc_a != pc_b:
        return True

    # 2. Distinct named indicator acronyms: SMA vs WMA vs HMA, VPIN vs DPIN, etc.
    ma_a = {m.upper() for m in _SIBLING_MA_RE.findall(ta)}
    ma_b = {m.upper() for m in _SIBLING_MA_RE.findall(tb)}
    if ma_a and ma_b and ma_a.isdisjoint(ma_b):
        return True

    # 3. Distinct explicit lookback windows (e.g. 20日 vs 60日, 1-day vs 1-month vs 3-month)
    win_a = {(m.group(1), m.group(0).lower().strip()) for m in _SIBLING_WINDOW_RE.finditer(ta)}
    win_b = {(m.group(1), m.group(0).lower().strip()) for m in _SIBLING_WINDOW_RE.finditer(tb)}
    if win_a and win_b and win_a != win_b:
        return True

    # 3b. Distinct calendar/seasonality buckets (Day-of-Week vs Day-of-Quarter vs Day-of-Year)
    sea_a = {m.lower() for m in _SIBLING_SEASON_RE.findall(ta)}
    sea_b = {m.lower() for m in _SIBLING_SEASON_RE.findall(tb)}
    if sea_a and sea_b and sea_a != sea_b:
        return True

    # 4. Mutually exclusive directional / bucket contrast pairs
    low_a, low_b = ta.lower(), tb.lower()
    for grp1, grp2 in _SIBLING_CONTRAST_GROUPS:
        a1 = any(tok in low_a for tok in grp1)
        a2 = any(tok in low_a for tok in grp2)
        b1 = any(tok in low_b for tok in grp1)
        b2 = any(tok in low_b for tok in grp2)
        if (a1 and not a2 and b2 and not b1) or (a2 and not a1 and b1 and not b2):
            return True

    return False


def _merge_cluster_losslessly(members: list[ResearchAsset]) -> tuple[ResearchAsset, dict[str, Any]]:
    """Select richest member as canonical and losslessly merge evidence, metrics, figures & specs."""
    ranked = sorted(members, key=_asset_richness_score, reverse=True)
    canon = ranked[0].model_copy(deep=True)
    secondaries = ranked[1:]

    seen_quotes = {(_compact_alnum_cjk(e.quote), e.doc_id) for e in canon.evidence_quotes}
    seen_metrics = {(m.metric_name.strip().lower(), m.value.strip()) for m in canon.empirical_metrics}
    seen_figs = {f.rel_path for f in canon.empirical_figures}
    seen_inds = {_compact_alnum_cjk(i.name) for i in canon.indicator_explanations}
    seen_inputs = {_compact_alnum_cjk(i.canonical_name or i.raw_name) for i in canon.inputs_required}
    repro_by_key = {
        (_compact_alnum_cjk(r.data_name), r.frequency): idx
        for idx, r in enumerate(canon.reproduction_data_spec)
    }

    merged_ids: list[str] = list(dict.fromkeys(canon.merged_from_ids))
    member_titles: list[str] = list(dict.fromkeys([canon.title, *canon.member_titles]))
    targets: list[str] = list(dict.fromkeys(canon.target_assets))

    for sec in secondaries:
        if sec.asset_id != canon.asset_id and sec.asset_id not in merged_ids:
            merged_ids.append(sec.asset_id)
        for prev_id in sec.merged_from_ids:
            if prev_id != canon.asset_id and prev_id not in merged_ids:
                merged_ids.append(prev_id)
        for mt in [sec.title, *sec.member_titles]:
            if mt and mt not in member_titles:
                member_titles.append(mt)
        for t in sec.target_assets:
            if t and t not in targets:
                targets.append(t)

        # Backfill missing scalar fields from secondary if canonical lacked them
        for scalar in (
            "subtitle",
            "hypothesis_rationale",
            "method_overview",
            "formula_latex",
            "empirical_summary",
            "empirical_sample_period",
            "empirical_universe",
            "applicable_markets_and_regimes",
            "applicable_regime",
            "failure_conditions",
        ):
            if not getattr(canon, scalar) and getattr(sec, scalar):
                setattr(canon, scalar, getattr(sec, scalar))
        if not canon.construction_steps and sec.construction_steps:
            canon.construction_steps = list(sec.construction_steps)

        # Lossless list merges
        for ev in sec.evidence_quotes:
            k = (_compact_alnum_cjk(ev.quote), ev.doc_id)
            if k not in seen_quotes:
                canon.evidence_quotes.append(ev)
                seen_quotes.add(k)
        for m in sec.empirical_metrics:
            k = (m.metric_name.strip().lower(), m.value.strip())
            if k not in seen_metrics:
                canon.empirical_metrics.append(m)
                seen_metrics.add(k)
        for f in sec.empirical_figures:
            if f.rel_path and f.rel_path not in seen_figs:
                canon.empirical_figures.append(f)
                seen_figs.add(f.rel_path)
        for ie in sec.indicator_explanations:
            k = _compact_alnum_cjk(ie.name)
            if k and k not in seen_inds:
                canon.indicator_explanations.append(ie)
                seen_inds.add(k)
        for inp in sec.inputs_required:
            k = _compact_alnum_cjk(inp.canonical_name or inp.raw_name)
            if k and k not in seen_inputs:
                canon.inputs_required.append(inp)
                seen_inputs.add(k)
        for r in sec.reproduction_data_spec:
            k = (_compact_alnum_cjk(r.data_name), r.frequency)
            if k not in repro_by_key:
                repro_by_key[k] = len(canon.reproduction_data_spec)
                canon.reproduction_data_spec.append(r)
            else:
                idx = repro_by_key[k]
                if _AVAIL_RANK.get(r.local_availability, 0) > _AVAIL_RANK.get(
                    canon.reproduction_data_spec[idx].local_availability, 0
                ):
                    canon.reproduction_data_spec[idx] = r

    canon.canonical_asset_id = canon.asset_id
    canon.merged_from_ids = merged_ids
    canon.member_titles = member_titles
    canon.target_assets = targets
    distinct_docs = {ev.doc_id for ev in canon.evidence_quotes if ev.doc_id}
    canon.source_report_count = max(1, len(distinct_docs), len(merged_ids) + 1 if not distinct_docs else len(distinct_docs))
    if canon.inputs_required:
        canon.data_readiness_score = compute_data_readiness(canon.inputs_required)
        if canon.data_readiness_score >= 0.8 and canon.verification_status == "untested":
            canon.verification_status = "ready_for_test"
    canon.updated_at = now_iso()

    cluster_info = {
        "asset_category": canon.asset_category,
        "canonical_asset_id": canon.asset_id,
        "canonical_title": canon.title,
        "canonical_richness": _asset_richness_score(ranked[0]),
        "merged_from_ids": [s.asset_id for s in secondaries],
        "merged_titles": [s.title for s in secondaries],
        "source_report_count": canon.source_report_count,
        "total_evidence_quotes": len(canon.evidence_quotes),
        "total_empirical_metrics": len(canon.empirical_metrics),
        "total_empirical_figures": len(canon.empirical_figures),
    }
    return canon, cluster_info


def _deduplicate_category_bucket(
    bucket: list[ResearchAsset],
    *,
    tfidf_threshold: float,
    indicator_jaccard_threshold: float,
) -> tuple[list[ResearchAsset], list[dict[str, Any]], int]:
    """Run multi-signal deduplication strictly within a single `asset_category` bucket."""
    n = len(bucket)
    if n == 0:
        return [], [], 0
    if n == 1:
        a = bucket[0].model_copy(deep=True)
        distinct_docs = {ev.doc_id for ev in a.evidence_quotes if ev.doc_id}
        a.source_report_count = max(1, a.source_report_count, len(distinct_docs))
        return [a], [], 0

    norm_titles = [normalize_asset_title(a.title) for a in bucket]
    tenor_pairs = [normalize_tenor_pair(a.title) for a in bucket]
    text_blobs = [
        " ".join(
            [
                a.title,
                a.phenomenon_or_factor,
                a.core_hypothesis,
                a.formula_latex or a.formula_or_logic,
            ]
        )
        for a in bucket
    ]
    tfidf_mat = _build_tfidf_matrix(text_blobs, n=3)
    cos_sim = tfidf_mat @ tfidf_mat.T
    ind_sets = [_asset_indicator_and_formula_tokens(a) for a in bucket]

    doc_sets = [{ev.doc_id for ev in a.evidence_quotes if ev.doc_id} for a in bucket]
    title_char_sets = [set(_char_ngrams(t, 2)) if len(t) >= 2 else ({t} if t else set()) for t in norm_titles]

    uf = _UnionFind(n)
    match_signals: dict[tuple[int, int], dict[str, Any]] = {}

    for i in range(n):
        for j in range(i + 1, n):
            # Guard: NEVER collapse two explicitly different tenor pairs (e.g. 30Y-10Y vs 10Y-2Y)
            if tenor_pairs[i] and tenor_pairs[j] and tenor_pairs[i] != tenor_pairs[j]:
                continue
            # Guard: NEVER over-merge distinct sibling factors (e.g. Alpha#001 vs Alpha#021, PC1 vs PC2, SMA vs WMA)
            if _are_distinct_siblings(bucket[i].title, bucket[j].title):
                continue

            ti, tj = norm_titles[i], norm_titles[j]
            title_exact = bool(ti) and ti == tj
            title_contain = (
                bool(ti and tj)
                and min(len(ti), len(tj)) >= 4
                and (ti in tj or tj in ti)
                and (min(len(ti), len(tj)) / max(len(ti), len(tj)) >= 0.55)
            )
            title_jacc = _jaccard(title_char_sets[i], title_char_sets[j])
            same_single_doc = bool(doc_sets[i] and doc_sets[i] == doc_sets[j] and len(doc_sets[i]) == 1)
            cos_val = float(cos_sim[i, j])
            ind_jacc = _jaccard(ind_sets[i], ind_sets[j])

            should_merge = False
            reason = ""
            if title_exact:
                should_merge = True
                reason = f"exact_title(cos={cos_val:.2f},ind={ind_jacc:.2f})"
            elif title_contain and (cos_val >= 0.25 or ind_jacc >= 0.25):
                should_merge = True
                reason = f"title_contain(cos={cos_val:.2f},ind={ind_jacc:.2f})"
            elif same_single_doc:
                # Two distinct records deliberately extracted from the SAME report must only merge if titles are nearly identical
                if title_jacc >= 0.72 and cos_val >= 0.70 and ind_jacc >= 0.65:
                    should_merge = True
                    reason = f"same_doc_near_dup(tj={title_jacc:.2f},cos={cos_val:.2f},ind={ind_jacc:.2f})"
            elif cos_val >= max(tfidf_threshold, 0.72) and ind_jacc >= 0.45 and title_jacc >= 0.25:
                should_merge = True
                reason = f"tfidf_cosine({cos_val:.2f},ind={ind_jacc:.2f},tj={title_jacc:.2f})"
            elif ind_jacc >= max(indicator_jaccard_threshold, 0.65) and cos_val >= 0.50 and title_jacc >= 0.30:
                should_merge = True
                reason = f"indicator_formula_overlap(ind={ind_jacc:.2f},cos={cos_val:.2f},tj={title_jacc:.2f})"

            if should_merge:
                uf.union(i, j)
                match_signals[(i, j)] = {
                    "reason": reason,
                    "cosine": round(cos_val, 3),
                    "indicator_jaccard": round(ind_jacc, 3),
                }

    groups: dict[int, list[int]] = {}
    for idx in range(n):
        groups.setdefault(uf.find(idx), []).append(idx)

    merged_bucket: list[ResearchAsset] = []
    clusters_report: list[dict[str, Any]] = []
    total_merged = 0

    for idxs in groups.values():
        if len(idxs) == 1:
            a = bucket[idxs[0]].model_copy(deep=True)
            distinct_docs = {ev.doc_id for ev in a.evidence_quotes if ev.doc_id}
            a.source_report_count = max(1, a.source_report_count, len(distinct_docs))
            merged_bucket.append(a)
        else:
            members = [bucket[k] for k in idxs]
            canon, info = _merge_cluster_losslessly(members)
            pair_notes = [
                match_signals[(min(a, b), max(a, b))]
                for a in idxs
                for b in idxs
                if a < b and (a, b) in match_signals
            ]
            info["match_signals"] = pair_notes
            merged_bucket.append(canon)
            clusters_report.append(info)
            total_merged += len(idxs) - 1

    return merged_bucket, clusters_report, total_merged


def deduplicate_research_assets(
    assets: list[ResearchAsset],
    *,
    tfidf_threshold: float = 0.56,
    indicator_jaccard_threshold: float = 0.55,
) -> tuple[list[ResearchAsset], dict[str, Any]]:
    """Cross-report multi-signal deduplication strictly bucketed by `asset_category` (factor vs methodology)."""
    main_assets = [a for a in assets if a.audit_status == "main"]
    passthrough = [a for a in assets if a.audit_status != "main"]

    factor_bucket = [a for a in main_assets if a.asset_category == "factor"]
    method_bucket = [a for a in main_assets if a.asset_category == "methodology"]

    merged_factors, factor_clusters, factor_merged_cnt = _deduplicate_category_bucket(
        factor_bucket,
        tfidf_threshold=tfidf_threshold,
        indicator_jaccard_threshold=indicator_jaccard_threshold,
    )
    merged_methods, method_clusters, method_merged_cnt = _deduplicate_category_bucket(
        method_bucket,
        tfidf_threshold=tfidf_threshold,
        indicator_jaccard_threshold=indicator_jaccard_threshold,
    )

    merged_main = merged_factors + merged_methods
    clusters_report = factor_clusters + method_clusters
    total_merged = factor_merged_cnt + method_merged_cnt

    merged_main.sort(key=lambda x: (-x.source_report_count, -_asset_richness_score(x)))
    report = {
        "generated_at": now_iso(),
        "input_total": len(assets),
        "input_main": len(main_assets),
        "output_main": len(merged_main),
        "passthrough_audit": len(passthrough),
        "clusters_merged": len(clusters_report),
        "total_merged_assets": total_merged,
        "by_category": {
            "factors": {
                "input_main": len(factor_bucket),
                "output_main": len(merged_factors),
                "clusters_merged": len(factor_clusters),
                "total_merged_assets": factor_merged_cnt,
            },
            "methodologies": {
                "input_main": len(method_bucket),
                "output_main": len(merged_methods),
                "clusters_merged": len(method_clusters),
                "total_merged_assets": method_merged_cnt,
            },
        },
        "clusters": clusters_report,
    }
    return merged_main + passthrough, report
