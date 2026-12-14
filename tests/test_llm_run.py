import json
from pathlib import Path
from typing import Any

import pytest

from backoffice_doc_ai.llm_run import make_header, run, summarize
from backoffice_doc_ai.providers import Completion, QuotaExhausted
from backoffice_doc_ai.schema import DocType, Document, Gold, Topic, Urgency

GOOD_REQUEST = {
    "doc_type": "support", "issuer": None, "amount": None, "currency": None, "due_date": None,
    "topic": "access", "urgency": "normal", "unsure": False,
}  # fmt: skip
GOOD_INVOICE = {
    "doc_type": "invoice", "issuer": "A AG", "amount": "10.00", "currency": "CHF",
    "due_date": "2026-01-31", "topic": None, "urgency": None, "unsure": False,
}  # fmt: skip


class FakeProvider:
    name = "fake-model"
    price_per_mtok: tuple[float, float] | None = None

    def __init__(self, answers: list[str | Exception]) -> None:
        self.answers = list(answers)
        self.calls = 0

    def complete(self, system: str, user: str, schema: dict[str, Any]) -> Completion:
        self.calls += 1
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return Completion(answer, 100, 20, 1.5, "completed")


def docs() -> list[Document]:
    support = Gold(
        id="g1", language="de", doc_type=DocType.SUPPORT, topic=Topic.ACCESS,
        urgency=Urgency.NORMAL,
    )  # fmt: skip
    invoice = Gold(
        id="g2", language="de", doc_type=DocType.INVOICE, issuer="A AG", amount="10.00",
        currency="CHF", due_date="2026-01-31",
    )  # fmt: skip
    other = Gold(id="g3", language="de", doc_type=DocType.OTHER)
    return [Document(gold=g, text="t") for g in (support, invoice, other)]


def header(p: FakeProvider) -> dict[str, Any]:
    return make_header(p, {}, {"usd": 0.0, "note": "test"})


def test_quota_stop_keeps_saved_answers_and_a_rerun_continues(tmp_path: Path) -> None:
    raw = tmp_path / "raw.jsonl"
    p = FakeProvider([json.dumps(GOOD_REQUEST), QuotaExhausted("daily")])
    first = run(p, docs(), raw, header(p))
    assert (first.done, first.stopped) == (1, "QuotaExhausted")
    assert len(raw.read_text(encoding="utf-8").splitlines()) == 2  # header + one answer

    p2 = FakeProvider([json.dumps(GOOD_INVOICE), json.dumps({**GOOD_REQUEST, "doc_type": "other",
                       "topic": None, "urgency": None})])  # fmt: skip
    second = run(p2, docs(), raw, header(p2))
    assert (second.done, second.skipped, second.stopped) == (2, 1, None)
    assert p2.calls == 2


def test_rerun_with_another_model_or_prompt_is_refused(tmp_path: Path) -> None:
    raw = tmp_path / "raw.jsonl"
    p = FakeProvider([json.dumps(GOOD_REQUEST)])
    run(p, docs()[:1], raw, header(p))
    other = FakeProvider([])
    other.name = "another-model"
    with pytest.raises(RuntimeError, match="another model"):
        run(other, docs(), raw, header(other))


def test_summary_counts_invalid_answers_and_scores_them_as_wrong(tmp_path: Path) -> None:
    raw = tmp_path / "raw.jsonl"
    bad_schema = json.dumps({**GOOD_INVOICE, "amount": "1'250.00"})
    p = FakeProvider([json.dumps(GOOD_REQUEST), bad_schema, "not json {"])
    run(p, docs(), raw, header(p))
    result = summarize(docs(), raw)
    assert result["llm"]["invalid_answers"] == {"schema": 1, "json": 1}
    assert result["llm"]["documents_answered"] == 3
    assert result["type"]["support"]["recall"] == 1.0
    assert result["type"]["invoice"]["recall"] == 0.0  # the invalid answer counts as wrong
    assert result["handover"]["handed_over"] == 2  # both invalid answers go to a human
    assert result["llm"]["cost"]["usd"] == 0.0


def test_partial_run_is_scored_on_the_answered_documents_only(tmp_path: Path) -> None:
    raw = tmp_path / "raw.jsonl"
    p = FakeProvider([json.dumps(GOOD_REQUEST), QuotaExhausted("daily")])
    run(p, docs(), raw, header(p))
    result = summarize(docs(), raw)
    assert (result["n"], result["llm"]["documents_total"]) == (1, 3)
