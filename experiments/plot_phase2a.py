"""Export the Phase 2A sampled fronts and paired solver comparison."""

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D


ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results/generated/phase2a"
FIGURES = ROOT / "figures/generated/phase2a"
THEMES = ("flatly", "darkly", "lux")
COLORS = {8: "#086C78", 16: "#AB4727"}


def save(fig, name):
    for extension in ("pdf", "png"):
        fig.savefig(FIGURES / f"{name}.{extension}", dpi=300, bbox_inches="tight")
    plt.close(fig)


def fronts(data):
    fig, axes = plt.subplots(1, 3, figsize=(9.4, 3.4), sharex=True, sharey=True, layout="constrained")
    for ax, theme in zip(axes, THEMES, strict=True):
        for count, marker in ((8, "o"), (16, "s")):
            points = [row["palette"] for row in data["sampled_front"] if row["instance"] == f"{theme}-{count}"]
            ax.plot([p["normal_vision_weighted_fidelity_delta_e2000"] for p in points],
                    [p["worst_separation"]["delta_e2000"] for p in points],
                    marker=marker, ms=4, color=COLORS[count], lw=1.1, linestyle=":")
        original = data["originals"][f"{theme}-16"]
        ax.scatter(0, original["worst_separation"]["delta_e2000"], color="#434952", marker="x", s=36)
        ax.set_title(theme.title(), loc="left", fontweight="bold")
        ax.grid(alpha=0.22)
        ax.set_axisbelow(True)
    axes[0].set_ylabel("Minimum separation (ΔE00)")
    axes[1].set_xlabel("Weighted palette deviation (ΔE00)")
    fig.legend(handles=[
        Line2D([0], [0], color=COLORS[8], marker="o", linestyle=":", label="8 candidates"),
        Line2D([0], [0], color=COLORS[16], marker="s", linestyle=":", label="16 candidates"),
        Line2D([0], [0], color="#434952", marker="x", linestyle="none", label="Original (contrast infeasible)"),
    ], loc="outside upper center", ncol=3, frameon=False)
    save(fig, "pareto-fronts")


def runtime(data):
    fig, (timing, certification) = plt.subplots(1, 2, figsize=(9.4, 3.75), layout="constrained")
    keys = [(theme, count) for theme in THEMES for count in (8, 16)]
    paired = {}
    for row in data["runs"]:
        key = (row["theme"], row["candidate_count"], row["budget_index"])
        paired.setdefault(key, {})[row["method"]] = row
    measured = [row["runtime_s"] for row in data["runs"]]
    bounds = [min(measured) * 0.8, max(measured) * 1.25]
    timing.plot(bounds, bounds, color="#687482", ls="--", lw=1, zorder=1)
    for (_, count, _), pair in paired.items():
        threshold, marginal = pair["threshold"], pair["marginal"]
        both = threshold["encoded_certified"] and marginal["encoded_certified"]
        timing.scatter(threshold["runtime_s"], marginal["runtime_s"], color=COLORS[count],
                       marker="o" if both else "x", s=22, alpha=0.78, zorder=2)
    timing.set(xscale="log", yscale="log", xlim=bounds, ylim=bounds, xlabel="Threshold runtime (s)", ylabel="Marginal MILP runtime (s)")
    timing.set_title("Paired subproblems", loc="left", fontweight="bold")
    timing.grid(alpha=0.2, which="both")
    timing.legend(handles=[
        Line2D([0], [0], marker="o", color=COLORS[8], linestyle="none", label="8 candidates"),
        Line2D([0], [0], marker="o", color=COLORS[16], linestyle="none", label="16 candidates"),
        Line2D([0], [0], marker="x", color="#434952", linestyle="none", label="At least one uncertified"),
    ], frameon=False, loc="lower right")

    method_colors = {"threshold": "#304C70", "marginal": "#AABFCE"}
    for index, (theme, count) in enumerate(keys):
        for method, offset in (("threshold", -0.19), ("marginal", 0.19)):
            runs = [row for row in data["runs"] if row["theme"] == theme and row["candidate_count"] == count and row["method"] == method]
            certified = sum(row["encoded_certified"] for row in runs)
            certification.bar(index + offset, certified, width=0.35, color=method_colors[method],
                              label=method.title() if index == 0 else None, zorder=2)
    limit = data["budget_count_requested"]
    certification.set(xticks=list(range(len(keys))), xticklabels=[f"{theme.title()}\n{count}" for theme, count in keys],
                      ylabel="Certified budget solves", ylim=(0, limit * 1.18), yticks=[0, limit // 2, limit])
    certification.set_title("Encoded optimality", loc="left", fontweight="bold")
    certification.grid(axis="y", alpha=0.22)
    certification.legend(frameon=False, loc="upper center", ncol=2)
    save(fig, "solver-runtime")


def main():
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "axes.spines.top": False,
                         "axes.spines.right": False, "pdf.fonttype": 42, "axes.labelcolor": "#27323A"})
    data = json.loads((RESULTS / "analysis.json").read_text())
    FIGURES.mkdir(parents=True, exist_ok=True)
    fronts(data)
    runtime(data)


if __name__ == "__main__":
    main()
