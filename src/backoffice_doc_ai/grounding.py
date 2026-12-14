"""Check after the model answer: amount and currency are only kept if the document says so."""

from __future__ import annotations

import re
from dataclasses import replace

from .rules import NUMBER, Prediction, parse_amount

CURRENCY_PATTERNS = {
    "CHF": r"\bCHF\b|\bFranken\b|\bSwiss francs?\b",
    "EUR": r"\bEUR\b|€|\bEuros?\b",
}


def numbers_in(text: str) -> set[str]:
    """Every number in the text in the form '1250.00', whatever separators it was written with."""
    found = (parse_amount(raw) for raw in re.findall(NUMBER, text))
    return {amount for amount in found if amount is not None}


def currency_in_text(currency: str, text: str) -> bool:
    return re.search(CURRENCY_PATTERNS[currency], text, re.IGNORECASE) is not None


def ground(pred: Prediction, text: str) -> Prediction:
    """Drop an amount or currency that does not appear in the text, and hand the document over.

    A value that appears is not proven right: the total can still be mixed up with a subtotal. A
    value that does not appear (a sum the model worked out, an amount only written in words, a
    currency that is not mentioned) is not read from the document, so a person has to decide.
    """
    if pred.doc_type != "invoice":
        return pred
    amount, currency = pred.amount, pred.currency
    if amount is not None and amount not in numbers_in(text):
        amount = None
    if currency is not None and not currency_in_text(currency, text):
        currency = None
    if (amount, currency) == (pred.amount, pred.currency):
        return pred
    return replace(pred, amount=amount, currency=currency, handover=True)
