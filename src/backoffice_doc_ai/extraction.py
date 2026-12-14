"""The answer a model has to give, and the check that decides whether an answer is usable."""

from __future__ import annotations

import json
from datetime import date
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

from .rules import Prediction
from .schema import DocType, Topic, Urgency

REQUESTS = (DocType.OFFER_PARTNER, DocType.SUPPORT)


class Extraction(BaseModel):
    """Every field is required, so a model has to say null instead of leaving a field out."""

    model_config = ConfigDict(extra="forbid")

    doc_type: DocType
    issuer: str | None = Field(description="Sender of the invoice as written, or null.")
    amount: str | None = Field(
        # [0-9] and not \d: the local runtime fails to parse \d in its grammar
        pattern=r"^[0-9]+\.[0-9]{2}$",
        description="Amount still to pay, digits with a dot and two decimals, e.g. 1250.00. "
        "Null if the document does not state it.",
    )
    currency: Literal["CHF", "EUR"] | None = Field(description="Currency of the amount, or null.")
    due_date: str | None = Field(
        pattern=r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$", description="Due date as YYYY-MM-DD, or null."
    )
    topic: Topic | None = Field(description="Only for offer_partner and support, else null.")
    urgency: Urgency | None = Field(description="Only for offer_partner and support, else null.")
    unsure: bool = Field(description="True if a human should look at this document.")

    @field_validator("due_date")
    @classmethod
    def due_date_is_a_real_date(cls, v: str | None) -> str | None:
        if v is not None:
            date.fromisoformat(v)  # the pattern checks the shape, this checks 2026-02-30
        return v

    @model_validator(mode="after")
    def fields_match_type(self) -> Extraction:
        invoice = (self.issuer, self.amount, self.currency, self.due_date)
        if self.doc_type != DocType.INVOICE and any(f is not None for f in invoice):
            raise ValueError("invoice fields set on a document that is not an invoice")
        is_request = self.doc_type in REQUESTS
        if not is_request and (self.topic is not None or self.urgency is not None):
            raise ValueError("topic or urgency set on a document that is not a request")
        if is_request and (self.topic is None or self.urgency is None):
            raise ValueError("a request needs topic and urgency")
        return self

    def to_prediction(self) -> Prediction:
        """Same shape as the rule baseline, so both go through the same evaluation."""
        missing = self.doc_type == DocType.INVOICE and None in (
            self.issuer, self.amount, self.currency, self.due_date
        )  # fmt: skip
        return Prediction(
            doc_type=self.doc_type.value,
            issuer=self.issuer,
            amount=self.amount,
            currency=self.currency,
            due_date=self.due_date,
            topic=self.topic.value if self.topic else None,
            urgency=self.urgency.value if self.urgency else None,
            handover=self.unsure or missing,
        )


def response_schema() -> dict[str, Any]:
    """JSON schema sent to the provider, so the answer is constrained at generation time.

    References are inlined: not every local runtime resolves $ref, and both providers should
    get the same flat schema.
    """
    schema = Extraction.model_json_schema()
    defs = schema.pop("$defs")

    def inline(node: Any) -> Any:
        if isinstance(node, dict):
            if "$ref" in node:
                return inline(defs[node["$ref"].rsplit("/", 1)[1]])
            return {k: inline(v) for k, v in node.items()}
        if isinstance(node, list):
            return [inline(v) for v in node]
        return node

    result: dict[str, Any] = inline(schema)
    return result


def parse_response(text: str) -> tuple[Extraction | None, str | None]:
    """Return the extraction, or the reason it was unusable: 'json' or 'schema'.

    Callers count the reasons. An unusable answer is never repaired or retried here.
    """
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return None, "json"
    try:
        return Extraction.model_validate(data), None
    except ValidationError:
        return None, "schema"


def parse_lenient(text: str) -> tuple[Extraction | None, bool]:
    """Second reading, shown next to the strict one: fields that do not belong to the type are
    dropped instead of rejecting the answer. A bad amount or date still makes it unusable.

    Returns the extraction and whether it needed that repair.
    """
    extraction, error = parse_response(text)
    if extraction is not None or error == "json":
        return extraction, False
    data = json.loads(text)
    if not isinstance(data, dict):
        return None, False
    if data.get("doc_type") != DocType.INVOICE:
        data.update(issuer=None, amount=None, currency=None, due_date=None)
    if data.get("doc_type") not in REQUESTS:
        data.update(topic=None, urgency=None)
    try:
        return Extraction.model_validate(data), True
    except ValidationError:
        return None, False
