"""Math 11 comparison figure (PDF + SVG in math11/figures/).

    MPLCONFIGDIR=.cache/phase1a/matplotlib .venv/bin/python -B math11/make_figures.py
"""

from __future__ import annotations

import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = Path(__file__).resolve().parent
INK, MUTED, GRID = "#191919", "#666666", "#e6e6e6"
COL = {"math10": "#9c9c9c", "internal": "#00b894", "hybrid_ea": "#257de0"}
LAB = {"math10": "Math 10 certified", "internal": "Internal incumbent only", "hybrid_ea": "Hybrid (NSGA-II witnesses)"}
plt.rcParams.update({"font.size": 8, "axes.edgecolor": MUTED, "axes.labelcolor": INK, "xtick.color": MUTED,
                     "ytick.color": MUTED, "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
                     "grid.color": GRID, "grid.linewidth": 0.6, "axes.axisbelow": True, "legend.frameon": False,
                     "pdf.fonttype": 42, "svg.fonttype": "none"})


def main():
    with (HERE / "results" / "runs.csv").open(newline="") as handle:
        rows = list(csv.DictReader(handle))
    key = {(r["instance"], r["tolerance"], r["method"]): r for r in rows}
    complete = [(c, t) for c, t in dict.fromkeys((r["instance"], r["tolerance"]) for r in rows)
                if key[(c, t, "math10")]["certified_complete"] == "True"]
    matched = [(c, t) for c, t in dict.fromkeys((r["instance"], r["tolerance"]) for r in rows) if (c, t) not in complete]
    fig, axes = plt.subplots(1, 3, figsize=(9.6, 3.0), gridspec_kw={"width_ratios": [1.3, 1.3, 0.8]})
    for ax, field, title in ((axes[0], "milp_calls", "MILP calls relative to Math 10"),
                             (axes[1], "end_to_end_s", "End-to-end time relative to Math 10\n(hybrid includes witness verification)")):
        for k, m in enumerate(("internal", "hybrid_ea")):
            xs = [i + (k - 0.5) * 0.36 for i in range(len(complete))]
            vals = [float(key[(c, t, m)][field]) / float(key[(c, t, "math10")][field]) for c, t in complete]
            ax.bar(xs, vals, width=0.34, color=COL[m], label=LAB[m], linewidth=0)
        ax.axhline(1.0, color=MUTED, linewidth=0.9)
        ax.set_xticks(range(len(complete)), [f"{c} {t}" for c, t in complete], fontsize=6.5, rotation=40, ha="right")
        ax.set_title(title, fontsize=8, loc="left", color=INK)
        ax.grid(axis="x", visible=False)
    for k, m in enumerate(("math10", "internal", "hybrid_ea")):
        xs = [i + (k - 1) * 0.26 for i in range(len(matched))]
        vals = [1 - int(key[(c, t, m)]["known_uncovered"]) / int(key[(c, t, m)]["known_vectors"]) for c, t in matched]
        axes[2].bar(xs, vals, width=0.24, color=COL[m], label=LAB[m] if m == "math10" else None, linewidth=0)
    axes[2].set_xticks(range(len(matched)), [f"{c}\n{t}" for c, t in matched], fontsize=6.5)
    axes[2].set_ylim(0, 1)
    axes[2].set_title("Matched 20 s budget: known vectors\nε-covered at interruption", fontsize=8, loc="left", color=INK)
    axes[2].grid(axis="x", visible=False)
    h, l = axes[0].get_legend_handles_labels()
    h2, l2 = axes[2].get_legend_handles_labels()
    fig.legend(h2 + h, l2 + l, ncol=3, loc="lower center", bbox_to_anchor=(0.5, 1.0), fontsize=7.5)
    fig.subplots_adjust(wspace=0.3)
    (HERE / "figures").mkdir(exist_ok=True)
    for ext in ("pdf", "svg"):
        fig.savefig(HERE / "figures" / f"hybrid_comparison.{ext}", bbox_inches="tight")
    plt.close(fig)
    print("figure written")


if __name__ == "__main__":
    main()
