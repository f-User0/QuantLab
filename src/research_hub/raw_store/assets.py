"""Read/write repository for curated ResearchAsset records (Pillar 3 -> Pillar 2 Web/Views).

Reads `data/curated/assets/research_assets.jsonl` (and optional `audit_queue.jsonl`),
normalizes legacy & v2 schemas gracefully, supports multi-dimensional filtering,
atomic verification-status updates, and migration-ready JSON exports.
"""

from __future__ import annotations

import collections
import json
import os
from pathlib import Path
from typing import Any

from research_hub.common.utils import new_ulid, now_iso
from research_hub.raw_store.store import RawStore

VALID_VERIFICATION_STATUSES = {
    "untested",
    "ready_for_test",
    "verified",
    "falsified",
    "archived",
}

VALID_ASSET_CATEGORIES = {"factor", "methodology"}

_AGNOSTIC_TOKENS = {
    "generic",
    "agnostic",
    "all",
    "cross_asset",
    "multi_asset",
    "universal",
    "通用",
    "无特定资产",
    "全资产",
}


def _atomic_write_text(dest: Path, text: str) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.parent / f".{dest.name}.tmp.{new_ulid()}"
    try:
        with tmp.open("w", encoding="utf-8") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, dest)
    except Exception:
        if tmp.exists():
            tmp.unlink(missing_ok=True)
        raise


def _infer_asset_category(raw: dict[str, Any]) -> str:
    explicit = str(raw.get("asset_category") or "").strip().lower()
    if explicit in VALID_ASSET_CATEGORIES:
        return explicit
    atype = str(raw.get("asset_type") or "").strip().lower()
    if atype in ("methodology", "strategy"):
        return "methodology"
    return "factor"


def _infer_is_agnostic(raw: dict[str, Any]) -> bool:
    if isinstance(raw.get("is_asset_agnostic"), bool):
        return bool(raw["is_asset_agnostic"])
    targets = [str(t).strip() for t in (raw.get("target_assets") or []) if str(t).strip()]
    if not targets:
        return True
    lowered = {t.lower() for t in targets}
    if lowered.issubset(_AGNOSTIC_TOKENS):
        return True
    if any(t in {"无特定资产", "通用", "generic", "agnostic"} for t in lowered):
        return True
    return False


def _fallback_reproduction_spec(raw: dict[str, Any]) -> list[dict[str, Any]]:
    existing = raw.get("reproduction_data_spec")
    if isinstance(existing, list) and existing:
        out: list[dict[str, Any]] = []
        for item in existing:
            if not isinstance(item, dict):
                continue
            avail = str(item.get("local_availability") or "need_external").strip()
            if avail not in ("available_in_hub", "partial", "need_external"):
                avail = "need_external"
            req_fields = item.get("required_fields") or []
            if isinstance(req_fields, str):
                req_fields = [req_fields]
            out.append(
                {
                    "data_name": str(item.get("data_name") or item.get("name") or "未命名数据"),
                    "category": str(item.get("category") or "general"),
                    "frequency": str(item.get("frequency") or raw.get("horizon_and_freq") or "unknown"),
                    "required_fields": [str(f) for f in req_fields if str(f).strip()],
                    "min_history": str(item.get("min_history") or ""),
                    "local_availability": avail,
                    "notes": str(item.get("notes") or ""),
                }
            )
        if out:
            return out

    # Graceful backward-compatible synthesis from legacy `inputs_required`
    inputs = raw.get("inputs_required") or []
    specs: list[dict[str, Any]] = []
    for inp in inputs:
        if not isinstance(inp, dict):
            continue
        name = str(inp.get("canonical_name") or inp.get("raw_name") or "").strip()
        if not name:
            continue
        code = str(inp.get("indicator_code") or "").strip()
        matched = bool(inp.get("matched_in_catalog"))
        specs.append(
            {
                "data_name": name,
                "category": str(inp.get("source_hint") or "indicator"),
                "frequency": str(inp.get("frequency") or raw.get("horizon_and_freq") or "unknown"),
                "required_fields": [code] if code else [str(inp.get("raw_name") or name)],
                "min_history": "",
                "local_availability": "available_in_hub" if matched else "need_external",
                "notes": f"指标代码: {code}" if code else "需按原研报口径准备或映射字段",
            }
        )
    return specs


