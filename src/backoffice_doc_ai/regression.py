"""The fixed regression set and the check that runs on recorded answers (no model call)."""

import random
import re
from pathlib import Path
from typing import Any

from .evaluate import invoice_outcomes
from .extraction import response_schema
from .grounding import numbers_in
from .llm_run import predictions, read_raw
from .prompt import SYSTEM_PROMPT, user_message
from .schema import Document

SEED = 42
# Two invoices where the local model returned a wrong amount that passed without a handover.
# Kept apart from the 40 documents: they were picked because they failed, not drawn by chance.
KNOWN_FAILURES = ("g081", "g092")
PER_OTHER_TYPE = 10
# Ten invoices. Few of them are plain, because plain ones are not where a worse prompt fails.
INVOICE_MIX = {"simple": 3, "breakdown": 3, "down": 2, "words": 1, "none": 1}

BREAKDOWN = re.compile(r"Subtotal|Zwischensumme|Zwischentotal|VAT|MwSt|USt|Netto|Net amount", re.I)
DOWN_PAYMENT = re.compile(
    r"Anzahlung|down payment|deposit|already paid|bereits bezahlt|Restbetrag|balance", re.I
)


def invoice_variant(doc: Document) -> str:
    """Guess the layout kind from the text. A rough sort for picking documents, not a label."""
    if doc.gold.amount is None:
        return "none"
    if doc.gold.amount not in numbers_in(doc.text):
        return "words"
    if DOWN_PAYMENT.search(doc.text):
        return "down"
    return "breakdown" if BREAKDOWN.search(doc.text) else "simple"


def select(docs: list[Document]) -> list[Document]:
    rng = random.Random(SEED)
    invoices = [d for d in docs if d.gold.doc_type.value == "invoice"]
    chosen: list[Document] = []
    for variant, n in INVOICE_MIX.items():
        chosen += rng.sample([d for d in invoices if invoice_variant(d) == variant], n)
    for doc_type in ("offer_partner", "support", "other"):
        pool = [d for d in docs if d.gold.doc_type.value == doc_type]
        chosen += rng.sample(pool, PER_OTHER_TYPE)
    return sorted(chosen, key=lambda d: d.gold.id)


def known_failures(docs: list[Document]) -> list[Document]:
    return [d for d in docs if d.gold.id in KNOWN_FAILURES]


def stale_parts(header: dict[str, Any]) -> list[str]:
    """Which parts of the recorded request differ from the code as it is now."""
    now = {
        "system_prompt": SYSTEM_PROMPT,
        "user_template": user_message("<document text>"),
        "schema": response_schema(),
    }
    return [name for name, value in now.items() if header[name] != value]


def amount_outcomes(docs: list[Document], raw_path: Path, grounded: bool = True) -> dict[str, int]:
    """Invoices sorted into correct, handover and wrong-without-handover (amount and currency)."""
    _, records = read_raw(raw_path)
    scored = [d for d in docs if d.gold.id in records]
    preds, _ = predictions(scored, records, grounded, lenient=False)
    return invoice_outcomes(scored, preds, ["amount", "currency"])
