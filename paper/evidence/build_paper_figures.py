"""Paper figures F1 (method pipeline), F2, F3 and the graphical abstract from stored, accepted states (no solver).

    PYTHONPATH=src:. MPLCONFIGDIR="$PWD/.cache/phase1a/matplotlib" .venv/bin/python -B paper/evidence/build_paper_figures.py

F2: exact encoded Pareto fronts of darkly-8 (666) and darkly-16 (3,990) projected on worst-case separation
    against modeled power (colour = fidelity), with the coarse / medium / fine additive epsilon-cover
    representatives overlaid.
F3: certified vectors and pending boxes at the end of each bounded K = 16 continuation run (R6B, R6C, R6F, then
    R6G CP-SAT recovery for darkly-16 and R6H for flatly-16 / lux-16). darkly-16 has 0 pending boxes after R6F
    but 6 UNRESOLVED boxes, closed only by the R6G recovery; flatly-16 and lux-16 stay certified partial.
    Counts are lower bounds; nothing is extrapolated. Tick labels avoid internal run identifiers.

Before plotting, `check_front_and_covers` re-verifies the adopted claims directly from the stored states:
front size, mutual nondominance in (F1 max, F2 min, F3 min), every representative on the exact front, and
additive epsilon-coverage of every exact vector. Any mismatch raises, so the figures cannot drift silently.
"""
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT)]

from math10.eps_pareto import FID_SCALE, POWER_UNIT, TOLERANCES  # noqa: E402
from math10.run_math10 import levels_raw  # noqa: E402

OUT = ROOT / "paper" / "evidence" / "figures"
FRONTS = {
    "darkly-8": (ROOT / "math7/state/darkly-8.followup.json", 666),
    "darkly-16": (ROOT / "research_finalization/r6g/state/darkly-16.r6g.json", 3990),
}
COVERS = {
    "darkly-8": {"coarse": ("math10/state/darkly-8-coarse.json", 5), "medium": ("math10/state/darkly-8-medium.json", 7),
                 "fine": ("math10/state/darkly-8-fine.json", 25)},
    "darkly-16": {"coarse": ("math10/state/darkly-16-coarse.json", 5), "medium": ("math10/state/darkly-16-medium.json", 7),
                  "fine": ("research_finalization/r6a/state/darkly-16-fine.json", 39)},
}
CONTINUATIONS = ("r6b", "r6c", "r6f", "r6h")