def _normalize_indicator_explanations(raw_val: Any) -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    if isinstance(raw_val, dict):
        for k, v in raw_val.items():
            out.append({"symbol": str(k).strip(), "name": "", "explanation": str(v).strip()})
        return out
    if isinstance(raw_val, list):
        for item in raw_val:
            if isinstance(item, dict):
                sym = str(item.get("symbol") or item.get("latex") or item.get("code") or "").strip()
                name = str(item.get("name") or item.get("indicator") or item.get("term") or "").strip()
                expl = str(
                    item.get("formula_or_desc")
                    or item.get("explanation")
                    or item.get("definition")
                    or item.get("meaning")
                    or item.get("description")
                    or ""
                ).strip()
                unit = str(item.get("unit_or_freq") or item.get("unit") or "").strip()
                if unit and expl and unit not in expl:
                    expl = f"{expl}（{unit}）"
                if sym or name or expl:
                    out.append({"symbol": sym, "name": name, "explanation": expl})
            elif isinstance(item, str) and item.strip():
                out.append({"symbol": "", "name": "", "explanation": item.strip()})
    return out


def _normalize_construction_steps(raw_val: Any) -> list[str]:
    if not isinstance(raw_val, list):
        return []
    out: list[str] = []
    for item in raw_val:
        if isinstance(item, str) and item.strip():
            out.append(item.strip())
        elif isinstance(item, dict):
            txt = str(item.get("description") or item.get("detail") or item.get("step") or item.get("text") or "").strip()
            title = str(item.get("title") or "").strip()
            combined = f"{title}：{txt}" if (title and txt and title != txt) else (txt or title)
            if combined:
                out.append(combined)
    return out


def _normalize_empirical_metrics(raw_val: Any) -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    if isinstance(raw_val, dict):
        for k, v in raw_val.items():
            out.append({"metric": str(k).strip(), "value": str(v).strip(), "benchmark": "", "period": "", "note": ""})
        return out
    if isinstance(raw_val, list):
        for item in raw_val:
            if not isinstance(item, dict):
                continue
            metric = str(item.get("metric_name") or item.get("metric") or item.get("name") or item.get("indicator") or "").strip()
            value = str(item.get("value") if item.get("value") is not None else "").strip()
            if not metric and not value:
                continue
            out.append(
                {
                    "metric": metric or "指标",
                    "value": value or "—",
                    "benchmark": str(item.get("benchmark_or_group") or item.get("benchmark") or item.get("baseline") or "").strip(),
                    "period": str(item.get("period") or item.get("sample_period") or "").strip(),
                    "note": str(item.get("note") or item.get("notes") or item.get("context") or "").strip(),
                }
            )
    return out


def _normalize_empirical_figures(raw_val: Any) -> list[dict[str, Any]]:
    if not isinstance(raw_val, list):
        return []
    out: list[dict[str, Any]] = []
    for item in raw_val:
        if not isinstance(item, dict):
            continue
        rel = str(item.get("rel_path") or item.get("image_rel_path") or item.get("path") or item.get("image_path") or "").strip()
        rel = rel.lstrip("/")
        if rel.startswith("curated/"):
            rel = rel[len("curated/") :]
        if not rel or ".." in rel:
            continue
        out.append(
            {
                "rel_path": rel,
                "caption": str(item.get("caption") or item.get("title") or item.get("description") or "").strip(),
                "pdf_page": item.get("pdf_page"),
                "report_page": str(item.get("report_page") or "").strip(),
                "raw_id": str(item.get("raw_id") or "").strip(),
                "source_title": str(item.get("source_title") or item.get("report_title") or "").strip(),
            }
        )
    return out


