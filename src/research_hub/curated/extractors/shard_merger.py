"""Lock-free shard validation and merge helpers for curated ResearchAssets.

Workers write isolated JSONL files.  This module is deliberately deterministic so a
shard can be retried safely and a merge can be run repeatedly without changing the
curated result.
"""

from __future__ import annotations

import json
import hashlib
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pandas as pd

from research_hub.common.utils import now_iso
from research_hub.curated.db_sync import sync_curated_to_unified_db
from research_hub.curated.exporters import render_asset_card_md
from research_hub.curated.extractors.deduplicator import deduplicate_research_assets
from research_hub.curated.extractors.formula_enricher import validate_formula_latex
from research_hub.curated.extractors.report_synthesizer import (
    clean_structured_asset_hygiene,
    enforce_category_and_cleanliness,
    normalize_data_frequency,
    sanitize_katex_formula,
    wrap_inline_latex_in_desc,
)
from research_hub.curated.features.pit_builder import refresh_duckdb_views
from research_hub.curated.quality_gates import (
    check_chinese_prose_gate,
    check_symbol_alignment_gate,
    compute_quality_tier,
    detect_templated_overview_prefixes,
)
from research_hub.curated.schemas import EvidenceQuote, ResearchAsset


_JSON_COLS = (
    "target_assets", "indicator_explanations", "construction_steps", "empirical_metrics",
    "empirical_figures", "reproduction_data_spec", "inputs_required", "missing_params",
    "evidence_quotes", "extractor_meta", "member_titles", "merged_from_ids", "tags", "backtest_refs",
)
_HF_RE = re.compile(
    r"(?:高频|日内|分钟|逐笔|订单簿|盘口|微观结构|量价|技术分析|技术指标|动量|反转|因子|alpha|alpha|order\s*book|microstructure|intraday|high[- ]?freq|technical)",
    re.I,
)
_HF_STRONG_RE = re.compile(
    r"(?:高频|逐笔|订单簿|盘口|微观结构|分钟级|日内|order\s*book|microstructure|intraday|high[- ]?freq)",
    re.I,
)
_NOISE_RE = re.compile(
    r"(?:行业|产业链|公司深度|个股深度|公司研究|消费|医药|地产|银行业|有色|煤炭|机械|汽车|食品饮料|旅游|传媒|军工|电子行业|化工行业)",
    re.I,
)
_BOILERPLATE_COPY_PHRASES = (
    "来源文本将该变量作为独立信号或构造要素",
    "从来源数据提取",
    "报告明确讨论了",
    "完成缺失处理后于下一可交易时点使用",
)
_GENERIC_FACTOR_TITLES = {
    "高频订单簿/价量因子",
    "风格轮动择时因子",
    "量价综合因子",
    "资金流/融资流向因子",
    "波动率因子",
    "价格变化",
    "高频因子",
    "量价因子",
}
_CHINESE_RE = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff]")


def _sanitize_prose_latex(text: str) -> str:
    """Wrap unwrapped inline LaTeX commands so prose has no bare backslash commands."""
    value = str(text or "").strip()
    if not value or "\\" not in value:
        return value
    # JSON producers occasionally leave two literal slashes before a command.
    value = re.sub(r"\\\\(?=[A-Za-z])", r"\\", value)
    # Preserve already-delimited math while fixing commands in surrounding prose.
    parts = re.split(r"(\$[^$]*\$)", value)
    for index in range(0, len(parts), 2):
        parts[index] = wrap_inline_latex_in_desc(parts[index])
    return "".join(parts)


def _append_reason(reasons: list[str], reason: str) -> None:
    if reason not in reasons:
        reasons.append(reason)


def _mark_review(asset: ResearchAsset, reason: str) -> None:
    prior = [x for x in (asset.reject_reason or "").split(";") if x]
    if reason not in prior:
        prior.append(reason)
    asset.audit_status = "review_queue"
    asset.reject_reason = ";".join(prior)
    asset.verification_status = "untested"
    asset.updated_at = now_iso()


