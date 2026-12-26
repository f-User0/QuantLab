"""Local Apple Silicon MLX LLM client & optional noisy-text deep cleaner.

Designed for Mac Studio (Apple M3 Ultra / Metal GPU) to run local 4-bit quantized
models (default: `mlx-community/Qwen2.5-7B-Instruct-4bit`, overridable via
`RHUB_LOCAL_LLM_MODEL`) with the exact same `call_json` interface and SQLite SHA-256
idempotent cache as `LLMClient`. Also supports `LOCAL_LLM_BASE_URL` for local
OpenAI-compatible servers (`mlx_lm.server` / `ollama`).
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

import requests

from research_hub.curated.extractors.llm_client import LLMError, Usage

DEFAULT_LOCAL_MODEL = "mlx-community/Qwen2.5-7B-Instruct-4bit"

_MODEL_CACHE_LOCK = threading.Lock()
_LOADED_MODELS: dict[str, tuple[Any, Any]] = {}


def default_local_model_id() -> str:
    return os.environ.get("RHUB_LOCAL_LLM_MODEL", DEFAULT_LOCAL_MODEL).strip() or DEFAULT_LOCAL_MODEL


@dataclass
class LocalPerfStats:
    calls: int = 0
    cache_hits: int = 0
    gen_calls: int = 0
    prompt_tokens: int = 0
    gen_tokens: int = 0
    total_sec: float = 0.0
    load_sec: float = 0.0
    model: str = ""
    backend: str = "mlx_inprocess"

    @property
    def avg_tok_per_sec(self) -> float:
        return round(self.gen_tokens / self.total_sec, 2) if self.total_sec > 0 else 0.0

    def as_dict(self) -> dict[str, Any]:
        return {
            "model": self.model,
            "backend": self.backend,
            "calls": self.calls,
            "cache_hits": self.cache_hits,
            "gen_calls": self.gen_calls,
            "prompt_tokens": self.prompt_tokens,
            "gen_tokens": self.gen_tokens,
            "total_sec": round(self.total_sec, 3),
            "load_sec": round(self.load_sec, 3),
            "avg_tok_per_sec": self.avg_tok_per_sec,
        }


def _strip_reasoning_and_fences(raw: str) -> str:
    text = (raw or "").strip()
    # Strip <think>...</think> blocks if using Qwen3 reasoning checkpoints
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL).strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if len(lines) >= 2:
            text = "\n".join(lines[1:])
        if "```" in text:
            text = text.rsplit("```", 1)[0]
    return text.strip()


def _extract_json_dict(raw: str) -> dict[str, Any] | None:
    cleaned = _strip_reasoning_and_fences(raw)
    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass

    # Try locating outermost balanced {...} object
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start >= 0 and end > start:
        candidate = cleaned[start : end + 1]
        try:
            parsed = json.loads(candidate)
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            # Minor trailing-comma cleanup
            fixed = re.sub(r",\s*([}\]])", r"\1", candidate)
            try:
                parsed = json.loads(fixed)
                if isinstance(parsed, dict):
                    return parsed
            except json.JSONDecodeError:
                pass
    return None


def _modelscope_cache_dir(model_id: str) -> Path:
    return Path.home() / ".cache" / "modelscope" / "hub" / model_id


def resolve_local_model_path(model_id: str) -> Path | None:
    """Return local directory path if weights already exist in local dir or ModelScope cache."""
    direct = Path(model_id).expanduser()
    if direct.is_dir() and any(direct.glob("*.safetensors")):
        return direct
    ms_dir = _modelscope_cache_dir(model_id)
    if ms_dir.is_dir():
        st = list(ms_dir.glob("*.safetensors"))
        if st and sum(p.stat().st_size for p in st) > 100_000_000:
            return ms_dir
    return None


def download_model_from_modelscope(
    model_id: str,
    *,
    workers: int = 8,
) -> Path:
    """Fast multi-range download of an MLX model repo from ModelScope into ~/.cache/modelscope/hub/."""
    from concurrent.futures import ThreadPoolExecutor

    dest = _modelscope_cache_dir(model_id)
    dest.mkdir(parents=True, exist_ok=True)
    api_url = f"https://modelscope.cn/api/v1/models/{model_id}/repo/files"
    resp = requests.get(api_url, timeout=30)
    resp.raise_for_status()
    files = resp.json().get("Data", {}).get("Files", [])
    if not files:
        raise RuntimeError(f"ModelScope repo empty or not found: {model_id}")

    base_resolve = f"https://modelscope.cn/models/{model_id}/resolve/master"

    def _download_small(name: str, expected_size: int) -> None:
        out_p = dest / name
        if out_p.is_file() and (expected_size <= 0 or out_p.stat().st_size == expected_size):
            return
        tmp_p = dest / f"{name}.part"
        with requests.get(f"{base_resolve}/{name}", stream=True, timeout=60) as r:
            r.raise_for_status()
            with tmp_p.open("wb") as f:
                for chunk in r.iter_content(chunk_size=1024 * 1024):
                    if chunk:
                        f.write(chunk)
        tmp_p.replace(out_p)

    def _download_large(name: str, total_size: int) -> None:
        out_p = dest / name
        if out_p.is_file() and out_p.stat().st_size == total_size:
            return
        url = f"{base_resolve}/{name}"
        # Check range support via a 1-byte probe
        probe = requests.get(url, headers={"Range": "bytes=0-0"}, timeout=30)
        supports_range = probe.status_code == 206
        probe.close()

        tmp_p = dest / f"{name}.part"
        if not supports_range or workers <= 1 or total_size < 32 * 1024 * 1024:
            _download_small(name, total_size)
            return

        # Pre-allocate file and download byte ranges concurrently
        with tmp_p.open("wb") as f:
            f.truncate(total_size)

        chunk_size = (total_size + workers - 1) // workers
        ranges = [
            (i * chunk_size, min(total_size - 1, (i + 1) * chunk_size - 1))
            for i in range(workers)
            if i * chunk_size < total_size
        ]

        def _fetch_range(start_b: int, end_b: int) -> None:
            for attempt in range(4):
                try:
                    with requests.get(
                        url,
                        headers={"Range": f"bytes={start_b}-{end_b}"},
                        stream=True,
                        timeout=120,
                    ) as r:
                        r.raise_for_status()
                        offset = start_b
                        with tmp_p.open("r+b") as fh:
                            fh.seek(offset)
                            for blk in r.iter_content(chunk_size=1024 * 1024):
                                if blk:
                                    fh.write(blk)
                                    offset += len(blk)
                    if offset != end_b + 1:
                        raise IOError(f"Short read {offset} != {end_b + 1}")
                    return
                except Exception:  # noqa: BLE001
                    if attempt == 3:
                        raise
                    time.sleep(1.5 * (attempt + 1))

        with ThreadPoolExecutor(max_workers=len(ranges)) as ex:
            futs = [ex.submit(_fetch_range, s, e) for s, e in ranges]
            for fut in futs:
                fut.result()
        tmp_p.replace(out_p)

    for fmeta in files:
        fname = str(fmeta.get("Name") or "")
        fsize = int(fmeta.get("Size") or 0)
        if not fname or "/" in fname:
            continue
        if fsize > 64 * 1024 * 1024:
            _download_large(fname, fsize)
        else:
            _download_small(fname, fsize)
    return dest


def _load_mlx_model(model_id: str) -> tuple[Any, Any, float]:
    with _MODEL_CACHE_LOCK:
        if model_id in _LOADED_MODELS:
            m, t = _LOADED_MODELS[model_id]
            return m, t, 0.0
        t0 = time.perf_counter()
        from mlx_lm import load as mlx_load

        resolved = resolve_local_model_path(model_id)
        load_target = str(resolved) if resolved is not None else model_id
        model, tokenizer = mlx_load(load_target)
        dt = time.perf_counter() - t0
        _LOADED_MODELS[model_id] = (model, tokenizer)
        return model, tokenizer, dt


def local_llm_status(model_id: str | None = None) -> dict[str, Any]:
    """Inspect local MLX runtime, Metal GPU availability, HF cache presence, and env config."""
    target_model = model_id or default_local_model_id()
    base_url = os.environ.get("LOCAL_LLM_BASE_URL", "").strip()
    mlx_info: dict[str, Any] = {"installed": False}
    try:
        import mlx.core as mx
        import mlx_lm

        mlx_info = {
            "installed": True,
            "mlx_version": getattr(mx, "__version__", "unknown"),
            "mlx_lm_version": getattr(mlx_lm, "__version__", "unknown"),
            "default_device": str(mx.default_device()),
            "metal_available": bool(mx.metal.is_available()) if hasattr(mx, "metal") else False,
        }
    except Exception as exc:  # noqa: BLE001
        mlx_info["error"] = str(exc)

    # Check both ModelScope local cache and HuggingFace local cache
    ms_path = resolve_local_model_path(target_model)
    hf_cache = Path.home() / ".cache" / "huggingface" / "hub"
    repo_dir_name = "models--" + target_model.replace("/", "--")
    repo_dir = hf_cache / repo_dir_name
    if ms_path is not None:
        cached_safetensors = list(ms_path.glob("*.safetensors"))
        active_cache_dir = str(ms_path)
    else:
        cached_safetensors = list(repo_dir.rglob("*.safetensors")) if repo_dir.exists() else []
        active_cache_dir = str(repo_dir)
    cached_bytes = sum(p.stat().st_size for p in cached_safetensors if p.exists())

    return {
        "model_id": target_model,
        "env_override": os.environ.get("RHUB_LOCAL_LLM_MODEL", ""),
        "local_base_url": base_url,
        "mlx": mlx_info,
        "model_cached_locally": bool(cached_safetensors and cached_bytes > 100_000_000),
        "cached_weights_gb": round(cached_bytes / (1024**3), 2),
        "cache_dir": active_cache_dir,
    }


class LocalMlxClient:
    """Drop-in local Apple Silicon MLX client sharing LLMClient's `call_json` & SQLite cache contract."""

    def __init__(
        self,
        *,
        model: str | None = None,
        prompt_version: str = "v2",
        cache_path: Path | None = None,
        base_url: str | None = None,
        temperature: float = 0.0,
        timeout: int = 120,
        offline: bool = False,
        generate_fn: Callable[[str, str, int], tuple[str, int, int]] | None = None,
    ) -> None:
        self.model = model or default_local_model_id()
        self.prompt_version = prompt_version
        self.base_url = (base_url if base_url is not None else os.environ.get("LOCAL_LLM_BASE_URL", "")).rstrip("/")
        self.temperature = temperature
        self.timeout = timeout
        self.offline = offline
        self._generate_fn = generate_fn

        backend = "custom_fn" if generate_fn is not None else ("local_http" if self.base_url else "mlx_inprocess")
        self.usage = Usage()
        self.perf = LocalPerfStats(model=self.model, backend=backend)

        self._lock = threading.Lock()
        self._db: sqlite3.Connection | None = None
        if cache_path is not None:
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            self._db = sqlite3.connect(str(cache_path), check_same_thread=False)
            self._db.execute(
                "CREATE TABLE IF NOT EXISTS cache ("
                "key TEXT PRIMARY KEY, response TEXT, model TEXT, usage TEXT, ts REAL)"
            )
            self._db.commit()

    def close(self) -> None:
        if self._db is not None:
            self._db.close()
            self._db = None

    def make_cache_key(self, task: str, messages: list[dict[str, str]], params: dict[str, Any]) -> str:
        blob = json.dumps(
            {
                "m": self.model,
                "pv": self.prompt_version,
                "task": task,
                "params": params,
                "msgs": messages,
            },
            ensure_ascii=False,
            sort_keys=True,
        )
        return hashlib.sha256(blob.encode("utf-8")).hexdigest()

    def _cache_get(self, key: str) -> dict[str, Any] | None:
        if self._db is None:
            return None
        with self._lock:
            row = self._db.execute("SELECT response FROM cache WHERE key=?", (key,)).fetchone()
        return json.loads(row[0]) if row else None

    def _cache_put(self, key: str, response: dict[str, Any], usage: dict[str, Any]) -> None:
        if self._db is None:
            return
        with self._lock:
            self._db.execute(
                "INSERT OR REPLACE INTO cache VALUES (?,?,?,?,?)",
                (key, json.dumps(response, ensure_ascii=False), self.model, json.dumps(usage), time.time()),
            )
            self._db.commit()

    def _raw_generate(self, system: str, user: str, max_tokens: int) -> tuple[str, int, int]:
        """Generate raw completion text and return (text, prompt_tokens, gen_tokens)."""
        if self._generate_fn is not None:
            return self._generate_fn(system, user, max_tokens)

        if self.base_url:
            r = requests.post(
                f"{self.base_url}/chat/completions",
                headers={"Content-Type": "application/json"},
                json={
                    "model": self.model,
                    "messages": [
                        {"role": "system", "content": system},
                        {"role": "user", "content": user},
                    ],
                    "temperature": self.temperature,
                    "max_tokens": max_tokens,
                },
                timeout=self.timeout,
            )
            r.raise_for_status()
            body = r.json()
            text = body["choices"][0]["message"]["content"]
            u = body.get("usage") or {}
            return text, int(u.get("prompt_tokens", 0)), int(u.get("completion_tokens", 0))

        # Direct in-process MLX GPU inference
        model, tokenizer, load_dt = _load_mlx_model(self.model)
        if load_dt > 0:
            self.perf.load_sec += load_dt

        from mlx_lm import generate as mlx_generate
        from mlx_lm.sample_utils import make_sampler

        messages = [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ]
        if hasattr(tokenizer, "apply_chat_template"):
            prompt = tokenizer.apply_chat_template(
                messages, tokenize=False, add_generation_prompt=True
            )
        else:
            prompt = f"System: {system}\n\nUser: {user}\n\nAssistant:"

        prompt_toks = len(tokenizer.encode(prompt))
        sampler = make_sampler(temp=self.temperature)
        with self._lock:
            output = mlx_generate(
                model,
                tokenizer,
                prompt=prompt,
                max_tokens=max_tokens,
                sampler=sampler,
                verbose=False,
            )
        gen_toks = len(tokenizer.encode(output))
        return output, prompt_toks, gen_toks

    def call_json(
        self,
        task: str,
        system: str,
        user: str,
        *,
        max_tokens: int = 1600,
    ) -> tuple[dict[str, Any], str]:
        """Return (parsed_json_dict, cache_key), sharing SQLite cache & repairing malformed JSON."""
        messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
        params = {
            "temperature": self.temperature,
            "max_tokens": max_tokens,
            "response_format": "json_object",
        }
        key = self.make_cache_key(task, messages, params)

        cached = self._cache_get(key)
        if cached is not None:
            with self._lock:
                self.usage.calls += 1
                self.usage.cache_hits += 1
                self.perf.calls += 1
                self.perf.cache_hits += 1
            return cached, key

        if self.offline:
            raise LLMError(f"local_mlx offline 模式且缓存未命中: task={task}")

        t0 = time.perf_counter()
        try:
            raw_text, p_toks, g_toks = self._raw_generate(system, user, max_tokens)
        except Exception as exc:  # noqa: BLE001
            raise LLMError(f"local_mlx 推理失败 (task={task}): {exc}") from exc
        elapsed = time.perf_counter() - t0

        parsed = _extract_json_dict(raw_text)
        if parsed is None:
            # 1-shot deterministic JSON repair using the same local model
            try:
                t1 = time.perf_counter()
                fix_text, fp_toks, fg_toks = self._raw_generate(
                    "你是严格的 JSON 修复器。只把用户输入修复为一个合法 JSON 对象，禁止输出任何解释文字或 Markdown 围栏。",
                    raw_text[:6000],
                    max(max_tokens, 1400),
                )
                elapsed += time.perf_counter() - t1
                p_toks += fp_toks
                g_toks += fg_toks
                parsed = _extract_json_dict(fix_text)
            except Exception as exc:  # noqa: BLE001
                raise LLMError(f"local_mlx JSON 修复调用失败: {exc}") from exc

        if parsed is None:
            raise LLMError(f"local_mlx 输出无法解析为合法 JSON 对象: {raw_text[:200]}")

        u_dict = {
            "prompt_tokens": p_toks,
            "completion_tokens": g_toks,
            "elapsed_sec": round(elapsed, 3),
            "tok_per_sec": round(g_toks / elapsed, 2) if elapsed > 0 else 0.0,
        }
        with self._lock:
            self.usage.calls += 1
            self.usage.prompt_tokens += p_toks
            self.usage.completion_tokens += g_toks
            self.usage.models[self.model] = self.usage.models.get(self.model, 0) + 1
            self.perf.calls += 1
            self.perf.gen_calls += 1
            self.perf.prompt_tokens += p_toks
            self.perf.gen_tokens += g_toks
            self.perf.total_sec += elapsed

        self._cache_put(key, parsed, u_dict)
        return parsed, key


