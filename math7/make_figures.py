"""Math 7 figures (PDF + PNG in math7/figures/).

    MPLCONFIGDIR=.cache/phase1a/matplotlib .venv/bin/python -B math7/make_figures.py
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = Path(__file__).resolve().parent
RES, FIG = HERE / "results", HERE / "figures"
INK, MUTED, GRID = "#191919", "#666666", "#e6e6e6"
BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
FORM = {"marginal": ("Marginal MILP", AQUA), "pairwise": ("Pairwise threshold", ORANGE),
        "aggregated": ("Aggregated threshold", BLUE)}
plt.rcParams.update({"font.size": 8.5, "axes.edgecolor": MUTED, "axes.labelcolor": INK, "xtick.color": MUTED,
                     "ytick.color": MUTED, "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
                     "grid.color": GRID, "grid.linewidth": 0.6, "axes.axisbelow": True, "legend.frameon": False,
                     "savefig.dpi": 200, "pdf.fonttype": 42})


def save(fig, name):
    FIG.mkdir(exist_ok=True)
    for ext in ("pdf", "png"):
        fig.savefig(FIG / f"{name}.{ext}", bbox_inches="tight")
    plt.close(fig)


def fronts_figure():
    fronts = json.loads((RES / "part_a_fronts.json").read_text())
    ids = [i for i in ("flatly-8", "darkly-8", "lux-8") if i in fronts]
    fig, axes = plt.subplots(1, len(ids), figsize=(8.6, 2.7))
    for ax, cid in zip(axes, ids):
        f = fronts[cid]
        cert = {tuple(v) for v in f["vectors"]}
        xs = [v[1] / 1e6 for v in cert]
        ys = [v[2] for v in cert]
        ax.scatter(xs, ys, s=4, color="#9c9c9c", linewidths=0, label="Certified nondominated (partial set)")
        found = [v for v in map(tuple, f["sampled_math5"]) if v in cert]
        missing = [v for v in map(tuple, f["sampled_math5"]) if v not in cert]
        ax.scatter([v[1] / 1e6 for v in found], [v[2] for v in found], s=30, color=BLUE,
                   edgecolors="white", linewidths=0.8, label="Math 5 sample, in partial set", zorder=3)
        if missing:
            ax.scatter([v[1] / 1e6 for v in missing], [v[2] for v in missing], s=34, marker="D", color=ORANGE,
                       edgecolors="white", linewidths=0.8, label="Math 5 sample, not yet reached", zorder=3)
        ax.set_title(f"{cid}: {len(cert)} points (partial)", fontsize=8.5, color=INK, loc="left")
    fig.supxlabel("F2 fidelity, encoded (10⁶ units = 1 weighted ΔE00)", fontsize=8.5, color=INK, y=-0.04)
    axes[0].set_ylabel("F3 modeled power (encoded units)")
    handles, labels = [], []
    for ax in axes:
        for h, l in zip(*ax.get_legend_handles_labels()):
            if l not in labels:
                handles.append(h)
                labels.append(l)
    fig.legend(handles, labels, ncol=3, loc="lower left", bbox_to_anchor=(0.05, 1.0), fontsize=7.5)
    save(fig, "partial_fronts_projection")


def formulation_figure():
    rows = json.loads((RES / "part_b_formulations.json").read_text())["rows"]
    subs = list(dict.fromkeys((r["instance"], r["level_kind"]) for r in rows))
    opt = {(r["instance"], r["level_kind"]): r["milp_value"] for r in rows
           if r.get("milp_status") == "OPTIMAL" and r["formulation"] == "pairwise"}
    feas = [s for s in subs if opt.get(s)]
    fig, axes = plt.subplots(1, 2, figsize=(7.4, 2.9))
    width = 0.27
    for k, (form, (label, color)) in enumerate(FORM.items()):
        gaps, times = [], []
        for s in feas:
            r = next(x for x in rows if (x["instance"], x["level_kind"]) == s and x["formulation"] == form)
            gaps.append((opt[s] - r["lp_value"]) / opt[s])
        for s in subs:
            r = next(x for x in rows if (x["instance"], x["level_kind"]) == s and x["formulation"] == form)
            times.append(r.get("milp_s"))
        xs = [i + (k - 1) * width for i in range(len(feas))]
        axes[0].bar(xs, gaps, width=width * 0.92, color=color, label=label, linewidth=0)
        xs = [i + (k - 1) * width for i in range(len(subs))]
        axes[1].bar(xs, times, width=width * 0.92, color=color, label=label, linewidth=0)
    axes[0].set_xticks(range(len(feas)), [f"{a} {b}" for a, b in feas], rotation=60, ha="right", fontsize=6.5)
    axes[0].set_ylabel("LP gap to integer optimum\n(opt − LP) / opt, shared objective F2")
    axes[0].set_title("LP relaxation strength (feasible levels)", fontsize=8.5, loc="left", color=INK)
    axes[1].set_xticks(range(len(subs)), [f"{a} {b}" for a, b in subs], rotation=60, ha="right", fontsize=6.5)
    axes[1].set_yscale("log")
    axes[1].set_ylabel("MILP wall time (s, log)")
    axes[1].set_title("MILP time (8 s limit; incl. infeasible levels)", fontsize=8.5, loc="left", color=INK)
    axes[0].legend(ncol=3, loc="lower left", bbox_to_anchor=(0, 1.1), fontsize=7.5)
    for ax in axes:
        ax.grid(axis="x", visible=False)
    save(fig, "formulation_comparison")


if __name__ == "__main__":
    fronts_figure()
    formulation_figure()
    print("figures written to", FIG)
