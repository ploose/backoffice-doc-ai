import pytest

from backoffice_doc_ai.pseudonymize import pseudonymize


def clean(text: str) -> str:
    return pseudonymize(text)[0]


@pytest.mark.parametrize(
    ("text", "placeholder"),
    [
        ("Mail an anna.muster@example.ch bitte", "[EMAIL]"),
        ("Tel. 079 123 45 67", "[PHONE]"),
        ("Tel. +41 79 123 45 67", "[PHONE]"),
        ("Tel. 079/123 45 67", "[PHONE]"),
        ("AHV 756.1234.5678.97", "[AHV]"),
        ("IBAN CH93 0076 2011 6238 5295 7", "[IBAN]"),
        ("geboren am 03.03.1985", "[DOB]"),
        ("Date of birth: 3 March 1985", "[DOB]"),
        ("Seestrasse 9, 9400 Rorschach", "[ADDRESS]"),
        ("Sehr geehrte Frau Muster", "[NAME]"),
    ],
)
def test_replaces_each_kind(text: str, placeholder: str) -> None:
    assert placeholder in clean(text)


def test_amounts_and_due_dates_stay() -> None:
    text = "Rechnung 2026-1187, CHF 1'250.00, zahlbar bis 28.02.2026, EUR 1.250,00"
    assert clean(text) == text


def test_date_without_keyword_stays() -> None:
    assert clean("Fällig: 03.03.1985") == "Fällig: 03.03.1985"


def test_company_in_signature_stays() -> None:
    text = "Freundliche Grüsse\nHofer Medizintechnik AG"
    assert clean(text) == text


def test_person_in_signature_is_replaced() -> None:
    assert clean("Freundliche Grüsse\nAnna Muster") == "Freundliche Grüsse\n[NAME]"
    assert clean("Danke\nA. Keller") == "Danke\n[NAME]"


def test_company_in_from_line_stays() -> None:
    text = "Von: Kern Haustechnik AG <billing@example.ch>"
    assert clean(text) == "Von: Kern Haustechnik AG <[EMAIL]>"


def test_double_surname_in_signature() -> None:
    assert clean("Freundliche Grüsse\nAnna Muster-Keller") == "Freundliche Grüsse\n[NAME]"


def test_from_line() -> None:
    assert clean("Von: Anna Muster <a@b.ch>") == "Von: [NAME] <[EMAIL]>"


def test_counts_only_what_was_replaced() -> None:
    _, found = pseudonymize("a@b.ch, c@d.ch\nFreundliche Grüsse\nHofer Medizintechnik AG")
    assert dict(found) == {"email": 2}


def test_known_gap_name_in_sentence_is_not_found() -> None:
    text = "Mein Name ist Anna Muster und ich schreibe wegen meiner Bestellung."
    assert "Anna Muster" in clean(text)
