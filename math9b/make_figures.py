"""Math 9B figures (PDF + PNG in math9b/figures/).

    MPLCONFIGDIR=.cache/phase1a/matplotlib .venv/bin/python -B math9b/make_figures.py
"""

from __future__ import annotations

import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = Path(__file__).resolve().parent
RES, FIG = HERE / "results", HERE / "figures"
INK, MUTED, GRID = "#191919", "#666666", "#e6e6e6"
CONF = {"C1_normal": ("Normal only", "#f2a600"), "C2_normal_redgreen": ("Normal + red-green", "#00b894"),
        "C3_accepted": ("Accepted (+ tritan)", "#257de0"), "C4_extended": ("Extended multi-severity", "#f47230")}
IDS = ["flatly-8", "darkly-8", "lux-8", "flatly-16", "darkly-16", "lux-16"]
plt.rcParams.update({"font.size": 8, "axes.edgecolor": MUTED, "axes.labelcolor": INK, "xtick.color": MUTED,
                     "ytick.color": MUTED, "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
                     "grid.color": GRID, "grid.linewidth": 0.6, "axes.axisbelow": True, "legend.frameon": False,
                     "savefig.dpi": 200, "pdf.fonttype": 42})


def read(name):
    with (RES / name).open(newline="") as handle:
        return list(csv.DictReader(handle))


def save(fig, name):
    FIG.mkdir(exist_ok=True)
    for ext in ("pdf", "png"):
        fig.savefig(FIG / f"{name}.{ext}", bbox_inches="tight")
    plt.close(fig)


def price_figure():
    rows = {(r["instance"], r["budget_from"], r["config"]): r for r in read("a_price_of_ignoring_cvd.csv")}
    fig, axes = plt.subplots(1, 2, figsize=(7.8, 2.9), sharey=True)
    width = 0.2
    for ax, budget in zip(axes, ("balanced", "maximum_separation")):
        for k, (c, (label, color)) in enumerate(CONF.items()):
            xs = [i + (k - 1.5) * width for i in range(len(IDS))]
            ax.bar(xs, [float(rows[(cid, budget, c)]["score_C4_extended"]) for cid in IDS], width=width * 0.92,
                   color=color, label=label, linewidth=0)
        ax.set_xticks(range(len(IDS)), IDS, rotation=30, ha="right")
        ax.set_title(f"Budgets matched to the accepted {budget.replace('_', '-')} palette", fontsize=8.5, loc="left", color=INK)
        ax.grid(axis="x", visible=False)
    axes[0].set_ylabel("Worst-case separation under all ten\nscenarios (normalized ΔE00)")
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h, l, ncol=4, loc="lower center", bbox_to_anchor=(0.5, 0.99), fontsize=7.5)
    fig.subplots_adjust(wspace=0.08)
    save(fig, "price_of_ignoring_cvd")


def discretization_figure():
    rows = read("d_discretization.csv")
    fig, axes = plt.subplots(1, 3, figsize=(7.8, 2.5), sharex=True)
    colors = {"flatly": "#257de0", "darkly": "#f47230", "lux": "#00b894"}
    for ax, sub in zip(axes, ("S1", "S2", "S3")):
        for theme, color in colors.items():
            pts = sorted((int(r["K"]), float(r["min_fidelity_weighted_delta_e2000"])) for r in rows
                         if r["theme"] == theme and r["subproblem"] == sub)
            ax.plot([p[0] for p in pts], [p[1] for p in pts], marker="o", color=color, linewidth=2, markersize=5, label=theme)
        ax.set_xscale("log", base=2)
        ax.set_xticks([8, 16, 32, 64], ["8", "16", "32", "64"])
        ax.set_title({"S1": "S1: separation ≥ 1.0", "S2": "S2: ≥ 2.0, power ≤ original",
                      "S3": "S3: ≥ 2.0, power ≤ ½ original"}[sub], fontsize=8, loc="left", color=INK)
        ax.set_xlabel("Candidates per role (K)")
    axes[0].set_ylabel("Certified minimum fidelity\ndeviation (weighted ΔE00)")
    axes[0].legend(fontsize=7.5)
    fig.subplots_adjust(wspace=0.35)
    save(fig, "discretization")


if __name__ == "__main__":
    price_figure()
    discretization_figure()
    print("figures written")
