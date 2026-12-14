"""Record the answers of the local model for the fixed regression set (needs Ollama).

Without a flag this writes the fixture that the regression test reads. With --worse-prompt it
records the answers of a deliberately worse prompt, which the test uses to show that it notices.
"""

import argparse
import json
from pathlib import Path

from backoffice_doc_ai.env import load_env_file
from backoffice_doc_ai.llm_run import make_header, run
from backoffice_doc_ai.prompt import SYSTEM_PROMPT
from backoffice_doc_ai.providers import OllamaProvider
from backoffice_doc_ai.regression import select
from backoffice_doc_ai.schema import Document

# The edit: the sentences that say what to do with subtotals, down payments and missing totals.
REMOVED = (
    "If there is a subtotal, VAT and a total, use the total. If a down payment was already "
    "made, use the balance that is still due. "
)
REMOVED_TOO = " If no amount to pay is stated, use null. Do not add up line items yourself."

parser = argparse.ArgumentParser()
parser.add_argument("--worse-prompt", action="store_true")
args = parser.parse_args()

root = Path(__file__).resolve().parent.parent
load_env_file()
with (root / "data" / "generated.jsonl").open(encoding="utf-8") as f:
    docs = [Document.model_validate_json(line) for line in f]

prompt = SYSTEM_PROMPT
name = "qwen_regression.jsonl"
if args.worse_prompt:
    assert REMOVED in prompt and REMOVED_TOO in prompt
    prompt = prompt.replace(REMOVED, "").replace(REMOVED_TOO, "")
    name = "qwen_regression_worse_prompt.jsonl"

provider = OllamaProvider()
config = {"temperature": 0, "seed": 42, "num_ctx": provider.num_ctx, "tag": "default"}
cost = {"usd": None, "note": "local hardware, no per-token price"}
raw = root / "tests" / "fixtures" / name
if raw.exists():
    raw.unlink()
result = run(provider, select(docs), raw, make_header(provider, config, cost, prompt),
             system_prompt=prompt)  # fmt: skip
print(json.dumps({"file": str(raw.relative_to(root)), "answered": result.done,
                  "stopped": result.stopped}))  # fmt: skip
