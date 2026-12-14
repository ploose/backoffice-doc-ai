import json
from typing import Any

import httpx2
import pytest

from backoffice_doc_ai.providers import GeminiProvider, QuotaExhausted, RateLimited

OK_BODY = {
    "status": "completed",
    "steps": [
        {"type": "thought", "summary": "..."},
        {"type": "model_output", "content": [{"type": "text", "text": '{"a": 1}'}]},
    ],
    "usage": {"total_input_tokens": 300, "total_output_tokens": 20, "total_thought_tokens": 50},
}


def provider(
    responses: list[httpx2.Response], waits: list[float]
) -> tuple[GeminiProvider, list[Any]]:
    seen: list[Any] = []
    queue = list(responses)

    def handler(request: httpx2.Request) -> httpx2.Response:
        seen.append(request)
        return queue.pop(0)

    client = httpx2.Client(transport=httpx2.MockTransport(handler))
    return GeminiProvider(client=client, sleep=waits.append, waits=(1, 2, 3)), seen


def limited(code: str, message: str = "slow down") -> httpx2.Response:
    return httpx2.Response(429, json={"error": {"code": code, "message": message}})


def test_request_has_schema_seed_no_temperature_and_key_only_in_header(monkeypatch: Any) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "secret-key")
    p, seen = provider([httpx2.Response(200, json=OK_BODY)], [])
    done = p.complete("sys", "doc", {"type": "object"})
    body = json.loads(seen[0].content)
    assert body["model"] == "gemini-3.5-flash-lite"
    assert body["response_format"]["schema"] == {"type": "object"}
    assert body["generation_config"]["seed"] == 42
    assert "temperature" not in json.dumps(body)  # only sent when asked for
    assert body["store"] is False
    assert seen[0].headers["x-goog-api-key"] == "secret-key"
    assert "secret-key" not in str(seen[0].url) and "secret-key" not in json.dumps(body)
    assert (done.text, done.input_tokens, done.output_tokens) == ('{"a": 1}', 300, 70)
    assert done.stop_reason == "completed"


def test_rate_limit_waits_and_retries(monkeypatch: Any) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    waits: list[float] = []
    p, seen = provider(
        [limited("rate_limit_exceeded"), limited("rate_limit_exceeded"),
         httpx2.Response(200, json=OK_BODY)],
        waits,
    )  # fmt: skip
    assert p.complete("s", "d", {}).text == '{"a": 1}'
    assert waits == [1, 2] and len(seen) == 3


def test_gives_up_after_the_last_wait(monkeypatch: Any) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    waits: list[float] = []
    p, seen = provider([limited("rate_limit_exceeded")] * 4, waits)
    with pytest.raises(RateLimited):
        p.complete("s", "d", {})
    assert waits == [1, 2, 3] and len(seen) == 4


def test_daily_quota_stops_at_once_without_waiting(monkeypatch: Any) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    waits: list[float] = []
    p, seen = provider([limited("quota_exceeded", "You have exceeded your daily quota.")], waits)
    with pytest.raises(QuotaExhausted):
        p.complete("s", "d", {})
    assert waits == [] and len(seen) == 1


def test_other_client_errors_are_not_retried(monkeypatch: Any) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    p, seen = provider([httpx2.Response(400, json={"error": {"code": "invalid_argument"}})], [])
    with pytest.raises(httpx2.HTTPStatusError):
        p.complete("s", "d", {})
    assert len(seen) == 1


def test_missing_key_is_a_clear_error(monkeypatch: Any) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="GEMINI_API_KEY"):
        GeminiProvider()


def test_thinking_level_and_temperature_are_only_sent_when_set(monkeypatch: Any) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    ok = httpx2.Response(200, json=OK_BODY)
    seen: list[Any] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        seen.append(json.loads(request.content)["generation_config"])
        return ok

    client = httpx2.Client(transport=httpx2.MockTransport(handler))
    GeminiProvider(client=client, thinking_level=None).complete("s", "d", {})
    GeminiProvider(client=client, thinking_level="low", temperature=0.0).complete("s", "d", {})
    assert "thinking_level" not in seen[0] and "temperature" not in seen[0]
    assert seen[1]["thinking_level"] == "low" and seen[1]["temperature"] == 0.0


def test_daily_quota_is_recognised_by_its_quota_id_too(monkeypatch: Any) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    message = "Quota exceeded for metric ... GenerateRequestsPerDayPerProject"
    body = {"error": {"code": 429, "status": "RESOURCE_EXHAUSTED", "message": message}}
    waits: list[float] = []
    p, seen = provider([httpx2.Response(429, json=body)], waits)
    with pytest.raises(QuotaExhausted):
        p.complete("s", "d", {})
    assert waits == [] and len(seen) == 1
