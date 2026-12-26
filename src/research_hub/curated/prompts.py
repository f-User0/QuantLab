"""Single Source of Truth loader for local LLM prompts (`configs/prompts/local_llm_prompts.yaml`).

Shared by `local_mlx.py`, `report_synthesizer.py`, `pipeline.py`, and the web backend
`/api/v1/prompts` endpoint so every local LLM call and UI inspection view reads from the
exact same versioned YAML registry.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import yaml

from research_hub.common.config import _find_project_root

REQUIRED_PROMPT_KEYS: tuple[str, ...] = (
    "chunk_text_clean",
    "stage_a_split_discover",
    "stage_b_concrete_factor",
    "stage_b_methodology",
    "formula_formalize",
)


@dataclass(frozen=True)
class PromptEntry:
    """Single versioned local LLM prompt definition."""

    key: str
    version: str
    name: str
    stage: str
    default_model: str
    max_tokens: int
    temperature: float
    description: str
    input_contract: str
    output_contract: str
    system_prompt: str

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class PromptRegistry:
    """Complete versioned registry loaded from `configs/prompts/local_llm_prompts.yaml`."""

    registry_version: str
    default_model: str
    updated_at: str
    description: str
    source_path: str
    prompts: dict[str, PromptEntry] = field(default_factory=dict)

    def get(self, key: str) -> PromptEntry:
        if key not in self.prompts:
            available = ", ".join(sorted(self.prompts.keys()))
            raise KeyError(f"Unknown prompt key '{key}'. Available keys: {available}")
        return self.prompts[key]

    def as_api_dict(self) -> dict[str, Any]:
        ordered_keys = [
            *REQUIRED_PROMPT_KEYS,
            *[k for k in sorted(self.prompts.keys()) if k not in REQUIRED_PROMPT_KEYS],
        ]
        items = [self.prompts[k].as_dict() for k in ordered_keys if k in self.prompts]
        return {
            "registry_version": self.registry_version,
            "default_model": self.default_model,
            "updated_at": self.updated_at,
            "description": self.description,
            "source_path": self.source_path,
            "prompt_count": len(items),
            "prompts": items,
            "prompts_by_key": {p["key"]: p for p in items},
        }


def default_registry_path(configs_dir: Path | str | None = None) -> Path:
    """Resolve the authoritative `configs/prompts/local_llm_prompts.yaml` path."""
    if configs_dir is not None:
        return Path(configs_dir) / "prompts" / "local_llm_prompts.yaml"
    root = _find_project_root(Path(__file__).resolve().parent)
    return root / "configs" / "prompts" / "local_llm_prompts.yaml"


def load_prompt_registry(path: Path | str | None = None) -> PromptRegistry:
    """Load and validate the unified local LLM prompt registry YAML."""
    resolved = Path(path) if path is not None else default_registry_path()
    if not resolved.is_file():
        raise FileNotFoundError(f"Local LLM prompt registry not found: {resolved}")

    raw = yaml.safe_load(resolved.read_text(encoding="utf-8")) or {}
    if not isinstance(raw, dict):
        raise ValueError(f"Invalid prompt registry YAML format: {resolved}")

    reg_ver = str(raw.get("registry_version") or "v6.1").strip()
    reg_model = str(raw.get("default_model") or "mlx-community/Qwen2.5-14B-Instruct-4bit").strip()
    updated_at = str(raw.get("updated_at") or "").strip()
    reg_desc = str(raw.get("description") or "").strip()

    raw_prompts = raw.get("prompts")
    if not isinstance(raw_prompts, dict):
        raise ValueError(f"Missing 'prompts' mapping in {resolved}")

    entries: dict[str, PromptEntry] = {}
    for key, cfg in raw_prompts.items():
        if not isinstance(cfg, dict):
            continue
        sys_prompt = str(cfg.get("system_prompt") or "").strip()
        if not sys_prompt:
            raise ValueError(f"Prompt '{key}' has empty system_prompt in {resolved}")
        entries[str(key)] = PromptEntry(
            key=str(cfg.get("key") or key).strip(),
            version=str(cfg.get("version") or reg_ver).strip(),
            name=str(cfg.get("name") or key).strip(),
            stage=str(cfg.get("stage") or "").strip(),
            default_model=str(cfg.get("default_model") or reg_model).strip(),
            max_tokens=int(cfg.get("max_tokens") or 2048),
            temperature=float(cfg.get("temperature", 0.0)),
            description=str(cfg.get("description") or "").strip(),
            input_contract=str(cfg.get("input_contract") or "").strip(),
            output_contract=str(cfg.get("output_contract") or "").strip(),
            system_prompt=sys_prompt,
        )

    missing = [k for k in REQUIRED_PROMPT_KEYS if k not in entries]
    if missing:
        raise ValueError(f"Prompt registry {resolved} missing required keys: {missing}")

    return PromptRegistry(
        registry_version=reg_ver,
        default_model=reg_model,
        updated_at=updated_at,
        description=reg_desc,
        source_path=str(resolved),
        prompts=entries,
    )


def get_prompt(key: str, path: Path | str | None = None) -> PromptEntry:
    """Return a single PromptEntry by key from the unified prompt registry."""
    return load_prompt_registry(path).get(key)


def export_registry_for_api(path: Path | str | None = None) -> dict[str, Any]:
    """Return a JSON-serializable registry payload for `/api/v1/prompts`."""
    return load_prompt_registry(path).as_api_dict()
