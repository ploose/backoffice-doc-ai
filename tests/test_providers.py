import json
from typing import Any

import httpx2

from backoffice_doc_ai.providers import OllamaProvider

SCHEMA: dict[str, Any] = {"type": "object"}


def test_ollama_sends_schema_and_fixed_options_and_reads_counts() -> None:
    seen: dict[str, Any] = {}

    def handler(request: httpx2.Request) -> httpx2.Response:
        seen["url"] = str(request.url)
        seen["body"] = json.loads(request.content)
        return httpx2.Response(
            200,
            json={
                "message": {"content": '{"a": 1}'}, "prompt_eval_count": 120,
                "eval_count": 30, "done_reason": "stop",
            },
        )  # fmt: skip

    client = httpx2.Client(transport=httpx2.MockTransport(handler))
    provider = OllamaProvider(client=client, base_url="http://localhost:1")
    done = provider.complete("sys", "doc text", SCHEMA)
    assert seen["url"] == "http://localhost:1/api/chat"
    assert seen["body"]["format"] == SCHEMA
    assert seen["body"]["options"]["temperature"] == 0
    assert seen["body"]["stream"] is False
    assert (done.text, done.input_tokens, done.output_tokens) == ('{"a": 1}', 120, 30)


def test_ollama_base_url_ignores_the_server_bind_address(monkeypatch: Any) -> None:
    monkeypatch.setenv("OLLAMA_HOST", "0.0.0.0")
    monkeypatch.delenv("OLLAMA_BASE_URL", raising=False)
    assert OllamaProvider().base_url == "http://127.0.0.1:11434"
