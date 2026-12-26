"""Idempotent SQLite-cached JSON LLM client with backoff, repair, and cost accounting."""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import requests

DEFAULT_BASE_URL = "https://api.deepseek.com"
DEFAULT_MODEL = "deepseek-chat"


class LLMError(RuntimeError):
    """Raised when an LLM call fails after retries or when offline cache misses."""


@dataclass
class Usage:
    calls: int = 0
    cache_hits: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    cached_tokens: int = 0
    models: dict[str, int] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "calls": self.calls,
            "cache_hits": self.cache_hits,
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
            "cached_tokens": self.cached_tokens,
            "models": dict(self.models),
            "est_cost_rmb": round(
                self.prompt_tokens / 1e6 * 2.0 + self.completion_tokens / 1e6 * 3.0, 4
            ),
        }


class LLMClient:
    """OpenAI-compatible JSON LLM client with deterministic SHA-256 SQLite cache."""

    def __init__(
        self,
        *,
        model: str = DEFAULT_MODEL,
        base_url: str = DEFAULT_BASE_URL,
        prompt_version: str = "v1",
        cache_path: Path | None = None,
        api_key_env: str = "DEEPSEEK_API_KEY",
        temperature: float = 0.0,
        max_retries: int = 4,
        timeout: int = 60,
        offline: bool = False,
    ) -> None:
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.prompt_version = prompt_version
        self.temperature = temperature
        self.max_retries = max_retries
        self.timeout = timeout
        self.offline = offline
        self.usage = Usage()
        self._api_key = os.environ.get(api_key_env, "")
        if not self.offline and not self._api_key:
            raise LLMError(
                f"环境变量 {api_key_env} 缺失；可设置 offline=True 或使用确定性规则抽取模式。"
            )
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

    def call_json(
        self,
        task: str,
        system: str,
        user: str,
        *,
        max_tokens: int = 1200,
    ) -> tuple[dict[str, Any], str]:
        """Return (parsed_json_dict, cache_key). Hits cache without network call."""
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
            return cached, key
        if self.offline:
            raise LLMError(f"offline 模式且缓存未命中: task={task}")

        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": self.temperature,
            "top_p": 1,
            "max_tokens": max_tokens,
            "response_format": {"type": "json_object"},
        }
        last_err: str | None = None
        for attempt in range(self.max_retries):
            try:
                r = requests.post(
                    f"{self.base_url}/chat/completions",
                    headers={
                        "Authorization": f"Bearer {self._api_key}",
                        "Content-Type": "application/json",
                    },
                    json=payload,
                    timeout=self.timeout,
                )
                if r.status_code in (429, 500, 502, 503, 504):
                    last_err = f"HTTP {r.status_code}"
                    time.sleep(min(2**attempt, 20))
                    continue
                r.raise_for_status()
                body = r.json()
                content = body["choices"][0]["message"]["content"]
                parsed = self._parse_or_repair_json(content, max_tokens)
                u = body.get("usage", {})
                rmodel = body.get("model", self.model)
                with self._lock:
                    self.usage.calls += 1
                    self.usage.prompt_tokens += int(u.get("prompt_tokens", 0))
                    self.usage.completion_tokens += int(u.get("completion_tokens", 0))
                    self.usage.cached_tokens += int(u.get("prompt_cache_hit_tokens", 0))
                    self.usage.models[rmodel] = self.usage.models.get(rmodel, 0) + 1
                self._cache_put(key, parsed, u)
                return parsed, key
            except requests.RequestException as exc:
                last_err = str(exc)
                time.sleep(min(2**attempt, 20))
        raise LLMError(f"task={task} 重试 {self.max_retries} 次仍失败: {last_err}")

    def _parse_or_repair_json(self, content: str, max_tokens: int) -> dict[str, Any]:
        try:
            data = json.loads(content)
            if isinstance(data, dict):
                return data
        except json.JSONDecodeError:
            pass
        # Strip markdown fences if present before spending a repair call
        stripped = content.strip()
        if stripped.startswith("```"):
            stripped = stripped.split("\n", 1)[-1].rsplit("```", 1)[0].strip()
            try:
                data = json.loads(stripped)
                if isinstance(data, dict):
                    return data
            except json.JSONDecodeError:
                pass
        try:
            fix = requests.post(
                f"{self.base_url}/chat/completions",
                headers={
                    "Authorization": f"Bearer {self._api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": self.model,
                    "messages": [
                        {"role": "system", "content": "把下面内容修正为合法 JSON 对象，只输出 JSON。"},
                        {"role": "user", "content": content},
                    ],
                    "temperature": 0,
                    "max_tokens": max(max_tokens, 1200),
                    "response_format": {"type": "json_object"},
                },
                timeout=self.timeout,
            )
            fix.raise_for_status()
            data = json.loads(fix.json()["choices"][0]["message"]["content"])
            if isinstance(data, dict):
                return data
            raise LLMError("修复后仍非 JSON 对象")
        except (requests.RequestException, json.JSONDecodeError, KeyError) as exc:
            raise LLMError(f"JSON 解析+修复均失败: {exc}") from exc