def _evidence_from_raw(raw: dict[str, Any], asset: ResearchAsset) -> tuple[ResearchAsset, str | None]:
    """Fill a missing evidence row from explicit shard-level lineage fields."""
    ev = list(asset.evidence_quotes or [])
    raw_id = str(raw.get("raw_id") or raw.get("source_raw_id") or "").strip()
    doc_id = str(raw.get("doc_id") or raw.get("source_doc_id") or "").strip()
    if not ev and raw_id and doc_id:
        ev.append(EvidenceQuote(
            doc_id=doc_id,
            raw_id=raw_id,
            source_id=str(raw.get("source_id") or ""),
            title=str(raw.get("title") or asset.title),
            quote=str(raw.get("quote") or raw.get("evidence") or asset.summary or asset.title),
        ))
        asset.evidence_quotes = ev
    elif ev and (raw_id or doc_id):
        repaired: list[EvidenceQuote] = []
        for item in ev:
            if (not item.raw_id and raw_id) or (not item.doc_id and doc_id):
                item = item.model_copy(update={"raw_id": item.raw_id or raw_id, "doc_id": item.doc_id or doc_id})
            repaired.append(item)
        asset.evidence_quotes = repaired
        ev = repaired
    if not ev:
        return asset, "missing_evidence_provenance"
    if any(not str(x.doc_id or "").strip() or not str(x.raw_id or "").strip() for x in ev):
        return asset, "missing_evidence_provenance"
    return asset, None


def _quality_export_dict(asset: ResearchAsset) -> dict[str, Any]:
    """Return a schema row plus deterministic quality stamps and diagnostics.

    Quality fields intentionally live in the export layer.  Older ResearchAsset
    rows remain loadable while JSONL/Parquet consumers and the review queue get a
    stable, inspectable gate result.
    """
    d = asset.model_dump()
    katex_valid = "katex_validation_failed" not in set(x for x in (asset.reject_reason or "").split(";") if x)
    d.update(compute_quality_tier(asset, katex_valid=katex_valid))
    d["quality_gate_reasons"] = [x for x in (asset.reject_reason or "").split(";") if x]
    return d


