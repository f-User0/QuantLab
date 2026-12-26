"""Pillar 3 four-layer strongly typed schemas with end-to-end lineage."""

from __future__ import annotations

import math
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator

from research_hub.common.contracts import PublishPrecision, SourceType

ParseTier = Literal["tier1_native", "tier1_table", "tier2a_ocr", "tier2b_vlm", "text_direct"]
SourceModality = Literal["prose", "table", "ocr_image", "vlm_figure", "transcript", "html_text"]
AssetCategory = Literal["factor", "methodology"]
AssetType = Literal[
    "hypothesis",
    "factor",
    "methodology",
    "signal_rule",
    "strategy",
    "view",
    "transmission_chain",
]
AssetGranularity = Literal["micro_heuristic", "single_factor", "composite_model", "full_strategy"]
AssetDomain = Literal[
    "technical_analysis",
    "high_freq",
    "rates_bond",
    "credit_bond",
    "macro",
    "equity",
    "futures",
    "multi_asset",
    "other",
]
HorizonFreq = Literal[
    "tick",
    "1m",
    "5m",
    "15m",
    "1h",
    "daily",
    "weekly",
    "monthly",
    "quarterly",
    "event",
    "unknown",
]
ExpectedDirection = Literal[
    "positive",
    "negative",
    "mean_reverting",
    "momentum",
    "nonlinear",
    "regime_dependent",
    "neutral",
    "unknown",
]
FaithfulnessStatus = Literal["code_verified", "vlm_verified", "rule_verified", "pending_human", "n/a"]
AuditStatus = Literal["main", "review_queue", "pending_human"]
VerificationStatus = Literal["untested", "ready_for_test", "verified", "falsified", "archived"]


# ---------------------------------------------------------------------------
# Layer 1: CleanedDocument
# ---------------------------------------------------------------------------


class PageMapEntry(BaseModel):
    pdf_page: int
    report_page: str = ""
    char_start: int = 0
    char_end: int = 0
    parse_tier: ParseTier = "tier1_native"
    text_chars: int = 0
    drawing_count: int = 0
    image_count: int = 0
    is_vector_heavy: bool = False
    is_multicolumn: bool = False
    has_table_anchor: bool = False


class ExtractedTable(BaseModel):
    table_id: str
    pdf_page: int = 0
    report_page: str = ""
    caption: str = ""
    headers: list[str] = Field(default_factory=list)
    rows: list[list[str]] = Field(default_factory=list)
    markdown: str = ""
    parse_tier: ParseTier = "tier1_table"


class ExtractedFigure(BaseModel):
    figure_id: str
    pdf_page: int = 0
    report_page: str = ""
    caption: str = ""
    figure_type: str = "image"  # chart | kline | formula | table_image | image
    ocr_text: str = ""
    vlm_summary: str = ""
    latex_formula: str = ""
    image_sha256: str = ""
    parse_tier: ParseTier = "tier2a_ocr"
    skipped_reason: str = ""


class CleaningAudit(BaseModel):
    trad_to_simp_applied: bool = False
    dedup_paragraphs_removed: int = 0
    boilerplate_lines_removed: int = 0
    content_preserved: bool = True
    tier_counts: dict[str, int] = Field(default_factory=dict)
    parse_ms: float = 0.0
    warnings: list[str] = Field(default_factory=list)


class CleanedDocument(BaseModel):
    """Layer 1: Normalized, deduplicated document with full provenance & PIT anchors."""

    doc_id: str
    raw_id: str
    source_type: SourceType
    source_id: str
    source_name: str = ""
    title: str
    author_or_org: str = ""
    canonical_url: str = ""
    publish_datetime: str = ""
    publish_date: str = ""
    publish_precision: PublishPrecision = "unknown"
    event_date: str = ""
    available_datetime: str = ""
    content_sha256: str
    body_sha256: str = ""
    dedup_group_id: str = ""
    body_markdown: str
    page_count: int = 1
    page_map: list[PageMapEntry] = Field(default_factory=list)
    tables: list[ExtractedTable] = Field(default_factory=list)
    figures: list[ExtractedFigure] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    curated_md_rel_path: str = ""
    raw_rel_path: str = ""
    pipeline_version: str = "m3-clean-v1"
    cleaning_audit: CleaningAudit = Field(default_factory=CleaningAudit)
    cleaned_at: str = ""


