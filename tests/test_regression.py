from pathlib import Path

from backoffice_doc_ai.llm_run import read_raw
from backoffice_doc_ai.regression import amount_outcomes, select, stale_parts
from backoffice_doc_ai.schema import Document

root = Path(__file__).resolve().parent.parent
FIXTURE = root / "tests" / "fixtures" / "qwen_regression.jsonl"


def regression_docs() -> list[Document]:
    with (root / "data" / "generated.jsonl").open(encoding="utf-8") as f:
        return select([Document.model_validate_json(line) for line in f])


def test_fixture_was_recorded_with_the_current_prompt_and_schema() -> None:
    header, _ = read_raw(FIXTURE)
    assert stale_parts(header) == [], (
        "the prompt, the user template or the schema changed since the answers were recorded; "
        "run scripts/record_regression.py (needs Ollama) and read the new numbers before committing"
    )


def test_fixture_covers_exactly_the_fixed_documents() -> None:
    _, records = read_raw(FIXTURE)
    assert sorted(records) == [d.gold.id for d in regression_docs()]


def test_no_wrong_amount_or_currency_passes_without_a_handover() -> None:
    outcomes = amount_outcomes(regression_docs(), FIXTURE, grounded=True)
    assert outcomes["wrong_without_handover"] == 0, outcomes
