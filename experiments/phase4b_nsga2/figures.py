"""Vector figures for the fixed multiobjective benchmark."""

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import numpy as np


def make_figures(output, rows, stats, references):
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 8,
                         "axes.spines.top": False, "axes.spines.right": False,
                         "pdf.fonttype": 42, "svg.fonttype": "none", "svg.hashsalt": "phase4b"})
    palette = {
        "nsga2": ("NSGA-II", "#125a77", "o", -.25),
        "math5_sampled": ("Math 5 sampled", "#9c4231", "D", -.125),
        "math6_local_search": ("Math 6 local, pooled cells", "#32734a", "^", 0),
        "math6_random_search": ("Math 6 random, pooled cells", "#745995", "v", .125),
        "math6_greedy": ("Math 6 greedy, pooled cells", "#796025", "s", .25),
        "math7_partial": ("Math 7 partial certified", "#334452", "P", .375),
        "math7_complete": ("Math 7 complete encoded", "#334452", "*", .375),
    }
    groups = {(r["instance"], r["method"], r["metric"]): r for r in stats}
    ids = list(references)
    fig, axes = plt.subplots(2, 1, sharex=True, figsize=(7.2, 4.5))
    for ax, field, label in zip(axes, ("normalized_hypervolume", "igd_plus"),
                                ("Normalized hypervolume", "IGD+ to instance reference"), strict=True):
        for i, cid in enumerate(ids):
            for method, (_, color, marker, offset) in palette.items():
                r = groups.get((cid, method, field))
                if r is not None:
                    m = r["median"]
                    ax.errorbar(i + offset, m, yerr=[[m-r["q1"]], [r["q3"]-m]],
                                fmt=marker, markersize=4.5, capsize=2, color=color, zorder=3)
        ax.set_ylabel(label)
        ax.grid(axis="y", alpha=.24)
        ax.set_xlim(-.5, len(ids)-.45)
    axes[-1].set_xticks(range(len(ids)), [cid.title() + ("*" if cid == "darkly-8" else "") for cid in ids])
    handles = [Line2D([], [], color=c, marker=m, linestyle="", label=l, markersize=4.5)
               for l, c, m, _ in palette.values()]
    fig.legend(handles=handles, frameon=False, ncols=3, loc="upper center")
    fig.text(.13, .025, "* Darkly-8 uses the complete front for IGD+. Other instances use pooled empirical references.")
    fig.subplots_adjust(left=.13, right=.98, top=.80, bottom=.14, hspace=.20)
    save(fig, output, "approximation_quality")

    fig, ax = plt.subplots(figsize=(6.0, 2.45), layout="constrained")
    display = ["nsga2", "math5_sampled", "math6_local_search", "math6_random_search", "math6_greedy"]
    for i, method in enumerate(display):
        label, color, marker, _ = palette[method]
        vals = sorted(r["exact_vectors_recovered"] for r in rows
                      if r["instance"] == "darkly-8" and r["method"] == method)
        offsets = np.linspace(-.19, .19, len(vals)) if len(vals) > 1 else np.zeros(len(vals))
        ax.scatter(vals, i + offsets, marker=marker, color=color, alpha=.8, s=16, zorder=3)
    ax.set_yticks(range(len(display)), [palette[m][0] for m in display])
    ax.set_xlabel("Exact Darkly-8 objective vectors recovered (of 666)")
    ax.invert_yaxis()
    ax.grid(axis="x", alpha=.24)
    save(fig, output, "darkly8_recovery")


def save(fig, output, name):
    fig.savefig(output / f"{name}.pdf", metadata={"CreationDate": None, "ModDate": None})
    fig.savefig(output / f"{name}.svg", metadata={"Date": None})
    plt.close(fig)