def warmup_local_model(
    model_id: str | None = None,
    *,
    source: str = "auto",
) -> dict[str, Any]:
    """Download/load the configured local MLX model and run a short JSON smoke benchmark."""
    target = model_id or default_local_model_id()
    dl_sec = 0.0
    if source in ("modelscope", "auto") and resolve_local_model_path(target) is None:
        # Check if already cached in HuggingFace before downloading from ModelScope
        st = local_llm_status(target)
        if not st["model_cached_locally"]:
            t_dl = time.perf_counter()
            try:
                download_model_from_modelscope(target, workers=8)
                dl_sec = round(time.perf_counter() - t_dl, 2)
            except Exception:
                if source == "modelscope":
                    raise

    client = LocalMlxClient(model=target, prompt_version="warmup-v1", cache_path=None)
    try:
        t0 = time.perf_counter()
        parsed, _ = client.call_json(
            "warmup",
            "你是金融量化助手。只输出合法 JSON 对象。",
            '返回 {"status": "ready", "model_role": "research_extractor", "sample_factor": "10Y-1Y国债期限利差"}',
            max_tokens=128,
        )
        total_wall = round(time.perf_counter() - t0, 3)
        return {
            "ok": True,
            "model_id": target,
            "download_sec": dl_sec,
            "response": parsed,
            "wall_sec": total_wall,
            "perf": client.perf.as_dict(),
        }
    finally:
        client.close()


def clean_noisy_chunk_with_local_llm(
    client: LocalMlxClient,
    raw_text: str,
    *,
    max_input_chars: int = 2400,
) -> tuple[str, bool]:
    """Optional local LLM deep cleaner for garbled multi-column or broken-formula PDF chunks.

    Reads the fixed `chunk_text_clean` prompt from the unified registry
    (`configs/prompts/local_llm_prompts.yaml`) and enforces a conservative length guard so the
    model cannot hallucinate or truncate away more than 45% of the chunk content.
    """
    from research_hub.curated.prompts import get_prompt

    snippet = (raw_text or "").strip()
    if len(snippet) < 40:
        return snippet, False
    entry = get_prompt("chunk_text_clean")
    system = entry.system_prompt
    try:
        res, _ = client.call_json(
            "chunk_deep_clean",
            system,
            snippet[:max_input_chars],
            max_tokens=min(entry.max_tokens, max(512, len(snippet) + 256)),
        )
        cleaned = str(res.get("cleaned_text") or "").strip()
        if cleaned and 0.55 * len(snippet) <= len(cleaned) <= 1.45 * len(snippet):
            return cleaned, (cleaned != snippet)
    except LLMError:
        pass
    return snippet, False
