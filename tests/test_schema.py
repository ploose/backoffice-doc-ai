import pytest

from backoffice_doc_ai.schema import DocType, Urgency, parse_case

INVOICE = """{"id": "x1", "language": "de", "doc_type": "invoice", "issuer": "Muster AG",
"amount": "1250.00", "currency": "CHF", "due_date": null}
---
Rechnung Muster AG
Total CHF 1'250.00
"""


def test_parse_invoice_keeps_text_and_missing_field() -> None:
    doc = parse_case(INVOICE)
    assert doc.gold.doc_type is DocType.INVOICE
    assert doc.gold.amount == "1250.00"
    assert doc.gold.due_date is None
    assert doc.text.startswith("Rechnung Muster AG")


def test_header_without_separator_is_rejected() -> None:
    with pytest.raises(ValueError, match="---"):
        parse_case('{"id": "x", "language": "de", "doc_type": "other"}')


def test_invoice_fields_on_other_type_are_rejected() -> None:
    raw = '{"id": "x", "language": "de", "doc_type": "other", "amount": "5.00"}\n---\ntext'
    with pytest.raises(ValueError, match="invoice fields"):
        parse_case(raw)


def test_request_needs_topic_and_urgency() -> None:
    raw = '{"id": "x", "language": "en", "doc_type": "support", "topic": "access"}\n---\ntext'
    with pytest.raises(ValueError, match="urgency"):
        parse_case(raw)
    ok = raw.replace('"access"', '"access", "urgency": "high"')
    assert parse_case(ok).gold.urgency is Urgency.HIGH
