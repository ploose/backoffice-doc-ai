"""Baseline without a model: keyword rules and regular expressions."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, timedelta

from .synth_invoices import MONTHS_DE, MONTHS_EN

INVOICE_NO = re.compile(r"\b(?:Rechnung|Invoice)\s+(?:Nr\.|no\.)?\s*\d[\d\-/]*", re.I)

OTHER_CUES = [
    "newsletter", "abbestellen", "unsubscribe", "automatische antwort", "automatic reply",
    "out of office", "nicht im büro", "einladung", "invitation", "zahlungsbestätigung",
    "payment confirmation", "rabatt", "% off", "bewerbung", "application",
]  # fmt: skip
OFFER_CUES = [
    "offerte", "quote", "partnerschaft", "partnership", "zusammenarbeit", "work with you",
    "preisliste", "price list", "sponsor", "lizenzen", "licences", "überweisung von patienten",
    "referrals", "laboranalysen", "lab analysis",
]  # fmt: skip
SUPPORT_CUES = [
    "termin", "appointment", "rezept", "prescription", "login", "einloggen", "log in", "passwort",
    "password", "app", "abrechnung", "statement", "belastet", "charged", "videoverbindung",
    "video connection", "fehlermeldung", "error message", "datenschutz", "privacy", "besuch",
    "visit", "konto", "account", "reschedule", "consultation", "sprechstunde", "verschieben",
    "two-factor", "zwei-faktor", "general question", "allgemeine frage", "feedback", "frage",
]  # fmt: skip

# At a tie the first topic wins, so the order matters: "my statement lists a consultation" is
# billing, not appointment.
TOPIC_CUES = {
    "billing": ["abrechnung", "statement", "belastet", "charged", "preisliste", "price list",
                "rechnung", "invoice", "billing"],  # fmt: skip
    "technical_issue": ["absturz", "stürzt", "crash", "fehlermeldung", "error", "videoverbindung",
                        "video connection", "hochladen", "uploading"],  # fmt: skip
    "access": ["login", "einloggen", "log in", "passwort", "password", "zwei-faktor",
               "two-factor"],  # fmt: skip
    "prescription": ["rezept", "prescription", "medikament", "medication", "dosierung", "dosage"],
    "appointment": ["termin", "appointment", "sprechstunde", "consultation"],
    "partnership": ["partnerschaft", "partnership", "zusammenarbeit", "work with you",
                    "überweisung", "referrals", "laboranalysen", "lab analysis"],  # fmt: skip
}  # fmt: skip

HIGH_CUES = [
    "dringend", "urgent", "sofort", "immediately", "asap", "übermorgen", "day after tomorrow",
    "mahnung", "reminder", "frist", "deadline", "steht alles still", "been down", "ausgehen",
    "run out",
]  # fmt: skip
LOW_CUES = [
    "eilt nicht", "keine eile", "no rush", "no hurry", "nur festhalten", "just wanted to note",
    "zur information", "for your information", "kein handlungsbedarf", "no action needed",
]  # fmt: skip

NUMBER = r"\d{1,3}(?:['.,]\d{3})+(?:[.,]\d{2})?|\d+(?:[.,]\d{1,2})?"
CURRENCY = r"(?:CHF|EUR|€)"
TOTAL_PRIORITY = [r"restbetrag|balance due", r"(?<!sub)total|gesamtbetrag|amount due"]
DUE_LABEL = re.compile(r"zahlbar bis|due date|fällig", re.I)
TERMS = re.compile(r"(\d+)\s*tage netto|net\s*(\d+)\s*days", re.I)


@dataclass
class Prediction:
    doc_type: str
    issuer: str | None = None
    amount: str | None = None
    currency: str | None = None
    due_date: str | None = None
    topic: str | None = None
    urgency: str | None = None
    handover: bool = False


def parse_amount(raw: str) -> str | None:
    """Normalise "1'250.00", "1.250,00", "1,250.00" or "1250" to "1250.00".

    The last separator is the decimal mark if one or two digits follow it. Otherwise
    every separator is a thousands separator ("1.250" is 1250, not 1.25).
    """
    s = raw.strip().replace("'", "")
    if not re.fullmatch(r"\d[\d.,]*", s):
        return None
    seps = [m.start() for m in re.finditer(r"[.,]", s)]
    if seps and len(s) - seps[-1] - 1 <= 2:
        whole, frac = s[: seps[-1]], s[seps[-1] + 1 :]
    else:
        whole, frac = s, ""
    return f"{int(re.sub(r'[.,]', '', whole))}.{frac.ljust(2, '0')}"


def find_amount(text: str) -> str | None:
    for pattern in TOTAL_PRIORITY:
        for line in reversed(text.splitlines()):
            if re.search(pattern, line, re.I):
                nums = re.findall(NUMBER, line)
                if nums:
                    return parse_amount(nums[-1])
    return None


def find_currency(text: str) -> str | None:
    m = re.search(CURRENCY, text)
    if m:
        return "EUR" if m.group() in ("EUR", "€") else "CHF"
    if re.search(r"franken|swiss francs?", text, re.I):
        return "CHF"
    if re.search(r"\beuros?\b", text, re.I):
        return "EUR"
    return None


def parse_dates(text: str) -> list[tuple[int, date]]:
    found: list[tuple[int, date]] = []
    for m in re.finditer(r"\b(\d{1,2})\.(\d{1,2})\.(\d{4})\b", text):
        found.append((m.start(), date(int(m[3]), int(m[2]), int(m[1]))))
    for m in re.finditer(r"\b(\d{4})-(\d{2})-(\d{2})\b", text):
        found.append((m.start(), date(int(m[1]), int(m[2]), int(m[3]))))
    for m in re.finditer(r"\b(\d{1,2})\. (\w+) (\d{4})\b", text):
        if m[2] in MONTHS_DE:
            found.append((m.start(), date(int(m[3]), MONTHS_DE.index(m[2]) + 1, int(m[1]))))
    for m in re.finditer(r"\b(\w+) (\d{1,2}), (\d{4})\b", text):
        if m[1] in MONTHS_EN:
            found.append((m.start(), date(int(m[3]), MONTHS_EN.index(m[1]) + 1, int(m[2]))))
    return sorted(found)


def find_due_date(text: str) -> str | None:
    dates = parse_dates(text)
    for line_start, line in _lines(text):
        if DUE_LABEL.search(line):
            for pos, d in dates:
                if line_start <= pos < line_start + len(line):
                    return d.isoformat()
    terms = TERMS.search(text)
    if terms and dates:
        days = int(terms.group(1) or terms.group(2))
        return (dates[0][1] + timedelta(days=days)).isoformat()
    return None


def _lines(text: str) -> list[tuple[int, str]]:
    out, pos = [], 0
    for line in text.split("\n"):
        out.append((pos, line))
        pos += len(line) + 1
    return out


def find_issuer(text: str) -> str | None:
    lines = [ln.strip() for ln in text.splitlines()]
    m = re.search(r"^(?:From|Von):\s*(.+?)\s*<", text, re.M)
    if m:
        name = m.group(1)
        return None if name in ("Buchhaltung", "Accounts") else name
    for i, ln in enumerate(lines):
        if re.match(r"(?:Zahlbar an|Payable to):", ln) and i + 1 < len(lines):
            return lines[i + 1] or None
    first = lines[0] if lines else ""
    first = re.split(r"\s\|\s|,", first)[0].strip()
    # a name never starts with a digit: that is a postal code or a date, not an issuer
    if not first or re.match(r"(?:Rechnung|Invoice)\b", first, re.I) or not first[0].isalpha():
        return None
    return first


def classify(text: str) -> tuple[str, bool]:
    """Return the type and whether no cue matched at all (then a human should look)."""
    low = text.lower()
    if INVOICE_NO.search(text):
        return "invoice", False
    if any(c in low for c in OTHER_CUES):
        return "other", False
    offer = sum(c in low for c in OFFER_CUES)
    support = sum(c in low for c in SUPPORT_CUES)
    if offer == 0 and support == 0:
        return "other", True
    return ("offer_partner" if offer >= support else "support"), False


def predict(text: str) -> Prediction:
    doc_type, unsure = classify(text)
    pred = Prediction(doc_type=doc_type, handover=unsure)
    low = text.lower()
    if doc_type == "invoice":
        pred.issuer = find_issuer(text)
        pred.amount = find_amount(text)
        pred.currency = find_currency(text)
        pred.due_date = find_due_date(text)
        pred.handover = None in (pred.issuer, pred.amount, pred.currency, pred.due_date)
    elif doc_type in ("offer_partner", "support"):
        scores = {t: sum(c in low for c in cues) for t, cues in TOPIC_CUES.items()}
        best = max(scores, key=lambda t: scores[t])
        pred.topic = best if scores[best] > 0 else "other"
        if any(c in low for c in HIGH_CUES):
            pred.urgency = "high"
        elif any(c in low for c in LOW_CUES):
            pred.urgency = "low"
        else:
            pred.urgency = "normal"
    return pred
