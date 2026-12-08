"""Vector figures for the external empirical evaluation."""

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).resolve().parent
plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 8.5, "axes.labelsize": 9,
    "axes.spines.top": False, "axes.spines.right": False,
    "pdf.fonttype": 42, "svg.fonttype": "none", "svg.hashsalt": "ColorVisionOpt Phase 4A",
})
COLORS = ["#606870", "#b74735", "#16766b", "#4262ab"]


def save(fig, name):
    fig.savefig(HERE / f"{name}.pdf", metadata={"CreationDate": None, "ModDate": None})
    fig.savefig(HERE / f"{name}.svg", metadata={"Date": None})
    plt.close(fig)


def human_oled_figures(values, strata_table, oled_result):
    fig, axes = plt.subplots(2, 2, figsize=(7, 4.25), sharey="col", layout="constrained")
    for row, (cohort, (rho, delta)) in enumerate(values.items()):
        for col, (data, labels, colors, limit) in enumerate((
            (rho, ["Normal", "Protan", "Deutan", "Tritan"], COLORS, (-.7, 1.0)),
            (delta[:, 1:], ["Protan", "Deutan", "Tritan"], COLORS[1:], (-.7, .5)),
        )):
            ax = axes[row, col]
            boxes = ax.boxplot(data, tick_labels=labels, patch_artist=True, showfliers=False,
                               whis=(5, 95), medianprops={"color": "#162532", "linewidth": 1.4})
            for box, color in zip(boxes["boxes"], colors):
                box.set(facecolor=color, alpha=.53, edgecolor=color)
            ax.axhline(0, color="#535b65", linewidth=.75, linestyle="--")
            ax.set_ylim(*limit)
            ax.grid(axis="y", alpha=.18)
        heading = "Color-typical" if cohort == "typical" else "Screened color-atypical"
        axes[row, 0].set_ylabel(f"{heading}  |  n = {len(rho)}")
    axes[0, 0].set_title("Participant Spearman ρ")
    axes[0, 1].set_title("Within-participant Δρ vs. normal")
    save(fig, "human_perception")

    primary = oled_result["primary_1_to_100"]
    strata = [r for r in strata_table if r["analysis"] == "primary_1_to_100" and r["included"]]
    fig, (ax, side) = plt.subplots(1, 2, figsize=(7, 2.65), layout="constrained",
                                  gridspec_kw={"width_ratios": [1.5, 1]})
    lo, hi = primary["mean_rho_ci"]
    mean = primary["mean_of_exact_brightness_stratum_rhos"]
    ax.axhspan(lo, hi, color="#84b8bf", alpha=.28, label="95% CI for stratum mean")
    ax.axhline(mean, color="#237786", linewidth=1.2)
    ax.axhline(0, color="#535b65", linewidth=.75, linestyle="--")
    ax.scatter([r["brightness_level"] for r in strata], [r["content_rho"] for r in strata],
               s=[3 + 1.3 * r["scenarios"] for r in strata], color="#174e68", alpha=.73,
               edgecolors="none", zorder=3)
    ax.set(xlabel="Reported brightness level", ylabel="Within-level Spearman ρ", ylim=(-1, 1))
    ax.legend(frameon=False, fontsize=7, loc="lower right")
    labels = ["Brightness", "RGB summary", "Brightness × RGB"]
    points = primary["pooled"]
    center = np.array([r["rho"] for r in points])
    low = center - [r["ci_low"] for r in points]
    high = np.array([r["ci_high"] for r in points]) - center
    side.errorbar(center, range(3), xerr=(low, high), fmt="o", capsize=2.5,
                  color="#174e68", markersize=4.5)
    side.set_yticks(range(3), labels)
    side.invert_yaxis()
    side.set(xlim=(0, 1.025), xlabel="Pooled Spearman ρ")
    side.grid(axis="x", alpha=.22)
    save(fig, "oled_rankings")