# ---------------------------------------------------------------------------
# Layer 2: DocumentChunk
# ---------------------------------------------------------------------------


class DocumentChunk(BaseModel):
    """Layer 2: Section-aware, table/formula-safe chunk for RAG & extraction."""

    chunk_id: str
    doc_id: str
    raw_id: str
    source_type: SourceType
    source_id: str
    title: str = ""
    publish_datetime: str = ""
    chunk_index: int
    section_path: str = ""
    pdf_page: int = 0
    report_page: str = ""
    char_start: int = 0
    char_end: int = 0
    source_modality: SourceModality = "prose"
    text: str
    token_est: int = 0
    contains_table: bool = False
    contains_formula: bool = False
    contains_figure: bool = False


# ---------------------------------------------------------------------------
# Layer 3: ResearchAsset (Verifiable Hypothesis / Factor / Methodology Hub)
# ---------------------------------------------------------------------------


class RequiredInput(BaseModel):
    raw_name: str
    canonical_name: str = ""
    indicator_code: str = ""
    frequency: str = ""
    matched_in_catalog: bool = False
    source_hint: str = ""


LocalAvailability = Literal["available_in_hub", "partial", "need_external"]


class ReproductionDataReq(BaseModel):
    """Structured data requirement for reproducing & testing a hypothesis/factor."""

    data_name: str
    category: str = ""  # market_ohlcv | high_freq_tick | rates_yield | macro_indicator | policy_text | orderbook | fundamental
    frequency: str = "daily"
    required_fields: list[str] = Field(default_factory=list)
    min_history: str = ""
    local_availability: LocalAvailability = "need_external"
    notes: str = ""


class IndicatorExplanation(BaseModel):
    """Per-symbol/indicator definition for publication-grade research memos."""

    symbol: str = ""
    name: str
    formula_or_desc: str
    unit_or_freq: str = ""


class EmpiricalMetric(BaseModel):
    """Verbatim empirical backtest metric reported in the source research report."""

    metric_name: str
    value: str
    benchmark_or_group: str = ""
    note: str = ""


class EmpiricalFigure(BaseModel):
    """Extracted empirical chart image cropped from the source PDF report."""

    rel_path: str  # strict relative POSIX path under DATA_ROOT, e.g. curated/assets/figures/<asset_id>/fig_p12_1.png
    caption: str = ""
    pdf_page: int = 0
    report_page: str = ""
    width: int = 0
    height: int = 0


class EvidenceQuote(BaseModel):
    doc_id: str
    raw_id: str = ""
    chunk_id: str = ""
    title: str = ""
    source_id: str = ""
    canonical_url: str = ""
    publish_datetime: str = ""
    pdf_page: int = 0
    report_page: str = ""
    char_start: int = 0
    char_end: int = 0
    source_modality: SourceModality = "prose"
    quote: str
    context_text: str = ""


class ExtractorMeta(BaseModel):
    extractor_type: Literal["llm", "local_mlx", "v4_synthesizer", "v5_synthesizer", "v6_synthesizer", "rule", "golden_seed", "hybrid"] = "rule"
    model: str = ""
    prompt_version: str = ""
    cache_key: str = ""


class BacktestRef(BaseModel):
    project: str
    run_id: str
    recorded_at: str
    status: VerificationStatus
    metrics: dict[str, Any] = Field(default_factory=dict)
    report_ref: str = ""
    notes: str = ""


