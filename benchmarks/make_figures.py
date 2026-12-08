"""Math 6 figures from benchmarks/results/*.csv (PDF + PNG in benchmarks/figures/).

    MPLCONFIGDIR=.cache/phase1a/matplotlib .venv/bin/python -B benchmarks/make_figures.py

Palette: validated categorical slots (blue, orange, aqua, yellow) on white; every
method is also named on the axis or legend, so identity never relies on color alone.
"""

from __future__ import annotations

import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = Path(__file__).resolve().parent
RES, FIG = HERE / "results", HERE / "figures"
METHODS = [("exact_milp", "Exact MILP"), ("local_search", "Local search"),
           ("random_search", "Random search"), ("greedy", "Greedy")]
COLORS = {"exact_milp": "#257de0", "local_search": "#f47230", "random_search": "#00b894", "greedy": "#f2a600"}
INK, MUTED, GRID = "#191919", "#666666", "#e6e6e6"

plt.rcParams.update({"font.size": 9, "axes.edgecolor": MUTED, "axes.labelcolor": INK, "xtick.color": MUTED,
                     "ytick.color": MUTED, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "axes.axisbelow": True,
                     "legend.frameon": False, "savefig.dpi": 200, "pdf.fonttype": 42})


def load(name):
    with (RES / name).open(newline="") as handle:
        return list(csv.DictReader(handle))


def num(v):
    return None if v in ("", None) else float(v)


def save(fig, name):
    FIG.mkdir(exist_ok=True)
    for ext in ("pdf", "png"):
        fig.savefig(FIG / f"{name}.{ext}", bbox_inches="tight")
    plt.close(fig)


def rates_figure(summary):
    instances = [r for r in dict.fromkeys(row["instance"] for row in summary) if r != "ALL"]
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 2.8), sharey=True)
    width = 0.2
    for ax, key, title in ((axes[0], "feasibility_rate", "Feasible solution found"),
                           (axes[1], "optimal_rate", "Certified optimum reached")):
        for k, (m, label) in enumerate(METHODS):
            vals = [num(next(r for r in summary if r["instance"] == i and r["method"] == m)[key]) for i in instances]
            xs = [i + (k - 1.5) * width for i in range(len(instances))]
            ax.bar(xs, vals, width=width * 0.9, color=COLORS[m], label=label, linewidth=0)
        ax.set_xticks(range(len(instances)), instances, rotation=30, ha="right")
        ax.set_ylim(0, 1.05)
        ax.set_title(title, fontsize=9, color=INK, loc="left")
        ax.grid(axis="x", visible=False)
    axes[0].set_ylabel("Share of runs (certified subproblems)")
    axes[0].legend(ncol=4, loc="lower left", bbox_to_anchor=(0, 1.12), fontsize=8)
    save(fig, "feasibility_and_optimality_rates")


def gap_figure(runs):
    fig, ax = plt.subplots(figsize=(4.2, 2.8))
    data, labels, colors = [], [], []
    for m, label in METHODS[1:]:
        vals = [num(r["separation_gap"]) for r in runs if r["method"] == m and r["reference_status"].startswith("CERTIFIED")
                and r["feasible"] == "True"]
        data.append(vals)
        labels.append(f"{label}\n(n={len(vals)})")
        colors.append(COLORS[m])
    parts = ax.boxplot(data, patch_artist=True, widths=0.5, showfliers=True,
                       medianprops={"color": INK, "linewidth": 1.2},
                       flierprops={"marker": "o", "markersize": 3, "markerfacecolor": "none", "markeredgecolor": MUTED})
    for patch, c in zip(parts["boxes"], colors):
        patch.set_facecolor(c)
        patch.set_edgecolor(c)
        patch.set_alpha(0.85)
    ax.set_xticks(range(1, len(labels) + 1), labels)
    ax.set_ylabel("Separation gap to certified optimum\n(normalized ΔE00, feasible runs)")
    ax.axhline(0, color=COLORS["exact_milp"], linewidth=1.5)
    ax.text(0.98, 0.95, "Blue line: exact MILP, gap 0\n(certified reference)", color=INK, fontsize=7,
            va="top", ha="right", transform=ax.transAxes)
    save(fig, "separation_gap_distribution")


def runtime_figure(runs):
    fig, ax = plt.subplots(figsize=(5.2, 2.9))
    exact = {}
    for r in runs:
        if r["reference_status"].startswith("CERTIFIED"):
            exact[(r["instance"], r["eps2_index"], r["eps3_index"])] = num(r["exact_runtime_s"])
    data = [list(exact.values())]
    for m, _ in METHODS[1:]:
        data.append([num(r["runtime_s"]) for r in runs if r["method"] == m and r["reference_status"].startswith("CERTIFIED")])
    parts = ax.boxplot(data, patch_artist=True, widths=0.5, medianprops={"color": INK, "linewidth": 1.2},
                       flierprops={"marker": "o", "markersize": 3, "markerfacecolor": "none", "markeredgecolor": MUTED})
    for patch, (m, _) in zip(parts["boxes"], METHODS):
        patch.set_facecolor(COLORS[m])
        patch.set_edgecolor(COLORS[m])
        patch.set_alpha(0.85)
    ax.set_yscale("log")
    ax.set_xticks(range(1, 5), [label for _, label in METHODS])
    ax.set_ylabel("Wall-clock time per\nsubproblem run (s, log scale)")
    save(fig, "runtime_per_subproblem")


if __name__ == "__main__":
    runs = load("baseline_runs.csv")
    summary = load("summary_by_instance.csv")
    rates_figure(summary)
    gap_figure(runs)
    runtime_figure(runs)
    print("figures written to", FIG)
