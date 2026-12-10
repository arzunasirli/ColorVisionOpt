"""Math 12 comparison figure (PDF + SVG in math12/figures/).

    MPLCONFIGDIR=.cache/phase1a/matplotlib .venv/bin/python -B math12/make_figure.py
"""

from __future__ import annotations

import json
import statistics
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = Path(__file__).resolve().parent
INK, MUTED, GRID = "#191919", "#666666", "#e6e6e6"
FORMS = {"full_pairwise": ("Full pairwise", "#f47230", "s"), "full_aggregated": ("Full aggregated", "#257de0", "^"),
         "dynamic_A": ("Dynamic A (pairwise rows)", "#00b894", "o"), "dynamic_B": ("Dynamic B (aggregated rows)", "#f2a600", "D")}
plt.rcParams.update({"font.size": 8, "axes.edgecolor": MUTED, "axes.labelcolor": INK, "xtick.color": MUTED,
                     "ytick.color": MUTED, "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
                     "grid.color": GRID, "grid.linewidth": 0.6, "axes.axisbelow": True, "legend.frameon": False,
                     "pdf.fonttype": 42, "svg.fonttype": "none"})


def main():
    rows = [json.loads(line) for line in (HERE / "results" / "runs.jsonl").read_text().splitlines()]
    ks = sorted({r["K"] for r in rows})
    fig, axes = plt.subplots(1, 2, figsize=(8.0, 3.0))
    for k_off, (form, (label, color, marker)) in enumerate(FORMS.items()):
        sel = [r for r in rows if r["formulation"] == form]
        off = (k_off - 1.5) * 0.06
        for r in sel:
            x = r["K"] * 2 ** off
            if r["status"] == "OPTIMAL":
                axes[0].scatter(x, r["end_to_end_s"], s=10, color=color, marker=marker, alpha=0.45, linewidths=0)
            else:
                axes[0].scatter(x, r["end_to_end_s"], s=26, color=color, marker="x", linewidths=1.2)
        med = [statistics.median(r["end_to_end_s"] for r in sel if r["K"] == k) for k in ks]
        axes[0].plot([k * 2 ** off for k in ks], med, color=color, marker=marker, linewidth=2, markersize=5, label=label)
        nnz = [statistics.median(r["peak_nonzeros"] for r in sel if r["K"] == k) for k in ks]
        axes[1].plot(ks, nnz, color=color, marker=marker, linewidth=2, markersize=5)
    axes[0].axhline(15, color=MUTED, linewidth=0.8, linestyle="--")
    axes[0].text(ks[0] * 0.92, 15, "15 s budget; × = not certified", color=MUTED, fontsize=7, va="bottom")
    axes[0].set_yscale("log")
    axes[0].set_ylabel("End-to-end time per subproblem (s, log)\nincl. rebuilding and checking")
    axes[1].set_yscale("log")
    axes[1].set_ylabel("Peak matrix nonzeros (median, log)")
    for ax in axes:
        ax.set_xscale("log", base=2)
        ax.set_xticks(ks, [str(k) for k in ks])
        ax.set_xlabel("Candidates per role (K)")
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h, l, ncol=4, loc="lower center", bbox_to_anchor=(0.5, 0.98), fontsize=7.5)
    fig.subplots_adjust(wspace=0.35)
    (HERE / "figures").mkdir(exist_ok=True)
    for ext in ("pdf", "svg"):
        fig.savefig(HERE / "figures" / f"constraint_generation.{ext}", bbox_inches="tight")
    plt.close(fig)
    print("figure written")


if __name__ == "__main__":
    main()
