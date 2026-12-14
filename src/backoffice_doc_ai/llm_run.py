"""Run a provider over documents and keep every raw answer, so nothing is lost on an abort."""

from __future__ import annotations

import json
import statistics
import time
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

from .evaluate import evaluate
from .extraction import parse_lenient, parse_response, response_schema
from .grounding import ground
from .prompt import PROMPT_VERSION, SYSTEM_PROMPT, user_message
from .providers import Provider, QuotaExhausted, RateLimited
from .rules import Prediction
from .schema import Document


@dataclass
class RunResult:
    done: int
    skipped: int
    stopped: str | None  # None, "RateLimited" or "QuotaExhausted"


def make_header(
    provider: Provider, config: dict[str, Any], cost: dict[str, Any],
    system_prompt: str = SYSTEM_PROMPT,
) -> dict[str, Any]:  # fmt: skip
    return {
        "type": "header", "model": provider.name, "run_date": date.today().isoformat(),
        "prompt_version": PROMPT_VERSION, "system_prompt": system_prompt,
        "user_template": user_message("<document text>"), "schema": response_schema(),
        "config": config, "cost": cost,
    }  # fmt: skip


def read_raw(path: Path) -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
    lines = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
    return lines[0], {r["id"]: r for r in lines[1:]}


def run(
    provider: Provider,
    docs: list[Document],
    raw_path: Path,
    header: dict[str, Any],
    min_interval: float = 0.0,
    sleep: Callable[[float], None] = time.sleep,
    system_prompt: str = SYSTEM_PROMPT,
) -> RunResult:
    """Append one line per answered document. Rerunning continues where a run stopped."""
    done: dict[str, dict[str, Any]] = {}
    if raw_path.exists():
        old_header, done = read_raw(raw_path)
        if (old_header["model"], old_header["prompt_version"]) != (
            header["model"], header["prompt_version"],
        ):  # fmt: skip
            raise RuntimeError("raw file belongs to another model or prompt version")
    else:
        raw_path.parent.mkdir(parents=True, exist_ok=True)
        raw_path.write_text(json.dumps(header, ensure_ascii=False) + "\n", encoding="utf-8",
                            newline="\n")  # fmt: skip
    schema = response_schema()
    count, skipped = 0, 0
    with raw_path.open("a", encoding="utf-8", newline="\n") as out:
        for doc in docs:
            if doc.gold.id in done:
                skipped += 1
                continue
            if count and min_interval:
                sleep(min_interval)
            try:
                c = provider.complete(system_prompt, user_message(doc.text), schema)
            except (RateLimited, QuotaExhausted) as exc:
                return RunResult(count, skipped, type(exc).__name__)
            _, error = parse_response(c.text)
            record = {
                "type": "doc", "id": doc.gold.id, "raw": c.text, "error": error,
                "input_tokens": c.input_tokens, "output_tokens": c.output_tokens,
                "seconds": round(c.seconds, 3), "stop_reason": c.stop_reason,
            }  # fmt: skip
            out.write(json.dumps(record, ensure_ascii=False) + "\n")
            out.flush()
            count += 1
    return RunResult(count, skipped, None)


def predictions(
    scored: list[Document], records: dict[str, dict[str, Any]], grounded: bool, lenient: bool
) -> tuple[list[Prediction], int]:
    """One prediction per document, from the saved raw answers. Also counts repaired answers."""
    preds: list[Prediction] = []
    repaired_count = 0
    for d in scored:
        raw = records[d.gold.id]["raw"]
        if lenient:
            extraction, repaired = parse_lenient(raw)
            repaired_count += repaired
        else:
            extraction, _ = parse_response(raw)
        pred = extraction.to_prediction() if extraction else Prediction("invalid", handover=True)
        preds.append(ground(pred, d.text) if grounded else pred)
    return preds, repaired_count


def summarize(docs: list[Document], raw_path: Path, grounded: bool = False) -> dict[str, Any]:
    """Score the saved answers. An unusable answer counts as wrong and goes to a human.

    With grounded=True, amount and currency that the document text does not contain are dropped
    and the document goes to a human (see grounding.py).
    """
    header, records = read_raw(raw_path)
    scored = [d for d in docs if d.gold.id in records]
    preds, _ = predictions(scored, records, grounded, lenient=False)
    result = evaluate(scored, preds)
    lenient_preds, rescued = predictions(scored, records, grounded, lenient=True)
    result["lenient"] = {
        "note": "same answers, but fields that do not belong to the type are dropped instead of "
        "rejecting the whole answer",
        "answers_rescued": rescued,
        "evaluation": evaluate(scored, lenient_preds),
    }
    recs = [records[d.gold.id] for d in scored]
    seconds = sorted(r["seconds"] for r in recs)
    result["llm"] = {
        "model": header["model"], "prompt_version": header["prompt_version"],
        "grounding_check": grounded,
        "run_date": header["run_date"], "documents_answered": len(recs),
        "documents_total": len(docs),
        "invalid_answers": dict(Counter(r["error"] for r in recs if r["error"])),
        "stop_reasons": dict(Counter(str(r["stop_reason"]) for r in recs)),
        "seconds_per_document": {
            "median": statistics.median(seconds),
            "p95": seconds[min(len(seconds) - 1, int(0.95 * len(seconds)))],
            "mean": round(statistics.fmean(seconds), 3),
        },
        "tokens": {
            "input_total": sum(r["input_tokens"] for r in recs),
            "output_total": sum(r["output_tokens"] for r in recs),
        },
        "cost": header["cost"],
    }  # fmt: skip
    return result
