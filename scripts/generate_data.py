from pathlib import Path

from backoffice_doc_ai.synth import SEED, generate

out = Path(__file__).resolve().parent.parent / "data" / "generated.jsonl"
docs = generate(SEED)
out.write_text("".join(d.model_dump_json() + "\n" for d in docs), encoding="utf-8", newline="\n")
print(f"wrote {len(docs)} documents to {out.name} (seed {SEED})")
