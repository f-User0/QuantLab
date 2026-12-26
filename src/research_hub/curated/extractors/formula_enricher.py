"""Formula formalization & enrichment pipeline for ResearchAssets missing `formula_latex` (v6.1).

Grounded strictly in the source report excerpts (`curated/docs/documents.parquet` or
`documents.jsonl`), calls the local MLX LLM with the fixed `formula_formalize` prompt from
`configs/prompts/local_llm_prompts.yaml`, sanitizes & validates KaTeX-compatible LaTeX,
merges synchronized `indicator_explanations`, atomically persists JSONL/Parquet/cards, and
syncs into the unified SQLite `catalog.db` (including `prompt_runs` audit log).
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

import pandas as pd

from research_hub.common.config import HubConfig
from research_hub.common.utils import now_iso
from research_hub.curated.db_sync import sync_curated_to_unified_db
from research_hub.curated.exporters import render_asset_card_md
from research_hub.curated.extractors.asset_extractor import JsonLLMProtocol
from research_hub.curated.extractors.local_mlx import LocalMlxClient
from research_hub.curated.extractors.report_synthesizer import (
    _ELLIPSIS_LEAK_RE,
    _PSEUDO_FORMULA_PATTERNS,
    sanitize_katex_formula,
)
from research_hub.curated.features.pit_builder import refresh_duckdb_views
from research_hub.curated.prompts import get_prompt
from research_hub.curated.schemas import (
    CleanedDocument,
    IndicatorExplanation,
    ResearchAsset,
)

_MATH_SIGNAL_RE = re.compile(
    r"(?:\\[a-zA-Z]+|[=<>≤≥≈∝∑∏√∈]|[\^_]|[\+\-\*/÷×])"
)
_ANGLE_PLACEHOLDER_RE = re.compile(r"<[^<>]{2,40}>")
_BEGIN_ENV_RE = re.compile(r"\\begin\{([a-zA-Z*]+)\}")
_END_ENV_RE = re.compile(r"\\end\{([a-zA-Z*]+)\}")

_JSON_COLS = (
    "target_assets",
    "indicator_explanations",
    "construction_steps",
    "empirical_metrics",
    "empirical_figures",
    "reproduction_data_spec",
    "inputs_required",
    "missing_params",
    "evidence_quotes",
    "extractor_meta",
    "member_titles",
    "merged_from_ids",
    "tags",
    "backtest_refs",
)


def _atomic_write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.tmp.{os.getpid()}")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def _atomic_write_parquet(path: Path, df: pd.DataFrame) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.tmp.{os.getpid()}.parquet")
    df.to_parquet(tmp, index=False)
    os.replace(tmp, path)


def sanitize_formula_latex(raw: str) -> str:
    """Strip accidental markdown code fences and outer `$` / `$$` wrappers from LaTeX."""
    text = (raw or "").strip()
    if not text:
        return ""

    # Strip leading/trailing markdown code fences (```latex ... ``` or ``` ... ```)
    if text.startswith("```"):
        lines = text.splitlines()
        if len(lines) >= 2:
            lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines).strip()

    # Strip outer \[ ... \] or $$ ... $$ or single $ ... $ wrappers repeatedly
    for _ in range(3):
        prev = text
        if text.startswith("$$") and text.endswith("$$") and len(text) > 4:
            text = text[2:-2].strip()
        elif text.startswith(r"\[") and text.endswith(r"\]") and len(text) > 4:
            text = text[2:-2].strip()
        elif (
            text.startswith("$")
            and text.endswith("$")
            and not text.startswith("$$")
            and len(text) > 2
            and text.count("$") == 2
        ):
            text = text[1:-1].strip()
        if text == prev:
            break

    # Normalize excessive blank lines & fix KaTeX escape defects while preserving multi-line derivations
    return sanitize_katex_formula(text)


def _has_balanced_braces(latex: str) -> bool:
    depth = 0
    i = 0
    n = len(latex)
    while i < n:
        ch = latex[i]
        if ch == "\\" and i + 1 < n:
            # Skip escaped character (e.g. \{ or \})
            i += 2
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth < 0:
                return False
        i += 1
    return depth == 0


def _has_balanced_environments(latex: str) -> bool:
    begins = _BEGIN_ENV_RE.findall(latex)
    ends = _END_ENV_RE.findall(latex)
    return begins == ends or (len(begins) == len(ends) and sorted(begins) == sorted(ends))


def validate_formula_latex(latex: str) -> tuple[bool, str]:
    """Validate that a sanitized LaTeX formula is rigorous, non-placeholder, and KaTeX-safe."""
    s = (latex or "").strip()
    if len(s) < 3:
        return False, "empty_or_too_short"
    if _ELLIPSIS_LEAK_RE.search(s):
        return False, "ellipsis_placeholder_leak"
    if _ANGLE_PLACEHOLDER_RE.search(s):
        return False, "angle_bracket_placeholder_leak"
    for pat in _PSEUDO_FORMULA_PATTERNS:
        if pat.search(s):
            return False, "pseudo_formula_placeholder"
    if not _has_balanced_braces(s):
        return False, "unbalanced_braces"
    if not _has_balanced_environments(s):
        return False, "unbalanced_latex_env"
    if not _MATH_SIGNAL_RE.search(s):
        return False, "no_mathematical_notation"
    return True, ""


def _norm_symbol_key(ie: IndicatorExplanation) -> str:
    sym = re.sub(r"[\s\$\\{}]+", "", (ie.symbol or "").strip()).lower()
    if sym:
        return f"sym:{sym}"
    name = re.sub(r"\s+", "", (ie.name or "").strip()).lower()
    return f"name:{name}"


def merge_indicator_explanations(
    existing: list[IndicatorExplanation],
    incoming: list[IndicatorExplanation],
) -> list[IndicatorExplanation]:
    """Merge new symbol explanations with existing ones, deduplicating by symbol without losing detail."""
    merged: dict[str, IndicatorExplanation] = {}
    order: list[str] = []

    for item in existing:
        if not (item.name or "").strip() and not (item.symbol or "").strip():
            continue
        k = _norm_symbol_key(item)
        if k not in merged:
            order.append(k)
        merged[k] = item

    for item in incoming:
        if not (item.name or "").strip() and not (item.symbol or "").strip():
            continue
        k = _norm_symbol_key(item)
        if k not in merged:
            order.append(k)
            merged[k] = item
        else:
            prev = merged[k]
            # Prefer incoming if it provides richer description or missing unit/symbol
            prev_score = len(prev.formula_or_desc or "") + len(prev.unit_or_freq or "") + (4 if prev.symbol else 0)
            new_score = len(item.formula_or_desc or "") + len(item.unit_or_freq or "") + (4 if item.symbol else 0)
            if new_score >= prev_score:
                merged[k] = IndicatorExplanation(
                    symbol=item.symbol or prev.symbol,
                    name=item.name or prev.name,
                    formula_or_desc=item.formula_or_desc or prev.formula_or_desc,
                    unit_or_freq=item.unit_or_freq or prev.unit_or_freq,
                )

    return [merged[k] for k in order]


def _load_documents_index(curated_dir: Path) -> dict[str, CleanedDocument]:
    """Load curated documents indexed by both `doc_id` and `raw_id` (Parquet or JSONL)."""
    index: dict[str, CleanedDocument] = {}

    pq_path = curated_dir / "docs" / "documents.parquet"
    if pq_path.is_file():
        df = pd.read_parquet(pq_path)
        for row in df.to_dict(orient="records"):
            for k in ("page_map", "tables", "figures", "cleaning_audit", "tags"):
                if isinstance(row.get(k), str):
                    try:
                        row[k] = json.loads(row[k])
                    except ValueError:
                        pass
            try:
                doc = CleanedDocument(**row)
            except Exception:  # noqa: BLE001
                continue
            if doc.doc_id:
                index[doc.doc_id] = doc
            if doc.raw_id:
                index[doc.raw_id] = doc

    for jsonl_candidate in (
        curated_dir / "docs" / "documents.jsonl",
        curated_dir / "documents" / "documents.jsonl",
    ):
        if not jsonl_candidate.is_file():
            continue
        for line in jsonl_candidate.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                doc = CleanedDocument(**json.loads(line))
            except Exception:  # noqa: BLE001
                continue
            if doc.doc_id and doc.doc_id not in index:
                index[doc.doc_id] = doc
            if doc.raw_id and doc.raw_id not in index:
                index[doc.raw_id] = doc

    return index


def extract_source_excerpt_for_asset(
    asset: ResearchAsset,
    docs_index: dict[str, CleanedDocument],
    *,
    max_chars: int = 4500,
) -> str:
    """Extract grounded source text (`pdf_page ± 1` or pseudo-page chunks, up to ~4,500 chars)."""
    doc: CleanedDocument | None = None
    target_pages: list[int] = []

    for ev in asset.evidence_quotes:
        if doc is None:
            if ev.doc_id and ev.doc_id in docs_index:
                doc = docs_index[ev.doc_id]
            elif ev.raw_id and ev.raw_id in docs_index:
                doc = docs_index[ev.raw_id]
        if ev.pdf_page and ev.pdf_page > 0:
            target_pages.append(int(ev.pdf_page))

    blocks: list[str] = []
    used = 0

    if doc is not None:
        body = doc.body_markdown or ""
        if doc.page_map and target_pages:
            wanted_pages: set[int] = set()
            for pg in target_pages:
                for delta in (-1, 0, 1):
                    if pg + delta >= 1:
                        wanted_pages.add(pg + delta)
            for pm in doc.page_map:
                if pm.pdf_page not in wanted_pages:
                    continue
                seg = body[pm.char_start : pm.char_end].strip()
                if not seg:
                    continue
                chunk = f"=== [PDF第{pm.pdf_page}页] ===\n{seg}\n"
                if used + len(chunk) > max_chars:
                    remain = max(0, max_chars - used)
                    if remain > 200:
                        blocks.append(chunk[:remain])
                    used = max_chars
                    break
                blocks.append(chunk)
                used += len(chunk)

        if not blocks and body:
            # Locate around the first matching evidence quote if present, else take head
            anchor_pos = -1
            for ev in asset.evidence_quotes:
                q = (ev.quote or "").strip()
                if len(q) >= 10:
                    pos = body.find(q[:24])
                    if pos >= 0:
                        anchor_pos = pos
                        break
            if anchor_pos >= 0:
                start = max(0, anchor_pos - 1200)
                end = min(len(body), start + max_chars)
                blocks.append(body[start:end].strip())
            else:
                blocks.append(body[:max_chars].strip())

    if not blocks and asset.evidence_quotes:
        quote_lines = [
            f"[PDF第{ev.pdf_page or 1}页] {ev.quote}" + (f"\n{ev.context_text}" if ev.context_text else "")
            for ev in asset.evidence_quotes
            if (ev.quote or "").strip()
        ]
        blocks.append("\n".join(quote_lines)[:max_chars])

    return "\n".join(blocks).strip()[:max_chars]


def _build_formula_user_prompt(asset: ResearchAsset, source_excerpt: str) -> str:
    cat_desc = "方法论 (methodology)" if asset.asset_category == "methodology" else "具体因子 (factor)"
    subtype = asset.methodology_subtype if asset.asset_category == "methodology" else asset.factor_subtype
    existing_inds = [ie.model_dump() for ie in asset.indicator_explanations]
    payload = {
        "title": asset.title,
        "subtitle": asset.subtitle,
        "asset_category": asset.asset_category,
        "subtype": subtype,
        "domain": asset.domain,
        "horizon_and_freq": asset.horizon_and_freq,
        "phenomenon_or_factor": asset.phenomenon_or_factor,
        "core_hypothesis": asset.core_hypothesis,
        "method_overview": asset.method_overview,
        "formula_or_logic": asset.formula_or_logic,
        "construction_steps": asset.construction_steps,
        "existing_indicator_explanations": existing_inds,
    }
    return (
        f"【目标类别】{cat_desc}\n"
        f"【资产结构化信息】\n{json.dumps(payload, ensure_ascii=False, indent=2)}\n\n"
        f"【对应源研报原文片段】\n{source_excerpt or '（仅依据上述已核验文字逻辑与构造步骤）'}\n\n"
        "请严格依据以上原文与文字说明，将其精确形式化为可被 KaTeX 渲染的纯 LaTeX 数学公式 formula_latex，"
        "并补全与公式符号一一对应的 indicator_explanations，只输出合法 JSON 对象。"
    )


def _persist_assets_atomically(
    cfg: HubConfig,
    main_assets: list[ResearchAsset],
    audit_assets: list[ResearchAsset],
    updated_ids: set[str],
) -> None:
    assets_dir = cfg.curated_dir / "assets"
    cards_dir = assets_dir / "cards"
    assets_dir.mkdir(parents=True, exist_ok=True)
    cards_dir.mkdir(parents=True, exist_ok=True)

    main_jsonl = assets_dir / "research_assets.jsonl"
    pq_path = assets_dir / "research_assets.parquet"

    jsonl_text = "".join(json.dumps(a.model_dump(), ensure_ascii=False) + "\n" for a in main_assets)
    _atomic_write_text(main_jsonl, jsonl_text)

    all_assets = [*main_assets, *audit_assets]
    rows: list[dict[str, Any]] = []
    for a in all_assets:
        d = a.model_dump()
        for k in _JSON_COLS:
            d[k] = json.dumps(d[k], ensure_ascii=False)
        rows.append(d)
    if rows:
        _atomic_write_parquet(pq_path, pd.DataFrame(rows))
    else:
        _atomic_write_parquet(pq_path, pd.DataFrame(columns=list(ResearchAsset.model_fields.keys())))

    for a in main_assets:
        if a.asset_id in updated_ids:
            _atomic_write_text(cards_dir / f"{a.asset_id}.md", render_asset_card_md(a))


def enrich_missing_formulas(
    cfg: HubConfig,
    *,
    only_missing: bool = True,
    category: str = "all",
    asset_ids: list[str] | None = None,
    model: str | None = None,
    limit: int = 0,
    llm_client: JsonLLMProtocol | None = None,
) -> dict[str, Any]:
    """Enrich `main` ResearchAssets missing `formula_latex` using local MLX + `formula_formalize` prompt."""
    started_at = now_iso()
    assets_dir = cfg.curated_dir / "assets"
    main_jsonl = assets_dir / "research_assets.jsonl"
    audit_jsonl = assets_dir / "audit_queue.jsonl"

    if not main_jsonl.is_file():
        return {
            "total_main": 0,
            "candidates": 0,
            "enriched": 0,
            "skipped_invalid": 0,
            "errors": 0,
            "updated_asset_ids": [],
        }

    main_assets: list[ResearchAsset] = [
        ResearchAsset(**json.loads(line))
        for line in main_jsonl.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    audit_assets: list[ResearchAsset] = (
        [
            ResearchAsset(**json.loads(line))
            for line in audit_jsonl.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        if audit_jsonl.is_file()
        else []
    )

    wanted_ids = {x.strip() for x in (asset_ids or []) if x.strip()}
    cat_filter = (category or "all").strip().lower()

    targets: list[ResearchAsset] = []
    for a in main_assets:
        if wanted_ids and a.asset_id not in wanted_ids:
            continue
        if cat_filter in ("factor", "methodology") and a.asset_category != cat_filter:
            continue
        if only_missing and (a.formula_latex or "").strip():
            continue
        targets.append(a)

    if limit and limit > 0:
        targets = targets[:limit]

    prompt_entry = get_prompt("formula_formalize", cfg.configs_dir / "prompts" / "local_llm_prompts.yaml")
    docs_index = _load_documents_index(cfg.curated_dir)

    owns_client = False
    client = llm_client
    if client is None:
        client = LocalMlxClient(
            model=model or prompt_entry.default_model,
            prompt_version=f"formula-formalize-{prompt_entry.version}",
            cache_path=cfg.curated_dir / "_state" / "llm_cache.sqlite",
        )
        owns_client = True

    updated_ids: set[str] = set()
    invalid_details: list[dict[str, str]] = []
    error_details: list[dict[str, str]] = []

    try:
        for asset in targets:
            excerpt = extract_source_excerpt_for_asset(asset, docs_index, max_chars=4500)
            user_prompt = _build_formula_user_prompt(asset, excerpt)
            try:
                resp, _ = client.call_json(
                    "v6_formula_formalize",
                    prompt_entry.system_prompt,
                    user_prompt,
                    max_tokens=prompt_entry.max_tokens,
                )
            except Exception as exc:  # noqa: BLE001
                error_details.append({"asset_id": asset.asset_id, "error": str(exc)})
                continue

            if not isinstance(resp, dict):
                invalid_details.append({"asset_id": asset.asset_id, "reason": "non_dict_response"})
                continue

            cleaned_latex = sanitize_formula_latex(str(resp.get("formula_latex") or ""))
            ok, reason = validate_formula_latex(cleaned_latex)
            if not ok:
                invalid_details.append({"asset_id": asset.asset_id, "reason": reason})
                continue

            incoming_inds: list[IndicatorExplanation] = []
            for item in resp.get("indicator_explanations") or []:
                if not isinstance(item, dict):
                    continue
                name = str(item.get("name") or "").strip()
                symbol = str(item.get("symbol") or "").strip()
                if not name and not symbol:
                    continue
                incoming_inds.append(
                    IndicatorExplanation(
                        symbol=symbol,
                        name=name or symbol,
                        formula_or_desc=str(item.get("formula_or_desc") or "").strip(),
                        unit_or_freq=str(item.get("unit_or_freq") or "").strip(),
                    )
                )

            asset.formula_latex = cleaned_latex[:1200]
            if not (asset.formula_or_logic or "").strip():
                asset.formula_or_logic = cleaned_latex[:500]
            if incoming_inds:
                asset.indicator_explanations = merge_indicator_explanations(
                    asset.indicator_explanations,
                    incoming_inds,
                )
            asset.updated_at = now_iso()
            updated_ids.add(asset.asset_id)

        db_sync_res: dict[str, Any] = {}
        if updated_ids:
            _persist_assets_atomically(cfg, main_assets, audit_assets, updated_ids)
            refresh_duckdb_views(cfg.curated_dir)
            factors_enriched = sum(
                1 for a in main_assets if a.asset_id in updated_ids and a.asset_category == "factor"
            )
            methods_enriched = sum(
                1 for a in main_assets if a.asset_id in updated_ids and a.asset_category == "methodology"
            )
            db_sync_res = sync_curated_to_unified_db(
                cfg,
                prompt_run_meta={
                    "prompt_key": "formula_formalize",
                    "prompt_version": prompt_entry.version,
                    "model_name": getattr(client, "model", model or prompt_entry.default_model),
                    "docs_processed": len(targets),
                    "factors_created": factors_enriched,
                    "methodologies_created": methods_enriched,
                    "rejected_count": len(invalid_details),
                    "dedup_merged_count": 0,
                    "started_at": started_at,
                    "finished_at": now_iso(),
                    "summary": {
                        "enriched_count": len(updated_ids),
                        "skipped_invalid": len(invalid_details),
                        "errors": len(error_details),
                        "category_filter": cat_filter,
                        "only_missing": only_missing,
                    },
                },
            )

        out: dict[str, Any] = {
            "prompt_key": "formula_formalize",
            "prompt_version": prompt_entry.version,
            "model": getattr(client, "model", model or prompt_entry.default_model),
            "total_main": len(main_assets),
            "candidates": len(targets),
            "enriched": len(updated_ids),
            "skipped_invalid": len(invalid_details),
            "errors": len(error_details),
            "updated_asset_ids": sorted(updated_ids),
            "invalid_details": invalid_details,
            "error_details": error_details,
            "db_sync": db_sync_res,
        }
        if hasattr(client, "perf"):
            out["local_perf"] = client.perf.as_dict()
        return out
    finally:
        if owns_client and hasattr(client, "close"):
            client.close()