def validate_and_normalize_shard_asset(
    raw_dict: dict[str, Any], *, katex_check: bool = True
) -> tuple[ResearchAsset | None, str]:
    """Construct, normalize and quality-gate one shard record.

    A structurally valid but low-quality record is returned with ``audit_status`` set
    to ``review_queue``.  Only records that cannot be parsed as a ResearchAsset return
    ``None``.  This preserves lineage for manual review and never manufactures a formula.
    """
    if not isinstance(raw_dict, dict):
        return None, "record_not_an_object"
    payload = dict(raw_dict)
    if payload.get("formula_latex") is None:
        payload["formula_latex"] = ""
    if payload.get("evidence_quotes") is None:
        payload["evidence_quotes"] = []
    if not payload.get("horizon_and_freq") and payload.get("frequency"):
        payload["horizon_and_freq"] = payload.get("frequency")
    valid_freqs = {"tick", "1m", "5m", "15m", "1h", "daily", "weekly", "monthly", "quarterly", "event", "unknown"}
    invalid_frequency = bool(payload.get("horizon_and_freq") and str(payload.get("horizon_and_freq")).lower() not in valid_freqs)
    if invalid_frequency:
        payload["horizon_and_freq"] = "unknown"
    try:
        asset = ResearchAsset(**payload)
    except Exception as exc:
        return None, f"invalid_research_asset:{type(exc).__name__}"

    reasons: list[str] = []
    if invalid_frequency:
        reasons.append("invalid_frequency")
    if not str(asset.asset_id or "").strip():
        # A deterministic lineage-based ID keeps the review record addressable without
        # inventing any scientific content.
        seed = json.dumps(raw_dict, ensure_ascii=False, sort_keys=True, default=str)
        asset.asset_id = "shard_" + hashlib.sha256(seed.encode("utf-8")).hexdigest()[:20]
        reasons.append("missing_asset_id")
    asset, ev_reason = _evidence_from_raw(raw_dict, asset)
    if ev_reason:
        reasons.append(ev_reason)

    asset, flags = enforce_category_and_cleanliness(asset)
    clean_structured_asset_hygiene(asset)
    asset.horizon_and_freq = normalize_data_frequency(asset)  # type: ignore[assignment]

    # Keep prose fields readable when extractors emit raw LaTeX commands. The
    # indicator descriptions are also cleaned by clean_structured_asset_hygiene,
    # while these fields need the same treatment explicitly.
    asset.method_overview = _sanitize_prose_latex(asset.method_overview)
    asset.construction_steps = [
        _sanitize_prose_latex(step) for step in (asset.construction_steps or [])
    ]
    for explanation in asset.indicator_explanations or []:
        explanation.formula_or_desc = _sanitize_prose_latex(explanation.formula_or_desc)
    if asset.expected_direction == "unknown":
        asset.expected_direction = "regime_dependent"

    formula = sanitize_katex_formula(asset.formula_latex or "")
    asset.formula_latex = formula
    if len(formula.strip()) < 12:
        _append_reason(reasons, "formula_empty_or_terse")
    else:
        ok, formula_reason = validate_formula_latex(formula)
        if not ok:
            reasons.append(f"invalid_formula:{formula_reason}")
        elif katex_check:
            checked, failed = _katex_validate_batch([formula], Path(__file__).resolve().parents[4])
            if checked and failed:
                reasons.append("katex_validation_failed")
    for flag in flags:
        if flag in ("umbrella_generic_factor", "prompt_template_leak"):
            _append_reason(reasons, flag)

    prose_blob = " ".join(
        [asset.hypothesis_rationale or "", *(asset.construction_steps or [])]
    )
    if any(phrase in prose_blob for phrase in _BOILERPLATE_COPY_PHRASES):
        _append_reason(reasons, "boilerplate_copy")
    if (
        len(asset.construction_steps or []) < 2
        or len(asset.indicator_explanations or []) < 2
        or len((asset.method_overview or "").strip()) < 30
    ):
        _append_reason(reasons, "insufficient_steps_or_symbols")

    title = (asset.title or "").strip()
    invalid_title = (
        "｜" in title
        or "|" in title
        or bool(re.search(r"\sframework$", title, flags=re.IGNORECASE))
        or not _CHINESE_RE.search(title)
        or (asset.asset_category == "factor" and title in _GENERIC_FACTOR_TITLES)
    )
    if invalid_title:
        _append_reason(reasons, "generic_or_invalid_title")

    # Independent ingestion-boundary gates.  These checks are deliberately
    # fail-closed so a worker cannot bypass the report synthesizer's stricter
    # quality policy by writing JSONL directly.
    symbol_ok, symbol_reason, symbol_score = check_symbol_alignment_gate(
        asset.formula_latex, asset.indicator_explanations
    )
    if not symbol_ok:
        _append_reason(reasons, symbol_reason)
    chinese_ok, chinese_reason = check_chinese_prose_gate(
        asset.method_overview, asset.summary or asset.core_hypothesis
    )
    if not chinese_ok:
        _append_reason(reasons, chinese_reason)
    template_prefixes = detect_templated_overview_prefixes(
        f"{asset.method_overview}\n{asset.summary}\n{asset.core_hypothesis}"
    )
    if template_prefixes:
        _append_reason(reasons, "templated_overview_prefix")

    # Compute a tier before deciding where the row belongs.  The candidate is
    # considered main for this calculation only when no gate has failed yet.
    if not reasons:
        asset.audit_status = "main"
    tier_stamp = compute_quality_tier(asset, katex_valid=True)
    if tier_stamp["quality_tier"] == "tier_b_basic":
        _append_reason(reasons, "quality_tier_b")

    if reasons:
        prior = [x for x in (asset.reject_reason or "").split(";") if x]
        for reason in reasons:
            if reason not in prior:
                prior.append(reason)
        asset.audit_status = "review_queue"
        asset.reject_reason = ";".join(prior)
        asset.verification_status = "untested"
        asset.updated_at = now_iso()
        return asset, ";".join(reasons)
    asset.audit_status = "main"
    asset.reject_reason = ""
    asset.updated_at = asset.updated_at or now_iso()
    return asset, ""


