import json
from collections.abc import Mapping

import pytest

from backoffice_doc_ai.extraction import Extraction, parse_response, response_schema

INVOICE = {
    "doc_type": "invoice", "issuer": "Muster AG", "amount": "1250.00", "currency": "CHF",
    "due_date": "2026-03-31", "topic": None, "urgency": None, "unsure": False,
}  # fmt: skip
REQUEST = {
    "doc_type": "support", "issuer": None, "amount": None, "currency": None,
    "due_date": None, "topic": "access", "urgency": "high", "unsure": False,
}  # fmt: skip


def parse(data: Mapping[str, object]) -> tuple[Extraction | None, str | None]:
    return parse_response(json.dumps(data))


def valid(data: Mapping[str, object]) -> Extraction:
    extraction, error = parse(data)
    assert extraction is not None, error
    return extraction


def test_valid_invoice_becomes_a_prediction() -> None:
    pred = valid(INVOICE).to_prediction()
    assert (pred.amount, pred.currency, pred.handover) == ("1250.00", "CHF", False)


def test_invoice_with_a_null_field_is_handed_over_even_if_model_is_sure() -> None:
    assert valid({**INVOICE, "due_date": None}).to_prediction().handover


def test_model_can_ask_for_review_itself() -> None:
    assert valid({**REQUEST, "unsure": True}).to_prediction().handover


@pytest.mark.parametrize(
    "bad",
    [
        {**INVOICE, "amount": "1'250.00"},  # not normalised
        {**INVOICE, "amount": "1250"},  # no decimals
        {**INVOICE, "due_date": "31.03.2026"},  # wrong date format
        {**INVOICE, "due_date": "2026-02-30"},  # not a real date
        {**INVOICE, "currency": "USD"},
        {**INVOICE, "topic": "billing", "urgency": "low"},  # request fields on an invoice
        {**REQUEST, "amount": "10.00"},  # invoice field on a request
        {**REQUEST, "urgency": None},  # request without urgency
        {**REQUEST, "doc_type": "other"},  # topic on a type that has none
        {**REQUEST, "extra": 1},
    ],
)
def test_unusable_answers_are_rejected_as_schema_errors(bad: Mapping[str, object]) -> None:
    assert parse(bad) == (None, "schema")


def test_missing_field_is_a_schema_error() -> None:
    incomplete = {k: v for k, v in INVOICE.items() if k != "unsure"}
    assert parse(incomplete) == (None, "schema")


def test_text_that_is_not_json_is_counted_separately() -> None:
    assert parse_response("Sure! Here is the result: {") == (None, "json")


def test_schema_has_no_open_fields() -> None:
    schema = response_schema()
    assert schema["additionalProperties"] is False
    assert set(schema["required"]) == set(schema["properties"])
    assert "$ref" not in json.dumps(schema) and "$defs" not in schema
    assert schema["properties"]["urgency"]["anyOf"][0]["enum"] == ["low", "normal", "high"]


def test_lenient_reading_drops_fields_that_do_not_belong_but_keeps_bad_formats_invalid() -> None:
    from backoffice_doc_ai.extraction import parse_lenient

    stray = json.dumps({**REQUEST, "issuer": "unspecified"})
    assert parse_response(stray) == (None, "schema")
    extraction, repaired = parse_lenient(stray)
    assert repaired and extraction is not None and extraction.issuer is None

    bad_amount = json.dumps({**INVOICE, "amount": "These figures are in CHF"})
    assert parse_lenient(bad_amount) == (None, False)
    assert parse_lenient("not json")[0] is None
    assert parse_lenient(json.dumps(INVOICE))[1] is False


def test_amount_pattern_is_part_of_the_schema_sent_to_the_provider() -> None:
    props = response_schema()["properties"]
    assert props["amount"]["anyOf"][0]["pattern"] == r"^[0-9]+\.[0-9]{2}$"
    assert props["due_date"]["anyOf"][0]["pattern"] == r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$"
