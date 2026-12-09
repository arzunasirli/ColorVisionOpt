"""Math 10 vector figures (PDF + SVG in math10/figures/).

    PYTHONPATH=src MPLCONFIGDIR=.cache/phase1a/matplotlib .venv/bin/python -B -m math10.make_figures
"""

from __future__ import annotations

import csv
import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from math10 import eps_pareto as ep
from math10 import run_math10 as r10

FIG = r10.HERE / "figures"
INK, MUTED, GRID = "#191919", "#666666", "#e6e6e6"
BLUE, ORANGE, AQUA, YELLOW = "#257de0", "#f47230", "#00b894", "#f2a600"
plt.rcParams.update({"font.size": 8, "axes.edgecolor": MUTED, "axes.labelcolor": INK, "xtick.color": MUTED,
                     "ytick.color": MUTED, "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
                     "grid.color": GRID, "grid.linewidth": 0.6, "axes.axisbelow": True, "legend.frameon": False,
                     "pdf.fonttype": 42, "svg.fonttype": "none"})


def runs():
    with (r10.RES / "runs.csv").open(newline="") as handle:
        return [r for r in csv.DictReader(handle) if "representative_vectors" in r and r["representative_vectors"]]


def save(fig, name):
    FIG.mkdir(exist_ok=True)
    for ext in ("pdf", "svg"):
        fig.savefig(FIG / f"{name}.{ext}", bbox_inches="tight")
    plt.close(fig)


def darkly_front():
    state = json.loads((r10.ROOT / "math7" / "state" / "darkly-8.followup.json").read_text())
    lv = r10.levels_raw("darkly-8")
    exact = ep.physical([tuple(v) for v, _ in state["points"]], lv)
    rows = {r["tolerance"]: r for r in runs() if r["instance"] == "darkly-8"}
    fig, axes = plt.subplots(1, 3, figsize=(8.4, 2.8), sharex=True, sharey=True)
    for ax, t in zip(axes, ("fine", "medium", "coarse")):
        ax.scatter([p[1] for p in exact], [p[2] * 1e3 for p in exact], s=4, color="#b0b0b0", linewidths=0,
                   label="Exact Pareto front (666)")
        reps = ep.physical([tuple(v) for v in json.loads(rows[t]["representative_vectors"])], lv)
        sc = ax.scatter([p[1] for p in reps], [p[2] * 1e3 for p in reps], c=[-p[0] for p in reps], cmap="Blues",
                        vmin=0, vmax=30, s=34, edgecolors=INK, linewidths=0.6, zorder=3, label="ε-representatives")
        tol = ep.tolerance(t)
        ax.set_title(f"{t}: {len(reps)} representatives\nε = ({tol.eps1:g}, {tol.eps2:g}, {tol.eps3 * 1e3:.3f})",
                     fontsize=7.5, loc="left", color=INK)
    fig.supxlabel("Fidelity deviation (weighted ΔE00);   ε = (separation ΔE00, fidelity, power 10⁻³ mW/px)",
                  fontsize=7.5, color=INK, y=-0.06)
    axes[0].set_ylabel("Modeled power (10⁻³ mW/pixel)")
    cb = fig.colorbar(sc, ax=axes, shrink=0.85, pad=0.01)
    cb.set_label("Worst-case separation (raw ΔE00)")
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h, l, ncol=2, loc="lower center", bbox_to_anchor=(0.45, 1.0), fontsize=7.5)
    save(fig, "darkly8_eps_vs_exact")


def effort():
    exact = {}
    for cid in ("darkly-8", "flatly-8", "lux-8"):
        name = f"{cid}.followup.json" if cid == "darkly-8" else f"{cid}.json"
        st = json.loads((r10.ROOT / "math7" / "state" / name).read_text())
        complete = not st["pending"] and not any(r["status"] == "UNRESOLVED" for _, r in st["done"])
        exact[cid] = (st["stats"]["box_solves"], st["stats"]["solver_calls"], complete)
    rows = runs()
    fig, axes = plt.subplots(1, 2, figsize=(8.0, 2.8))
    labels = ["Math 7 exact", "ε fine", "ε medium", "ε coarse"]
    colors = ["#9c9c9c", BLUE, AQUA, YELLOW]
    for ax, k, title in ((axes[0], 0, "Box solves"), (axes[1], 1, "MILP calls")):
        for i, cid in enumerate(exact):
            vals = [exact[cid][k]] + [int(next(r for r in rows if r["instance"] == cid and r["tolerance"] == t)
                                          ["box_solves" if k == 0 else "milp_calls"]) for t in ("fine", "medium", "coarse")]
            for j, v in enumerate(vals):
                hatch = "///" if j == 0 and not exact[cid][2] else None
                ax.bar(i + (j - 1.5) * 0.2, v, width=0.18, color=colors[j], hatch=hatch, edgecolor="white", linewidth=0,
                       label=labels[j] if i == 0 else None)
        ax.set_yscale("log")
        ax.set_xticks(range(3), list(exact))
        ax.set_title(title, fontsize=8.5, loc="left", color=INK)
        ax.grid(axis="x", visible=False)
    axes[0].set_title("Box solves (hatched: exact run stopped, incomplete)", fontsize=8.5, loc="left", color=INK)
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h, l, ncol=4, loc="lower center", bbox_to_anchor=(0.5, 0.98), fontsize=7.5)
    fig.subplots_adjust(wspace=0.25)
    save(fig, "computational_effort")


if __name__ == "__main__":
    darkly_front()
    effort()
    print("figures written")
