"""One thin interface, two implementations: a cloud API and a local model."""

from __future__ import annotations

import os
import time
from dataclasses import dataclass
from typing import Any, Protocol

import httpx2

SEED = 42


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
    price_per_mtok = None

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
