"""Metrics. Every figure comes with its n, because at this size percentages are coarse."""

from __future__ import annotations

from collections import Counter
from typing import Any

from .rules import Prediction
from .schema import Document

INVOICE_FIELDS = ["issuer", "amount", "currency", "due_date"]


def same(field: str, gold: Any, pred: Any) -> bool:
    """Exact match. The issuer ignores case, because some layouts print it in capitals."""
    g, p = getattr(gold, field), getattr(pred, field)
    if field == "issuer" and g is not None and p is not None:
        return bool(g.casefold() == p.casefold())
    return bool(g == p)
TYPES = ["invoice", "offer_partner", "support", "other"]


def prf(golds: list[str], preds: list[str], labels: list[str]) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for label in labels:
        tp = sum(g == label and p == label for g, p in zip(golds, preds, strict=True))
        fp = sum(g != label and p == label for g, p in zip(golds, preds, strict=True))
        fn = sum(g == label and p != label for g, p in zip(golds, preds, strict=True))
        precision = tp / (tp + fp) if tp + fp else None
        recall = tp / (tp + fn) if tp + fn else None
        f1 = 2 * tp / (2 * tp + fp + fn) if tp + fp + fn else None
        out[label] = {"precision": precision, "recall": recall, "f1": f1, "n": tp + fn}
    return out


def evaluate(docs: list[Document], preds: list[Prediction]) -> dict[str, Any]:
    golds = [d.gold for d in docs]
    result: dict[str, Any] = {"n": len(docs)}
    result["type"] = prf(
        [g.doc_type.value for g in golds], [p.doc_type for p in preds], TYPES
    )
    pairs = list(zip(golds, preds, strict=True))

    invoices = [(g, p) for g, p in pairs if g.doc_type == "invoice"]
    fields = {}
    for f in INVOICE_FIELDS:
        ok = sum(same(f, g, p) for g, p in invoices)
        fields[f] = {"correct": ok, "n": len(invoices)}
    result["invoice_fields"] = fields
    # "amount correct" above also counts gold null and prediction null. Split it:
    with_amount = [(g, p) for g, p in invoices if g.amount is not None]
    result["amount_split"] = {
        "gold_has_amount": len(with_amount),
        "read_correctly": sum(same("amount", g, p) for g, p in with_amount),
        "gold_null_and_null_predicted": sum(
            g.amount is None and p.amount is None for g, p in invoices
        ),
        "gold_null_but_value_predicted": sum(
            g.amount is None and p.amount is not None for g, p in invoices
        ),
    }

    requests = [(g, p) for g, p in pairs if g.topic is not None]
    for f in ("topic", "urgency"):
        ok = sum(same(f, g, p) for g, p in requests)
        result[f] = {"correct": ok, "n": len(requests)}
    result["urgency_confusion"] = dict(
        Counter(f"{g.urgency}->{p.urgency}" for g, p in requests if g.urgency != p.urgency)
    )

    # Invoices that were processed without a human: how many of those are fully right?
    auto = [(g, p) for g, p in invoices if p.doc_type == "invoice" and not p.handover]
    auto_ok = sum(all(same(f, g, p) for f in INVOICE_FIELDS) for g, p in auto)
    wrong_amount = sum(not same("amount", g, p) for g, p in auto)
    must_hand_over = [
        (g, p) for g, p in invoices if any(getattr(g, f) is None for f in INVOICE_FIELDS)
    ]
    result["invoice_auto"] = {
        "invoices": len(invoices),
        "processed_automatically": len(auto),
        "fully_correct": auto_ok,
        "wrong_amount_passed_through": wrong_amount,
        "gold_has_gap": len(must_hand_over),
        "gap_handed_over": sum(p.handover for _, p in must_hand_over),
    }
    result["handover"] = {"handed_over": sum(p.handover for p in preds), "n": len(preds)}
    return result


def invoice_outcomes(
    docs: list[Document], preds: list[Prediction], fields: list[str]
) -> dict[str, int]:
    """Every gold invoice ends up in exactly one bucket.

    handover: a person looks at it, whatever else is true. correct: no handover and all the given
    fields right. wrong_without_handover: no handover and at least one given field wrong.
    """
    buckets = {"correct": 0, "handover": 0, "wrong_without_handover": 0}
    for doc, pred in zip(docs, preds, strict=True):
        if doc.gold.doc_type != "invoice":
            continue
        if pred.handover:
            buckets["handover"] += 1
        elif pred.doc_type == "invoice" and all(same(f, doc.gold, pred) for f in fields):
            buckets["correct"] += 1
        else:
            buckets["wrong_without_handover"] += 1
    return buckets
