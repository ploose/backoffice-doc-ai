"""Print one hard case and what the four systems answered, as Markdown.

The answers of the two models are read from the saved raw answers in results/raw/. The rules and
the TF-IDF classifier have no per-case file, so they are computed again (the rules are frozen, the
classifier is trained on data/generated.jsonl).
"""

import argparse
from pathlib import Path

from backoffice_doc_ai.evaluate import same
from backoffice_doc_ai.extraction import parse_response
from backoffice_doc_ai.llm_run import read_raw
from backoffice_doc_ai.rules import Prediction, predict
from backoffice_doc_ai.schema import Document, Gold, load_cases
from backoffice_doc_ai.tfidf import make_model

FIELDS = ("issuer", "amount", "currency", "due_date")

parser = argparse.ArgumentParser()
parser.add_argument("case", help="for example h05")
case_id = parser.parse_args().case

root = Path(__file__).resolve().parent.parent
doc = next(d for d in load_cases(root / "data" / "hard") if d.gold.id == case_id)
with (root / "data" / "generated.jsonl").open(encoding="utf-8") as f:
    train = [Document.model_validate_json(line) for line in f]


def from_raw(name: str) -> Prediction:
    _, records = read_raw(root / "results" / "raw" / name)
    extraction, _ = parse_response(records[case_id]["raw"])
    return extraction.to_prediction() if extraction else Prediction("invalid", handover=True)


def verdict(gold: Gold, pred: Prediction) -> str:
    if pred.doc_type != gold.doc_type.value:
        return "wrong type" if pred.handover else "wrong type, not handed to a person"
    gap = any(getattr(gold, f) is None for f in FIELDS)
    if pred.handover:
        return "right: handed to a person" if gap else "handed to a person, not needed"
    return "right" if all(same(f, gold, pred) for f in FIELDS) else "wrong, not handed to a person"


def cell(value: str | None) -> str:
    return "none" if value is None else value


tfidf = make_model().fit([d.text for d in train], [d.gold.doc_type.value for d in train])
tfidf_type = str(tfidf.predict([doc.text])[0])

systems = {
    "Rules": predict(doc.text),
    "Qwen 2.5 14B": from_raw("ollama_qwen2.5-14b_v2_hard.jsonl"),
    "Gemini 3.5 Flash Lite": from_raw("gemini_gemini-3.5-flash-lite_v2_hard.jsonl"),
}

g = doc.gold
print("```")
print(doc.text)
print("```\n")
print(f"Gold label: type `{g.doc_type.value}`, amount {cell(g.amount)}, "
      f"currency {cell(g.currency)}, due date {cell(g.due_date)}.\n")  # fmt: skip
print("| System | Type | Amount | Due date | Handed to a person | Verdict |")
print("|---|---|---|---|---|---|")
for name, p in systems.items():
    print(f"| {name} | {p.doc_type} | {cell(p.amount)} | {cell(p.due_date)} | "
          f"{'yes' if p.handover else 'no'} | {verdict(g, p)} |")  # fmt: skip
right = "right" if tfidf_type == g.doc_type.value else "wrong type"
print(f"| TF-IDF | {tfidf_type} | not read | not read | not available |"
      f" {right} (type only) |")  # fmt: skip
