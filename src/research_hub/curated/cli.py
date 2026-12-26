"""Typer CLI sub-app for Pillar 3 (`rhub curated ...`)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

import typer

from research_hub.common.config import load_config
from research_hub.curated.cleaners.pdf_parser import (
    PdfParserConfig,
    benchmark_pdf_directory,
)
from research_hub.curated.db_sync import sync_curated_to_unified_db
from research_hub.curated.extractors.asset_extractor import load_spot_bond_golden_items
from research_hub.curated.extractors.formula_enricher import enrich_missing_formulas
from research_hub.curated.extractors.local_mlx import (
    default_local_model_id,
    local_llm_status,
    warmup_local_model,
)
from research_hub.curated.extractors.shard_merger import (
    merge_asset_shards,
    rank_high_frequency_document_queue,
)
from research_hub.curated.features.indicator_catalog import (
    IndicatorCatalogManager,
    build_builtin_policy_indicators,
    import_wind_indicators_csv,
)
from research_hub.curated.features.pit_builder import PitFeatureStore, refresh_duckdb_views
from research_hub.curated.pipeline import CuratedPipeline
from research_hub.curated.sdk import ResearchHub

app = typer.Typer(
    name="curated",
    help="Pillar 3: Tiered PDF/Text cleaning, local MLX extraction, verifiable ResearchAssets, PIT features & exports.",
    no_args_is_help=True,
    context_settings={"max_content_width": 120},
)

local_llm_app = typer.Typer(
    name="local-llm",
    help="Manage and benchmark local Apple Silicon MLX models.",
    no_args_is_help=True,
)
app.add_typer(local_llm_app, name="local-llm")


@local_llm_app.command("status")
def cmd_local_llm_status(
    model: Optional[str] = typer.Option(None, "--model", help="HuggingFace MLX model ID"),
) -> None:
    """Check local MLX Metal GPU runtime and cached model weights."""
    typer.echo(json.dumps(local_llm_status(model), ensure_ascii=False, indent=2))


@local_llm_app.command("warmup")
def cmd_local_llm_warmup(
    model: Optional[str] = typer.Option(
        None,
        "--model",
        help="HuggingFace/ModelScope MLX model ID (default: mlx-community/Qwen2.5-7B-Instruct-4bit)",
    ),
    source: str = typer.Option(
        "auto",
        "--source",
        help="Download source when not cached: auto (ModelScope first) | modelscope | huggingface",
    ),
) -> None:
    """Download/load the local MLX model into Metal GPU and run a JSON speed benchmark."""
    res = warmup_local_model(model or default_local_model_id(), source=source)
    typer.echo(json.dumps(res, ensure_ascii=False, indent=2))


@app.command("clean")
def cmd_clean(
    pdf_dir: Optional[Path] = typer.Option(None, "--pdf-dir", help="Directly clean a local folder of PDFs"),
    source_type: Optional[str] = typer.Option(None, "--source-type", help="Filter Pillar 2 raw records by source_type"),
    source_id: Optional[str] = typer.Option(None, "--source-id", help="Comma-separated source_id filter"),
    since: Optional[str] = typer.Option(None, "--since", help="Only process raw records ingested since ISO date"),
    limit: Optional[int] = typer.Option(None, "--limit", help="Max raw records to process"),
    enable_ocr: bool = typer.Option(False, "--enable-ocr", help="Enable Tier 2A RapidOCR on scanned/garbled pages"),
    data_root: Optional[Path] = typer.Option(None, "--data-root", help="Override DATA_ROOT"),
) -> None:
    """Run Layer 1 + Layer 2 cleaning & chunking (from Pillar 2 RawStore or a local PDF directory)."""
    cfg = load_config(data_root=data_root)
    cfg.etl.pdf_enable_ocr = enable_ocr
    pipe = CuratedPipeline(cfg)
    try:
        if pdf_dir is not None:
            docs = [pipe.pdf_parser.parse(p, title=p.stem) for p in sorted(pdf_dir.glob("*.pdf"))]
            res = pipe.ingest_cleaned_documents(docs)
            typer.echo(json.dumps(res, ensure_ascii=False, indent=2))
            return

        from research_hub.raw_store.store import RawStore

        raw_store = RawStore(cfg)
        st = [x.strip() for x in source_type.split(",") if x.strip()] if source_type else None
        sid = [x.strip() for x in source_id.split(",") if x.strip()] if source_id else None
        res = pipe.run_clean_from_raw_store(
            raw_store,
            source_types=st,  # type: ignore[arg-type]
            source_ids=sid,
            since=since,
            limit=limit,
        )
        typer.echo(json.dumps(res, ensure_ascii=False, indent=2))
    finally:
        pipe.close()


@app.command("extract")
def cmd_extract(
    prompt: str = typer.Option("technical_highfreq_v1", "--prompt", help="Prompt YAML name in configs/prompts/"),
    mode: str = typer.Option("rule", "--mode", help="Extraction mode: rule | local_mlx | llm | hybrid"),
    model: Optional[str] = typer.Option(None, "--model", help="Override LLM/MLX model ID"),
    max_chunks: Optional[int] = typer.Option(None, "--max-chunks", help="Max recalled chunks to process"),
    source_type: Optional[str] = typer.Option(None, "--source-type", help="Comma-separated source_type filter (e.g. report)"),
    source_id: Optional[str] = typer.Option(None, "--source-id", help="Comma-separated source_id filter (e.g. fxbaogao_legacy)"),
    workers: int = typer.Option(6, "--workers", help="Concurrent cloud LLM workers"),
    data_root: Optional[Path] = typer.Option(None, "--data-root", help="Override DATA_ROOT"),
) -> None:
    """Run Layer 3 verifiable ResearchAsset extraction over cleaned chunks."""
    cfg = load_config(data_root=data_root)
    pipe = CuratedPipeline(cfg)
    try:
        st_list = [x.strip() for x in source_type.split(",") if x.strip()] if source_type else None
        sid_list = [x.strip() for x in source_id.split(",") if x.strip()] if source_id else None
        res = pipe.run_extract_assets(
            prompt_name=prompt,
            mode=mode,  # type: ignore[arg-type]
            model=model,
            workers=workers,
            max_chunks=max_chunks,
            source_types=st_list,
            source_ids=sid_list,
        )
        typer.echo(json.dumps(res, ensure_ascii=False, indent=2))
    finally:
        pipe.close()


@app.command("synthesize", epilog="Option reference: --max-factors-per-doc accepts up to 15 factors per document.")
def cmd_synthesize(
    doc_ids: Optional[str] = typer.Option(None, "--doc-ids", help="Comma-separated doc_id list to synthesize"),
    source_type: Optional[str] = typer.Option(None, "--source-type", help="Comma-separated source_type filter"),
    source_id: Optional[str] = typer.Option(None, "--source-id", help="Comma-separated source_id filter"),
    limit: Optional[int] = typer.Option(None, "--limit", help="Max documents to synthesize"),
    prompt: str = typer.Option(
        "local_llm_prompts",
        "--prompt",
        help="Synthesis prompt YAML name in configs/prompts/ (default: local_llm_prompts)",
    ),
    max_factors_per_doc: int = typer.Option(
        8,
        "--max-factors-per-doc",
        min=1,
        max=15,
        help="Max atomic factors to extract per research report (1-15)",
    ),
    model: str = typer.Option(
        "mlx-community/Qwen2.5-14B-Instruct-4bit",
        "--model",
        help="Local MLX model ID for two-stage whole-report synthesis",
    ),
    replace_existing: bool = typer.Option(
        False,
        "--replace-existing",
        help="Replace existing assets store instead of merging into prior assets",
    ),
    extract_figures: bool = typer.Option(
        True,
        "--figures/--no-figures",
        help="Extract empirical backtest chart PNGs from source PDFs",
    ),
    output_shard: Optional[Path] = typer.Option(
        None,
        "--output-shard",
        help="Write synthesized assets to an isolated JSONL shard without mutating the main catalog",
    ),
    data_root: Optional[Path] = typer.Option(None, "--data-root", help="Override DATA_ROOT"),
) -> None:
    """Run v5 whole-report two-stage split synthesis (factor vs methodology) + figure cropping + gate + dedup."""
    cfg = load_config(data_root=data_root)
    pipe = CuratedPipeline(cfg)
    try:
        did_list = [x.strip() for x in doc_ids.split(",") if x.strip()] if doc_ids else None
        st_list = [x.strip() for x in source_type.split(",") if x.strip()] if source_type else None
        sid_list = [x.strip() for x in source_id.split(",") if x.strip()] if source_id else None
        res = pipe.run_synthesize_reports(
            doc_ids=did_list,
            source_types=st_list,
            source_ids=sid_list,
            limit=limit,
            prompt_name=prompt,
            max_factors_per_doc=max_factors_per_doc,
            model=model,
            replace_existing=replace_existing,
            extract_figures=extract_figures,
            output_shard=output_shard,
        )
        typer.echo(json.dumps(res, ensure_ascii=False, indent=2))
    finally:
        pipe.close()


@app.command("merge-shards")
def cmd_merge_shards(
    shards_dir: Optional[Path] = typer.Option(None, "--shards-dir", help="Directory containing isolated shard JSONL files"),
    no_archive: bool = typer.Option(False, "--no-archive", help="Keep successfully merged shard files in place"),
    no_katex_check: bool = typer.Option(False, "--no-katex-check", help="Skip the optional Node/KaTeX batch validation"),
    data_root: Optional[Path] = typer.Option(None, "--data-root", help="Override DATA_ROOT"),
) -> None:
    """Merge isolated synthesis shards into the curated stores and unified catalog."""
    cfg = load_config(data_root=data_root)
    res = merge_asset_shards(
        cfg.curated_dir,
        cfg.catalog_db_path,
        shards_dir,
        archive_merged=not no_archive,
        run_katex_check=not no_katex_check,
    )
    typer.echo(json.dumps(res, ensure_ascii=False, indent=2))


@app.command("hf-queue")
def cmd_hf_queue(
    limit: int = typer.Option(100, "--limit", min=1, help="Maximum documents to return"),
    format: str = typer.Option("json", "--format", case_sensitive=False, help="Output format: json or text"),
    data_root: Optional[Path] = typer.Option(None, "--data-root", help="Override DATA_ROOT"),
) -> None:
    """Show high-frequency, microstructure and technical reports awaiting synthesis."""
    cfg = load_config(data_root=data_root)
    rows = rank_high_frequency_document_queue(cfg.curated_dir, limit=limit)
    fmt = format.lower()
    if fmt not in {"json", "text"}:
        raise typer.BadParameter("format must be json or text", param_hint="--format")
    if fmt == "text":
        for row in rows:
            typer.echo(
                f"{row['doc_id']}\t{row['raw_id']}\t{row['source_type']}\t{row['source_id']}\t"
                f"{row['page_count']}\t{row['char_count']}\t{row['hf_score']}\t{row['title']}"
            )
    else:
        typer.echo(json.dumps(rows, ensure_ascii=False, indent=2))


@app.command("dedup")
def cmd_dedup(
    data_root: Optional[Path] = typer.Option(None, "--data-root", help="Override DATA_ROOT"),
) -> None:
    """Run standalone cross-report multi-signal deduplication and write dedup_report.json."""
    cfg = load_config(data_root=data_root)
    pipe = CuratedPipeline(cfg)
    try:
        report = pipe.run_dedup_assets()
        typer.echo(json.dumps(report, ensure_ascii=False, indent=2))
    finally:
        pipe.close()


@app.command("sync-db")
def cmd_sync_db(
    data_root: Optional[Path] = typer.Option(None, "--data-root", help="Override DATA_ROOT"),
) -> None:
    """Synchronize curated documents & research assets into the unified SQLite catalog.db."""
    cfg = load_config(data_root=data_root)
    res = sync_curated_to_unified_db(cfg)
    typer.echo(json.dumps(res, ensure_ascii=False, indent=2))


@app.command("reclassify-and-clean")
def cmd_reclassify_and_clean(
    data_root: Optional[Path] = typer.Option(None, "--data-root", help="Override DATA_ROOT"),
) -> None:
    """Batch-apply v6 deterministic reclassification, template-leak & umbrella guards, dedup and DB sync."""
    cfg = load_config(data_root=data_root)
    pipe = CuratedPipeline(cfg)
    try:
        res = pipe.run_reclassify_and_clean()
        typer.echo(json.dumps(res, ensure_ascii=False, indent=2))
    finally:
        pipe.close()


@app.command("enrich-formulas")
def cmd_enrich_formulas(
    only_missing: bool = typer.Option(
        True,
        "--only-missing/--all",
        help="Only formalize assets currently missing `formula_latex` (default: --only-missing)",
    ),
    category: str = typer.Option(
        "all",
        "--category",
        help="Filter target category: all | factor | methodology",
    ),
    asset_ids: Optional[str] = typer.Option(
        None,
        "--asset-ids",
        help="Optional comma-separated asset_id list to enrich",
    ),
    model: str = typer.Option(
        "mlx-community/Qwen2.5-14B-Instruct-4bit",
        "--model",
        help="Local MLX model ID for formula formalization",
    ),
    limit: int = typer.Option(
        0,
        "--limit",
        help="Max assets to process (0 = no limit)",
    ),
    data_root: Optional[Path] = typer.Option(None, "--data-root", help="Override DATA_ROOT"),
) -> None:
    """Formalize missing `formula_latex` & synchronized symbol explanations via local MLX + sync catalog.db."""
    cfg = load_config(data_root=data_root)
    ids_list = [x.strip() for x in (asset_ids or "").split(",") if x.strip()] or None
    res = enrich_missing_formulas(
        cfg,
        only_missing=only_missing,
        category=category,
        asset_ids=ids_list,
        model=model,
        limit=limit,
    )
    typer.echo(json.dumps(res, ensure_ascii=False, indent=2))


@app.command("build-features")
def cmd_build_features(
    wind_catalog_csv: Optional[Path] = typer.Option(None, "--wind-catalog-csv", help="Import api_wind_indicators_all.csv"),
    wind_date_csv: Optional[Path] = typer.Option(None, "--wind-date-csv", help="Import api_wind_date.csv trading calendar"),
    include_policy: bool = typer.Option(True, "--include-policy/--no-policy", help="Score Layer 1 policy docs into Layer 4"),
    data_root: Optional[Path] = typer.Option(None, "--data-root", help="Override DATA_ROOT"),
) -> None:
    """Build Layer 4 IndicatorCatalog, PIT Parquet features, and refresh DuckDB views."""
    cfg = load_config(data_root=data_root)
    pipe = CuratedPipeline(cfg)
    out: dict[str, object] = {}
    try:
        cat_mgr = IndicatorCatalogManager(cfg.curated_dir)
        metas = build_builtin_policy_indicators()
        if wind_catalog_csv is not None:
            metas.extend(import_wind_indicators_csv(wind_catalog_csv))
        cat_mgr.save(metas)
        out["catalog_count"] = len(cat_mgr.load())

        if wind_date_csv is not None:
            PitFeatureStore(cfg.curated_dir).save_trading_calendar(wind_date_csv)
            out["trading_calendar"] = "saved"

        if include_policy:
            out["policy"] = pipe.run_build_policy_features()
        refresh_duckdb_views(cfg.curated_dir)
        typer.echo(json.dumps(out, ensure_ascii=False, indent=2))
    finally:
        pipe.close()


@app.command("query-assets")
def cmd_query_assets(
    category: Optional[str] = typer.Option(None, "--category", help="Filter by top-level category: factor | methodology"),
    domain: Optional[str] = typer.Option(None, "--domain"),
    asset_type: Optional[str] = typer.Option(None, "--type"),
    status: Optional[str] = typer.Option(None, "--status"),
    keyword: Optional[str] = typer.Option(None, "--keyword"),
    data_root: Optional[Path] = typer.Option(None, "--data-root"),
) -> None:
    """Query curated ResearchAssets from the CLI."""
    cfg = load_config(data_root=data_root)
    hub = ResearchHub.open(cfg.curated_dir)
    df = hub.query_assets(
        asset_category=category,
        domain=domain,
        asset_type=asset_type,
        verification_status=status,
        keyword=keyword,
        as_dataframe=True,
    )
    if df.empty:
        typer.echo("No matching research assets found.")
    else:
        typer.echo(df.to_string(index=False))


@app.command("export")
def cmd_export(
    kind: str = typer.Option("excel-review", "--kind", help="excel-review | hypothesis-pack | bond-strategy-csv"),
    out: Path = typer.Option(..., "--out", help="Output file (for excel-review) or directory"),
    asset_ids: Optional[str] = typer.Option(None, "--asset-ids", help="Comma-separated asset IDs for hypothesis-pack"),
    data_root: Optional[Path] = typer.Option(None, "--data-root"),
) -> None:
    """Export curated data in review Excel, hypothesis experiment pack, or bond-strategy CSV format."""
    cfg = load_config(data_root=data_root)
    hub = ResearchHub.open(cfg.curated_dir)
    if kind == "excel-review":
        path = hub.export_excel_review(out)
        typer.echo(f"Exported Excel review workbook: {path}")
    elif kind == "hypothesis-pack":
        ids = [x.strip() for x in (asset_ids or "").split(",") if x.strip()]
        if not ids:
            ids = [a.asset_id for a in hub.query_assets()]  # type: ignore[union-attr]
        res = hub.export_hypothesis_pack(ids, out)
        typer.echo(json.dumps({k: str(v) for k, v in res.items()}, ensure_ascii=False, indent=2))
    elif kind == "bond-strategy-csv":
        res = hub.export_bond_strategy_csv(out)
        typer.echo(json.dumps({k: str(v) for k, v in res.items()}, ensure_ascii=False, indent=2))
    else:
        raise typer.BadParameter(f"Unknown export kind: {kind}")


@app.command("benchmark-pdfs")
def cmd_benchmark_pdfs(
    pdf_dir: Path = typer.Option(..., "--pdf-dir", help="Directory containing PDF research reports"),
    golden_xlsx: Optional[Path] = typer.Option(None, "--golden-xlsx", help="Optional golden factor Excel workbook"),
    enable_tables: bool = typer.Option(True, "--tables/--no-tables", help="Enable Tier 1 targeted table extraction"),
    enable_ocr: bool = typer.Option(False, "--enable-ocr", help="Enable Tier 2A RapidOCR"),
) -> None:
    """Run tiered PDF speed, deduplication, dual-page, and golden recall benchmark."""
    golden = load_spot_bond_golden_items(golden_xlsx) if golden_xlsx is not None else None
    report = benchmark_pdf_directory(
        pdf_dir,
        golden_items=golden,
        config=PdfParserConfig(enable_tables=enable_tables, enable_ocr=enable_ocr),
    )
    typer.echo(json.dumps(report, ensure_ascii=False, indent=2))