def _vectors(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if data["pending"]:
        raise ValueError(f"{path}: state has pending boxes")
    return np.array([p[0] for p in data["points"]], dtype=np.int64)


def nondominated_count_violations(front):
    """Number of members weakly dominated by another, different member (F1 max, F2 and F3 min)."""
    bad = 0
    for v in front:
        dom = (front[:, 0] >= v[0]) & (front[:, 1] <= v[1]) & (front[:, 2] <= v[2]) & np.any(front != v, axis=1)
        bad += bool(dom.any())
    return bad


def covered(reps, front, levels, tol):
    """Boolean per exact vector: some representative additively eps-covers it (encoded-derived units)."""
    e1, e2, e3 = tol
    s_rep, s_front = levels[reps[:, 0]], levels[front[:, 0]]
    out = np.zeros(len(front), dtype=bool)
    for k, n in enumerate(front):
        out[k] = np.any((s_rep >= s_front[k] - e1)
                        & (reps[:, 1] / FID_SCALE <= n[1] / FID_SCALE + e2)
                        & (reps[:, 2] * POWER_UNIT <= n[2] * POWER_UNIT + e3))
    return out


def check_front_and_covers(cid):
    path, expected = FRONTS[cid]
    front = _vectors(path)
    levels = np.array(levels_raw(cid))
    if len(front) != expected or len({tuple(v) for v in front.tolist()}) != expected:
        raise AssertionError(f"{cid}: expected {expected} distinct exact vectors, found {len(front)}")
    if nondominated_count_violations(front):
        raise AssertionError(f"{cid}: stored front is not mutually nondominated")
    members = {tuple(v) for v in front.tolist()}
    reps = {}
    for name, (rel, n_rep) in COVERS[cid].items():
        r = _vectors(ROOT / rel)
        if len(r) != n_rep:
            raise AssertionError(f"{cid} {name}: expected {n_rep} representatives, found {len(r)}")
        if not all(tuple(v) in members for v in r.tolist()):
            raise AssertionError(f"{cid} {name}: a representative is not on the exact front")
        if not covered(r, front, levels, TOLERANCES[name]).all():
            raise AssertionError(f"{cid} {name}: an exact vector is not eps-covered")
        reps[name] = r
    return front, reps, levels


def progress():
    """(continuation, instance) -> (vectors, pending) at the end of each stored continuation, plus darkly-16 final."""
    rows = {}
    for r in CONTINUATIONS:
        data = json.loads((ROOT / "research_finalization" / r / "enumeration.json").read_text(encoding="utf-8"))
        for cid, rec in data["instances"].items():
            end = rec.get("after") or rec["summary"]
            rows[(r, cid)] = (end["points"], end.get("pending", end.get("pending_boxes")))
    final = json.loads(FRONTS["darkly-16"][0].read_text(encoding="utf-8"))
    rows[("r6g", "darkly-16")] = (len(final["points"]), len(final["pending"]))
    return rows


F1_STAGES = [  # (title, body); every count is an adopted fact (FINAL_RESEARCH_FACTS.md sections 3-5)
    ("1  Rendered interface", "Bootswatch 5.3.8 dashboards\n(Flatly, Darkly, Lux), Chromium\n960 x 540 = 518,400 pixels\npixel-to-role attribution"),
    ("2  Semantic role graph", "11 roles, 11 separation edges\n6 critical pairs (5 \u0394E00 floor)\n8 annotated contrast contexts\nnormal + protan, deutan, tritan"),
    ("3  Candidates and integer tables", "K = 8 or 16 colours per role\nmax F1: worst-case separation rank\nmin F2: deviation (1e-6 \u0394E00)\nmin F3: modeled OLED power"),
    ("4  Box enumeration", "per box: lexmax F1, then min F2, min F3\nbox solver: threshold MILP (HiGHS)\nor CP-SAT (alternative box solver)\nindexed inheritance; fronts or \u03b5-covers"),
    ("5  CP-SAT certification", "independent model: attainability,\nnondominance, global completeness,\n\u03b5-coverage (encoded, raw)\nshared inputs: integer tables"),
    ("6  Outputs and audit", "4 complete + 2 partial fronts\n15,862 certified vectors\n18 certified \u03b5-covers\nre-rendered palette audit"),
]


def plot_f1(plt):
    from matplotlib.patches import FancyArrowPatch, FancyBboxPatch
    fig, ax = plt.subplots(figsize=(7.16, 2.1))
    ax.set_xlim(0, 3)
    ax.set_ylim(0, 2)
    ax.axis("off")
    w, h = 0.9, 0.74
    pos = [(0.05, 1.12), (1.05, 1.12), (2.05, 1.12), (2.05, 0.12), (1.05, 0.12), (0.05, 0.12)]
    for k, ((x, y), (title, body)) in enumerate(zip(pos, F1_STAGES)):
        exact = k in (3, 4)
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.0,rounding_size=0.04",
                                    fc="#eef4fb" if exact else "#f5f5f5", ec="#1f78b4" if exact else "#888888", lw=1.0))
        ax.text(x + 0.04, y + h - 0.07, title, fontsize=7.2, weight="bold", va="top", color="#222222")
        ax.text(x + 0.04, y + h - 0.22, body, fontsize=6.4, va="top", color="#333333", linespacing=1.35)
    arrows = [((0.95, 1.49), (1.05, 1.49)), ((1.95, 1.49), (2.05, 1.49)), ((2.5, 1.12), (2.5, 0.86)),
              ((2.05, 0.49), (1.95, 0.49)), ((1.05, 0.49), (0.95, 0.49))]
    for a, b in arrows:
        ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", mutation_scale=9, color="#444444", lw=1.0))
    fig.tight_layout(pad=0.2)
    for ext in ("pdf", "png"):
        fig.savefig(OUT / f"f1_method_pipeline.{ext}", dpi=300)
    plt.close(fig)


