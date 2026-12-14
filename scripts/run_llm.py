"""Run a model over the 120 generated documents. The hard cases are deliberately not an option."""

import argparse
import json
import re
from pathlib import Path

from backoffice_doc_ai.env import load_env_file
from backoffice_doc_ai.llm_run import make_header, run, summarize
from backoffice_doc_ai.prompt import PROMPT_VERSION
from backoffice_doc_ai.providers import GEMINI_CONFIG, GeminiProvider, OllamaProvider, Provider
from backoffice_doc_ai.schema import Document

root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser()
parser.add_argument("--provider", choices=["gemini", "ollama"], required=True)
parser.add_argument("--limit", type=int, help="only the first N documents (smoke test)")
parser.add_argument("--min-interval", type=float, default=0.0, help="seconds between requests")
args = parser.parse_args()

load_env_file()
provider: Provider
if args.provider == "gemini":
    provider = GeminiProvider()
    config = GEMINI_CONFIG | {"thinking_level": provider.thinking_level}
    cost = {"usd": 0.0, "note": "free tier, no charge; a snapshot of one model family"}
else:
    provider = OllamaProvider()
    config = {"temperature": 0, "seed": 42, "num_ctx": provider.num_ctx, "tag": "default"}
    cost = {"usd": None, "note": "local hardware, no per-token price"}

with (root / "data" / "generated.jsonl").open(encoding="utf-8") as f:
    docs = [Document.model_validate_json(line) for line in f]
name = re.sub(r"[^a-z0-9.]+", "-", provider.name.lower())
tag = f"{args.provider}_{name}_{PROMPT_VERSION}"
raw = root / "results" / "raw" / f"{tag}_generated.jsonl"
chosen = docs[: args.limit] if args.limit else docs
header = make_header(provider, config, cost)
result = run(provider, chosen, raw, header, args.min_interval)
print(f"answered {result.done}, already saved {result.skipped}, stopped: {result.stopped}")

summary = summarize(chosen, raw)
out = root / "results" / f"{args.provider}_generated_{PROMPT_VERSION}.json"
text = json.dumps(summary, indent=2, ensure_ascii=False) + "\n"
out.write_text(text, encoding="utf-8", newline="\n")
llm = summary["llm"]
print(f"{llm['documents_answered']} of {llm['documents_total']} documents scored, "
      f"invalid {llm['invalid_answers']}, median {llm['seconds_per_document']['median']} s")
