"""One thin interface, two implementations: a cloud API and a local model."""

from __future__ import annotations

import json
import os
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Literal, Protocol

import httpx2

SEED = 42

# Model and limits as checked on 2026-12-14. Names, terms and limits change; this is a snapshot.
# Facts about the API come from Google's docs (aistudio.google.com/docs: models, pricing,
# rate-limits, structured-output, thinking, billing). The limits come from the AI Studio
# dashboard of the project, read by the project owner on the same day: the docs do not list them.
GEMINI_CONFIG: dict[str, Any] = {
    "model": "gemini-3.5-flash-lite",
    "checked_on": "2026-12-14",
    "free_tier_limits": {
        "rpm": 15, "tpm": 250_000, "rpd": 500,
        "source": "AI Studio dashboard, project on the free tier, 2026-12-14",
        "applies_per": "project; the daily limit resets at midnight Pacific time (docs)",
    },  # fmt: skip
    "not_used": {
        "gemini-3.8-flash": "5 RPM and 20 RPD on the same dashboard, too few for 120 documents. "
        "The docs also contradict themselves on whether it is the current or the previous Flash.",
    },
    "price": "Free of charge on the free tier (pricing page). The project has no billing account, "
    "so a request cannot be charged.",
    "free_vs_paid": "Decided per Google Cloud project (linked billing account), not per key.",
    "data_use": "On the free tier, content may be used to improve Google products. "
    "Only synthetic documents are sent.",
}


@dataclass(frozen=True)
class Completion:
    text: str
    input_tokens: int
    output_tokens: int
    seconds: float
    stop_reason: str | None


class Provider(Protocol):
    name: str
    # (input, output) in USD per million tokens, None where there is no per-token price
    price_per_mtok: tuple[float, float] | None

    def complete(self, system: str, user: str, schema: dict[str, Any]) -> Completion: ...


class OllamaProvider:
    price_per_mtok: tuple[float, float] | None = None

    def __init__(
        self,
        model: str = "qwen2.5:14b",
        base_url: str | None = None,
        client: httpx2.Client | None = None,
        num_ctx: int = 8192,
    ) -> None:
        self.name = model
        self.num_ctx = num_ctx
        # not OLLAMA_HOST: that one is the address the server listens on, often 0.0.0.0
        self.base_url = base_url or os.environ.get("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
        self.client = client or httpx2.Client(timeout=300.0)

    def complete(self, system: str, user: str, schema: dict[str, Any]) -> Completion:
        payload = {
            "model": self.name,
            "stream": False,
            "format": schema,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "options": {"temperature": 0, "seed": SEED, "num_ctx": self.num_ctx},
        }
        start = time.perf_counter()
        response = self.client.post(f"{self.base_url}/api/chat", json=payload)
        response.raise_for_status()
        seconds = time.perf_counter() - start
        data = response.json()
        return Completion(
            data["message"]["content"], data.get("prompt_eval_count", 0),
            data.get("eval_count", 0), seconds, data.get("done_reason"),
        )  # fmt: skip


class RateLimited(RuntimeError):
    """Still limited after all waits. The caller stops; nothing already saved is lost."""


class QuotaExhausted(RuntimeError):
    """The daily quota is used up. Waiting a few minutes does not help."""


class GeminiProvider:
    price_per_mtok: tuple[float, float] | None = None  # free tier
    url = "https://generativelanguage.googleapis.com/v1beta/interactions"

    def __init__(
        self,
        model: str = GEMINI_CONFIG["model"],
        thinking_level: Literal["minimal", "low", "medium", "high"] | None = "low",
        temperature: float | None = None,
        client: httpx2.Client | None = None,
        sleep: Callable[[float], None] = time.sleep,
        waits: tuple[float, ...] = (20, 40, 80, 160, 300),
    ) -> None:
        key = os.environ.get("GEMINI_API_KEY")
        if not key:
            raise RuntimeError("GEMINI_API_KEY is not set")
        self.name = model
        self.thinking_level = thinking_level
        self.temperature = temperature
        self.client = client or httpx2.Client(timeout=120.0)
        self._sleep = sleep
        self._waits = waits
        self._headers = {"x-goog-api-key": key, "Content-Type": "application/json"}

    def complete(self, system: str, user: str, schema: dict[str, Any]) -> Completion:
        generation_config: dict[str, Any] = {
            "max_output_tokens": 4096,  # thinking tokens count against this
            "seed": SEED,
        }
        if self.thinking_level is not None:
            generation_config["thinking_level"] = self.thinking_level
        if self.temperature is not None:
            generation_config["temperature"] = self.temperature
        body = {
            "model": self.name,
            "system_instruction": system,
            "input": user,
            "generation_config": generation_config,
            "response_format": {"type": "text", "mime_type": "application/json", "schema": schema},
            "store": False,  # do not keep the interaction on Google's side
        }
        start = time.perf_counter()
        for attempt in range(len(self._waits) + 1):
            response = self.client.post(self.url, json=body, headers=self._headers)
            if response.status_code == 429 or response.status_code >= 500:
                if response.status_code == 429 and _is_daily_quota(response):
                    raise QuotaExhausted(_error_message(response))
                if attempt == len(self._waits):
                    raise RateLimited(_error_message(response))
                self._sleep(float(response.headers.get("retry-after", self._waits[attempt])))
                continue
            response.raise_for_status()
            break
        data = response.json()
        text = "".join(
            part["text"]
            for step in data.get("steps", [])
            if step.get("type") == "model_output"
            for part in step.get("content", [])
            if part.get("type") == "text"
        )
        usage = data.get("usage", {})
        out = usage.get("total_output_tokens", 0) + usage.get("total_thought_tokens", 0)
        return Completion(
            text, usage.get("total_input_tokens", 0), out, time.perf_counter() - start,
            data.get("status"),
        )  # fmt: skip


def _error_message(response: httpx2.Response) -> str:
    try:
        err = response.json()["error"]
        return f"HTTP {response.status_code} {err.get('code')}: {err.get('message')}"
    except (ValueError, KeyError, TypeError):
        return f"HTTP {response.status_code}"


def _is_daily_quota(response: httpx2.Response) -> bool:
    try:
        err = response.json()["error"]
    except (ValueError, KeyError, TypeError):
        return False
    # the daily quota is named in the error text, e.g. "...PerDay..." or "daily quota"
    text = json.dumps(err).lower().replace("_", "").replace(" ", "")
    return err.get("code") == "quota_exceeded" or "perday" in text or "daily" in text
