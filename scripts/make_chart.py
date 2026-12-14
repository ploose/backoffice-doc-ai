"""Bar chart of the hard-case results, read from the saved result files. Calls no model.

Writes docs/hard_results.png. Rules and TF-IDF are shown in grey, the two models in colour.
Qwen is counted strictly: an invalid answer is wrong.
"""

import json
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402

root = Path(__file__).resolve().parent.parent
results = root / "results"


def load(name: str) -> dict[str, Any]:
    data: dict[str, Any] = json.loads((results / name).read_text(encoding="utf-8"))
    return data


def type_correct(evaluation: dict[str, Any]) -> int:
    return sum(round(c["recall"] * c["n"]) for c in evaluation["type"].values())


def counts(evaluation: dict[str, Any]) -> list[int | None]:
    return [
        type_correct(evaluation),
        evaluation["topic"]["correct"],
        evaluation["urgency"]["correct"],
        evaluation["invoice_auto"]["fully_correct"],
    ]


baseline = load("baseline_hard.json")
tfidf_correct = baseline["tfidf_logreg"]["type_correct"]["correct"]
rules = baseline["rules"]
qwen = load("ollama_hard_v2.json")
gemini = load("gemini_hard_v2.json")

n_type, n_topic = rules["n"], rules["topic"]["n"]
n_urgency, n_invoices = rules["urgency"]["n"], rules["invoice_auto"]["invoices"]
sizes = [n_type, n_topic, n_urgency, n_invoices]
labels = [
    f"Document type\n(of {n_type})",
    f"Topic\n(of {n_topic} requests)",
    f"Urgency\n(of {n_urgency} requests)",
    f"Invoices passed on\nwithout a person and\nfully correct (of {n_invoices})",
]

# name, colour, counts per group (None = the system does not do this)
SERIES: list[tuple[str, str, list[int | None]]] = [
    ("Rules", "#6b7280", counts(rules)),
    ("TF-IDF (type only)", "#b4bac3", [tfidf_correct, None, None, None]),
    ("Qwen 2.5 14B (local)", "#3b78ad", counts(qwen)),
    ("Gemini 3.5 Flash Lite (cloud)", "#cf7a2e", counts(gemini)),
]

INK, INK_SOFT, GRID = "#191919", "#666666", "#e6e6e6"
BAR = 0.19  # width of one bar, in group units
fig, ax = plt.subplots(figsize=(9, 5), dpi=200)
fig.patch.set_facecolor("white")
ax.set_facecolor("white")

for g in range(4):
    present = [(name, colour, c[g]) for name, colour, c in SERIES if c[g] is not None]
    left = g - BAR * len(present) / 2
    for i, (_, colour, value) in enumerate(present):
        assert value is not None
        share = 100 * value / sizes[g]
        x = left + BAR * (i + 0.5)
        ax.bar(x, share, BAR, color=colour, edgecolor="white", linewidth=1.5, zorder=3)
        ax.text(x, share + 1.5, str(value), ha="center", va="bottom", fontsize=9, color=INK)

ax.set_xticks(range(4))
ax.set_xticklabels(labels, fontsize=9, color=INK)
ax.set_ylim(0, 100)
ax.set_yticks([0, 25, 50, 75, 100])
ax.set_yticklabels([f"{t} %" for t in (0, 25, 50, 75, 100)], fontsize=9, color=INK_SOFT)
ax.grid(axis="y", color=GRID, linewidth=0.8, zorder=0)
ax.tick_params(axis="both", length=0)
for side in ("top", "right", "left"):
    ax.spines[side].set_visible(False)
ax.spines["bottom"].set_color(GRID)

handles = [Rectangle((0, 0), 1, 1, color=colour) for _, colour, _ in SERIES]
ax.legend(handles, [name for name, _, _ in SERIES], loc="lower center", bbox_to_anchor=(0.5, 1.0),
          ncol=4, frameon=False, fontsize=8.5, labelcolor=INK, handlelength=1.0,
          columnspacing=1.6)  # fmt: skip
ax.set_ylabel("Share of cases right", fontsize=9, color=INK_SOFT)
fig.text(0.01, 0.01, "Number above a bar: cases counted. Qwen counted strictly (an invalid answer "
         "is wrong). The 30 hand-written cases, prompt v2, one run each.",
         fontsize=7.5, color=INK_SOFT, ha="left")  # fmt: skip

fig.tight_layout(rect=(0, 0.03, 1, 1))
out = root / "docs" / "hard_results.png"
out.parent.mkdir(exist_ok=True)
fig.savefig(out, facecolor="white", metadata={"Software": None})
print(f"wrote {out.relative_to(root)}")
