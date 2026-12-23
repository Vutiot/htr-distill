"""Draw the distillation curve on Poissy: words wrong on the test set against teacher lines used for training.

    pip install matplotlib
    python scripts/plot_poissy_curve.py            # -> results/poissy-curve.png
"""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from htr_distill.evaluate import load_pairs
from htr_distill.metrics import evaluate
from htr_distill.normalize import Level

GT = Path("corpus/poissy/test/gt.jsonl")
PRED = Path("results/poissy_test")
SIZES = [0, 200, 1000, 5000]
STUDENTS = [
    ("PyLaia", "#B45309", "s", ["pylaia-rimes-white", *(f"pylaia-poissy-{n}" for n in SIZES[1:])]),
    ("Qwen3-VL-8B", "#1D4ED8", "o", ["qwen3-vl-8b-zeroshot", *(f"qwen3-vl-8b-poissy-{n}" for n in SIZES[1:])]),
]


def wer(name: str) -> tuple[float, float, float]:
    _, refs, hyps, missing = load_pairs(GT, PRED / f"{name}.jsonl")
    if missing:
        raise SystemExit(f"{name}: {missing} test lines missing")
    report, _ = evaluate(refs, hyps, normalizer=Level("nopunct"))
    return 100 * report.wer, 100 * report.wer_ci[0], 100 * report.wer_ci[1]


plt.rcParams.update({"font.size": 11, "axes.spines.top": False, "axes.spines.right": False})
fig, ax = plt.subplots(figsize=(6.6, 4.3), layout="constrained")
x = range(len(SIZES))
for label, color, marker, names in STUDENTS:
    mid, low, high = zip(*map(wer, names))
    err = [[m - a for m, a in zip(mid, low)], [b - m for m, b in zip(mid, high)]]
    ax.errorbar(x, mid, yerr=err, color=color, marker=marker, lw=2, ms=6, capsize=3, elinewidth=1)
    ax.annotate(f"{label}\n{mid[-1]:.0f} %", (x[-1], mid[-1]), (12, 0), textcoords="offset points", color=color, va="center")
mid, low, high = wer("teacher-opus-5-6-v1-b25")
ax.axhspan(low, high, color="0.88", lw=0)
ax.axhline(mid, color="0.35", lw=1.2, ls="--")
ax.text(0.05, high + 1.2, f"Opus 5.6 (teacher) {mid:.0f} %", color="0.3")
ax.set_xticks(x, ["0\n(not trained\non Poissy)", "200", "1,000", "5,000"])
ax.set_xlim(-0.2, 3.95)
ax.set_ylim(0, 90)
ax.set_xticks(x)
ax.grid(axis="y", color="0.92")
ax.set_axisbelow(True)
ax.set_xlabel("Training lines read by Opus 5.6 (bars and band: 95 % intervals)")
ax.set_ylabel("Words wrong on the test set (WER, %)")
ax.set_title("Both small models keep improving with more teacher lines", loc="left", fontsize=11)
fig.savefig("results/poissy-curve.png", dpi=200)
