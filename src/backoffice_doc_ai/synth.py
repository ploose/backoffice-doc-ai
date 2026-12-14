from __future__ import annotations

import random

from .schema import DocType, Document
from .synth_invoices import make_invoices
from .synth_mail import make_others, make_requests

SEED = 42
COUNTS = {DocType.INVOICE: 40, DocType.OFFER_PARTNER: 30, DocType.SUPPORT: 35, DocType.OTHER: 15}


def generate(seed: int = SEED) -> list[Document]:
    rng = random.Random(seed)
    docs: list[Document] = []
    for doc_type, n in COUNTS.items():
        n_de = n * 3 // 5  # 60 % German
        langs = ["de"] * n_de + ["en"] * (n - n_de)
        rng.shuffle(langs)
        if doc_type == DocType.INVOICE:
            docs += make_invoices(rng, langs)
        elif doc_type == DocType.OTHER:
            docs += make_others(rng, langs)
        else:
            docs += make_requests(rng, doc_type, langs)
    rng.shuffle(docs)
    for i, doc in enumerate(docs, 1):
        doc.gold.id = f"g{i:03d}"
    return docs
