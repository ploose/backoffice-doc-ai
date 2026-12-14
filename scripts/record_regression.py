"""Record the answers of the local model for the regression documents (needs Ollama).

Writes tests/fixtures/qwen_regression.jsonl (the 40 fixed documents), or with --known-failures
tests/fixtures/qwen_known_failures.jsonl (the two documents that failed before).
"""

import argparse
import json
from pathlib import Path

from backoffice_doc_ai.env import load_env_file
from backoffice_doc_ai.llm_run import make_header, run
from backoffice_doc_ai.providers import OllamaProvider
from backoffice_doc_ai.regression import known_failures, select
from backoffice_doc_ai.schema import Document

parser = argparse.ArgumentParser()
parser.add_argument("--known-failures", action="store_true")
args = parser.parse_args()

root = Path(__file__).resolve().parent.parent
load_env_file()
with (root / "data" / "generated.jsonl").open(encoding="utf-8") as f:
    docs = [Document.model_validate_json(line) for line in f]

chosen = known_failures(docs) if args.known_failures else select(docs)
name = "qwen_known_failures.jsonl" if args.known_failures else "qwen_regression.jsonl"

provider = OllamaProvider()
config = {"temperature": 0, "seed": 42, "num_ctx": provider.num_ctx, "tag": "default"}
cost = {"usd": None, "note": "local hardware, no per-token price"}
raw = root / "tests" / "fixtures" / name
if raw.exists():
    raw.unlink()
result = run(provider, chosen, raw, make_header(provider, config, cost))
print(json.dumps({"file": str(raw.relative_to(root)), "answered": result.done,
                  "stopped": result.stopped}))  # fmt: skip
