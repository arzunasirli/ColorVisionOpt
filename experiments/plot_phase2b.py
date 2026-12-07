"""Export publication figures for Phase 2B sensitivity."""

import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D


ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results/generated/phase2b"
FIGURES = ROOT / "figures/generated/phase2b"
THEMES = {"flatly": "#006C78", "darkly": "#694588", "lux": "#9F451F"}
STYLES = {
    "baseline": ("Baseline", "#333C48", "o"),
    "floor_3": ("Floor 3", "#557F9A", "+"),
    "floor_10": ("Floor 10", "#1A68A3", "^"),
    "pixel_weights": ("Area weighting", "#227B54", "s"),
    "machado_proxy": ("Machado proxy", "#AC5323", "D"),
}


def save(fig, name):
    for extension in ("pdf", "png"):
        fig.savefig(FIGURES / f"{name}.{extension}", dpi=300, bbox_inches="tight")
    plt.close(fig)


def effects(points):
    fig, (floor, weights, tritan) = plt.subplots(1, 3, figsize=(10.3, 3.35), layout="constrained")
    for index, (theme, color) in enumerate(THEMES.items()):
        for count, style, marker in ((8, "--", "o"), (16, "-", "s")):
            values = [points[theme, count, name, "minimum_deviation"] for name in ("floor_3", "baseline", "floor_10")]
            floor.plot([3, 5, 10], [float(row["equal_fidelity_delta_e2000"]) for row in values],
                       color=color, ls=style, marker=marker, lw=1.1, ms=4, markerfacecolor="none" if count == 8 else color)
        old = points[theme, 16, "baseline", "minimum_deviation"]
        new = points[theme, 16, "pixel_weights", "minimum_deviation"]
        x, y = ([float(row[key]) for row in (old, new)]
                for key in ("equal_fidelity_delta_e2000", "area_fidelity_delta_e2000"))
        weights.plot(x, y, lw=1.1, color=color)
        weights.scatter(x[0], y[0], marker="o", facecolors="white", edgecolors=color, s=46, zorder=3)
        weights.scatter(x[1], y[1], marker="s", color=color, s=24, zorder=4)
        choices = ("baseline", "machado_proxy")
        for offset, choice, marker in ((-0.13, choices[0], "o"), (0.13, choices[1], "s")):
            row = points[theme, 16, choice, "maximum_separation"]
            tritan.scatter(index + offset, float(row["brettel_separation_delta_e2000"]),
                           marker=marker, color=color, s=35, zorder=3)
    floor.set(title="Critical separation floor", xlabel="Critical threshold (ΔE00)", ylabel="Minimum equal-weight deviation (ΔE00)",
              xticks=[3, 5, 10], ylim=(0.35, 4.45))
    floor.legend(handles=[
        *[Line2D([0], [0], color=color, label=theme.title()) for theme, color in THEMES.items()],
        Line2D([0], [0], color="#56606A", marker="o", markerfacecolor="none", ls="--", label="8 candidates"),
        Line2D([0], [0], color="#56606A", marker="s", label="16 candidates"),
    ], frameon=False, fontsize=7, loc="upper center", ncol=2)
    weights.set(title="Fidelity weighting", xlabel="Equal-weight deviation (ΔE00)", ylabel="Area-weighted deviation (ΔE00)")
    weights.legend(handles=[
        Line2D([0], [0], color="#56606A", marker="o", markerfacecolor="white", ls="none", label="Equal-weight optimized"),
        Line2D([0], [0], color="#56606A", marker="s", ls="none", label="Area-weight optimized"),
    ], frameon=False, fontsize=7)
    tritan.set(title="Tritan model", ylabel="Maximum-separation palette\nscored with Brettel (ΔE00)",
               xticks=range(3), xticklabels=[name.title() for name in THEMES], ylim=(0, 34))
    tritan.legend(handles=[
        Line2D([0], [0], color="#56606A", marker="o", ls="none", label="Brettel optimized"),
        Line2D([0], [0], color="#56606A", marker="s", ls="none", label="Machado proxy optimized"),
    ], frameon=False, fontsize=7, loc="lower center")
    for ax in (floor, weights, tritan):
        ax.grid(alpha=.2)
        ax.set_axisbelow(True)
    save(fig, "sensitivity-effects")


def tradeoffs(points):
    fig, axes = plt.subplots(1, 3, sharey=True, sharex=True, figsize=(9.4, 3.45), layout="constrained")
    labels = ("minimum_deviation", "relative_midpoint", "maximum_separation")
    for theme, ax in zip(THEMES, axes, strict=True):
        for name, (_, color, marker) in STYLES.items():
            rows = [points[theme, 16, name, point] for point in labels]
            ax.plot([float(row["equal_fidelity_delta_e2000"]) for row in rows],
                    [float(row["brettel_separation_delta_e2000"]) for row in rows],
                    color=color, linestyle=":", lw=1, marker=marker, ms=4, markerfacecolor="none")
        ax.set_title(theme.title(), loc="left", fontweight="bold")
        ax.grid(alpha=.2)
        ax.set_axisbelow(True)
    axes[0].set_ylabel("Brettel-scored separation (ΔE00)")
    axes[1].set_xlabel("Equal-weight deviation (ΔE00)")
    fig.legend(handles=[Line2D([0], [0], color=color, marker=marker, ls=":", markerfacecolor="none", label=label)
                        for label, color, marker in STYLES.values()],
               loc="outside upper center", ncol=5, frameon=False)
    save(fig, "sensitivity-tradeoffs")


def main():
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 8.5, "axes.spines.top": False,
                         "axes.spines.right": False, "pdf.fonttype": 42, "axes.titleweight": "bold"})
    with (RESULTS / "sensitivity.csv").open(newline="") as stream:
        points = {(row["theme"], int(row["candidate_count"]), row["variant"], row["point"]): row
                  for row in csv.DictReader(stream)}
    FIGURES.mkdir(parents=True, exist_ok=True)
    effects(points)
    tradeoffs(points)


if __name__ == "__main__":
    main()