def _katex_validate_batch(formulas: list[str], project_root: Path) -> tuple[int, int]:
    """Validate formulas with the vendored KaTeX runtime when Node is available."""
    if not formulas:
        return 0, 0
    katex = project_root / "frontend" / "vendor" / "katex" / "katex.min.js"
    if not katex.is_file():
        # Fail closed. A formula that cannot be checked must never enter main.
        return len(formulas), len(formulas)
    # Match frontend/src/math.js sanitizeDisplayTex for multiline formulas.
    prepared: list[str] = []
    for formula in formulas:
        tex = str(formula or "").strip()
        lines = [line.strip() for line in tex.splitlines() if line.strip()]
        if len(lines) > 1 and r"\begin{" not in tex:
            tex = r"\begin{aligned} " + r" \\ ".join(lines) + r" \end{aligned}"
        prepared.append(tex)
    script = (
        "const fs=require('fs'); const katex=require(process.argv[1]); "
        "const xs=JSON.parse(fs.readFileSync(0,'utf8')); let bad=0; "
        "for(const x of xs){try{katex.renderToString(x,{throwOnError:true,displayMode:true});}catch(e){bad++;}} "
        "process.stdout.write(JSON.stringify({checked:xs.length,bad}));"
    )
    try:
        proc = subprocess.run(
            ["node", "-e", script, str(katex)], input=json.dumps(prepared).encode(),
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False, timeout=30,
        )
        if proc.returncode == 0:
            out = json.loads(proc.stdout.decode() or "{}")
            return int(out.get("checked", 0)), int(out.get("bad", 0))
    except (OSError, subprocess.SubprocessError, json.JSONDecodeError, ValueError):
        pass
    # Node/runtime failures are treated as validation failures so the main catalog
    # remains a zero-KaTeX-error surface.
    return len(formulas), len(formulas)


def _atomic_text(path: Path, lines: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write("".join(lines))
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_name, path)
    finally:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)


def _persist_assets(curated_dir: Path, assets: list[ResearchAsset]) -> None:
    assets_dir = curated_dir / "assets"
    cards_dir = assets_dir / "cards"
    assets_dir.mkdir(parents=True, exist_ok=True)
    cards_dir.mkdir(parents=True, exist_ok=True)
    main = [a for a in assets if a.audit_status == "main"]
    review = [a for a in assets if a.audit_status != "main"]
    _atomic_text(assets_dir / "research_assets.jsonl", [json.dumps(_quality_export_dict(a), ensure_ascii=False) + "\n" for a in main])
    _atomic_text(assets_dir / "audit_queue.jsonl", [json.dumps(_quality_export_dict(a), ensure_ascii=False) + "\n" for a in review])
    rows = []
    for a in assets:
        d = _quality_export_dict(a)
        for k in _JSON_COLS:
            d[k] = json.dumps(d[k], ensure_ascii=False)
        rows.append(d)
    frame = pd.DataFrame(rows) if rows else pd.DataFrame(columns=list(ResearchAsset.model_fields.keys()))
    pq = assets_dir / "research_assets.parquet"
    tmp = pq.with_name(f".{pq.name}.{os.getpid()}.tmp")
    frame.to_parquet(tmp, index=False)
    os.replace(tmp, pq)
    for card in cards_dir.glob("*.md"):
        card.unlink(missing_ok=True)
    for a in main:
        (cards_dir / f"{a.asset_id}.md").write_text(render_asset_card_md(a), encoding="utf-8")


