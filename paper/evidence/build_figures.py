"""Prepare two-column IEEE graphics from the accepted Phase 2A and 2B files."""

from collections import defaultdict
import csv
from hashlib import sha256
import json
from pathlib import Path
import re

import matplotlib

matplotlib.use("Agg")
from matplotlib import font_manager
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from PIL import Image


ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "figures/generated/phase2c"
P, S = (ROOT / "results/generated" / name for name in ("phase2a", "phase2b"))
THEMES = ("flatly", "darkly", "lux")
SIZE_COLORS = {8: "#0C6875", 16: "#A64326"}
THEME_COLORS = {"flatly": "#0C6875", "darkly": "#684687", "lux": "#A64326"}
WIDTH = 7.16
FONT_DIR = Path("/System/Library/Fonts/Supplemental")


def rows(path):
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream))


def save(fig, name, height):
    path = OUT / f"{name}.pdf"
    fig.savefig(path, dpi=320, facecolor="white", metadata={"CreationDate": None, "ModDate": None})
    fig.savefig(OUT / f"{name}.png", dpi=320, facecolor="white")
    plt.close(fig)
    pdf = path.read_bytes()
    media_box = re.search(rb"/MediaBox\s*\[\s*0\s+0\s+([\d.]+)\s+([\d.]+)\s*\]", pdf)
    if not media_box or not (abs(float(media_box[1]) - WIDTH * 72) < 0.01 and abs(float(media_box[2]) - height * 72) < 0.01):
        raise ValueError(f"Incorrect PDF size for {name}")
    if b"/FontFile2" not in pdf or (name != "dashboard-comparison" and b"/Subtype /Image" in pdf):
        raise ValueError(f"Missing embedded fonts or unexpected rasterization for {name}")


def fronts():
    points = rows(P / "sampled_front.csv")
    originals = json.loads((P / "analysis.json").read_text())["originals"]
    height = 2.95
    fig, axes = plt.subplots(1, 3, figsize=(WIDTH, height), sharex=True, sharey=True, layout="constrained")
    for theme, ax in zip(THEMES, axes, strict=True):
        for count, marker, style in ((8, "o", ":"), (16, "s", "--")):
            selected = [r for r in points if r["instance"] == f"{theme}-{count}"]
            ax.plot([float(r["weighted_fidelity_delta_e2000"]) for r in selected],
                    [float(r["separation_delta_e2000"]) for r in selected],
                    style, color=SIZE_COLORS[count], marker=marker, lw=1, ms=3.7)
        ax.scatter(0, originals[f"{theme}-16"]["worst_separation"]["delta_e2000"], marker="x", color="#414349", s=24)
        ax.set_title(theme.title(), loc="left")
        ax.set_xticks([0, 10, 20, 30])
        ax.set_yticks([5, 10, 15, 20, 25, 30])
        ax.grid(color="#e2e4e7", lw=.5)
        ax.set_axisbelow(True)
    axes[0].set_ylabel("Worst-case separation (ΔE00)")
    axes[1].set_xlabel("Weighted deviation (ΔE00)")
    fig.legend(handles=[
        Line2D([], [], color=SIZE_COLORS[8], marker="o", ls=":", label="8 candidates"),
        Line2D([], [], color=SIZE_COLORS[16], marker="s", ls="--", label="16 candidates"),
        Line2D([], [], color="#414349", marker="x", ls="none", label="Original (contrast infeasible)"),
    ], loc="outside upper center", ncol=3)
    save(fig, "sampled-pareto", height)


def runtime():
    runs = rows(P / "solver_runs.csv")
    pairs = defaultdict(dict)
    for row in runs:
        pairs[row["instance"], row["budget_index"]][row["method"]] = row
    height = 3.25
    fig, (timing, bars) = plt.subplots(1, 2, figsize=(WIDTH, height), layout="constrained")
    times = [float(row["runtime_s"]) for row in runs]
    limits = [min(times) * .78, max(times) * 1.3]
    timing.plot(limits, limits, lw=.8, ls="--", color="#59616f")
    for pair in pairs.values():
        threshold, marginal = (pair[method] for method in ("threshold", "marginal"))
        certified = all(row["encoded_certified"] == "True" for row in pair.values())
        timing.scatter(float(threshold["runtime_s"]), float(marginal["runtime_s"]),
                       color=SIZE_COLORS[int(threshold["candidate_count"])], marker="o" if certified else "x", s=13)
    timing.set(xscale="log", yscale="log", xlim=limits, ylim=limits,
               xlabel="Threshold runtime (s)", ylabel="Marginal runtime (s)", title="(a) Matched budgets")
    timing.grid(color="#e2e4e7", lw=.5)
    timing.legend(handles=[
        Line2D([], [], color=SIZE_COLORS[8], marker="o", ls="none", label="8 candidates"),
        Line2D([], [], color=SIZE_COLORS[16], marker="o", ls="none", label="16 candidates"),
        Line2D([], [], color="#414349", marker="x", ls="none", label="At least one uncertified"),
    ], loc="lower right")
    names = [f"{theme}-{size}" for theme in THEMES for size in (8, 16)]
    for i, method in enumerate(("threshold", "marginal")):
        counts = [sum(row["encoded_certified"] == "True" for row in runs if row["instance"] == name and row["method"] == method)
                  for name in names]
        bars.bar([j + .36 * (i - .5) for j in range(6)], counts, width=.34, label=method.title(),
                 color=("#354C69", "#D8E4EA")[i], edgecolor="#354C69", hatch="" if i == 0 else "///", linewidth=.6)
    bars.set(title="(b) Encoded certification", ylabel="Certified solves",
             xticks=range(6), xticklabels=[name.replace("-", "\n").title() for name in names],
             yticks=[0, 6, 12], ylim=(0, 15))
    bars.legend(loc="upper center", ncol=2)
    bars.grid(axis="y", color="#e2e4e7", lw=.5)
    bars.set_axisbelow(True)
    save(fig, "solver-comparison", height)


