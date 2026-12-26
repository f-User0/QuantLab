"""Cross-project ResearchHub SDK for zero-friction consumption by backtest, factor & AI projects."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd

from research_hub.common.utils import now_iso
from research_hub.curated.exporters import (
    export_bond_strategy_csv,
    export_excel_review,
    export_hypothesis_pack,
    render_asset_card_md,
)
from research_hub.curated.features.indicator_catalog import IndicatorCatalogManager
from research_hub.curated.features.pit_builder import (
    PitFeatureStore,
    align_pit_panel,
    refresh_duckdb_views,
)
from research_hub.curated.schemas import (
    BacktestRef,
    DocumentChunk,
    ResearchAsset,
    VerificationStatus,
)


_ASSET_JSON_LIST_COLS = (
    "target_assets",
    "indicator_explanations",
    "construction_steps",
    "empirical_metrics",
    "empirical_figures",
    "reproduction_data_spec",
    "inputs_required",
    "missing_params",
    "evidence_quotes",
    "member_titles",
    "merged_from_ids",
    "tags",
    "backtest_refs",
)
_ASSET_JSON_COLS = (*_ASSET_JSON_LIST_COLS, "extractor_meta")
_ASSET_SCALAR_STR_COLS = (
    "methodology_subtype",
    "factor_subtype",
    "subtitle",
    "phenomenon_or_factor",
    "hypothesis_rationale",
    "validation_method",
    "method_overview",
    "formula_latex",
    "empirical_summary",
    "empirical_sample_period",
    "empirical_universe",
    "applicable_markets_and_regimes",
    "asset_applicability_note",
)


def _deserialize_asset_row(row: dict[str, Any]) -> ResearchAsset:
    d = dict(row)
    for k in _ASSET_JSON_COLS:
        v = d.get(k)
        if isinstance(v, str):
            d[k] = json.loads(v)
        elif (v is None or (isinstance(v, float) and pd.isna(v))) and k in _ASSET_JSON_LIST_COLS:
            d[k] = []
    # Graceful backward compatibility for pre-v4 / pre-v5 Parquet files missing new columns
    for s_col in _ASSET_SCALAR_STR_COLS:
        if d.get(s_col) is None or (isinstance(d.get(s_col), float) and pd.isna(d.get(s_col))):
            d[s_col] = ""
    raw_cat = d.get("asset_category")
    if raw_cat is None or (isinstance(raw_cat, float) and pd.isna(raw_cat)) or not str(raw_cat).strip():
        d.pop("asset_category", None)
    if d.get("is_asset_agnostic") is None or (isinstance(d.get("is_asset_agnostic"), float) and pd.isna(d.get("is_asset_agnostic"))):
        d["is_asset_agnostic"] = False
    if d.get("source_report_count") is None or (isinstance(d.get("source_report_count"), float) and pd.isna(d.get("source_report_count"))):
        d["source_report_count"] = 1
    else:
        d["source_report_count"] = int(d["source_report_count"])
    return ResearchAsset(**d)


class ResearchHub:
    """Lightweight read/write SDK over `data/curated/` for external research & backtest repos."""

    def __init__(self, curated_dir: Path | str) -> None:
        self.curated_dir = Path(curated_dir).resolve()
        self.catalog_mgr = IndicatorCatalogManager(self.curated_dir)
        self.pit_store = PitFeatureStore(self.curated_dir)

    @classmethod
    def open(cls, curated_dir: Path | str) -> "ResearchHub":
        return cls(curated_dir)

    def _load_all_assets(self) -> list[ResearchAsset]:
        pq = self.curated_dir / "assets" / "research_assets.parquet"
        if not pq.is_file():
            return []
        df = pd.read_parquet(pq)
        return [_deserialize_asset_row(r) for r in df.to_dict(orient="records")]

    def _save_all_assets(self, assets: list[ResearchAsset]) -> None:
        assets_dir = self.curated_dir / "assets"
        cards_dir = assets_dir / "cards"
        assets_dir.mkdir(parents=True, exist_ok=True)
        cards_dir.mkdir(parents=True, exist_ok=True)

        rows = []
        for a in assets:
            d = a.model_dump()
            for k in _ASSET_JSON_COLS:
                d[k] = json.dumps(d[k], ensure_ascii=False)
            rows.append(d)
        pd.DataFrame(rows).to_parquet(assets_dir / "research_assets.parquet", index=False)

        with (assets_dir / "research_assets.jsonl").open("w", encoding="utf-8") as fm, (
            assets_dir / "audit_queue.jsonl"
        ).open("w", encoding="utf-8") as fa:
            for a in assets:
                line = json.dumps(a.model_dump(), ensure_ascii=False) + "\n"
                if a.audit_status == "main":
                    fm.write(line)
                    (cards_dir / f"{a.asset_id}.md").write_text(render_asset_card_md(a), encoding="utf-8")
                else:
                    fa.write(line)
        refresh_duckdb_views(self.curated_dir)

    # ------------------------------------------------------------------
    # Layer 3: ResearchAsset queries & closed-loop verification writeback
    # ------------------------------------------------------------------

    def query_assets(
        self,
        *,
        asset_category: str | list[str] | None = None,
        asset_type: str | list[str] | None = None,
        domain: str | list[str] | None = None,
        granularity: str | list[str] | None = None,
        horizon_and_freq: str | list[str] | None = None,
        verification_status: str | list[str] | None = None,
        audit_status: str | list[str] | None = "main",
        min_data_readiness: float | None = None,
        keyword: str | None = None,
        as_dataframe: bool = False,
    ) -> list[ResearchAsset] | pd.DataFrame:
        """Query verifiable research assets with multi-dimensional filtering."""
        assets = self._load_all_assets()

        def _as_set(v: str | list[str] | None) -> set[str] | None:
            if v is None:
                return None
            return {v} if isinstance(v, str) else set(v)

        s_cat = _as_set(asset_category)
        s_type = _as_set(asset_type)
        s_dom = _as_set(domain)
        s_gran = _as_set(granularity)
        s_freq = _as_set(horizon_and_freq)
        s_ver = _as_set(verification_status)
        s_aud = _as_set(audit_status)
        kw = (keyword or "").strip().lower()

        out: list[ResearchAsset] = []
        for a in assets:
            if s_cat and a.asset_category not in s_cat:
                continue
            if s_type and a.asset_type not in s_type:
                continue
            if s_dom and a.domain not in s_dom:
                continue
            if s_gran and a.granularity not in s_gran:
                continue
            if s_freq and a.horizon_and_freq not in s_freq:
                continue
            if s_ver and a.verification_status not in s_ver:
                continue
            if s_aud and a.audit_status not in s_aud:
                continue
            if min_data_readiness is not None and a.data_readiness_score < min_data_readiness:
                continue
            if kw:
                hay = (
                    f"{a.title} {a.subtitle} {a.phenomenon_or_factor} {a.summary} "
                    f"{a.core_hypothesis} {a.hypothesis_rationale} {a.method_overview} "
                    f"{a.empirical_summary} {a.validation_method} {a.asset_applicability_note} "
                    f"{a.formula_latex} {a.formula_or_logic}"
                ).lower()
                if kw not in hay:
                    continue
            out.append(a)

        if as_dataframe:
            return pd.DataFrame(
                [
                    {
                        "asset_id": a.asset_id,
                        "asset_category": a.asset_category,
                        "factor_subtype": a.factor_subtype,
                        "methodology_subtype": a.methodology_subtype,
                        "asset_type": a.asset_type,
                        "granularity": a.granularity,
                        "domain": a.domain,
                        "horizon_and_freq": a.horizon_and_freq,
                        "title": a.title,
                        "phenomenon_or_factor": a.phenomenon_or_factor,
                        "core_hypothesis": a.core_hypothesis,
                        "validation_method": a.validation_method,
                        "is_asset_agnostic": a.is_asset_agnostic,
                        "asset_applicability_note": a.asset_applicability_note,
                        "repro_data_count": len(a.reproduction_data_spec),
                        "verification_status": a.verification_status,
                        "data_readiness_score": a.data_readiness_score,
                        "audit_status": a.audit_status,
                        "faithfulness_status": a.faithfulness_status,
                        "evidence_count": len(a.evidence_quotes),
                    }
                    for a in out
                ]
            )
        return out

    def get_asset(self, asset_id: str) -> ResearchAsset | None:
        for a in self._load_all_assets():
            if a.asset_id == asset_id:
                return a
        return None

    def record_verification(
        self,
        asset_id: str,
        status: VerificationStatus,
        *,
        metrics: dict[str, Any] | None = None,
        project: str = "external_backtest",
        run_id: str = "",
        report_ref: str = "",
        notes: str = "",
    ) -> ResearchAsset:
        """Close the research loop: persist external backtest/verification result back onto the asset."""
        assets = self._load_all_assets()
        target: ResearchAsset | None = None
        ts = now_iso()
        for a in assets:
            if a.asset_id == asset_id:
                a.verification_status = status
                a.updated_at = ts
                a.backtest_refs.append(
                    BacktestRef(
                        project=project,
                        run_id=run_id or f"run_{ts}",
                        recorded_at=ts,
                        status=status,
                        metrics=metrics or {},
                        report_ref=report_ref,
                        notes=notes,
                    )
                )
                target = a
                break
        if target is None:
            raise KeyError(f"ResearchAsset not found: {asset_id}")
        self._save_all_assets(assets)
        return target

    # ------------------------------------------------------------------
    # Layer 4: Strict PIT Feature Panel & High-Frequency Loading
    # ------------------------------------------------------------------

    def get_feature_manifest(
        self,
        *,
        series_ids: list[str] | None = None,
        panel: pd.DataFrame | None = None,
    ) -> pd.DataFrame:
        """Return enriched feature_manifest (filling economic_group / availability_lag / description)."""
        cat = {m.series_id: m for m in self.catalog_mgr.load()}
        target_cols = list(panel.columns) if panel is not None else (series_ids or list(cat.keys()))

        rows = []
        for col in target_cols:
            meta = cat.get(col)
            if panel is not None and col in panel.columns:
                s = panel[col]
                cov = float(s.notna().mean()) if len(s) else 0.0
                first_v = str(s.first_valid_index())[:10] if s.first_valid_index() is not None else ""
                last_v = str(s.last_valid_index())[:10] if s.last_valid_index() is not None else ""
                n_uniq = int(s.nunique(dropna=True))
            else:
                cov, first_v, last_v, n_uniq = 0.0, "", "", 0

            rows.append(
                {
                    "field": col,
                    "canonical_name": meta.canonical_name if meta else col,
                    "frequency": meta.frequency if meta else ("event" if col.startswith("POLICY__") else "daily"),
                    "coverage": round(cov, 4),
                    "first_valid": first_v,
                    "last_valid": last_v,
                    "n_unique": n_uniq,
                    "economic_group": meta.economic_group if meta else "",
                    "availability_lag_bdays": meta.availability_lag_bdays if meta else 0,
                    "timezone_shift_bdays": meta.timezone_shift_bdays if meta else 0,
                    "unit": meta.unit if meta else "",
                    "description": meta.description if meta else "",
                }
            )
        return pd.DataFrame(rows)

    def load_pit_panel(
        self,
        series_ids: list[str] | None,
        *,
        start: str,
        end: str,
        freq: str = "daily",
        include_curve_features: bool = False,
        return_manifest: bool = False,
    ) -> pd.DataFrame | tuple[pd.DataFrame, pd.DataFrame]:
        """Load strictly Point-in-Time aligned wide feature panel via backward merge_asof."""
        long_df = self.pit_store.load_low_freq(series_ids=series_ids, start=start, end=end)
        cat_by_id = {m.series_id: m for m in self.catalog_mgr.load()}
        panel = align_pit_panel(
            long_df,
            start=start,
            end=end,
            freq=freq,
            catalog_by_id=cat_by_id,
            include_curve_features=include_curve_features,
        )
        if return_manifest:
            return panel, self.get_feature_manifest(panel=panel)
        return panel

    def load_high_freq(
        self,
        dataset: str,
        *,
        symbols: list[str] | None = None,
        start_ts: str | None = None,
        end_ts: str | None = None,
    ) -> pd.DataFrame:
        return self.pit_store.load_high_freq(
            dataset=dataset, symbols=symbols, start_ts=start_ts, end_ts=end_ts
        )

    # ------------------------------------------------------------------
    # Layer 2: RAG / Research Chunk Search
    # ------------------------------------------------------------------

    def search_chunks(
        self,
        query: str,
        *,
        source_type: str | None = None,
        source_id: str | None = None,
        date_range: tuple[str, str] | None = None,
        top_k: int = 20,
    ) -> list[DocumentChunk]:
        """Search Layer 2 chunks by keyword tokens + metadata filters via DuckDB."""
        pq = self.curated_dir / "chunks" / "chunks.parquet"
        if not pq.is_file():
            return []

        tokens = [t.strip() for t in query.split() if t.strip()]
        con = duckdb.connect()
        try:
            clauses = ["1=1"]
            params: list[Any] = []
            if source_type:
                clauses.append("source_type = ?")
                params.append(source_type)
            if source_id:
                clauses.append("source_id = ?")
                params.append(source_id)
            if date_range:
                clauses.append("substr(publish_datetime, 1, 10) >= ? AND substr(publish_datetime, 1, 10) <= ?")
                params.extend([date_range[0][:10], date_range[1][:10]])

            if tokens:
                score_expr = " + ".join(["CASE WHEN lower(text) LIKE ? THEN 1 ELSE 0 END"] * len(tokens))
                token_params = [f"%{t.lower()}%" for t in tokens]
                or_clause = " OR ".join(["lower(text) LIKE ?"] * len(tokens))
                clauses.append(f"({or_clause})")
                sql = (
                    f"SELECT *, ({score_expr}) AS _score "
                    f"FROM read_parquet('{pq.as_posix()}') "
                    f"WHERE {' AND '.join(clauses)} "
                    f"ORDER BY _score DESC, publish_datetime DESC LIMIT ?"
                )
                df = con.execute(sql, [*token_params, *params, *token_params, top_k]).df()
                if "_score" in df.columns:
                    df = df.drop(columns=["_score"])
            else:
                sql = (
                    f"SELECT * FROM read_parquet('{pq.as_posix()}') "
                    f"WHERE {' AND '.join(clauses)} "
                    f"ORDER BY publish_datetime DESC LIMIT ?"
                )
                df = con.execute(sql, [*params, top_k]).df()
        finally:
            con.close()

        return [DocumentChunk(**r) for r in df.to_dict(orient="records")]

    # ------------------------------------------------------------------
    # Transfer & Export helpers
    # ------------------------------------------------------------------

    def export_hypothesis_pack(
        self,
        asset_ids: list[str],
        out_dir: Path | str,
        *,
        date_range: tuple[str, str] | None = None,
        freq: str = "daily",
        include_curve_features: bool = False,
    ) -> dict[str, Path]:
        """One-call export of verifiable hypothesis pack + required PIT data slice."""
        wanted = set(asset_ids)
        assets = [a for a in self._load_all_assets() if a.asset_id in wanted]
        if not assets:
            raise ValueError(f"No matching assets found for asset_ids={asset_ids}")

        req_codes = sorted(
            {inp.indicator_code for a in assets for inp in a.inputs_required if inp.indicator_code}
        )
        panel: pd.DataFrame | None = None
        manifest: pd.DataFrame | None = None
        if req_codes:
            start = date_range[0] if date_range else "2010-01-01"
            end = date_range[1] if date_range else "2099-12-31"
            panel, manifest = self.load_pit_panel(
                req_codes,
                start=start,
                end=end,
                freq=freq,
                include_curve_features=include_curve_features,
                return_manifest=True,
            )
        else:
            manifest = self.get_feature_manifest(series_ids=[])

        return export_hypothesis_pack(assets, out_dir, pit_panel=panel, manifest_df=manifest)

    def export_excel_review(self, out_xlsx: Path | str) -> Path:
        assets = self._load_all_assets()
        cat_df = self.catalog_mgr.load_frame()
        return export_excel_review(assets, out_xlsx, catalog_df=cat_df)

    def export_bond_strategy_csv(
        self,
        out_dir: Path | str,
        *,
        series_ids: list[str] | None = None,
        start: str = "2010-01-01",
        end: str = "2099-12-31",
        include_curve_features: bool = False,
    ) -> dict[str, Path]:
        panel, manifest = self.load_pit_panel(
            series_ids,
            start=start,
            end=end,
            freq="daily",
            include_curve_features=include_curve_features,
            return_manifest=True,
        )
        return export_bond_strategy_csv(panel, manifest, out_dir)

    def stats(self) -> dict[str, Any]:
        """Quick summary across all four curated layers."""
        docs_pq = self.curated_dir / "docs" / "documents.parquet"
        chunks_pq = self.curated_dir / "chunks" / "chunks.parquet"
        assets = self._load_all_assets()
        cat_df = self.catalog_mgr.load_frame()
        main_assets = [a for a in assets if a.audit_status == "main"]
        return {
            "curated_dir": str(self.curated_dir),
            "documents": int(len(pd.read_parquet(docs_pq))) if docs_pq.is_file() else 0,
            "chunks": int(len(pd.read_parquet(chunks_pq))) if chunks_pq.is_file() else 0,
            "assets_total": len(assets),
            "assets_main": len(main_assets),
            "assets_factors": sum(1 for a in main_assets if a.asset_category == "factor"),
            "assets_methodologies": sum(1 for a in main_assets if a.asset_category == "methodology"),
            "assets_ready_for_test": sum(1 for a in assets if a.verification_status == "ready_for_test"),
            "assets_verified": sum(1 for a in assets if a.verification_status == "verified"),
            "catalog_indicators": int(len(cat_df)),
        }
