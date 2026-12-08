"""Math 9 figures (PDF + PNG in math9/figures/).

    MPLCONFIGDIR=.cache/phase1a/matplotlib .venv/bin/python -B math9/make_figures.py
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
VAR = {"M100": ("Machado 100 (primary)", "#257de0", "o"), "BRETTEL": ("Brettel dichromacy", "#f47230", "s"),
       "M80": ("Machado 80 (anomalous)", "#00b894", "^"), "M50": ("Machado 50 (anomalous)", "#f2a600", "D")}
PALS = [("original", "Original"), ("minimum_deviation", "Min. deviation"), ("balanced", "Balanced"),
        ("maximum_separation", "Max. separation"), ("minimum_power", "Min. power")]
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


def cvd_figure():
    rows = {(r["instance"], r["palette"], r["variant"]): float(r["separation"]) for r in read("cvd_evaluation.csv")}
    fig, axes = plt.subplots(2, 3, figsize=(7.8, 4.4), sharey=True, sharex=True)
    for ax, cid in zip(axes.flat, IDS):
        for k, (v, (label, color, marker)) in enumerate(VAR.items()):
            xs = [i + (k - 1.5) * 0.17 for i in range(len(PALS))]
            ax.scatter(xs, [rows[(cid, p, v)] for p, _ in PALS], s=22, color=color, marker=marker, label=label,
                       linewidths=0.5, edgecolors="white", zorder=3)
        ax.set_title(cid, fontsize=8.5, color=INK, loc="left")
        ax.set_xticks(range(len(PALS)), [n for _, n in PALS], rotation=35, ha="right")
        ax.grid(axis="x", visible=False)
    for ax in axes[:, 0]:
        ax.set_ylabel("Worst-case separation\n(normalized ΔE00)")
    h, l = axes[0, 0].get_legend_handles_labels()
    fig.legend(h, l, ncol=4, loc="lower center", bbox_to_anchor=(0.5, 0.98), fontsize=7.5)
    fig.subplots_adjust(hspace=0.25, wspace=0.08)
    save(fig, "cvd_model_sensitivity")


def oled_figure():
    rows = read("oled_full_render_power.csv")
    fig, axes = plt.subplots(2, 3, figsize=(7.8, 4.2), sharex=True)
    for ax, cid in zip(axes.flat, IDS):
        for i, (p, _) in enumerate(PALS[1:]):
            vals = [float(r["percent_change_vs_original"]) for r in rows if r["instance"] == cid and r["palette"] == p]
            nom = next(float(r["percent_change_vs_original"]) for r in rows
                       if r["instance"] == cid and r["palette"] == p and r["scenario"] == "nominal")
            ax.plot([i, i], [min(vals), max(vals)], color="#257de0", linewidth=5, solid_capstyle="round", alpha=0.35)
            ax.scatter([i], [nom], s=18, color="#257de0", zorder=3)
        ax.axhline(0, color=MUTED, linewidth=0.8)
        ax.set_title(cid, fontsize=8.5, color=INK, loc="left")
        ax.set_xticks(range(4), [n for _, n in PALS[1:]], rotation=35, ha="right")
        ax.grid(axis="x", visible=False)
    for ax in axes[:, 0]:
        ax.set_ylabel("Modeled power change\nvs original (%)")
    fig.text(0.5, 0.98, "Dot: historical coefficients. Bar: range over 49 hypothetical ±10/±20% coefficient scenarios",
             ha="center", fontsize=7.5, color=INK)
    fig.subplots_adjust(hspace=0.3, wspace=0.35)
    save(fig, "oled_coefficient_sensitivity")


if __name__ == "__main__":
    cvd_figure()
    oled_figure()
    print("figures written")
