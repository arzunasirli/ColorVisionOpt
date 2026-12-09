"""Build publication figures from the saved evaluations and screenshots."""

import csv
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from PIL import Image

LABELS = {"shop": "Shop Homepage", "admin": "SB Admin"}
PALETTES = {"original": "Original", "minimum_deviation": "Min. deviation",
            "maximum_separation": "Max. separation", "minimum_modeled_power": "Min. modeled power",
            "balanced": "Balanced"}
SCENARIOS = ("normal", "protanopia", "deuteranopia", "tritanopia")


def save(fig, path):
    fig.savefig(path, dpi=200, metadata={"CreationDate": None, "ModDate": None})
    plt.close(fig)


def make_figures(output):
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "pdf.fonttype": 42})
    with (output / "summary.csv").open() as stream:
        rows = list(csv.DictReader(stream))
    figures = output / "figures"
    figures.mkdir(exist_ok=True)
    for interface, label in LABELS.items():
        chosen = [r for r in rows if int(r["candidate_count"]) == 8 and r["interface"] == interface]
        by_palette = {r["palette"]: r for r in chosen}
        fig, axes = plt.subplots(2, 3, figsize=(9, 5.35), layout="constrained")
        for ax, (category, name) in zip(axes.flat, PALETTES.items()):
            ax.set_title(name)
            ax.axis("off")
            if category in by_palette:
                ax.imshow(Image.open(output / by_palette[category]["render_path"]))
            else:
                ax.text(.5, .5, "No certified selection", ha="center")
        axes.flat[-1].axis("off")
        fig.suptitle(f"{label} · K = 8")
        save(fig, figures / f"{interface}_palette_comparison.pdf")
        if "balanced" not in by_palette:
            continue
        fig, axes = plt.subplots(2, 4, figsize=(10, 4.4), layout="constrained")
        for i, category in enumerate(("original", "balanced")):
            for ax, scenario in zip(axes[i], SCENARIOS, strict=True):
                path = output / by_palette[category]["render_path"]
                if scenario != "normal":
                    path = path.with_name(path.stem + "-" + scenario + ".png")
                ax.imshow(Image.open(path))
                ax.axis("off")
                ax.set_title(f"{PALETTES[category]} · {scenario}")
        fig.suptitle(f"{label} · model-based views, K = 8")
        save(fig, figures / f"{interface}_vision_comparison.pdf")
    fig, axes = plt.subplots(1, 2, figsize=(7.5, 3.25), layout="constrained")
    colors = {"original": "#6c7074", "minimum_deviation": "#29755b", "maximum_separation": "#914936",
              "minimum_modeled_power": "#24467b", "balanced": "#74457f"}
    for ax, (key, name) in zip(axes, LABELS.items(), strict=True):
        for row in rows:
            if key != row["interface"] or (row["palette"] == "original" and row["candidate_count"] == '16'):
                continue
            p = row["palette"]
            ax.scatter(float(row["modeled_power_change_pct"]), float(row["raw_worst_delta_e00"]),
                       c=colors[p], marker="o" if row["candidate_count"] == '8' else "^",
                       label=PALETTES[p])
        ax.axvline(0, color="0.7", linewidth=.7)
        ax.set_title(name)
        ax.set_xlabel("Full-render modeled power change (%)")
        ax.set_ylabel("Worst primary scenario ΔE₀₀")
        ax.grid(alpha=.18)
    from matplotlib.lines import Line2D
    handles = [Line2D([], [], color=c, marker="o", linestyle="none", label=PALETTES[k])
               for k, c in colors.items()]
    fig.legend(handles=handles, ncols=3, frameon=False, loc="outside lower center")
    fig.suptitle("Historical Nexus One model · circles K = 8, triangles K = 16")
    save(fig, figures / "separation_power_comparison.pdf")
