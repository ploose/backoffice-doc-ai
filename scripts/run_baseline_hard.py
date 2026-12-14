"""Final measurement of the baselines on the hand-written cases. Prints numbers only."""

import json
from pathlib import Path
from typing import Any

from backoffice_doc_ai.evaluate import TYPES, evaluate, prf
from backoffice_doc_ai.rules import predict
from backoffice_doc_ai.schema import Document, load_cases
from backoffice_doc_ai.tfidf import make_model

root = Path(__file__).resolve().parent.parent
with (root / "data" / "generated.jsonl").open(encoding="utf-8") as f:
    train = [Document.model_validate_json(line) for line in f]
hard = load_cases(root / "data" / "hard")

model = make_model().fit([d.text for d in train], [d.gold.doc_type.value for d in train])
tfidf_pred = [str(p) for p in model.predict([d.text for d in hard])]
golds = [d.gold.doc_type.value for d in hard]

result: dict[str, Any] = {
    "data": "data/hard",
    "rules": evaluate(hard, [predict(d.text) for d in hard]),
    "tfidf_logreg": {
        "note": "document type only, trained on all of data/generated.jsonl",
        "type": prf(golds, tfidf_pred, TYPES),
        "type_correct": {"correct": sum(g == p for g, p in zip(golds, tfidf_pred, strict=True))},
    },
}
out = root / "results" / "baseline_hard.json"
text = json.dumps(result, indent=2, ensure_ascii=False) + "\n"
out.write_text(text, encoding="utf-8", newline="\n")
print(text)
