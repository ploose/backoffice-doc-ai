"""Two measurements for the pseudonymisation. Calls no model.

1. Does it change what the frozen rules read from the 120 generated documents?
2. How much invented personal data is still in the text afterwards? The snippets below are
   written by hand and appended to the generated documents. They are not a sample of real
   mail: they show which spellings the regexes handle and which they do not.
"""

import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

from backoffice_doc_ai.pseudonymize import pseudonymize
from backoffice_doc_ai.rules import predict
from backoffice_doc_ai.schema import Document

root = Path(__file__).resolve().parent.parent
with (root / "data" / "generated.jsonl").open(encoding="utf-8") as f:
    docs = [Document.model_validate_json(line) for line in f]

# 1. Effect on extraction and false replacements in the data as it is.
changed = 0
replaced: Counter[str] = Counter()
for d in docs:
    cleaned, found = pseudonymize(d.text)
    replaced.update(found)
    changed += cleaned != d.text
same_prediction = sum(predict(pseudonymize(d.text)[0]) == predict(d.text) for d in docs)

# 2. Invented personal data: (kind, snippet, the string that must be gone).
SNIPPETS: list[tuple[str, str, str]] = [
    ("email", "Kontakt: anna.muster@example.ch", "anna.muster@example.ch"),
    ("email", "Reply to Anna.Muster+b@mail.example.com", "anna.muster+b@mail.example.com"),
    ("email", "Mail: anna dot muster at example dot ch", "anna dot muster at example dot ch"),
    ("phone", "Tel. 079 123 45 67", "0791234567"),
    ("phone", "Mobile: +41 79 123 45 67", "41791234567"),
    ("phone", "Tel 079/123 45 67", "0791234567"),
    ("phone", "Telefon 0791234567", "0791234567"),
    ("phone", "Phone: +41 (0)79 123 45 67", "41791234567"),
    ("phone", "Telefon: 071 222 33 44", "0712223344"),
    ("phone", "Tel. 079 123 4567", "0791234567"),
    ("phone", "Erreichbar unter null sieben neun eins zwei drei vier", "null sieben neun"),
    ("ahv", "AHV-Nr. 756.1234.5678.97", "7561234567897"),
    ("ahv", "AHV 756 1234 5678 97", "7561234567897"),
    ("ahv", "AHV: 7561234567897", "7561234567897"),
    ("iban", "IBAN CH93 0076 2011 6238 5295 7", "CH9300762011623852957"),
    ("iban", "IBAN: CH9300762011623852957", "CH9300762011623852957"),
    ("iban", "IBAN DE89 3704 0044 0532 0130 00", "DE89370400440532013000"),
    ("iban", "iban ch93 0076 2011 6238 5295 7", "ch9300762011623852957"),
    ("birth_date", "geboren am 03.03.1985", "03.03.1985"),
    ("birth_date", "Geburtsdatum: 3. März 1985", "3. März 1985"),
    ("birth_date", "Date of birth: 1985-03-03", "1985-03-03"),
    ("birth_date", "DOB 03/03/1985", "03/03/1985"),
    ("birth_date", "Patientin (*03.03.1985)", "03.03.1985"),
    ("birth_date", "Jahrgang 1985, Mutter von zwei Kindern", "Jahrgang 1985"),
    ("address", "Seestrasse 9, 9400 Rorschach", "Seestrasse 9"),
    ("address", "Bahnhofplatz 2 8001 Zürich", "Bahnhofplatz 2"),
    ("address", "Hauptstr. 14, CH-9000 St. Gallen", "Hauptstr. 14"),
    ("address", "Rue du Lac 3, 1003 Lausanne", "Rue du Lac 3"),
    ("address", "Ich wohne an der Seestrasse 9 in Rorschach", "Seestrasse 9"),
    ("name", "Freundliche Grüsse\nAnna Muster", "Muster"),
    ("name", "Best regards\nJohn Smith", "Smith"),
    ("name", "Danke\nA. Keller", "Keller"),
    ("name", "Sehr geehrte Frau Muster", "Muster"),
    ("name", "Dear Mr. Smith", "Smith"),
    ("name", "Von: Anna Muster <anna@example.ch>", "Muster"),
    ("name", "Mein Name ist Anna Muster.", "Muster"),
    ("name", "Freundliche Grüsse\nANNA MUSTER", "MUSTER"),
    ("name", "Freundliche Grüsse\nAnna Muster-Keller", "Muster-Keller"),
]


def gone(needle: str, text: str) -> bool:
    flat = re.sub(r"[^0-9A-Za-zÄÖÜäöüéèà]", "", text).lower()
    return re.sub(r"[^0-9A-Za-zÄÖÜäöüéèà]", "", needle).lower() not in flat


rows: list[dict[str, Any]] = []
for i, (kind, snippet, needle) in enumerate(SNIPPETS):
    doc = docs[i % len(docs)]
    cleaned, _ = pseudonymize(doc.text + "\n\n" + snippet)
    rows.append({"kind": kind, "snippet": snippet, "removed": gone(needle, cleaned)})

by_kind: dict[str, dict[str, int]] = {}
for row in rows:
    k = by_kind.setdefault(row["kind"], {"removed": 0, "total": 0})
    k["total"] += 1
    k["removed"] += row["removed"]

result = {
    "generated_documents": len(docs),
    "documents_changed_by_pseudonymisation": changed,
    "replacements_in_generated_data": dict(replaced),
    "rules_prediction_unchanged": f"{same_prediction} of {len(docs)}",
    "injected_snippets": len(rows),
    "removed_by_kind": by_kind,
    "not_removed": [r["snippet"] for r in rows if not r["removed"]],
}
out = root / "results" / "pseudonymization.json"
out.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8",
               newline="\n")  # fmt: skip
print(json.dumps(result, indent=2, ensure_ascii=False))
