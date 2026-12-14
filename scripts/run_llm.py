"""Run a model over the generated documents (default) or, on purpose, over the 30 hard cases."""

import argparse
import json
import re
from pathlib import Path
from typing import Any

from backoffice_doc_ai.env import load_env_file
from backoffice_doc_ai.llm_run import make_header, read_raw, run, summarize
from backoffice_doc_ai.prompt import PROMPT_VERSION
from backoffice_doc_ai.providers import GEMINI_CONFIG, GeminiProvider, OllamaProvider, Provider
from backoffice_doc_ai.schema import Document, load_cases

root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser()
parser.add_argument("--provider", choices=["gemini", "ollama"], required=True)
parser.add_argument("--data", choices=["generated", "hard"], default="generated")
parser.add_argument("--limit", type=int, help="only the first N documents (smoke test)")
parser.add_argument("--min-interval", type=float, default=0.0, help="seconds between requests")
parser.add_argument("--score-only", type=Path, help="score a saved raw file, call no model")
parser.add_argument("--thinking-level", default="low", choices=["none", "minimal", "low", "medium"])
parser.add_argument("--temperature", type=float, help="Gemini only; left out if not given")
args = parser.parse_args()

load_env_file()
if args.data == "hard":
    docs = load_cases(root / "data" / "hard")
else:
    with (root / "data" / "generated.jsonl").open(encoding="utf-8") as f:
        docs = [Document.model_validate_json(line) for line in f]
chosen = docs[: args.limit] if args.limit else docs


def write_summary(raw: Path) -> None:
    summary = summarize(chosen, raw)
    version = read_raw(raw)[0]["prompt_version"]
    out = root / "results" / f"{args.provider}_{args.data}_{version}.json"
    out.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8",
                   newline="\n")  # fmt: skip
    llm = summary["llm"]
    print(f"{llm['documents_answered']} of {llm['documents_total']} documents scored, "
          f"invalid {llm['invalid_answers']}, median {llm['seconds_per_document']['median']} s")


if args.score_only:
    write_summary(args.score_only)
    raise SystemExit(0)

provider: Provider
config: dict[str, Any]
if args.provider == "gemini":
    level = None if args.thinking_level == "none" else args.thinking_level
    provider = GeminiProvider(thinking_level=level, temperature=args.temperature)
    config = GEMINI_CONFIG | {"thinking_level": level, "temperature": args.temperature,
                              "seed": 42, "min_interval_s": args.min_interval}  # fmt: skip
    cost = {"usd": 0.0, "note": "free tier, no charge; a snapshot of one model family"}
else:
    provider = OllamaProvider()
    config = {"temperature": 0, "seed": 42, "num_ctx": provider.num_ctx, "tag": "default"}
    cost = {"usd": None, "note": "local hardware, no per-token price"}

name = re.sub(r"[^a-z0-9.]+", "-", provider.name.lower())
raw = root / "results" / "raw" / f"{args.provider}_{name}_{PROMPT_VERSION}_{args.data}.jsonl"
result = run(provider, chosen, raw, make_header(provider, config, cost), args.min_interval)
print(f"answered {result.done}, already saved {result.skipped}, stopped: {result.stopped}")
write_summary(raw)
