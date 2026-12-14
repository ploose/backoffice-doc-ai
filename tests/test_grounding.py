import pytest

from backoffice_doc_ai.grounding import currency_in_text, ground, numbers_in
from backoffice_doc_ai.rules import Prediction


def invoice(amount: str | None, currency: str | None = "CHF") -> Prediction:
    return Prediction("invoice", "A AG", amount, currency, "2026-01-31", handover=False)


@pytest.mark.parametrize(
    "written", ["CHF 1'250.00", "1.250,00 CHF", "CHF 1250", "CHF 1,250.00", "Total: 1250.00"]
)
def test_amount_is_found_whatever_the_separators(written: str) -> None:
    assert "1250.00" in numbers_in(written)


def test_amount_in_the_text_is_kept() -> None:
    pred = ground(invoice("1250.00"), "Rechnung\nTotal CHF 1'250.00\nbis 31.01.2026")
    assert (pred.amount, pred.currency, pred.handover) == ("1250.00", "CHF", False)


def test_amount_that_is_not_in_the_text_is_dropped_and_handed_over() -> None:
    text = "Pos 1: 2089\nPos 2: 1833.05\nPos 3: 1809\nTotal: as per quote\nCHF"
    pred = ground(invoice("5731.05"), text)  # the sum of the positions, not stated anywhere
    assert (pred.amount, pred.handover) == (None, True)


def test_amount_only_written_in_words_cannot_be_checked() -> None:
    text = "Total: zweitausendfünfhundertdreiundsiebzig Franken"
    pred = ground(invoice("2573.00"), text)
    assert (pred.amount, pred.currency, pred.handover) == (None, "CHF", True)


def test_currency_must_be_named_in_the_text() -> None:
    pred = ground(invoice("10.00", "CHF"), "Total 10.00")
    assert (pred.amount, pred.currency, pred.handover) == ("10.00", None, True)


def test_currency_words_and_symbols_count() -> None:
    assert currency_in_text("EUR", "Total 454.00 €")
    assert currency_in_text("EUR", "two thousand euros")
    assert currency_in_text("CHF", "tausend Franken")
    assert not currency_in_text("EUR", "Wir sind in Europa tätig")


def test_everything_that_is_not_an_invoice_is_left_alone() -> None:
    pred = Prediction("support", topic="access", urgency="normal")
    assert ground(pred, "no numbers here") is pred


def test_a_null_amount_stays_a_null_amount_without_extra_handover() -> None:
    pred = Prediction("invoice", "A AG", None, "CHF", "2026-01-31", handover=False)
    assert ground(pred, "CHF").handover is False
