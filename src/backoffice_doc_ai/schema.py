from __future__ import annotations

import json
from enum import StrEnum
from pathlib import Path

from pydantic import BaseModel, model_validator


class DocType(StrEnum):
    INVOICE = "invoice"
    OFFER_PARTNER = "offer_partner"
    SUPPORT = "support"
    OTHER = "other"


class Urgency(StrEnum):
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"


class Topic(StrEnum):
    APPOINTMENT = "appointment"
    PRESCRIPTION = "prescription"
    ACCESS = "access"
    BILLING = "billing"
    TECHNICAL_ISSUE = "technical_issue"
    PARTNERSHIP = "partnership"
    OTHER = "other"


class Gold(BaseModel):
    """Gold label for one document.

    A field that is None means: not present in the text. For invoices that is
    the case where the system has to hand over to a human instead of guessing.
    """

    id: str
    language: str
    doc_type: DocType
    issuer: str | None = None
    amount: str | None = None  # normalised, dot as decimal separator: "1250.00"
    currency: str | None = None  # ISO code: "CHF", "EUR"
    due_date: str | None = None  # ISO date: "2026-03-31"
    topic: Topic | None = None
    urgency: Urgency | None = None

    @model_validator(mode="after")
    def fields_match_type(self) -> Gold:
        invoice_fields = (self.issuer, self.amount, self.currency, self.due_date)
        request_fields = (self.topic, self.urgency)
        is_request = self.doc_type in (DocType.OFFER_PARTNER, DocType.SUPPORT)
        if self.doc_type != DocType.INVOICE and any(f is not None for f in invoice_fields):
            raise ValueError(f"{self.id}: invoice fields set on a {self.doc_type} document")
        if not is_request and any(f is not None for f in request_fields):
            raise ValueError(f"{self.id}: topic/urgency set on a {self.doc_type} document")
        if is_request and (self.topic is None or self.urgency is None):
            raise ValueError(f"{self.id}: requests need topic and urgency")
        return self


class Document(BaseModel):
    gold: Gold
    text: str


def parse_case(raw: str) -> Document:
    """Parse a case file: a JSON header, a line with three dashes, then the raw text."""
    header, sep, text = raw.partition("\n---\n")
    if not sep:
        raise ValueError("case file needs a line with '---' between header and text")
    return Document(gold=Gold.model_validate(json.loads(header)), text=text.strip("\n"))


def load_cases(directory: Path) -> list[Document]:
    return [
        parse_case(p.read_text(encoding="utf-8").replace("\r\n", "\n"))
        for p in sorted(directory.glob("*.txt"))
    ]
