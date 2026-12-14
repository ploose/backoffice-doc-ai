import pytest

from backoffice_doc_ai.rules import find_amount, find_due_date, parse_amount, predict


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("1'250.00", "1250.00"),
        ("1.250,00", "1250.00"),
        ("1,250.00", "1250.00"),
        ("1250", "1250.00"),
        ("1250.5", "1250.50"),
        ("1.250", "1250.00"),  # three digits after the only separator: thousands
        ("12'345.60", "12345.60"),
        ("950,00", "950.00"),
    ],
)
def test_parse_amount_formats(raw: str, expected: str) -> None:
    assert parse_amount(raw) == expected


def test_amount_takes_balance_over_total() -> None:
    text = "Total: CHF 2'000.00\nAnzahlung: CHF 800.00\nRestbetrag: CHF 1'200.00"
    assert find_amount(text) == "1200.00"


def test_subtotal_is_not_the_total() -> None:
    assert find_amount("Subtotal: CHF 100.00\nVAT 8.1%: CHF 8.10\nTotal: CHF 108.10") == "108.10"


def test_amount_in_words_is_not_guessed() -> None:
    assert find_amount("Total: zweitausendfünfhundert Franken") is None


def test_due_date_from_net_terms_uses_invoice_date() -> None:
    text = "Rechnung 2026-100\nDatum: 01.03.2026\nZahlungsfrist: 30 Tage netto"
    assert find_due_date(text) == "2026-03-31"


def test_invoice_with_missing_field_is_handed_over() -> None:
    pred = predict("Rechnung Nr. 2026-5\nDatum: 01.03.2026\nTotal: CHF 100.00\n")
    assert pred.doc_type == "invoice"
    assert pred.due_date is None
    assert pred.handover


def test_mail_without_any_cue_is_other_and_handed_over() -> None:
    pred = predict("Hallo zusammen, bis bald.")
    assert (pred.doc_type, pred.handover) == ("other", True)