def normalize_asset(
    raw: dict[str, Any],
    *,
    source_queue: str = "main",
    store: RawStore | None = None,
    cards_dir: Path | None = None,
) -> dict[str, Any]:
    """Normalize a ResearchAsset dict with full v2 fields and backward-compatible fallbacks."""
    asset_id = str(raw.get("asset_id") or "")
    target_assets = [str(t).strip() for t in (raw.get("target_assets") or []) if str(t).strip()]
    is_agnostic = _infer_is_agnostic(raw)

    applicability_note = str(raw.get("asset_applicability_note") or "").strip()
    if not applicability_note:
        if is_agnostic:
            applicability_note = "无特定资产限制（通用方法论 / 可跨资产迁移验证）"
        else:
            applicability_note = f"原研报主要适用资产：{', '.join(target_assets)}"

    title = str(raw.get("title") or "").strip()
    summary = str(raw.get("summary") or "").strip()
    phenomenon = str(raw.get("phenomenon_or_factor") or "").strip() or summary or title
    core_hyp = str(raw.get("core_hypothesis") or "").strip() or summary
    formula = str(raw.get("formula_or_logic") or "").strip()
    validation_method = str(raw.get("validation_method") or "").strip()
    if not validation_method:
        if formula:
            validation_method = f"依据逻辑/公式构造信号并结合预期方向（{raw.get('expected_direction') or '待定'}）开展样本内外检验与分组回测。"
        else:
            validation_method = "需结合原研报口径构造指标序列并进行相关性、分层回测及稳健性检验。"

    repro_spec = _fallback_reproduction_spec(raw)
    inputs_req = [x for x in (raw.get("inputs_required") or []) if isinstance(x, dict)]
    evidence_quotes_in = [x for x in (raw.get("evidence_quotes") or []) if isinstance(x, dict)]

    enriched_quotes: list[dict[str, Any]] = []
    for eq in evidence_quotes_in:
        q_item = dict(eq)
        raw_id = str(q_item.get("raw_id") or "").strip()
        if raw_id and store is not None:
            rec = store.get_record(raw_id)
            if rec is not None:
                q_item.setdefault("raw_rel_path", rec.raw_rel_path)
                q_item.setdefault("file_ext", rec.file_ext)
                q_item.setdefault("author_or_org", rec.author_or_org)
                if not q_item.get("publish_datetime"):
                    q_item["publish_datetime"] = rec.publish_datetime or rec.publish_date
        enriched_quotes.append(q_item)

    readiness = raw.get("data_readiness_score")
    if readiness is None:
        if repro_spec:
            score_map = {"available_in_hub": 1.0, "partial": 0.5, "need_external": 0.0}
            readiness = round(sum(score_map.get(s["local_availability"], 0.0) for s in repro_spec) / len(repro_spec), 3)
        else:
            readiness = 0.0
    else:
        try:
            readiness = float(readiness)
        except (TypeError, ValueError):
            readiness = 0.0

    ver_status = str(raw.get("verification_status") or "untested").strip()
    if ver_status not in VALID_VERIFICATION_STATUSES:
        ver_status = "untested"

    card_rel_path = ""
    if cards_dir is not None and asset_id:
        card_file = cards_dir / f"{asset_id}.md"
        if card_file.is_file() and store is not None:
            try:
                card_rel_path = card_file.resolve().relative_to(store.data_root.resolve()).as_posix()
            except ValueError:
                card_rel_path = ""

    ext_meta = raw.get("extractor_meta") if isinstance(raw.get("extractor_meta"), dict) else {}
    raw_ext_type = str(ext_meta.get("extractor_type") or "").strip().lower()
    raw_ext_model = str(ext_meta.get("model") or "").strip()
    if raw_ext_type in ("local_mlx", "mlx") or "mlx" in raw_ext_model.lower():
        extractor_type = "local_mlx"
    elif raw_ext_type in ("llm", "openai", "deepseek", "api_llm") or raw_ext_model:
        extractor_type = "llm"
    else:
        extractor_type = "rule"

    # v4 academic & empirical reading fields (graceful backward-compatible fallbacks)
    subtitle = str(raw.get("subtitle") or "").strip()
    hypothesis_rationale = str(raw.get("hypothesis_rationale") or "").strip()
    method_overview = str(raw.get("method_overview") or "").strip()
    formula_latex = str(raw.get("formula_latex") or "").strip()
    indicator_explanations = _normalize_indicator_explanations(raw.get("indicator_explanations"))
    construction_steps = _normalize_construction_steps(raw.get("construction_steps"))
    empirical_summary = str(raw.get("empirical_summary") or "").strip()
    empirical_sample_period = str(raw.get("empirical_sample_period") or "").strip()
    empirical_universe = str(raw.get("empirical_universe") or "").strip()
    empirical_metrics = _normalize_empirical_metrics(raw.get("empirical_metrics"))
    empirical_figures = _normalize_empirical_figures(raw.get("empirical_figures"))
    applicable_markets_and_regimes = str(raw.get("applicable_markets_and_regimes") or "").strip()
    merged_from_ids = [str(x).strip() for x in (raw.get("merged_from_ids") or []) if str(x).strip()]

    raw_src_cnt = raw.get("source_report_count")
    if isinstance(raw_src_cnt, int) and raw_src_cnt > 0:
        source_report_count = raw_src_cnt
    else:
        unique_docs = {
            str(eq.get("raw_id") or eq.get("doc_id") or eq.get("title") or "").strip()
            for eq in enriched_quotes
            if str(eq.get("raw_id") or eq.get("doc_id") or eq.get("title") or "").strip()
        }
        source_report_count = len(unique_docs)

    has_v4_rich = bool(formula_latex or empirical_metrics or empirical_figures or method_overview or hypothesis_rationale)

    # v5 category split: concrete factor vs research methodology
    asset_category = _infer_asset_category(raw)
    methodology_subtype = str(raw.get("methodology_subtype") or "").strip()
    factor_subtype = str(raw.get("factor_subtype") or "").strip()

    return {
        "asset_id": asset_id,
        "canonical_asset_id": str(raw.get("canonical_asset_id") or asset_id),
        "asset_type": str(raw.get("asset_type") or "hypothesis"),
        "asset_category": asset_category,
        "methodology_subtype": methodology_subtype,
        "factor_subtype": factor_subtype,
        "granularity": str(raw.get("granularity") or ""),
        "domain": str(raw.get("domain") or "other"),
        "horizon_and_freq": str(raw.get("horizon_and_freq") or "unknown"),
        "title": title,
        "subtitle": subtitle,
        "summary": summary,
        "phenomenon_or_factor": phenomenon,
        "core_hypothesis": core_hyp,
        "hypothesis_rationale": hypothesis_rationale,
        "method_overview": method_overview,
        "formula_latex": formula_latex,
        "indicator_explanations": indicator_explanations,
        "construction_steps": construction_steps,
        "empirical_summary": empirical_summary,
        "empirical_sample_period": empirical_sample_period,
        "empirical_universe": empirical_universe,
        "empirical_metrics": empirical_metrics,
        "empirical_figures": empirical_figures,
        "applicable_markets_and_regimes": applicable_markets_and_regimes,
        "merged_from_ids": merged_from_ids,
        "source_report_count": source_report_count,
        "has_v4_rich": has_v4_rich,
        "validation_method": validation_method,
        "is_asset_agnostic": is_agnostic,
        "asset_applicability_note": applicability_note,
        "target_assets": target_assets,
        "reproduction_data_spec": repro_spec,
        "inputs_required": inputs_req,
        "formula_or_logic": formula,
        "missing_params": [str(x) for x in (raw.get("missing_params") or []) if str(x).strip()],
        "expected_direction": str(raw.get("expected_direction") or ""),
        "applicable_regime": str(raw.get("applicable_regime") or ""),
        "failure_conditions": str(raw.get("failure_conditions") or ""),
        "evidence_quotes": enriched_quotes,
        "publish_datetime": str(raw.get("publish_datetime") or ""),
        "faithfulness_status": str(raw.get("faithfulness_status") or ""),
        "audit_status": str(raw.get("audit_status") or ""),
        "verification_status": ver_status,
        "verification_note": str(raw.get("verification_note") or ""),
        "data_readiness_score": readiness,
        "backtest_refs": list(raw.get("backtest_refs") or []),
        "tags": [str(t) for t in (raw.get("tags") or []) if str(t).strip()],
        "confidence": raw.get("confidence"),
        "extractor_type": extractor_type,
        "extractor_model": raw_ext_model,
        "source_queue": source_queue,
        "card_rel_path": card_rel_path,
        "created_at": str(raw.get("created_at") or ""),
        "updated_at": str(raw.get("updated_at") or ""),
    }


