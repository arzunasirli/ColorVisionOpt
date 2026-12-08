"""Publication figures from Phase 3A records and captured PNGs."""
import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT = Path(__file__).resolve().parent
LABELS = {"maximum_separation": "Max. separation", "minimum_deviation": "Min. deviation",
          "minimum_power": "Min. modeled power", "balanced": "Balanced"}
MARKERS = ("o", "s", "^", "D")
THEMES = ("flatly", "darkly", "lux")


def save(fig, name):
    fig.savefig(OUT / "figures" / f"{name}.pdf", dpi=330)
    plt.close(fig)


def image(ax, path):
    ax.imshow(plt.imread(OUT / path), interpolation="none")
    ax.set_axis_off()


def build():
    (OUT / "figures").mkdir(exist_ok=True)
    plt.rcParams.update({"font.size": 9, "pdf.fonttype": 42, "axes.spines.top": False, "axes.spines.right": False})
    rows = json.loads((OUT / "results.json").read_text())["records"]
    index = {(r["instance"], r["selection"]): r for r in rows}
    for theme in THEMES:
        original = index[theme + "-8", "original"]["render"]
        fig, axes = plt.subplots(2, 5, figsize=(7.16, 2.5), layout="constrained")
        for i, size in enumerate((8, 16)):
            instance = f"{theme}-{size}"
            image(axes[i, 0], original)
            axes[i, 0].set_title(f"Original · {size} domain")
            for j, (key, label) in enumerate(LABELS.items(), 1):
                image(axes[i, j], index[instance, key]["render"])
                axes[i, j].set_title(label)
        save(fig, theme + "-dashboard-comparison")
        for size in (8, 16):
            instance = f"{theme}-{size}"
            fig, axes = plt.subplots(4, 5, figsize=(7.16, 4.7), layout="constrained")
            for i, scenario in enumerate(("normal", "protanopia", "deuteranopia", "tritanopia")):
                for j, key in enumerate(("original", *LABELS)):
                    path = original if key == "original" else index[instance, key]["render"]
                    if i:
                        path = path.removesuffix(".png") + f"-{scenario}.png"
                    image(axes[i, j], path)
                    if i == 0:
                        axes[i, j].set_title(LABELS.get(key, "Original"))
                axes[i, 0].text(-.035, .5, scenario.title(), rotation=90, va="center",
                                ha="right", transform=axes[i, 0].transAxes)
            fig.suptitle(f"{theme.title()} / {size} candidates · model-based vision scenarios", fontsize=10)
            save(fig, instance + "-vision")

    fig, axes = plt.subplots(1, 3, figsize=(7.16, 3.2), layout="constrained")
    for theme, ax in zip(THEMES, axes, strict=True):
        for i, (key, marker) in enumerate(zip(LABELS, MARKERS, strict=True)):
            for j, size in enumerate((8, 16)):
                r = index[f"{theme}-{size}", key]
                x = i + (j - .5) * .26
                ax.plot([x, x], [r["full_mW_per_pixel"]*1000, r["approx_mW_per_pixel"]*1000], color=".5")
                ax.scatter(x, r["full_mW_per_pixel"]*1000, marker=marker, color=("#176B79", "#A34D2D")[j])
                ax.scatter(x, r["approx_mW_per_pixel"]*1000, marker=marker, facecolors="none", edgecolors=("#176B79", "#A34D2D")[j])
        ax.axhline(index[theme+"-8", "original"]["full_mW_per_pixel"]*1000, ls="--", color=".4")
        ax.set(title=theme.title(), xticks=range(4), xticklabels=["Sep.", "Dev.", "Power", "Bal."])
    axes[0].set_ylabel("Modeled µW/pixel")
    fig.suptitle("PowerTutor Nexus One · 8 left / 16 right\nFilled: full render · Open: approximation · Dashed: original", fontsize=9)
    save(fig, "modeled-power")

    fields = [("fidelity_weighted_delta_e2000", "Weighted deviation (ΔE00)", 1),
              ("separation_delta_e2000", "Worst-case separation (ΔE00)", 1),
              ("full_mW_per_pixel", "Modeled µW/pixel", 1000)]
    fig, axes = plt.subplots(1, 3, figsize=(7.16, 3.15), layout="constrained")
    for ax, (x, y) in zip(axes, ((0, 1), (0, 2), (1, 2)), strict=True):
        xf, xl, xs = fields[x]
        yf, yl, ys = fields[y]
        for r in rows:
            key = r["selection"]
            marker = MARKERS[list(LABELS).index(key)] if key in LABELS else "x"
            color = ("#176B79", "#78508A", "#A34D2D")[THEMES.index(r["theme"])]
            ax.plot(r[xf]*xs, r[yf]*ys, marker=marker, color=color, ms=4, linestyle="none",
                    markerfacecolor="none" if r["instance"].endswith("-8") and key != "original" else color)
        ax.set(xlabel=xl, ylabel=yl)
    fig.suptitle("Selected palettes · Flatly teal / Darkly purple / Lux rust\n○ Separation · □ Deviation · △ Power · ◇ Balanced · × Original\nOpen: 8 candidates · Filled: 16 candidates", fontsize=9)
    save(fig, "trade-offs")


if __name__ == "__main__":
    build()
