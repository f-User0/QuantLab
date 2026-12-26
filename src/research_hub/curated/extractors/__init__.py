"""LLM clients (cloud + local Apple Silicon MLX), variable normalizer, and ResearchAsset extractor."""

from research_hub.curated.extractors.asset_extractor import (
    PromptSpec,
    ResearchAssetExtractor,
    deduplicate_assets,
    load_prompt_spec,
    load_spot_bond_golden_items,
    verify_quote_in_text,
)
from research_hub.curated.extractors.deduplicator import (
    deduplicate_research_assets,
    deduplicate_source_documents,
    normalize_asset_title,
    normalize_report_title,
)
from research_hub.curated.extractors.llm_client import LLMClient, LLMError, Usage
from research_hub.curated.extractors.local_mlx import (
    DEFAULT_LOCAL_MODEL,
    LocalMlxClient,
    LocalPerfStats,
    clean_noisy_chunk_with_local_llm,
    default_local_model_id,
    local_llm_status,
    warmup_local_model,
)
from research_hub.curated.extractors.report_synthesizer import (
    DEFAULT_V4_MODEL,
    ReportSynthesizer,
    SynthesisPromptSpec,
    build_stage_a_digest,
    evaluate_memo_quality,
    extract_empirical_figures_from_pdf,
    gather_cross_page_evidence,
    load_synthesis_prompt,
)
from research_hub.curated.extractors.variable_normalizer import (
    build_reproduction_data_spec,
    compute_data_readiness,
    normalize_inputs,
    normalize_tenor,
    normalize_tenor_pair,
    to_edb_query_variable,
)

__all__ = [
    "DEFAULT_LOCAL_MODEL",
    "DEFAULT_V4_MODEL",
    "LLMClient",
    "LLMError",
    "LocalMlxClient",
    "LocalPerfStats",
    "PromptSpec",
    "ReportSynthesizer",
    "ResearchAssetExtractor",
    "SynthesisPromptSpec",
    "Usage",
    "build_reproduction_data_spec",
    "build_stage_a_digest",
    "clean_noisy_chunk_with_local_llm",
    "compute_data_readiness",
    "deduplicate_assets",
    "deduplicate_research_assets",
    "deduplicate_source_documents",
    "default_local_model_id",
    "evaluate_memo_quality",
    "extract_empirical_figures_from_pdf",
    "gather_cross_page_evidence",
    "load_prompt_spec",
    "load_spot_bond_golden_items",
    "load_synthesis_prompt",
    "local_llm_status",
    "normalize_asset_title",
    "normalize_inputs",
    "normalize_report_title",
    "normalize_tenor",
    "normalize_tenor_pair",
    "to_edb_query_variable",
    "verify_quote_in_text",
    "warmup_local_model",
]