class AssetRepository:
    """Repository over curated/assets/research_assets.jsonl (+ optional audit_queue.jsonl)."""

    def __init__(self, store: RawStore) -> None:
        self.store = store
        self.assets_dir = store.config.curated_dir / "assets"
        self.main_jsonl = self.assets_dir / "research_assets.jsonl"
        self.audit_jsonl = self.assets_dir / "audit_queue.jsonl"
        self.cards_dir = self.assets_dir / "cards"

    def _read_jsonl(self, path: Path) -> list[dict[str, Any]]:
        if not path.is_file():
            return []
        rows: list[dict[str, Any]] = []
        with path.open("r", encoding="utf-8") as f:
            for line in f:
                s = line.strip()
                if not s:
                    continue
                try:
                    obj = json.loads(s)
                    if isinstance(obj, dict):
                        rows.append(obj)
                except json.JSONDecodeError:
                    continue
        return rows

    def load_all(self, include_audit_queue: bool = False) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        seen_ids: set[str] = set()
        for raw in self._read_jsonl(self.main_jsonl):
            norm = normalize_asset(raw, source_queue="main", store=self.store, cards_dir=self.cards_dir)
            if norm["asset_id"]:
                seen_ids.add(norm["asset_id"])
            items.append(norm)

        if include_audit_queue:
            for raw in self._read_jsonl(self.audit_jsonl):
                aid = str(raw.get("asset_id") or "")
                if aid and aid in seen_ids:
                    continue
                items.append(normalize_asset(raw, source_queue="audit_queue", store=self.store, cards_dir=self.cards_dir))
        return items

    def get(self, asset_id: str) -> dict[str, Any] | None:
        for item in self.load_all(include_audit_queue=True):
            if item["asset_id"] == asset_id:
                return item
        return None

    def query(
        self,
        *,
        q: str = "",
        category: str = "",
        domain: str | None = None,
        asset_type: str | None = None,
        freq: str | None = None,
        asset_scope: str = "all",
        target_asset: str | None = None,
        verification_status: str | None = None,
        min_readiness: float | None = None,
        audit_status: str | None = None,
        extractor: str | None = None,
        include_audit_queue: bool = False,
        limit: int = 30,
        offset: int = 0,
    ) -> dict[str, Any]:
        all_items = self.load_all(include_audit_queue=include_audit_queue)

        # Global KPI summary across all loaded assets (before narrow filters, for top KPI cards & facets)
        domain_counts = collections.Counter(it["domain"] for it in all_items)
        type_counts = collections.Counter(it["asset_type"] for it in all_items)
        freq_counts = collections.Counter(it["horizon_and_freq"] for it in all_items)
        ver_counts = collections.Counter(it["verification_status"] for it in all_items)
        ext_counts = collections.Counter(it["extractor_type"] for it in all_items)
        cat_counts = collections.Counter(it["asset_category"] for it in all_items)
        target_counts: collections.Counter[str] = collections.Counter()
        for it in all_items:
            for ta in it["target_assets"]:
                target_counts[ta] += 1

        summary = {
            "total_assets": len(all_items),
            "factor_count": cat_counts.get("factor", 0),
            "methodology_count": cat_counts.get("methodology", 0),
            "ready_for_test": sum(1 for it in all_items if it["verification_status"] == "ready_for_test" or (it["verification_status"] == "untested" and it["data_readiness_score"] >= 0.8)),
            "explicit_ready_for_test": ver_counts.get("ready_for_test", 0),
            "agnostic_count": sum(1 for it in all_items if it["is_asset_agnostic"]),
            "specific_count": sum(1 for it in all_items if not it["is_asset_agnostic"]),
            "verified_count": ver_counts.get("verified", 0),
            "falsified_count": ver_counts.get("falsified", 0),
            "untested_count": ver_counts.get("untested", 0),
            "mlx_count": ext_counts.get("local_mlx", 0) + ext_counts.get("llm", 0),
            "rule_count": ext_counts.get("rule", 0),
            "by_domain": [{"domain": k, "count": v} for k, v in domain_counts.most_common()],
            "by_type": [{"asset_type": k, "count": v} for k, v in type_counts.most_common()],
            "by_freq": [{"freq": k, "count": v} for k, v in freq_counts.most_common()],
            "by_target_asset": [{"target_asset": k, "count": v} for k, v in target_counts.most_common(40)],
        }

        # Apply filters
        cat_filter = (category or "").strip().lower()
        terms = [t.lower() for t in (q or "").strip().split() if t.strip()]
        filtered: list[dict[str, Any]] = []
        for it in all_items:
            if cat_filter in VALID_ASSET_CATEGORIES and it["asset_category"] != cat_filter:
                continue
            if domain and it["domain"] != domain:
                continue
            if asset_type and it["asset_type"] != asset_type:
                continue
            if freq and it["horizon_and_freq"] != freq:
                continue
            if asset_scope == "agnostic" and not it["is_asset_agnostic"]:
                continue
            if asset_scope == "specific" and it["is_asset_agnostic"]:
                continue
            if extractor and extractor != "all":
                if extractor == "local_mlx" and it["extractor_type"] not in ("local_mlx", "llm"):
                    continue
                elif extractor != "local_mlx" and it["extractor_type"] != extractor:
                    continue
            if target_asset:
                if target_asset.lower() not in [t.lower() for t in it["target_assets"]]:
                    continue
            if verification_status and it["verification_status"] != verification_status:
                continue
            if audit_status and it["audit_status"] != audit_status:
                continue
            if min_readiness is not None and it["data_readiness_score"] < min_readiness:
                continue
            if terms:
                haystack = " ".join(
                    [
                        it["title"],
                        it["subtitle"],
                        it["summary"],
                        it["phenomenon_or_factor"],
                        it["core_hypothesis"],
                        it["validation_method"],
                        it["formula_or_logic"],
                        it["asset_applicability_note"],
                        it["factor_subtype"],
                        it["methodology_subtype"],
                        " ".join(it["target_assets"]),
                        " ".join(it["tags"]),
                        " ".join(
                            f"{eq.get('title','')} {eq.get('quote','')} {eq.get('author_or_org','')}"
                            for eq in it["evidence_quotes"]
                        ),
                        " ".join(
                            f"{s.get('data_name','')} {' '.join(s.get('required_fields',[]))}"
                            for s in it["reproduction_data_spec"]
                        ),
                        " ".join(
                            f"{inp.get('raw_name','')} {inp.get('canonical_name','')} {inp.get('indicator_code','')}"
                            for inp in it["inputs_required"]
                        ),
                    ]
                ).lower()
                if not all(t in haystack for t in terms):
                    continue
            filtered.append(it)

        # Sort: prioritize v4 rich academic assets & local MLX/LLM extractions first, then readiness & recency
        filtered.sort(
            key=lambda x: (
                1 if x.get("has_v4_rich") else 0,
                1 if x["extractor_type"] in ("local_mlx", "llm") else 0,
                float(x["data_readiness_score"]),
                x["publish_datetime"] or x["updated_at"] or "",
                x["asset_id"],
            ),
            reverse=True,
        )

        page_items = filtered[offset : offset + limit]
        return {
            "total": len(filtered),
            "limit": limit,
            "offset": offset,
            "summary": summary,
            "kpi": summary,
            "items": page_items,
        }

    def update_verification(
        self,
        asset_id: str,
        status: str,
        note: str | None = None,
        metrics: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        if status not in VALID_VERIFICATION_STATUSES:
            raise ValueError(f"Invalid verification status: {status}. Expected one of {sorted(VALID_VERIFICATION_STATUSES)}")

        target_path: Path | None = None
        rows: list[dict[str, Any]] = []
        found_idx = -1

        for candidate in (self.main_jsonl, self.audit_jsonl):
            if not candidate.is_file():
                continue
            cand_rows = self._read_jsonl(candidate)
            for idx, r in enumerate(cand_rows):
                if str(r.get("asset_id") or "") == asset_id:
                    target_path = candidate
                    rows = cand_rows
                    found_idx = idx
                    break
            if found_idx != -1:
                break

        if found_idx == -1 or target_path is None:
            raise KeyError(f"asset_id not found: {asset_id}")

        now = now_iso()
        record = dict(rows[found_idx])
        record["verification_status"] = status
        record["updated_at"] = now
        if note is not None:
            record["verification_note"] = note
        if metrics:
            refs = list(record.get("backtest_refs") or [])
            refs.append({"recorded_at": now, "status": status, "note": note or "", "metrics": metrics})
            record["backtest_refs"] = refs
        rows[found_idx] = record

        serialized = "\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n"
        _atomic_write_text(target_path, serialized)

        # Best-effort sync to research_assets.parquet if main_jsonl updated and pandas/pyarrow available
        if target_path == self.main_jsonl:
            self._sync_parquet_best_effort(rows)

        queue_name = "main" if target_path == self.main_jsonl else "audit_queue"
        return normalize_asset(record, source_queue=queue_name, store=self.store, cards_dir=self.cards_dir)

    def _sync_parquet_best_effort(self, rows: list[dict[str, Any]]) -> None:
        parquet_path = self.assets_dir / "research_assets.parquet"
        if not parquet_path.is_file() or not rows:
            return
        try:
            import pandas as pd

            flat_rows = []
            for r in rows:
                flat = {}
                for k, v in r.items():
                    flat[k] = json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else v
                flat_rows.append(flat)
            df = pd.DataFrame(flat_rows)
            tmp = parquet_path.parent / f".{parquet_path.name}.tmp.{new_ulid()}"
            df.to_parquet(tmp, index=False)
            os.replace(tmp, parquet_path)
        except Exception:
            # JSONL is the atomic source of truth; never fail verify if parquet is locked
            pass

    def build_export_package(self, asset_ids: list[str]) -> dict[str, Any]:
        all_map = {it["asset_id"]: it for it in self.load_all(include_audit_queue=True)}
        selected = [all_map[aid] for aid in asset_ids if aid in all_map]
        return {
            "schema": "research_hub.asset_migration_pack.v2",
            "exported_at": now_iso(),
            "count": len(selected),
            "assets": selected,
        }