def nsga2_median_archive():
    """darkly-16 NSGA-II final archive (encoded, maximization F1) of the seed whose exact recovery is closest to the
    stored median; its overlap with the exact front must equal the stored R6H comparison value."""
    exact = {tuple(v) for v in _vectors(FRONTS["darkly-16"][0]).tolist()}
    stored = load_json("research_finalization/r6h/darkly16_comparison.json")["nsga2"]
    by_seed = {r["seed"]: r for r in stored["runs"]}
    target = stored["median"]["exact_recovered"]
    archives = {}
    for line in (ROOT / "experiments/phase4c_fair_benchmark/results/darkly-16_checkpoints.jsonl").read_text().splitlines():
        r = json.loads(line)
        if r["method"] == "nsga2":
            fin = np.asarray(r["milestones"][-1]["objectives"], dtype=np.int64).reshape(-1, 3) * np.array([-1, 1, 1])
            overlap = sum(tuple(v) in exact for v in fin.tolist())
            if overlap != by_seed[r["seed"]]["reference_overlap"]:
                raise AssertionError(f"NSGA-II seed {r['seed']}: overlap {overlap} differs from the stored comparison")
            archives[r["seed"]] = (fin, overlap)
    seed = min(archives, key=lambda s: (abs(archives[s][1] - target), s))
    return seed, archives[seed][0], archives[seed][1]