def sensitivity():
    records = rows(S / "sensitivity.csv")
    endpoints = {(row["theme"], int(row["candidate_count"]), row["variant"]): row
                 for row in records if row["point"] == "minimum_deviation"}
    height = 3.15
    fig, (floor, weight) = plt.subplots(1, 2, figsize=(WIDTH, height), layout="constrained")
    for theme in THEMES:
        color = THEME_COLORS[theme]
        for size, style, marker in ((8, "--", "o"), (16, "-", "s")):
            y = [float(endpoints[theme, size, variant]["equal_fidelity_delta_e2000"])
                 for variant in ("floor_3", "baseline", "floor_10")]
            floor.plot([3, 5, 10], y, color=color, ls=style, marker=marker, ms=4, lw=1,
                       markerfacecolor="white" if size == 8 else color)
        original, changed = (endpoints[theme, 16, variant] for variant in ("baseline", "pixel_weights"))
        x, y = ([float(row[key]) for row in (original, changed)]
                for key in ("equal_fidelity_delta_e2000", "area_fidelity_delta_e2000"))
        weight.plot(x, y, color=color, lw=1)
        weight.scatter(x[0], y[0], facecolors="white", edgecolors=color, marker="o", s=28, zorder=3)
        weight.scatter(x[1], y[1], color=color, marker="s", s=13, zorder=4)
    floor.set(title="(a) Critical separation floor", xlabel="Critical floor (ΔE00)", ylabel="Minimum equal-weight deviation (ΔE00)",
              xticks=[3, 5, 10], ylim=(.35, 4.7))
    floor.legend(handles=[
        Line2D([], [], color="#545b66", ls="--", marker="o", markerfacecolor="white", label="8 candidates"),
        Line2D([], [], color="#545b66", ls="-", marker="s", label="16 candidates"),
    ], loc="upper center", ncol=2)
    weight.set(title="(b) Fidelity weights, 16 candidates", xlabel="Equal-weight deviation (ΔE00)", ylabel="Area-weighted deviation (ΔE00)")
    weight.legend(handles=[
        Line2D([], [], color="#545b66", ls="none", marker="o", markerfacecolor="white", label="Equal-weight optimum"),
        Line2D([], [], color="#545b66", ls="none", marker="s", label="Area-weight optimum"),
    ], loc="lower right")
    for ax in (floor, weight):
        ax.grid(color="#e2e4e7", lw=.5)
        ax.set_axisbelow(True)
    fig.legend(handles=[Line2D([], [], color=color, lw=1.5, label=theme.title()) for theme, color in THEME_COLORS.items()],
               loc="outside upper center", ncol=3)
    save(fig, "sensitivity", height)


def dashboard():
    data = json.loads((P / "render_validation.json").read_text())
    audits = {(row["theme"], row["palette"]): row for row in data["renders"]}
    accepted = json.loads((P / "analysis.json").read_text())["selected_16_candidate_palettes"]
    height = 6.60
    fig = plt.figure(figsize=(WIDTH, height))
    for i, theme in enumerate(THEMES):
        y = .42 + (2 - i) * 2.04
        for x, label in ((.45, "original"), (3.70, "balanced")):
            row = audits[theme, label]
            png = P / row["file"]
            if sha256(png.read_bytes()).hexdigest() != row["sha256"]:
                raise ValueError(f"Screenshot checksum mismatch: {png}")
            with Image.open(png) as pixels:
                if pixels.size != (960, 540):
                    raise ValueError("Invalid accepted screenshot dimensions")
                ax = fig.add_axes([x / WIDTH, y / height, 3.0 / WIDTH, 1.6875 / height])
                ax.imshow(pixels.convert("RGB"), interpolation="none")
                ax.set_axis_off()
            point = accepted[theme][label]
            sep = point["worst_separation"]["delta_e2000"]
            failures = len(row["failed_contexts"])
            fig.text((x + 1.5) / WIDTH, (y - .069) / height,
                     f"{theme.title()}  |  Separation {sep:.2f} ΔE00  |  {failures}/8 contrast failures",
                     ha="center", va="top", fontsize=9)
    fig.text(1.95 / WIDTH, 6.39 / height, "Original palette", ha="center", weight="bold", fontsize=10)
    fig.text(5.20 / WIDTH, 6.39 / height, "Balanced palette", ha="center", weight="bold", fontsize=10)
    save(fig, "dashboard-comparison", height)


def main():
    for font in ("Arial.ttf", "Arial Bold.ttf"):
        font_manager.fontManager.addfont(str(FONT_DIR / font))
    plt.rcParams.update({
        "font.family": "Arial", "font.size": 9, "axes.titlesize": 10, "axes.titleweight": "bold",
        "legend.fontsize": 9, "legend.frameon": False, "axes.spines.top": False,
        "axes.spines.right": False, "pdf.fonttype": 42,
    })
    OUT.mkdir(parents=True, exist_ok=True)
    fronts()
    runtime()
    sensitivity()
    dashboard()


if __name__ == "__main__":
    main()
