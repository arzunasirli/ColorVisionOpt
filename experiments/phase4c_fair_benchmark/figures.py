"""Vector convergence figures from the matched-budget summaries."""

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import FixedLocator, NullLocator
import numpy as np

from .search import MILESTONES

METHODS = {
    "nsga2": ("NSGA-II", "#145d81", "o"),
    "random": ("Uniform random", "#a44931", "v"),
    "local": ("Restart local", "#327052", "s"),
}


def convergence(output, summary, instances):
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 8,
                         "pdf.fonttype": 42, "svg.fonttype": "none",
                         "svg.hashsalt": "ColorVisionOpt-4C",
                         "axes.spines.top": False, "axes.spines.right": False})
    lookup = {(r["instance"], r["method"], r["evaluations"], r["metric"]): r for r in summary}
    ticks = ["100", "500", "1k", "2.5k", "5k", "10k"]
    handles = [Line2D([], [], label=label, color=color, marker=marker, markersize=3.5)
               for label, color, marker in METHODS.values()]
    for metric, ylabel in (("hypervolume", "Normalized hypervolume"),
                            ("igd_plus", "IGD+ to instance reference")):
        fig, axes = plt.subplots(2, 3, figsize=(7.3, 4.0), sharex=True)
        for ax, cid in zip(axes.flat, instances, strict=True):
            for method, (_, color, marker) in METHODS.items():
                data = [lookup[cid, method, n, metric] for n in MILESTONES]
                y = np.array([r["median"] for r in data], dtype=float)
                q1 = np.array([r["q1"] for r in data], dtype=float)
                q3 = np.array([r["q3"] for r in data], dtype=float)
                ax.plot(MILESTONES, y, color=color, marker=marker, markersize=3, linewidth=1.2)
                ax.fill_between(MILESTONES, q1, q3, color=color, alpha=.13)
            ax.set_xscale("log")
            ax.xaxis.set_major_locator(FixedLocator(MILESTONES))
            ax.xaxis.set_minor_locator(NullLocator())
            ax.set_xticks(MILESTONES, labels=ticks)
            ax.set_ylim(bottom=0)
            ax.set_title(cid.title() + ("*" if cid == "darkly-8" and metric == "igd_plus" else ""))
            ax.grid(axis="y", alpha=.24)
        fig.legend(handles=handles, loc="upper center", frameon=False, ncols=3)
        fig.supylabel(ylabel, x=.025)
        fig.supxlabel("Full-assignment evaluations", y=.084 if metric == "igd_plus" else .041)
        if metric == "igd_plus":
            fig.text(.10, .018, "* Complete encoded reference. Other panels use matched empirical references.",
                     fontsize=7.5)
        fig.subplots_adjust(left=.11, right=.98, top=.85, bottom=.20 if metric == "igd_plus" else .16,
                            hspace=.33, wspace=.28)
        fig.savefig(output / f"convergence_{metric}.pdf", metadata={"CreationDate": None, "ModDate": None})
        fig.savefig(output / f"convergence_{metric}.svg", metadata={"Date": None})
        plt.close(fig)