def rows_csv(rel):
    import csv
    with (ROOT / rel).open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def load_json(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def _render_record(name):
    def walk(x):
        if isinstance(x, dict):
            if x.get("render") == f"renders/{name}":
                return x
            x = list(x.values())
        if isinstance(x, list):
            for v in x:
                hit = walk(v)
                if hit:
                    return hit
        return None
    rec = walk(load_json("experiments/phase3a/results.json"))
    if rec is None:
        raise AssertionError(f"no Phase 3A record for {name}")
    return rec


def plot_graphical_abstract(plt):
    """Three panels: (1) actual original and optimized darkly renders under normal vision and simulated deuteranopia,
    (2) graph-based tri-objective optimization with MILP box enumeration and CP-SAT, (3) headline results.
    Every number is read from, or asserted against, a stored artifact."""
    import matplotlib.image as mpimg
    from matplotlib.patches import FancyBboxPatch
    blue, orange, ink, muted = "#1f78b4", "#d95f02", "#222222", "#555555"
    bal = _render_record("darkly-16-balanced.png")
    orig_sep = {r["instance"]: r for r in rows_csv("paper/evidence/tables/representative_palettes.csv")
                if r["palette"] == "original"}["darkly-16"]["separation_worst_raw_dE00"]
    if (round(bal["separation_delta_e2000"], 2), bal["wcag_failures"], bal["critical_failures"]) != (27.09, 0, 0):
        raise AssertionError("balanced darkly-16 render record changed")
    final = {(r["row_type"], r["instance"], r["set"].split()[0]): r for r in rows_csv("paper/evidence/tables/final_results.csv")}
    fronts = [r for (t, _, _), r in final.items() if t == "exact_front"]
    covers = [r for (t, _, _), r in final.items() if t == "epsilon_cover"]
    n_complete = sum(r["completeness_or_coverage_status"].startswith("COMPLETE") for r in fronts)
    n_cert_covers = sum(int(r["pending_boxes"]) == 0 and int(r["unresolved_boxes"]) == 0 for r in covers)
    d16 = int(final[("exact_front", "darkly-16", "exact")]["size"])
    comp = float(final[("epsilon_cover", "darkly-16", "coarse")]["compression_exact_over_reps"])
    if (d16, comp, n_cert_covers, len(covers), n_complete, len(fronts)) != (3990, 798.0, 18, 18, 4, 6):
        raise AssertionError("headline results differ from final_results.csv")

    fig = plt.figure(figsize=(10, 4.0))
    gs = fig.add_gridspec(2, 4, width_ratios=[1, 1, 1.45, 1.35], wspace=0.06, hspace=0.12,
                          left=0.015, right=0.99, top=0.83, bottom=0.12)
    heads = [(0.015, "1  Recolour a real dashboard",
              f"worst-case CVD separation {float(orig_sep):.2f} → {bal['separation_delta_e2000']:.2f} ΔE00"),
             (0.44, "2  Graph-based optimization", "tri-objective, exact, independently certified"),
             (0.735, "3  Certified results", "encoded objectives")]
    for x, h, sub in heads:
        fig.text(x, 0.935, h, fontsize=10, weight="bold", color=ink)
        fig.text(x, 0.885, sub, fontsize=7, color=muted)
    renders = [("darkly-original.png", 0, 0, "original"), ("darkly-original-deuteranopia.png", 1, 0, "original, deutan sim."),
               ("darkly-16-balanced.png", 0, 1, "optimized (certified)"),
               ("darkly-16-balanced-deuteranopia.png", 1, 1, "optimized, deutan sim.")]
    for name, r, c, label in renders:
        ax = fig.add_subplot(gs[r, c])
        ax.imshow(mpimg.imread(ROOT / "experiments/phase3a/renders" / name))
        ax.set_xticks([]), ax.set_yticks([])
        for sp in ax.spines.values():
            sp.set_visible(True), sp.set_color("#bbbbbb")
        ax.set_title(label, fontsize=7, color=ink, pad=2)
    fig.text(0.26, 0.06, f"darkly-16 balanced palette: 0 contrast / critical failures, modeled power "
             f"{bal['modeled_percent_change']:+.0f}%", ha="center", fontsize=6.6, color=muted)

    # Panel 2: role graph + objectives + solvers
    ax = fig.add_subplot(gs[:, 2])
    ax.set_xlim(0, 1), ax.set_ylim(0, 1), ax.axis("off")
    ang = np.linspace(0, 2 * np.pi, 7, endpoint=False) + 0.3
    pts = np.c_[0.5 + 0.28 * np.cos(ang), 0.77 + 0.15 * np.sin(ang)]
    for i, j in [(0, 1), (1, 2), (2, 3), (3, 4), (4, 5), (5, 6), (6, 0), (0, 3), (1, 5), (2, 6)]:
        crit = (i, j) in [(0, 3), (2, 6)]
        ax.plot(*zip(pts[i], pts[j]), color=orange if crit else "#999999", lw=1.4 if crit else 0.9)
    ax.scatter(pts[:, 0], pts[:, 1], s=90, c=["#2a9fd6", "#e74c3c", "#f39c12", "#00bc8c", "#375a7f", "#adb5bd", "#3498db"],
               edgecolors="white", linewidths=1.0, zorder=3)
    ax.text(0.5, 0.56, "role graph (schematic of 11 roles); orange = critical pairs", ha="center", fontsize=6.6, color=muted)
    for k, (txt, y) in enumerate([("max F1  worst-case separation (normal + 3 CVD sims)", 0.46),
                                  ("min F2  deviation from the original palette", 0.39),
                                  ("min F3  modeled OLED content power", 0.32)]):
        ax.text(0.02, y, txt, fontsize=6.8, color=ink)
    ax.text(0.02, 0.25, "s.t. annotated WCAG contrast, 5 ΔE00 critical floor", fontsize=6.4, color=muted)
    for x, title, body in [(0.0, "MILP (HiGHS)", "lexicographic box\nenumeration"),
                           (0.52, "CP-SAT", "independent certificates\n+ alternative box solver")]:
        ax.add_patch(FancyBboxPatch((x, 0.01), 0.46, 0.18, boxstyle="round,pad=0.0,rounding_size=0.03",
                                    fc="#eef4fb", ec=blue, lw=1.0))
        ax.text(x + 0.23, 0.145, title, ha="center", fontsize=7.5, weight="bold", color=blue)
        ax.text(x + 0.23, 0.035, body, ha="center", fontsize=6.3, color=ink, linespacing=1.2)

    # Panel 3: headline tiles
    ax = fig.add_subplot(gs[:, 3])
    ax.set_xlim(0, 1), ax.set_ylim(0, 1), ax.axis("off")
    tiles = [(f"{d16:,}", "exact Pareto vectors,\ndarkly-16 (complete)"), (f"{comp:.0f}×", "coarse ε-cover\ncompression (5 reps)"),
             (f"{n_cert_covers}/{len(covers)}", "ε-covers with certified\ncoverage"), (f"{n_complete}/{len(fronts)}", "encoded fronts complete;\n2 certified partial")]
    for k, (big, small) in enumerate(tiles):
        x, y = (k % 2) * 0.51, 0.5 - (k // 2) * 0.5
        ax.add_patch(FancyBboxPatch((x + 0.01, y + 0.02), 0.47, 0.44, boxstyle="round,pad=0.0,rounding_size=0.03",
                                    fc="#f5f5f5", ec="#cccccc", lw=0.8))
        ax.text(x + 0.245, y + 0.29, big, ha="center", fontsize=17, weight="bold", color=blue)
        ax.text(x + 0.245, y + 0.07, small, ha="center", fontsize=6.6, color=ink, linespacing=1.2)

    fig.text(0.5, 0.015, "Limitations: encoded objectives · simulated CVD, no user study · modeled (not measured) OLED power · "
             "annotated contrast checks, not full WCAG conformance · 3 dashboards", ha="center", fontsize=7, color=muted)
    for ext in ("pdf", "png"):
        fig.savefig(OUT / f"graphical_abstract.{ext}", dpi=300)
    plt.close(fig)
    return bal


def plot():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({"font.size": 8, "axes.spines.top": False, "axes.spines.right": False,
                         "axes.edgecolor": "#888888", "axes.labelcolor": "#222222", "xtick.color": "#444444",
                         "ytick.color": "#444444", "pdf.fonttype": 42})
    OUT.mkdir(parents=True, exist_ok=True)
    from matplotlib.colors import LinearSegmentedColormap
    blues = LinearSegmentedColormap.from_list("blues_visible", plt.get_cmap("Blues")(np.linspace(0.3, 1.0, 256)))
    styles = {"coarse": ("o", "#d95f02", 34), "medium": ("s", "#1b1b1b", 22), "fine": ("^", "#7a0177", 18)}

    data = {cid: check_front_and_covers(cid) for cid in FRONTS}
    vmax = max(float(d[0][:, 1].max()) / FID_SCALE for d in data.values())   # one fidelity scale for both panels
    fig, axes = plt.subplots(1, 2, figsize=(7.16, 2.85), constrained_layout=True)
    for ax, cid in zip(axes, FRONTS):
        front, reps, levels = data[cid]
        sc = ax.scatter(front[:, 2] * POWER_UNIT * 1e3, levels[front[:, 0]], c=front[:, 1] / FID_SCALE,
                        cmap=blues, vmin=0, vmax=vmax, s=4, linewidths=0, rasterized=True)
        for name, r in reps.items():
            m, col, size = styles[name]
            ax.scatter(r[:, 2] * POWER_UNIT * 1e3, levels[r[:, 0]], marker=m, s=size, facecolors="none",
                       edgecolors=col, linewidths=1.0,
                       label=f"{name}: {len(r)} ({len(front) / len(r):.1f}×)")
        ax.set_title(f"{cid}: complete encoded front, {len(front):,} vectors", fontsize=8)
        ax.set_xlabel("modeled power (µW/pixel, PowerTutor model)")
        ax.set_ylabel("worst-case separation (ΔE00)")
        ax.legend(title="ε-cover reps (compression)", fontsize=6.5, title_fontsize=6.5, frameon=True,
                  framealpha=0.9, edgecolor="none", loc="center right")
    fig.colorbar(sc, ax=list(axes), label="fidelity deviation (weighted ΔE00), shared scale", shrink=0.9)
    fig.suptitle("2-D projection of the three-objective fronts onto separation and modeled power; deviation by colour (one shared scale).\n"
                 "Points that look dominated in this projection are nondominated in three dimensions.", fontsize=6.5, color="#333333")
    for ext in ("pdf", "png"):
        fig.savefig(OUT / f"f2_exact_front_and_covers.{ext}", dpi=300)
    plt.close(fig)

    plot_f1(plt)
    plot_graphical_abstract(plt)
    rows = progress()
    labels = ["1st", "2nd", "3rd", "final"]
    colors = {"darkly-16": "#1f78b4", "flatly-16": "#d95f02", "lux-16": "#7a0177"}
    markers = {"darkly-16": "o", "flatly-16": "s", "lux-16": "^"}
    fig, axes = plt.subplots(1, 2, figsize=(7.16, 2.3), constrained_layout=True)
    for cid in colors:
        steps = [r for r in (*CONTINUATIONS[:3], "r6g" if cid == "darkly-16" else "r6h") if (r, cid) in rows]
        x = [CONTINUATIONS.index(r) if r in CONTINUATIONS[:3] else 3 for r in steps]
        status = "complete" if cid == "darkly-16" else "certified partial (lower bound)"
        for ax, k in zip(axes, (0, 1)):
            ax.plot(x, [rows[(r, cid)][k] for r in steps], marker=markers[cid], color=colors[cid], lw=2, ms=5,
                    label=f"{cid}: {status}")
    axes[0].set_ylabel("Discovered Pareto vectors")
    axes[1].set_ylabel("pending boxes")
    for ax in axes:
        ax.set_xticks(range(4), labels)
        ax.set_xlabel("end of bounded continuation run")
        ax.set_ylim(bottom=0)
        ax.axvline(1.5, color="#888888", lw=0.8, ls="--")
    axes[1].text(1.45, 45, "indexed inheritance\nlookup from 3rd run \u2192", fontsize=6, ha="right", va="center", color="#555555")
    unresolved = json.loads((ROOT / "research_finalization/r6f/enumeration.json").read_text(encoding="utf-8"))
    n_unres = len(unresolved["instances"]["darkly-16"]["unresolved_boxes"])
    axes[1].annotate(f"darkly-16: 0 pending,\n{n_unres} UNRESOLVED; closed\nby CP-SAT recovery (final)", xy=(2, 0),
                     xytext=(0.05, 560), fontsize=6.5, arrowprops={"arrowstyle": "->", "color": "#444444", "lw": 0.8})
    axes[0].legend(fontsize=6.5, frameon=False, loc="upper left")
    axes[0].text(0.99, 0.02, "final: CP-SAT box solver (flatly, lux) or recovery (darkly);\n"
                 "counts are enumerator outputs; certification records are separate",
                 transform=axes[0].transAxes, ha="right", fontsize=5.8, color="#555555")
    for ext in ("pdf", "png"):
        fig.savefig(OUT / f"f3_k16_progress.{ext}", dpi=300)
    plt.close(fig)

    # Column-width variant (3.5 in, stacked panels, >= 7 pt text) for a one-column IEEE figure; same data.
    fig, axes = plt.subplots(2, 1, figsize=(3.5, 3.0), sharex=True, constrained_layout=True)
    for cid in colors:
        steps = [r for r in (*CONTINUATIONS[:3], "r6g" if cid == "darkly-16" else "r6h") if (r, cid) in rows]
        x = [CONTINUATIONS.index(r) if r in CONTINUATIONS[:3] else 3 for r in steps]
        status = "complete" if cid == "darkly-16" else "certified partial"
        for ax, k in zip(axes, (0, 1)):
            ax.plot(x, [rows[(r, cid)][k] for r in steps], marker=markers[cid], color=colors[cid], lw=1.6, ms=4,
                    label=f"{cid} ({status})")
    axes[0].set_ylabel("Pareto vectors found", fontsize=8)
    axes[1].set_ylabel("pending boxes", fontsize=8)
    axes[1].set_xticks(range(4), labels)
    axes[1].set_xlabel("end of bounded continuation run", fontsize=8)
    for ax in axes:
        ax.set_ylim(bottom=0)
        ax.axvline(1.5, color="#888888", lw=0.8, ls="--")
        ax.tick_params(labelsize=7.5)
    axes[0].legend(fontsize=7, frameon=False, loc="upper left")
    axes[1].annotate(f"darkly-16: 0 pending,\n{n_unres} UNRESOLVED", xy=(2, 0), xytext=(2.1, 200), fontsize=7,
                     arrowprops={"arrowstyle": "->", "color": "#444444", "lw": 0.8})
    for ext in ("pdf", "png"):
        fig.savefig(OUT / f"f3_k16_progress_column.{ext}", dpi=300)
    plt.close(fig)
    return rows


if __name__ == "__main__":
    rows = plot()
    for (r, cid), (pts, pend) in sorted(rows.items(), key=lambda kv: (kv[0][1], kv[0][0])):
        print(f"{cid:10s} {r}: vectors {pts:5d} pending {pend}")
    print("F1, F2, F3 and the graphical abstract written to", OUT.relative_to(ROOT))