def _load_jsonl(path: Path) -> list[ResearchAsset]:
    out: list[ResearchAsset] = []
    if not path.is_file():
        return out
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            out.append(ResearchAsset(**json.loads(line)))
        except Exception:
            continue
    return out


def merge_asset_shards(
    curated_dir: Path | str,
    catalog_db_path: Path | str,
    shards_dir: Path | str | None = None,
    *,
    archive_merged: bool = True,
    run_katex_check: bool = True,
) -> dict[str, Any]:
    """Merge all unarchived shard JSONL files into the curated stores atomically."""
    curated = Path(curated_dir)
    shard_root = Path(shards_dir) if shards_dir is not None else curated.parent / "curated" / "assets" / "shards"
    shard_root.mkdir(parents=True, exist_ok=True)
    files = sorted(p for p in shard_root.glob("*.jsonl") if p.is_file())
    existing = _load_jsonl(curated / "assets" / "research_assets.jsonl") + _load_jsonl(curated / "assets" / "audit_queue.jsonl")
    incoming: list[ResearchAsset] = []
    shard_batches: list[tuple[Path, list[ResearchAsset]]] = []
    demoted = 0
    for path in files:
        shard_assets: list[ResearchAsset] = []
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                raw = json.loads(line)
            except Exception:
                demoted += 1
                continue
            asset, reason = validate_and_normalize_shard_asset(raw, katex_check=False)
            if asset is None:
                demoted += 1
                continue
            if asset.audit_status != "main":
                demoted += 1
            incoming.append(asset)
            shard_assets.append(asset)
        shard_batches.append((path, shard_assets))

    existing_ids = {a.asset_id for a in existing}

    # A worker can mechanically loop one formula over many titles. Detect this
    # before ID replacement and semantic deduplication, otherwise the clones can
    # collapse into one apparently valid asset and evade review.
    for path, shard_assets in shard_batches:
        formula_groups: dict[str, list[ResearchAsset]] = {}
        for asset in shard_assets:
            if asset.asset_category != "factor":
                continue
            normalized_formula = re.sub(r"\s+", "", (asset.formula_latex or "").strip()).lower()
            if normalized_formula:
                formula_groups.setdefault(normalized_formula, []).append(asset)
        for group in formula_groups.values():
            if len({(asset.title or "").strip() for asset in group}) < 3:
                continue
            for asset in group:
                was_main = asset.audit_status == "main"
                _mark_review(asset, "template_cloned_formula")
                if was_main:
                    demoted += 1

    # Asset IDs are the idempotency key for worker retries. Keep the newest shard
    # representation for an ID before semantic cross-report deduplication.
    by_id: dict[str, ResearchAsset] = {}
    for asset in [*existing, *incoming]:
        by_id[asset.asset_id] = asset
    all_assets, dedup_report = deduplicate_research_assets(list(by_id.values()))
    checked = failed = 0
    if run_katex_check:
        formulas = [a.formula_latex for a in all_assets if a.audit_status == "main" and a.formula_latex]
        checked, failed = _katex_validate_batch(formulas, Path(__file__).resolve().parents[4])
        # The Python validator remains authoritative when Node is unavailable. Node failures
        # are demoted by matching formula text, preserving the complete asset record.
        if failed:
            for a in all_assets:
                if a.audit_status == "main" and a.formula_latex:
                    # Re-run individually only for deterministic demotion without relying on
                    # Node's error serialization.
                    one_checked, one_bad = _katex_validate_batch([a.formula_latex], Path(__file__).resolve().parents[4])
                    if one_checked and one_bad:
                        a.audit_status = "review_queue"
                        a.reject_reason = ";".join(x for x in [a.reject_reason, "katex_validation_failed"] if x)
                        demoted += 1
    _persist_assets(curated, all_assets)
    refresh_duckdb_views(curated)
    cfg = SimpleNamespace(curated_dir=curated, catalog_db_path=Path(catalog_db_path))
    db_sync = sync_curated_to_unified_db(cfg, prompt_run_meta={
        "prompt_key": "shard_merge_hf", "prompt_version": "v6.1", "model_name": "shard_merger",
        "docs_processed": 0, "factors_created": sum(a.audit_status == "main" and a.asset_category == "factor" for a in all_assets),
        "methodologies_created": sum(a.audit_status == "main" and a.asset_category == "methodology" for a in all_assets),
        "rejected_count": sum(a.audit_status != "main" for a in all_assets), "dedup_merged_count": int(dedup_report.get("total_merged_assets", 0)),
        "started_at": now_iso(), "finished_at": now_iso(),
    })
    if archive_merged and files:
        archived = shard_root / "merged"
        archived.mkdir(parents=True, exist_ok=True)
        for path in files:
            shutil.move(str(path), str(archived / path.name))
    main = [a for a in all_assets if a.audit_status == "main"]
    return {
        "shards_processed": len(files), "added_factors": sum(a.audit_status == "main" and a.asset_category == "factor" and a.asset_id not in existing_ids for a in incoming),
        "added_methodologies": sum(a.audit_status == "main" and a.asset_category == "methodology" and a.asset_id not in existing_ids for a in incoming),
        "demoted_to_review": demoted, "dedup_clusters_merged": int(dedup_report.get("clusters_merged", 0)),
        "katex_checked": checked, "katex_failed_count": failed,
        "final_main_factors": sum(a.asset_category == "factor" for a in main),
        "final_main_methodologies": sum(a.asset_category == "methodology" for a in main),
        "db_sync": db_sync,
    }


