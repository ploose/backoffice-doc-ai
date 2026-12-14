import json
from pathlib import Path
from typing import Any

from backoffice_doc_ai.evaluate import TYPES, evaluate, prf
from backoffice_doc_ai.rules import predict
from backoffice_doc_ai.schema import Document
from backoffice_doc_ai.tfidf import cross_validated_types

root = Path(__file__).resolve().parent.parent
with (root / "data" / "generated.jsonl").open(encoding="utf-8") as f:
    docs = [Document.model_validate_json(line) for line in f]

golds = [d.gold.doc_type.value for d in docs]
result: dict[str, Any] = {
    "data": "data/generated.jsonl",
    "rules": evaluate(docs, [predict(d.text) for d in docs]),
    "tfidf_logreg": {
        "note": "document type only, 5-fold cross-validation on the same documents",
        "type": prf(golds, cross_validated_types(docs), TYPES),
    },
}
out = root / "results" / "baseline_generated.json"
out.parent.mkdir(exist_ok=True)
text = json.dumps(result, indent=2, ensure_ascii=False) + "\n"
out.write_text(text, encoding="utf-8", newline="\n")
for name in ("rules", "tfidf_logreg"):
    print(name)
    for label, m in result[name]["type"].items():
        print(f"  {label:14} P={m['precision']:.3f} R={m['recall']:.3f} "
              f"F1={m['f1']:.3f} n={m['n']}")
