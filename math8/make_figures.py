"""Math 8 vector figures (PDF + SVG in math8/figures/).

    MPLCONFIGDIR=.cache/phase1a/matplotlib .venv/bin/python -B math8/make_figures.py
"""

from __future__ import annotations

import json
import statistics
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = Path(__file__).resolve().parent
RES, FIG = HERE / "results", HERE / "figures"
INK, MUTED, GRID = "#191919", "#666666", "#e6e6e6"
FORM = {"marginal": ("Marginal MILP", "#00b894", "o"), "pairwise": ("Pairwise threshold", "#f47230", "s"),
        "aggregated": ("Aggregated threshold", "#257de0", "^")}
plt.rcParams.update({"font.size": 8.5, "axes.edgecolor": MUTED, "axes.labelcolor": INK, "xtick.color": MUTED,
                     "ytick.color": MUTED, "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
                     "grid.color": GRID, "grid.linewidth": 0.6, "axes.axisbelow": True, "legend.frameon": False,
                     "pdf.fonttype": 42, "svg.fonttype": "none"})


def main():
    rows = [json.loads(line) for line in (RES / "benchmark_runs.jsonl").read_text().splitlines()]
    rows = [r for r in rows if r["status"] != "NOT_RUN"]
    ks = sorted({r["K"] for r in rows})
    opt = {(r["instance"], r["subproblem"]): r["milp_value"] for r in rows if r["status"] == "OPTIMAL"}
    fig, axes = plt.subplots(1, 3, figsize=(8.6, 2.8))
    for form, (label, color, marker) in FORM.items():
        sel = [r for r in rows if r["formulation"] == form]
        cons = [statistics.median(r["constraints"] for r in sel if r["K"] == k) for k in ks]
        axes[0].plot(ks, cons, marker=marker, color=color, linewidth=2, markersize=6, label=label)
        gaps, times = [], []
        for k in ks:
            g = [(opt[(r["instance"], r["subproblem"])] - r["lp_value"]) / opt[(r["instance"], r["subproblem"])]
                 for r in sel if r["K"] == k and (r["instance"], r["subproblem"]) in opt and r["lp_value"] is not None
                 and opt[(r["instance"], r["subproblem"])] > 0]
            gaps.append(statistics.median(g) if g else float("nan"))
            times.append(statistics.median(r["milp_s"] for r in sel if r["K"] == k))
            axes[2].scatter([k] * len([r for r in sel if r["K"] == k]), [r["milp_s"] for r in sel if r["K"] == k],
                            s=8, color=color, alpha=0.35, linewidths=0)
        axes[1].plot(ks, gaps, marker=marker, color=color, linewidth=2, markersize=6)
        axes[2].plot(ks, times, marker=marker, color=color, linewidth=2, markersize=6)
    axes[0].set_ylabel("Constraints (median)")
    axes[0].set_yscale("log")
    axes[1].set_ylabel("LP gap to certified optimum\n(median, shared objective F2)")
    axes[2].set_ylabel("MILP wall time (s, log)\nmedian line, runs as dots")
    axes[2].set_yscale("log")
    axes[2].axhline(10, color=MUTED, linewidth=0.8, linestyle="--")
    axes[2].text(ks[0], 10, " 10 s per-call limit", color=MUTED, fontsize=7, va="bottom")
    for ax in axes:
        ax.set_xscale("log", base=2)
        ax.set_xticks(ks, [str(k) for k in ks])
        ax.set_xlabel("Candidates per role (K)")
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, ncol=3, loc="lower center", bbox_to_anchor=(0.5, 0.98), fontsize=7.5)
    fig.subplots_adjust(wspace=0.55)
    FIG.mkdir(exist_ok=True)
    for ext in ("pdf", "svg"):
        fig.savefig(FIG / f"scalability.{ext}", bbox_inches="tight")
    plt.close(fig)
    print("figure written")


if __name__ == "__main__":
    main()