class ResearchAsset(BaseModel):
    """Layer 3: Verifiable hypothesis, factor, methodology, signal rule, strategy, or view."""

    asset_id: str
    canonical_asset_id: str = ""
    asset_category: AssetCategory = "factor"
    methodology_subtype: str = ""
    factor_subtype: str = ""
    asset_type: AssetType
    granularity: AssetGranularity = "single_factor"
    domain: AssetDomain = "rates_bond"
    horizon_and_freq: HorizonFreq = "daily"
    target_assets: list[str] = Field(default_factory=list)

    @model_validator(mode="before")
    @classmethod
    def _infer_v5_category_fields(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data
        out = dict(data)
        for sub_key in ("methodology_subtype", "factor_subtype"):
            sv = out.get(sub_key)
            if sv is None or (isinstance(sv, float) and math.isnan(sv)):
                out[sub_key] = ""
        raw_cat = out.get("asset_category")
        if (
            raw_cat is None
            or (isinstance(raw_cat, float) and math.isnan(raw_cat))
            or (isinstance(raw_cat, str) and not raw_cat.strip())
        ):
            if str(out.get("asset_type") or "").strip() == "methodology" or str(out.get("methodology_subtype") or "").strip():
                out["asset_category"] = "methodology"
            else:
                out["asset_category"] = "factor"
        return out

    title: str
    subtitle: str = ""
    phenomenon_or_factor: str = ""
    summary: str = ""
    core_hypothesis: str = ""
    hypothesis_rationale: str = ""
    validation_method: str = ""
    method_overview: str = ""
    formula_latex: str = ""
    indicator_explanations: list[IndicatorExplanation] = Field(default_factory=list)
    construction_steps: list[str] = Field(default_factory=list)
    empirical_summary: str = ""
    empirical_sample_period: str = ""
    empirical_universe: str = ""
    empirical_metrics: list[EmpiricalMetric] = Field(default_factory=list)
    empirical_figures: list[EmpiricalFigure] = Field(default_factory=list)
    applicable_markets_and_regimes: str = ""
    is_asset_agnostic: bool = False
    asset_applicability_note: str = ""
    reproduction_data_spec: list[ReproductionDataReq] = Field(default_factory=list)
    inputs_required: list[RequiredInput] = Field(default_factory=list)
    formula_or_logic: str = ""
    missing_params: list[str] = Field(default_factory=list)
    expected_direction: ExpectedDirection = "unknown"
    applicable_regime: str = ""
    failure_conditions: str = ""

    # Lineage & Audit
    evidence_quotes: list[EvidenceQuote] = Field(default_factory=list)
    publish_datetime: str = ""
    faithfulness_status: FaithfulnessStatus = "pending_human"
    audit_status: AuditStatus = "pending_human"
    reject_reason: str = ""
    confidence: float = 0.0
    extractor_meta: ExtractorMeta = Field(default_factory=ExtractorMeta)

    # Verification lifecycle & data readiness
    verification_status: VerificationStatus = "untested"
    data_readiness_score: float = 0.0
    member_titles: list[str] = Field(default_factory=list)
    merged_from_ids: list[str] = Field(default_factory=list)
    source_report_count: int = 1
    tags: list[str] = Field(default_factory=list)
    backtest_refs: list[BacktestRef] = Field(default_factory=list)
    created_at: str = ""
    updated_at: str = ""


# ---------------------------------------------------------------------------
# Layer 4: IndicatorMeta & PitFeatureRow
# ---------------------------------------------------------------------------


class IndicatorMeta(BaseModel):
    """Unified indicator catalog record enriching downstream feature manifests."""

    series_id: str
    canonical_name: str
    aliases: list[str] = Field(default_factory=list)
    source_system: str = "wind"
    frequency: str = "daily"  # daily | weekly | monthly | quarterly | event | high_freq
    economic_group: str = ""
    bond_tenor: str = ""
    unit: str = ""
    availability_lag_bdays: int = 0
    release_calendar_rule: str = ""
    timezone_shift_bdays: int = 0
    is_target_candidate: bool = False
    description: str = ""


class PitFeatureRow(BaseModel):
    """Strict Point-in-Time low/event frequency feature observation."""

    series_id: str
    obs_date: str  # YYYY-MM-DD (economic period or observation date)
    available_datetime: str  # YYYY-MM-DDTHH:MM:SS+08:00 or YYYY-MM-DD (first observable PIT)
    value: float
    frequency: str = "daily"
    source_id: str = ""
    raw_id: str = ""
    doc_id: str = ""
    revision_seq: int = 1


class HighFreqRow(BaseModel):
    """High-frequency / intraday bar or quote feature row."""

    dataset: str
    symbol: str
    event_ts: str  # ISO-8601 timestamp
    available_ts: str  # ISO-8601 PIT timestamp
    open: float | None = None
    high: float | None = None
    low: float | None = None
    close: float | None = None
    volume: float | None = None
    bid: float | None = None
    ask: float | None = None
    extra_json: str = "{}"
    raw_id: str = ""
