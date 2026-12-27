"""Deterministic quality gates for extracted research assets.

The shard merger is an ingestion boundary.  This module keeps the small, cheap
checks used at that boundary independent from the report synthesizer so workers
cannot accidentally bypass the same gates.  Gates are deliberately conservative
and return diagnostics that can be persisted in the review queue.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable, Mapping
from typing import Any

# Commands that describe LaTeX layout or typography rather than a data variable.
_STRUCTURAL_COMMANDS = {
    "begin", "end", "frac", "dfrac", "tfrac", "cfrac", "sqrt", "left", "right",
    "middle", "text", "mathrm", "mathbf", "mathit", "mathsf", "mathtt", "mathcal",
    "mathbb", "mathfrak", "operatorname", "overset", "underset", "overline",
    "underline", "bar", "hat", "widehat", "tilde", "widetilde", "vec", "dot",
    "ddot", "acute", "grave", "breve", "check", "not", "color", "displaystyle",
    "textstyle", "scriptstyle", "scriptscriptstyle", "substack", "limits", "nolimits",
    "!", ",", ":", ";", "quad", "qquad", "enspace", "thinspace", ",", " ",
    "cdot", "times", "pm", "mp", "le", "leq", "ge", "geq", "neq", "approx",
    "sim", "simeq", "equiv", "propto", "in", "to", "rightarrow", "leftarrow",
    "mapsto", "sum", "prod", "int", "iint", "iiint", "oint", "lim", "max", "min",
    "argmax", "argmin", "log", "ln", "exp", "sin", "cos", "tan", "sinh", "cosh",
}
_GREEK_MACROS = {
    "alpha": "alpha", "beta": "beta", "gamma": "gamma", "delta": "delta",
    "epsilon": "epsilon", "varepsilon": "epsilon", "zeta": "zeta", "eta": "eta",
    "theta": "theta", "vartheta": "theta", "iota": "iota", "kappa": "kappa",
    "lambda": "lambda", "mu": "mu", "nu": "nu", "xi": "xi", "pi": "pi",
    "varpi": "pi", "rho": "rho", "varrho": "rho", "sigma": "sigma", "varsigma": "sigma",
    "tau": "tau", "upsilon": "upsilon", "phi": "phi", "varphi": "phi", "chi": "chi",
    "psi": "psi", "omega": "omega", "Gamma": "gamma", "Delta": "delta", "Theta": "theta",
    "Lambda": "lambda", "Xi": "xi", "Pi": "pi", "Sigma": "sigma", "Upsilon": "upsilon",
    "Phi": "phi", "Psi": "psi", "Omega": "omega",
}
_GREEK_UNICODE = {
    "α": "alpha", "β": "beta", "γ": "gamma", "δ": "delta", "ε": "epsilon", "ϵ": "epsilon",
    "ζ": "zeta", "η": "eta", "θ": "theta", "ϑ": "theta", "ι": "iota", "κ": "kappa",
    "λ": "lambda", "μ": "mu", "ν": "nu", "ξ": "xi", "π": "pi", "ρ": "rho", "σ": "sigma",
    "ς": "sigma", "τ": "tau", "υ": "upsilon", "φ": "phi", "ϕ": "phi", "χ": "chi",
    "ψ": "psi", "ω": "omega", "Γ": "gamma", "Δ": "delta", "Θ": "theta", "Λ": "lambda",
    "Ξ": "xi", "Π": "pi", "Σ": "sigma", "Υ": "upsilon", "Φ": "phi", "Ψ": "psi", "Ω": "omega",
}
# Index letters and generic placeholders carry no indicator identity.  In
# particular, x_t/x_{t-k}/n is a common generic formula scaffold.
_GENERIC_SYMBOLS = {"x", "t", "k", "n", "i", "j", "m", "q"}
_PLACEHOLDER_RE = re.compile(
    r"(?:^|[\s:：])(?:\.\.\.|…|tbd|n/?a|待补充|待完善|暂无|无|未给出|省略|placeholder)(?:$|[\s。；;:：])",
    re.IGNORECASE,
)
_CJK_RE = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff]")
_LATIN_WORD_RE = re.compile(r"[A-Za-z]{2,}")
_TEMPLATE_PREFIXES = (
    "来源文本将该变量作为",
    "来源文本将该指标作为",
    "从来源数据提取",
    "报告明确讨论了",
    "报告中明确讨论了",
    "本文将该变量定义为",
    "本文将该指标定义为",
    "该变量用于衡量",
    "该指标用于衡量",
    "完成缺失处理后",
    "在下一可交易时点使用",
    "根据来源文本可知",
    "根据报告内容可知",
    "本研究从来源数据",
    "this variable is extracted",
    "the report explicitly discusses",
    "the indicator is extracted",
)


def _normalise_token(value: Any) -> str:
    """Normalize a symbol while retaining CJK and alphanumeric identifiers."""
    text = str(value or "").strip()
    if not text:
        return ""
    for src, dst in _GREEK_UNICODE.items():
        text = text.replace(src, dst)
    text = re.sub(r"\\([A-Za-z]+)", lambda m: _GREEK_MACROS.get(m.group(1), m.group(1)), text)
    text = text.lower()
    return re.sub(r"[^0-9a-z\u3400-\u4dbf\u4e00-\u9fff]+", "", text)


def _symbol_aliases(value: Any) -> set[str]:
    """Return compact and base aliases for an explanation symbol/name."""
    raw = str(value or "").strip()
    if not raw:
        return set()
    compact = _normalise_token(raw)
    parts = re.findall(r"[A-Za-z]+[A-Za-z0-9]*|[0-9]+|[\u3400-\u4dbf\u4e00-\u9fff]+", raw)
    aliases = {_normalise_token(p) for p in parts if _normalise_token(p)}
    if compact:
        aliases.add(compact)
    # A subscripted explanation such as PE_CSI300 should match PE in the
    # formula.  Long Chinese prose is kept as one alias and does not generate
    # every character as a false positive.
    for p in list(aliases):
        if len(p) > 1 and p not in _GENERIC_SYMBOLS:
            aliases.update(x for x in re.split(r"(?:_|__)", p) if x)
    return {x for x in aliases if x not in _GENERIC_SYMBOLS and len(x) >= 1}


def _iter_explanations(indicator_explanations: Any) -> list[Any]:
    if indicator_explanations is None:
        return []
    if isinstance(indicator_explanations, str):
        try:
            value = json.loads(indicator_explanations)
        except (TypeError, ValueError, json.JSONDecodeError):
            return [indicator_explanations]
        return _iter_explanations(value)
    if isinstance(indicator_explanations, Mapping):
        return [indicator_explanations]
    if isinstance(indicator_explanations, Iterable) and not isinstance(indicator_explanations, (bytes, bytearray)):
        return list(indicator_explanations)
    return [indicator_explanations]


def _explanation_aliases(item: Any) -> set[str]:
    if isinstance(item, Mapping):
        values = (item.get("symbol"), item.get("name"), item.get("canonical_name"), item.get("indicator_code"))
    elif isinstance(item, str):
        values = (item.split(":", 1)[0].split("：", 1)[0].strip(), item)
    else:
        values = (getattr(item, "symbol", ""), getattr(item, "name", ""), getattr(item, "canonical_name", ""), getattr(item, "indicator_code", ""))
    aliases: set[str] = set()
    for value in values:
        aliases.update(_symbol_aliases(value))
    return aliases


def _latex_symbols(formula_latex: Any) -> set[str]:
    """Extract data-variable aliases from LaTeX, omitting layout commands/index letters."""
    text = str(formula_latex or "")
    if not text:
        return set()
    for src, dst in _GREEK_UNICODE.items():
        text = text.replace(src, dst)
    # Keep content inside \text{...}, while stripping braces and commands below.
    text = re.sub(r"\\text\s*\{([^{}]*)\}", r" \1 ", text)
    text = re.sub(r"\\(?:operatorname|mathrm|mathbf|mathit|mathsf|mathtt|mathcal|mathbb|mathfrak)\s*\{([^{}]*)\}", r" \1 ", text)
    found: set[str] = set()
    # Macro names represent Greek variables. Structural macros are skipped but
    # their arguments remain and are found by the ordinary token pass.
    for macro in re.findall(r"\\([A-Za-z]+)", text):
        if macro in _GREEK_MACROS:
            found.add(_GREEK_MACROS[macro])
        elif macro.lower() not in _STRUCTURAL_COMMANDS and len(macro) > 1:
            found.add(_normalise_token(macro))
    # CJK and latin/number runs.  Number-only subscripts are ignored, while
    # alphanumeric identifiers such as CSI300 and 10Y remain useful aliases.
    for tok in re.findall(r"[A-Za-z][A-Za-z0-9]*|[\u3400-\u4dbf\u4e00-\u9fff]+|[0-9]+[A-Za-z]+", text):
        norm = _normalise_token(tok)
        if norm:
            found.add(norm)
    # Add compact pieces from symbols joined by underscores/subscripts.
    aliases = set(found)
    for tok in list(found):
        if tok not in _GENERIC_SYMBOLS and len(tok) > 1:
            aliases.update(x for x in re.split(r"_", tok) if x)
    return {x for x in aliases if x and x not in _GENERIC_SYMBOLS and not x.isdigit()}


def _is_placeholder_formula(formula_latex: Any) -> bool:
    text = str(formula_latex or "").strip()
    if not text:
        return True
    if _PLACEHOLDER_RE.search(text):
        return True
    # A bare ellipsis or prose-only placeholder should never pass the gate.
    if text.lower() in {"...", "…", "tbd", "n/a", "待补充", "待完善", "暂无", "无", "未给出"}:
        return True
    return False


def _raw_math_tokens(text: Any) -> set[str]:
    """Extract case-preserving math tokens including single-letter variables & implicit products like rT."""
    s = str(text or "")
    if not s:
        return set()
    for src, dst in _GREEK_UNICODE.items():
        s = s.replace(src, f" {dst} ")
    s = re.sub(r"\\(?:text|operatorname|mathrm|mathbf|mathit|mathsf|mathtt|mathcal|mathbb|mathfrak)\s*\{([^{}]*)\}", r" \1 ", s)
    # Remove structural LaTeX commands (keep their arguments)
    def _strip_cmd(m: re.Match[str]) -> str:
        cmd = m.group(1)
        if cmd in _GREEK_MACROS:
            return f" {_GREEK_MACROS[cmd]} "
        if cmd.lower() in _STRUCTURAL_COMMANDS:
            return " "
        return f" {cmd} "
    s = re.sub(r"\\([A-Za-z]+)", _strip_cmd, s)
    tokens: set[str] = set()
    for tok in re.findall(r"[A-Za-z][A-Za-z0-9]*", s):
        tokens.add(tok)
        tokens.add(tok.lower())
        # Split short mixed-case implicit math products like rT, kT, nT into single letters
        if 2 <= len(tok) <= 3 and any(c.islower() for c in tok) and any(c.isupper() for c in tok):
            for ch in tok:
                if ch.isalpha():
                    tokens.add(ch)
        # Split letter+digits like K1 -> K
        m_ld = re.match(r"^([A-Za-z]+)[0-9]+$", tok)
        if m_ld:
            tokens.add(m_ld.group(1))
    return tokens


def compute_symbol_alignment(formula_latex: Any, indicator_explanations: Any) -> tuple[float, list[str], bool]:
    """Score formula/explanation symbol alignment.

    The score is the fraction of indicator explanations with at least one
    symbol/name alias present in the formula.  Base-symbol matching means
    ``PE_CSI300`` matches ``PE`` in a formula.  Structural LaTeX commands and
    generic index variables (the ``x_t/x_{t-k}/n`` scaffold) are ignored.
    """
    placeholder = _is_placeholder_formula(formula_latex)
    formula_symbols = _latex_symbols(formula_latex)
    formula_raw_tokens = _raw_math_tokens(formula_latex)
    explanation_items = _iter_explanations(indicator_explanations)
    # Generic templates use x_t/x_{t-k}/n.  If explanations require that
    # scaffold but x_t is absent from the formula, mark it as a placeholder.
    raw_generic: set[str] = set()
    for item in explanation_items:
        if isinstance(item, Mapping):
            vals = (item.get("symbol"), item.get("name"), item.get("canonical_name"), item.get("indicator_code"))
        elif isinstance(item, str):
            vals = (item.split(":", 1)[0].split("：", 1)[0].strip(),)
        else:
            vals = (getattr(item, "symbol", ""), getattr(item, "name", ""), getattr(item, "canonical_name", ""), getattr(item, "indicator_code", ""))
        raw_generic.update(re.sub(r"[^a-z0-9]", "", str(v or "").lower()) for v in vals)
    if "xt" in raw_generic and any(v in raw_generic for v in ("xtk", "xtminusk")):
        formula_has_xt = False
        for match in re.finditer(r"x\s*(?:_|\^)\s*(?:\{\s*t(?:\s*[-+][^}]*)?\s*\}|t(?:\s*[-+][A-Za-z0-9]+)?)", str(formula_latex or ""), re.I):
            if not re.search(r"[-+]", match.group(0)):
                formula_has_xt = True
                break
        if not formula_has_xt:
            placeholder = True
    if not explanation_items:
        return 0.0, [], placeholder

    unmatched: list[str] = []
    matched = 0
    for idx, item in enumerate(explanation_items):
        aliases = _explanation_aliases(item)
        if isinstance(item, Mapping):
            raw_sym = str(item.get("symbol") or "")
            label = str(item.get("symbol") or item.get("name") or item.get("canonical_name") or f"indicator_{idx + 1}")
        elif isinstance(item, str):
            raw_sym = item.split(":", 1)[0].split("：", 1)[0].strip()
            label = raw_sym or f"indicator_{idx + 1}"
        else:
            raw_sym = str(getattr(item, "symbol", "") or "")
            label = str(getattr(item, "symbol", "") or getattr(item, "name", "") or f"indicator_{idx + 1}")
        sym_raw_tokens = _raw_math_tokens(raw_sym)
        # Case-sensitive literal symbol match (e.g. strike K, maturity T, rate r, index t)
        # ONLY when the record is not using the fake x_t/x_{t-k}/n placeholder scaffold.
        literal_hit = bool(
            not placeholder
            and sym_raw_tokens
            and any(tok in formula_raw_tokens for tok in sym_raw_tokens if len(tok) >= 1 and (tok.isupper() or tok in formula_raw_tokens))
            and (
                bool({t for t in sym_raw_tokens if t.isupper()} & formula_raw_tokens)
                or bool({t for t in sym_raw_tokens if len(t) == 1 and t.isalpha()} & formula_raw_tokens)
            )
        )
        if not aliases and not literal_hit:
            unmatched.append(label)
            continue
        # Formula aliases may include a base symbol and the explanation may be
        # an underscored/tenored form.  Any common alias is sufficient.
        if (aliases & formula_symbols) or literal_hit:
            matched += 1
        else:
            # Compact prefix/base fallback for e.g. ``PE_CSI300`` vs ``PE``.
            hit = False
            for alias in aliases:
                if len(alias) < 2:
                    continue
                if any(alias.startswith(fs) or fs.startswith(alias) for fs in formula_symbols if len(fs) >= 2):
                    hit = True
                    break
            if hit:
                matched += 1
            else:
                unmatched.append(label)
    denominator = len(explanation_items)
    score = matched / denominator if denominator else 0.0
    return round(score, 4), unmatched, placeholder


def check_symbol_alignment_gate(asset_or_formula: Any, indicator_explanations: Any = None) -> tuple[bool, str, float]:
    """Fail closed for placeholders and poorly aligned multi-symbol formulas.

    The preferred call takes a ResearchAsset/dict.  A two-argument form remains
    supported for workers that already split formula and explanation fields.
    """
    if indicator_explanations is None and isinstance(asset_or_formula, Mapping):
        formula_latex = asset_or_formula.get("formula_latex", "")
        indicator_explanations = asset_or_formula.get("indicator_explanations", [])
    elif indicator_explanations is None and hasattr(asset_or_formula, "formula_latex"):
        formula_latex = getattr(asset_or_formula, "formula_latex", "")
        indicator_explanations = getattr(asset_or_formula, "indicator_explanations", [])
    else:
        formula_latex = asset_or_formula
    score, unmatched, placeholder = compute_symbol_alignment(formula_latex, indicator_explanations)
    count = len(_iter_explanations(indicator_explanations))
    explicit_count = 0
    for row in _iter_explanations(indicator_explanations):
        if isinstance(row, Mapping):
            explicit_count += bool(str(row.get("symbol") or row.get("indicator_code") or row.get("canonical_name") or "").strip())
        elif isinstance(row, str):
            explicit_count += bool(re.search(r"[A-Za-z][A-Za-z0-9_{}-]*\s*[:：]", row))
        else:
            explicit_count += bool(str(getattr(row, "symbol", "") or getattr(row, "indicator_code", "")).strip())
    if placeholder:
        return False, "formula_placeholder", score
    # Display-name-only Chinese explanations cannot be aligned reliably to an
    # English formula and are excluded from this hard gate.
    if count >= 2 and explicit_count >= 2 and score < 0.50:
        details = ",".join(x for x in unmatched if x) or "unmatched_symbols"
        return False, f"symbol_alignment_below_threshold:{details}", score
    return True, "", score


def detect_templated_overview_prefixes(assets_or_text: Any, prefix_len: int = 24, threshold: int = 10) -> set[str]:
    """Detect repeated exact prefixes across generated asset overviews.

    Batch calls count the first ``prefix_len`` characters of each overview and
    return values reaching ``threshold``.  String calls retain the single-text
    boilerplate detector used by the shard gate.
    """
    if isinstance(assets_or_text, str):
        value = assets_or_text.strip().lower()
        return {prefix for prefix in _TEMPLATE_PREFIXES if prefix.lower() in value}
    if isinstance(assets_or_text, Mapping) or hasattr(assets_or_text, "method_overview"):
        assets = [assets_or_text]
    else:
        try:
            assets = list(assets_or_text or [])
        except TypeError:
            assets = []
    counts: dict[str, int] = {}
    for asset in assets:
        if isinstance(asset, Mapping):
            text = asset.get("method_overview") or asset.get("hypothesis_summary") or asset.get("summary") or ""
        else:
            text = getattr(asset, "method_overview", "") or getattr(asset, "hypothesis_summary", "") or getattr(asset, "summary", "") or ""
        prefix = str(text).strip()[: max(1, int(prefix_len))]
        if prefix:
            counts[prefix] = counts.get(prefix, 0) + 1
    return {prefix for prefix, count in counts.items() if count >= max(1, int(threshold))}


def _is_english_only_prose(text: Any) -> bool:
    value = str(text or "").strip()
    if not value:
        return False
    ascii_letters = len(re.findall(r"[A-Za-z]", value))
    cjk = len(_CJK_RE.findall(value))
    return ascii_letters >= 40 and cjk < 8 and ascii_letters / max(1, ascii_letters + cjk) > 0.65


def check_chinese_prose_gate(asset_or_method: Any, hypothesis_summary: Any = "") -> tuple[bool, str]:
    """Require Chinese prose for substantive summaries and reject template leakage."""
    if hypothesis_summary == "" and isinstance(asset_or_method, Mapping):
        fields = (str(asset_or_method.get("method_overview") or "").strip(), str(asset_or_method.get("hypothesis_summary") or asset_or_method.get("summary") or asset_or_method.get("core_hypothesis") or "").strip())
    elif hypothesis_summary == "" and hasattr(asset_or_method, "method_overview"):
        fields = (str(getattr(asset_or_method, "method_overview", "") or "").strip(), str(getattr(asset_or_method, "hypothesis_summary", "") or getattr(asset_or_method, "summary", "") or getattr(asset_or_method, "core_hypothesis", "") or "").strip())
    else:
        fields = (str(asset_or_method or "").strip(), str(hypothesis_summary or "").strip())
    for name, value in zip(("method_overview", "hypothesis_summary"), fields):
        if _is_english_only_prose(value):
            return False, f"english_only_{name}"
        prefixes = detect_templated_overview_prefixes(value)
        if prefixes:
            return False, f"templated_overview_prefix:{','.join(sorted(prefixes))}"
    return True, ""


def has_empirical_metrics(asset_or_metrics: Any) -> bool:
    """Whether an asset contains at least one substantive empirical metric."""
    metrics = asset_or_metrics
    if isinstance(asset_or_metrics, Mapping) and "empirical_metrics" in asset_or_metrics:
        metrics = asset_or_metrics.get("empirical_metrics")
    elif hasattr(asset_or_metrics, "empirical_metrics"):
        metrics = getattr(asset_or_metrics, "empirical_metrics")
    if isinstance(metrics, str):
        try:
            metrics = json.loads(metrics)
        except (TypeError, ValueError, json.JSONDecodeError):
            metrics = [metrics]
    if not metrics:
        return False
    if isinstance(metrics, Mapping):
        metrics = [metrics]
    try:
        items = list(metrics)
    except TypeError:
        items = [metrics]
    for item in items:
        if isinstance(item, Mapping):
            name = item.get("metric_name") or item.get("name") or item.get("metric")
            value = item.get("value") or item.get("metric_value")
        else:
            name = getattr(item, "metric_name", "") or getattr(item, "name", "")
            value = getattr(item, "value", "") or getattr(item, "metric_value", "")
        # A metric row needs both a meaningful label and a non-placeholder value.
        if str(name or "").strip() and str(value or "").strip() and not _is_placeholder_formula(value):
            return True
    return False


def _asset_value(asset: Any, key: str, default: Any = None) -> Any:
    if isinstance(asset, Mapping):
        return asset.get(key, default)
    return getattr(asset, key, default)


def compute_quality_tier(asset: Any, katex_valid: bool = True) -> dict[str, Any]:
    """Return deterministic S/A/B quality stamp for a ResearchAsset-like object.

    S requires KaTeX, substantive empirical metrics, a verified-looking source
    quote, Chinese prose, non-generic title, aligned symbols, and a sufficiently
    long formula.  A relaxes empirical metrics and quote quality while requiring
    two construction steps and two indicators.  Everything else is B.
    """
    formula = str(_asset_value(asset, "formula_latex", "") or "")
    explanations = _asset_value(asset, "indicator_explanations", []) or []
    score, _, placeholder = compute_symbol_alignment(formula, explanations)
    # Legacy cards often carry Chinese display names without machine-readable
    # symbols.  Alignment is not applicable to those rows, so do not penalize
    # an otherwise complete card while still enforcing the gate for explicit
    # symbol/code explanations.
    explicit_rows = 0
    for row in _iter_explanations(explanations):
        if isinstance(row, Mapping):
            explicit_rows += bool(str(row.get("symbol") or row.get("indicator_code") or row.get("canonical_name") or "").strip())
        elif isinstance(row, str):
            explicit_rows += bool(re.search(r"[A-Za-z][A-Za-z0-9_{}-]*\s*[:：]", row))
        else:
            explicit_rows += bool(str(getattr(row, "symbol", "") or getattr(row, "indicator_code", "")).strip())
    if explanations and explicit_rows == 0:
        score = 1.0
    title = str(_asset_value(asset, "title", "") or "")
    generic = bool(re.fullmatch(r"(?:高频量价因子|高频订单簿/价量因子|量价因子|技术因子|动量反转因子|多因子组合|因子筛选)", title.strip(), re.I))
    method = str(_asset_value(asset, "method_overview", "") or "")
    summary = str(_asset_value(asset, "core_hypothesis", "") or "") or str(_asset_value(asset, "hypothesis_summary", "") or "") or str(_asset_value(asset, "summary", "") or "")
    chinese_ok, _ = check_chinese_prose_gate(method, summary)
    metrics_ok = has_empirical_metrics(asset)
    steps = _asset_value(asset, "construction_steps", []) or []
    valid_steps = [x for x in steps if len(str(x or "").strip()) >= 8]
    quotes = _asset_value(asset, "evidence_quotes", []) or []
    substantive_quote = False
    for quote in quotes:
        q = quote.get("quote") if isinstance(quote, Mapping) else getattr(quote, "quote", "")
        if len(str(q or "").strip()) >= 12 and not _is_placeholder_formula(q):
            substantive_quote = True
            break
    audit = str(_asset_value(asset, "audit_status", "") or "")
    status_ok = audit != "review_queue"
    base = bool(katex_valid) and not placeholder and not generic and score >= 0.60 and chinese_ok and len(formula.strip()) >= 12 and status_ok
    tier = "tier_b_basic"
    if base and len(valid_steps) >= 2 and len(explanations) >= 2:
        tier = "tier_a_verified"
    if base and score >= 0.70 and metrics_ok and substantive_quote:
        tier = "tier_s_empirical"
    return {
        "quality_tier": tier,
        "symbol_alignment_score": round(score, 4),
        "has_empirical_metrics": bool(metrics_ok),
    }


__all__ = [
    "compute_symbol_alignment", "check_symbol_alignment_gate", "detect_templated_overview_prefixes",
    "check_chinese_prose_gate", "has_empirical_metrics", "compute_quality_tier",
]
