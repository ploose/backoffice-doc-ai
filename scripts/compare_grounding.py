"""Same saved model answers, scored without and with the grounding check. Calls no model."""

import json
from pathlib import Path
from typing import Any

from backoffice_doc_ai.evaluate import invoice_outcomes
from backoffice_doc_ai.llm_run import predictions, read_raw
from backoffice_doc_ai.schema import Document

root = Path(__file__).resolve().parent.parent
raws = {
    "qwen2.5:14b (local)": root / "results/raw/ollama_qwen2.5-14b_v2_generated.jsonl",
    "gemini-3.5-flash-lite (cloud)": root
    / "results/raw/gemini_gemini-3.5-flash-lite_v2_generated.jsonl",
}
with (root / "data" / "generated.jsonl").open(encoding="utf-8") as f:
    docs = [Document.model_validate_json(line) for line in f]

result: dict[str, Any] = {"data": "data/generated.jsonl", "prompt_version": "v2", "models": {}}
for name, path in raws.items():
    records = read_raw(path)[1]
    scored = [d for d in docs if d.gold.id in records]
    entry: dict[str, Any] = {"documents": len(scored)}
    for label, grounded in (("without_check", False), ("with_check", True)):
        preds, _ = predictions(scored, records, grounded, lenient=False)
        entry[label] = {
            "amount_and_currency": invoice_outcomes(scored, preds, ["amount", "currency"]),
            "all_four_fields": invoice_outcomes(
                scored, preds, ["issuer", "amount", "currency", "due_date"]
            ),
        }
    before, _ = predictions(scored, records, False, lenient=False)
    after, _ = predictions(scored, records, True, lenient=False)
    entry["changed_by_the_check"] = [
        {"id": d.gold.id, "gold_amount": d.gold.amount, "model_amount": b.amount,
         "kept_amount": a.amount, "model_currency": b.currency, "kept_currency": a.currency}
        for d, b, a in zip(scored, before, after, strict=True)
        if (b.amount, b.currency) != (a.amount, a.currency)
    ]  # fmt: skip
    result["models"][name] = entry

out = root / "results" / "grounding_effect_v2.json"
out.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8",
               newline="\n")  # fmt: skip
for name, e in result["models"].items():
    print(name, f"({e['documents']} documents)")
    for label in ("without_check", "with_check"):
        for key in ("amount_and_currency", "all_four_fields"):
            print(f"  {label:14} {key:20} {e[label][key]}")