def rank_high_frequency_document_queue(curated_dir: Path | str, *, limit: int = 100) -> list[dict[str, Any]]:
    """Rank unsynthesized quantitative high-frequency, microstructure and technical docs."""
    docs_path = Path(curated_dir) / "docs" / "documents.parquet"
    if not docs_path.is_file():
        return []
    df = pd.read_parquet(docs_path)
    synthesized: set[str] = set()
    synthesized_raw: set[str] = set()
    for fname in ("research_assets.jsonl", "audit_queue.jsonl"):
        for a in _load_jsonl(Path(curated_dir) / "assets" / fname):
            synthesized.update(e.doc_id for e in a.evidence_quotes if e.doc_id)
            synthesized_raw.update(e.raw_id for e in a.evidence_quotes if e.raw_id)
    rows: list[dict[str, Any]] = []
    for row in df.to_dict(orient="records"):
        doc_id = str(row.get("doc_id") or "")
        raw_id = str(row.get("raw_id") or "")
        if not doc_id or doc_id in synthesized or raw_id in synthesized_raw or str(row.get("source_type") or "") not in ("report", "research_report", "paper"):
            continue
        title = str(row.get("title") or "")
        body = str(row.get("body_markdown") or "")
        raw_tags = row.get("tags")
        if isinstance(raw_tags, str):
            try:
                raw_tags = json.loads(raw_tags)
            except json.JSONDecodeError:
                raw_tags = [raw_tags]
        tags = " ".join(str(x) for x in (list(raw_tags) if raw_tags is not None else [])).lower()
        blob = f"{title} {body[:12000]} {tags}"
        if not _HF_RE.search(blob) or _NOISE_RE.search(title) and not _HF_STRONG_RE.search(blob):
            continue
        score = float(len(_HF_RE.findall(title)) * 6 + len(_HF_STRONG_RE.findall(blob)) * 4 + len(_HF_RE.findall(blob[:4000])))
        rows.append({"doc_id": doc_id, "raw_id": raw_id, "source_type": str(row.get("source_type") or ""), "source_id": str(row.get("source_id") or ""), "page_count": int(row.get("page_count") or 0), "char_count": len(str(row.get("body_markdown") or "")), "title": title, "hf_score": round(score, 4)})
    rows.sort(key=lambda x: (-x["hf_score"], -x["char_count"], x["doc_id"]))
    return rows[: max(0, int(limit))]
