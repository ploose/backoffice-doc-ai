from pathlib import Path

from backoffice_doc_ai.llm_run import read_raw
from backoffice_doc_ai.regression import (
    amount_outcomes,
    known_failures,
    select,
    stale_parts,
)
from backoffice_doc_ai.schema import Document

root = Path(__file__).resolve().parent.parent
FIXTURES = root / "tests" / "fixtures"
SAMPLE = FIXTURES / "qwen_regression.jsonl"
KNOWN = FIXTURES / "qwen_known_failures.jsonl"
RERECORD = (
    "the prompt, the user template or the schema changed since the answers were recorded; "
    "run scripts/record_regression.py (and with --known-failures), needs Ollama, and read the "
    "new numbers before committing"
)


def all_docs() -> list[Document]:
    with (root / "data" / "generated.jsonl").open(encoding="utf-8") as f:
        return [Document.model_validate_json(line) for line in f]


# The 40 fixed documents (a draw from the generated data, 10 of them invoices)


def test_sample_was_recorded_with_the_current_prompt_and_schema() -> None:
    assert stale_parts(read_raw(SAMPLE)[0]) == [], RERECORD


def test_sample_covers_exactly_the_fixed_documents() -> None:
    assert sorted(read_raw(SAMPLE)[1]) == [d.gold.id for d in select(all_docs())]


def test_sample_has_no_wrong_amount_or_currency_without_a_handover() -> None:
    outcomes = amount_outcomes(select(all_docs()), SAMPLE, grounded=True)
    assert outcomes["wrong_without_handover"] == 0, outcomes


def test_sample_reads_at_least_three_of_ten_invoices_correctly_without_a_handover() -> None:
    outcomes = amount_outcomes(select(all_docs()), SAMPLE, grounded=True)
    assert outcomes["correct"] >= 3, outcomes


# The two known failures (not part of the sample: they were picked because they failed)


def test_known_failures_were_recorded_with_the_current_prompt_and_schema() -> None:
    assert stale_parts(read_raw(KNOWN)[0]) == [], RERECORD


def test_known_failures_are_still_wrong_without_the_check() -> None:
    outcomes = amount_outcomes(known_failures(all_docs()), KNOWN, grounded=False)
    assert outcomes["wrong_without_handover"] == 2, outcomes


def test_known_failures_are_caught_by_the_check() -> None:
    outcomes = amount_outcomes(known_failures(all_docs()), KNOWN, grounded=True)
    assert outcomes == {"correct": 0, "handover": 2, "wrong_without_handover": 0}, outcomes
