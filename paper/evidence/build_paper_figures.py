"""Paper figures F1 (method pipeline), F2, F3 and the graphical abstract from stored, accepted states (no solver).

    PYTHONPATH=src:. MPLCONFIGDIR="$PWD/.cache/phase1a/matplotlib" .venv/bin/python -B paper/evidence/build_paper_figures.py
    ... build_paper_figures.py --graphical-abstract    # rebuild only the graphical abstract (F1-F3 untouched)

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


GA_SIZE = (12.0, 5.0)                     # inches; 300 dpi PNG = 3600 x 1500 px
GA_CROP = (66, 208, 202, 384)             # render pixels (x0, y0, x1, y1): the four status dots and service names
GA_INK, GA_NAVY, GA_TEAL, GA_ORANGE, GA_MUTED, GA_RULE, GA_PAPER = (
    "#1a2433", "#1b2f55", "#0e7c7b", "#d9731a", "#5d6877", "#d5d9de", "#fbfaf7")
GA_ROLE_POS = {  # layout of the actual darkly-16 role graph (positions only; nodes and edges come from the instance)
    "success": (0.08, 0.78), "danger": (0.36, 0.98), "warning": (0.64, 0.78), "info": (0.50, 0.52),
    "panel": (0.22, 0.30), "chart-series": (0.62, 0.30), "background": (0.03, 0.04), "text-primary": (0.30, 0.04),
    "text-secondary": (0.50, 0.04), "button-background": (0.88, 0.06), "button-text": (0.88, 0.42),
}
GA_ROLE_LABEL = {"background": "background", "panel": "panel", "text-primary": "text", "text-secondary": "text 2",
                 "button-background": "button", "button-text": "button text", "success": "success",
                 "danger": "danger", "warning": "warning", "info": "info", "chart-series": "chart"}
GA_LABEL_OFFSET = {  # (dx, dy, ha) of each node label, in graph-axes units
    "success": (0.0, 0.11, "center"), "danger": (0.045, 0.0, "left"), "warning": (0.0, 0.11, "center"),
    "info": (0.045, -0.02, "left"), "panel": (-0.045, 0.0, "right"), "chart-series": (0.0, -0.11, "center"),
    "background": (-0.01, -0.11, "left"), "text-primary": (0.0, -0.11, "center"), "text-secondary": (0.0, -0.11, "center"),
    "button-background": (0.0, -0.11, "center"), "button-text": (0.0, 0.11, "center"),
}


def graphical_abstract_data():
    """Every value drawn in the graphical abstract, read from (and asserted against) stored artifacts."""
    import math10.run_math10 as rm
    orig, bal = _render_record("darkly-original.png"), _render_record("darkly-16-balanced.png")
    pal = {r["palette"]: r for r in rows_csv("paper/evidence/tables/representative_palettes.csv")
           if r["instance"] == "darkly-16"}
    if (round(bal["separation_delta_e2000"], 2), bal["wcag_failures"], bal["critical_failures"]) != (27.09, 0, 0):
        raise AssertionError("balanced darkly-16 render record changed")
    if (float(pal["original"]["separation_worst_raw_dE00"]), round(orig["separation_delta_e2000"], 2)) != (6.21, 6.21):
        raise AssertionError("original darkly separation changed")
    if round(bal["modeled_percent_change"]) != -33 or float(pal["balanced"]["power_full_render_change_pct"]) != -33.43:
        raise AssertionError("balanced darkly-16 modeled power change differs from the stored table")
    final = {(r["row_type"], r["instance"], r["set"].split()[0]): r for r in rows_csv("paper/evidence/tables/final_results.csv")}
    fronts = [r for (t, _, _), r in final.items() if t == "exact_front"]
    covers = [r for (t, _, _), r in final.items() if t == "epsilon_cover"]
    n_complete = sum(r["completeness_or_coverage_status"].startswith("COMPLETE") for r in fronts)
    n_cert_covers = sum(int(r["pending_boxes"]) == 0 and int(r["unresolved_boxes"]) == 0 for r in covers)
    d16 = int(final[("exact_front", "darkly-16", "exact")]["size"])
    comp = float(final[("epsilon_cover", "darkly-16", "coarse")]["compression_exact_over_reps"])
    if (d16, comp, n_cert_covers, len(covers), n_complete, len(fronts)) != (3990, 798.0, 18, 18, 4, 6):
        raise AssertionError("headline results differ from final_results.csv")
    front, reps, levels = check_front_and_covers("darkly-16")     # re-verifies front, nondominance and coverage
    bal_vec = np.array(bal["accepted"]["encoded"], dtype=np.int64)
    if not (front == bal_vec).all(axis=1).any():
        raise AssertionError("balanced palette is not a member of the exact darkly-16 front")
    if len(front) / len(reps["coarse"]) != comp:
        raise AssertionError("coarse compression differs between the stored state and final_results.csv")
    graph = rm.common.cases()["darkly-16"].graph
    if (len(graph["nodes"]), len(graph["separation_edges"]), len(graph["contrast_contexts"])) != (11, 11, 8):
        raise AssertionError("darkly-16 role graph changed")
    deutan = {}
    for name, rec in (("original", orig), ("balanced", bal)):
        deutan[name] = {s["edge_id"]: s["delta_e2000"] for s in rec["metrics"]["separation"] if s["scenario"] == "deuteranopia"}
    return {"orig": orig, "bal": bal, "front": front, "reps": reps, "levels": levels, "bal_vec": bal_vec,
            "graph": graph, "deutan": deutan, "d16": d16, "comp": comp, "n_cert_covers": n_cert_covers,
            "n_covers": len(covers), "n_complete": n_complete, "n_fronts": len(fronts)}


def plot_graphical_abstract(plt):
    """Problem -> method -> results, on one 12 x 5 in canvas.
    (1) actual original and certified balanced darkly-16 renders under normal vision and simulated deuteranopia, with
        enlarged crops of the status indicators, the stored palettes and the verified render metrics;
    (2) the actual darkly-16 semantic role graph, the three objectives, box enumeration and CP-SAT certification;
    (3) the stored exact darkly-16 front with the five coarse eps-cover representatives and the headline results.
    Every number is read from, or asserted against, a stored artifact (`graphical_abstract_data`)."""
    import matplotlib.image as mpimg
    from matplotlib import patheffects
    from matplotlib.colors import LinearSegmentedColormap
    from matplotlib.patches import ConnectionPatch, Ellipse, FancyArrowPatch, FancyBboxPatch, Rectangle
    from matplotlib.ticker import FixedLocator, NullLocator

    d = graphical_abstract_data()
    orig, bal = d["orig"], d["bal"]
    W, H = GA_SIZE
    rc = {"font.family": ["Arial", "Helvetica", "DejaVu Sans"], "mathtext.fontset": "custom",
          "mathtext.rm": "Arial", "mathtext.it": "Arial:italic", "mathtext.bf": "Arial:bold", "pdf.fonttype": 42,
          "axes.spines.top": False, "axes.spines.right": False}
    with plt.rc_context(rc):
        fig = plt.figure(figsize=GA_SIZE, facecolor=GA_PAPER)

        def ax_in(x, y, w, h):                 # axes placed in inches from the lower-left corner
            return fig.add_axes((x / W, y / H, w / W, h / H))

        def txt(x, y, s, **kw):                # text placed in inches
            kw.setdefault("color", GA_INK)
            return fig.text(x / W, y / H, s, **kw)

        def hline(x0, x1, y, **kw):
            fig.add_artist(plt.Line2D([x0 / W, x1 / W], [y / H] * 2, **kw))

        def stage_head(x, num, kicker, title):
            fig.add_artist(Ellipse(((x + 0.11) / W, 4.80 / H), 0.22 / W, 0.22 / H, transform=fig.transFigure,
                                   fc=GA_NAVY, ec="none"))
            txt(x + 0.11, 4.795, num, ha="center", va="center", fontsize=8.5, weight="bold", color="white")
            txt(x + 0.32, 4.80, kicker.upper(), va="center", fontsize=8, weight="bold", color=GA_TEAL)
            txt(x, 4.53, title, va="center", fontsize=11.5, weight="bold", color=GA_NAVY)

        # ---------------- stage frame: separators and connecting arrows
        for xs in (5.42, 8.68):
            fig.add_artist(plt.Line2D([xs / W] * 2, [0.42 / H, 4.92 / H], color=GA_RULE, lw=0.8))
            fig.add_artist(FancyArrowPatch(((xs - 0.12) / W, 3.0 / H), ((xs + 0.14) / W, 3.0 / H),
                                           transform=fig.transFigure, mutation_scale=14, fc=GA_TEAL, ec="none",
                                           arrowstyle="simple,head_width=0.9,head_length=0.7,tail_width=0.35"))
        stage_head(0.10, "1", "Problem", "Separable status colours, lower modeled OLED power")
        stage_head(5.60, "2", "Method", "Certified tri-objective optimization")
        stage_head(8.86, "3", "Results", "Exact fronts, certified compression")

        # ---------------- stage 1: renders, enlarged status crops, palettes, verified metrics
        rw = 1.62
        rh = rw * 540 / 960
        cx0, cy0, cx1, cy1 = GA_CROP
        cw = rh * (cx1 - cx0) / (cy1 - cy0)
        colw = rw + 0.06 + cw
        cols = [(0.36, "original", "Original Darkly palette", GA_MUTED),
                (0.36 + colw + 0.14, "16-balanced", "Certified balanced palette (darkly-16)", GA_TEAL)]
        rows = [(4.12 - rh, "", "Normal vision"), (4.12 - 2 * rh - 0.10, "-deuteranopia", "Deuteranopia (sim.)")]
        crops = {}
        for x, key, head, hc in cols:
            txt(x, 4.20, head, fontsize=8.3, weight="bold", color=hc, va="bottom")
            for y, suffix, _ in rows:
                img = mpimg.imread(ROOT / "experiments/phase3a/renders" / f"darkly-{key}{suffix}.png")
                a = ax_in(x, y, rw, rh)
                a.imshow(img, interpolation="lanczos")
                a.set_axis_off()
                a.add_patch(Rectangle((cx0, cy0), cx1 - cx0, cy1 - cy0, fill=False, ec=GA_ORANGE, lw=0.9))
                c = ax_in(x + rw + 0.06, y, cw, rh)
                c.imshow(img[cy0:cy1, cx0:cx1], interpolation="lanczos")
                c.set_xticks([]), c.set_yticks([])
                for sp in c.spines.values():
                    sp.set_visible(True), sp.set_color(GA_ORANGE), sp.set_linewidth(1.0)
                for corner in ((cx1, cy0), (cx1, cy1)):
                    fig.add_artist(ConnectionPatch(corner, (0, corner[1] - cy0), coordsA="data", coordsB="data",
                                                   axesA=a, axesB=c, color=GA_ORANGE, lw=0.5, alpha=0.8))
                crops[(key, suffix)] = c
        for y, _, label in rows:
            txt(0.22, y + rh / 2, label, rotation=90, ha="center", va="center", fontsize=7.3, color=GA_MUTED)
        # danger <-> warning under simulated deuteranopia: the original's weakest deuteranopia pair
        pair = "status-danger-warning"
        if min(d["deutan"]["original"], key=d["deutan"]["original"].get) != pair:
            raise AssertionError("danger-warning is no longer the original's weakest deuteranopia pair")
        y_deu = rows[1][0]
        for (x, key, _, _), name in zip(cols, ("original", "balanced")):
            c = crops[(key, "-deuteranopia")]
            c.annotate("", xy=(5, 66), xytext=(5, 114), annotation_clip=False,
                       arrowprops={"arrowstyle": "<->", "color": GA_ORANGE, "lw": 1.0, "shrinkA": 0, "shrinkB": 0})
            good = name == "balanced"
            txt(x + colw, y_deu - 0.06, f"danger ↔ warning, deutan sim.: {d['deutan'][name][pair]:.2f} ΔE$_{{00}}$",
                ha="right", va="top", fontsize=7.0, color=GA_TEAL if good else GA_ORANGE, weight="bold")
        # stored palettes, role by role
        roles = [n["role"] for n in d["graph"]["nodes"]]
        sw = colw / len(roles)
        y_sw = 1.42
        for (x, key, _, _), rec in zip(cols, (orig, bal)):
            hexes = rec["metrics"]["assignment"]
            for k, role in enumerate(roles):
                fig.add_artist(Rectangle(((x + k * sw + 0.012) / W, y_sw / H), (sw - 0.024) / W, 0.24 / H,
                                         transform=fig.transFigure, fc=hexes[role], ec="#9aa3ad", lw=0.4))
                if rec is bal and hexes[role] != orig["metrics"]["assignment"][role]:
                    hline(x + k * sw + 0.03, x + (k + 1) * sw - 0.03, y_sw - 0.05, color=GA_TEAL, lw=1.6,
                          solid_capstyle="round")
            for a0, a1, g in [(0, 2, "surfaces"), (2, 4, "text"), (4, 6, "button"), (6, 10, "status"), (10, 11, "chart")]:
                txt(x + (a0 + a1) / 2 * sw, y_sw + 0.28, g, ha="center", va="bottom", fontsize=6.2, color=GA_MUTED)
        txt(cols[0][0], y_sw - 0.08, "stored palettes, 11 semantic roles", va="top", fontsize=6.2, color=GA_MUTED)
        txt(cols[1][0] + colw, y_sw - 0.10, "— changed role", ha="right", va="top", fontsize=6.2, color=GA_TEAL)
        # verified render metrics (typographic, no cards)
        metrics = [
            (0.36, f"{orig['separation_delta_e2000']:.2f} → {bal['separation_delta_e2000']:.2f}", GA_NAVY,
             "worst-case separation, ΔE$_{00}$\n(normal + 3 simulated CVD types)"),
            (2.42, f"−{abs(bal['modeled_percent_change']):.0f}%", GA_TEAL, "modeled OLED\ncontent power"),
            (3.62, f"{bal['wcag_failures'] + bal['critical_failures']}", GA_TEAL,
             f"annotated contrast / critical-pair\nfailures (original: {orig['wcag_failures']} / {orig['critical_failures']})"),
        ]
        for x, big, col, small in metrics:
            txt(x, 0.76, big, fontsize=19, weight="bold", color=col, va="baseline")
            txt(x, 0.66, small, fontsize=6.8, color=GA_MUTED, va="top", linespacing=1.15)

        # ---------------- stage 2: actual role graph, objectives, enumeration + certification
        txt(5.60, 4.26, f"Semantic role graph of the Darkly dashboard ({len(d['graph']['nodes'])} roles, original colours)",
            fontsize=6.8, color=GA_MUTED, va="center")
        g = ax_in(5.62, 2.70, 2.86, 1.44)
        g.set_xlim(-0.04, 1.02), g.set_ylim(-0.12, 1.06), g.set_axis_off()
        P = GA_ROLE_POS
        hexes = {n["role"]: n["original_srgb_hex"] for n in d["graph"]["nodes"]}
        if set(P) != set(hexes):
            raise AssertionError("role graph layout does not match the instance roles")
        dashed = ("#8b95a1", 0.8, (0, (2, 1.6)))
        for cc in d["graph"]["contrast_contexts"]:
            g.annotate("", xy=P[cc["background"]], xytext=P[cc["foreground"]],
                       arrowprops={"arrowstyle": "-", "color": dashed[0], "lw": dashed[1], "ls": dashed[2],
                                   "connectionstyle": "arc3,rad=0.22", "shrinkA": 5, "shrinkB": 5})
        for e in d["graph"]["separation_edges"]:
            crit = e["critical_floor_delta_e"] is not None
            g.annotate("", xy=P[e["right"]], xytext=P[e["left"]],
                       arrowprops={"arrowstyle": "-", "color": GA_ORANGE if crit else GA_TEAL, "lw": 1.8 if crit else 1.1,
                                   "shrinkA": 5, "shrinkB": 5})
        for role, (x, y) in P.items():
            g.scatter([x], [y], s=90, c=[hexes[role]], edgecolors=GA_INK, linewidths=0.7, zorder=3)
            dx, dy, ha = GA_LABEL_OFFSET[role]
            g.text(x + dx, y + dy, GA_ROLE_LABEL[role], ha=ha, va="center", fontsize=6.6, color=GA_INK,
                   path_effects=[patheffects.withStroke(linewidth=2.4, foreground=GA_PAPER)], zorder=4)
        n_crit = sum(e["critical_floor_delta_e"] is not None for e in d["graph"]["separation_edges"])
        legend = [((GA_ORANGE, 1.8, "-"), f"{n_crit} critical status pairs (floor 5 ΔE$_{{00}}$)", 5.64, 2.58),
                  ((GA_TEAL, 1.1, "-"), f"{len(d['graph']['separation_edges']) - n_crit} mark-on-panel edges", 7.30, 2.58),
                  (dashed, f"{len(d['graph']['contrast_contexts'])} annotated contrast contexts", 5.64, 2.43)]
        for (col, lw, ls), label, x, y in legend:
            hline(x, x + 0.20, y, color=col, lw=lw, ls=ls)
            txt(x + 0.26, y, label, va="center", fontsize=6.2, color=GA_MUTED)
        # objectives
        objs = [("▲", "max", "$F_1$", "worst-case separation", "min ΔE$_{00}$ over edges × {normal, protan, deutan, tritan}"),
                ("▼", "min", "$F_2$", "deviation from the original palette", "weighted ΔE$_{00}$, normal vision"),
                ("▼", "min", "$F_3$", "modeled OLED content power", "PowerTutor model, pixel-weighted")]
        for k, (glyph, sense, F, name, note) in enumerate(objs):
            y = 2.13 - k * 0.27
            txt(5.64, y, glyph, fontsize=8, color=GA_TEAL if sense == "max" else GA_ORANGE, va="center")
            txt(5.82, y, f"{sense} {F}", fontsize=8.6, weight="bold", color=GA_NAVY, va="center")
            txt(6.38, y + 0.035, name, fontsize=7.5, weight="bold", color=GA_INK, va="bottom")
            txt(6.38, y + 0.01, note, fontsize=6.0, color=GA_MUTED, va="top")
        txt(5.64, 1.30, "s.t. annotated contrast, 5 ΔE$_{00}$ critical floor, one colour per role (K = 8 or 16)",
            fontsize=6.0, color=GA_MUTED, va="center")
        # enumeration -> certification
        boxes = [(5.62, "Box enumeration",
                  "lexicographic per box:\nmax $F_1$ → min $F_2$ → min $F_3$\nMILP (HiGHS) or CP-SAT"),
                 (7.10, "CP-SAT certification",
                  "independent model:\nattainability · nondominance\ncompleteness · ε-coverage")]
        for x, head, body in boxes:
            fig.add_artist(FancyBboxPatch((x / W, 0.52 / H), 1.36 / W, 0.66 / H, transform=fig.transFigure,
                                          boxstyle="round,pad=0,rounding_size=0.006", fc="#eef5f5", ec=GA_TEAL, lw=0.8))
            txt(x + 0.68, 1.06, head, ha="center", va="center", fontsize=7.4, weight="bold", color=GA_NAVY)
            txt(x + 0.68, 0.77, body, ha="center", va="center", fontsize=6.2, color=GA_INK, linespacing=1.25)
        fig.add_artist(FancyArrowPatch((6.99 / W, 0.85 / H), (7.09 / W, 0.85 / H), transform=fig.transFigure,
                                       arrowstyle="-|>", mutation_scale=8, color=GA_NAVY, lw=1.0))
        txt(7.05, 0.45, "both solver stacks read the same encoded integer tables", ha="center", va="top",
            fontsize=6.0, color=GA_MUTED, style="italic")

        # ---------------- stage 3: the stored exact darkly-16 front and the headline results
        front, reps, levels = d["front"], d["reps"], d["levels"]
        txt(8.86, 4.26, f"darkly-16 exact front, all {len(front):,} vectors (colour = $F_2$)",
            fontsize=6.8, color=GA_MUTED, va="center")
        p = ax_in(9.28, 2.46, 2.30, 1.66)
        p.set_facecolor(GA_PAPER)
        cmap = LinearSegmentedColormap.from_list("ga_fid", ["#cfe3e6", "#5fa9ad", GA_NAVY])
        fid = front[:, 1] / FID_SCALE
        pw = front[:, 2] * POWER_UNIT * 1e3
        p.scatter(pw, levels[front[:, 0]], c=fid, cmap=cmap, vmin=0, vmax=float(fid.max()),
                  s=3.0, linewidths=0, rasterized=True, zorder=1)
        cr = reps["coarse"]
        p.scatter(cr[:, 2] * POWER_UNIT * 1e3, levels[cr[:, 0]], s=46, facecolors="none", edgecolors=GA_ORANGE,
                  linewidths=1.5, zorder=3)
        bv = d["bal_vec"]
        bx, by = bv[2] * POWER_UNIT * 1e3, levels[bv[0]]
        p.scatter([bx], [by], marker="*", s=95, c=GA_TEAL, edgecolors="white", linewidths=0.6, zorder=4)
        p.set_xscale("log")
        p.set_xlim(0.05, 1.0), p.set_ylim(3, 30)
        p.xaxis.set_major_locator(FixedLocator([0.05, 0.1, 0.2, 0.5, 1.0]))
        p.xaxis.set_minor_locator(NullLocator())
        p.set_xticklabels(["0.05", "0.1", "0.2", "0.5", "1"])
        p.annotate("balanced palette\nrendered in stage 1", xy=(bx, by), xytext=(0.44, 0.95), textcoords="axes fraction",
                   fontsize=6.2, color=GA_TEAL, weight="bold", va="center",
                   arrowprops={"arrowstyle": "-", "color": GA_TEAL, "lw": 0.7, "shrinkB": 4})
        p.annotate(f"{len(cr)} coarse ε-cover\nrepresentatives", xy=(cr[-1, 2] * POWER_UNIT * 1e3, levels[cr[-1, 0]]),
                   xytext=(0.52, 0.16), textcoords="axes fraction", fontsize=6.2, color=GA_ORANGE, weight="bold",
                   va="center", arrowprops={"arrowstyle": "-", "color": GA_ORANGE, "lw": 0.7, "shrinkB": 4})
        p.set_xlabel("modeled OLED power (µW per pixel, log)", fontsize=6.8, color=GA_INK, labelpad=2)
        p.set_ylabel("worst-case separation (ΔE$_{00}$)", fontsize=6.8, color=GA_INK, labelpad=2)
        p.tick_params(labelsize=6.2, length=2.5, colors=GA_MUTED)
        for sp in ("left", "bottom"):
            p.spines[sp].set_color("#9aa3ad"), p.spines[sp].set_linewidth(0.6)
        cb = ax_in(11.66, 2.46, 0.06, 1.66)
        cb.imshow(np.linspace(1, 0, 256)[:, None], aspect="auto", cmap=cmap, extent=(0, 1, 0, float(fid.max())))
        cb.set_xticks([]), cb.yaxis.tick_right(), cb.tick_params(labelsize=5.6, length=1.5, colors=GA_MUTED)
        for sp in cb.spines.values():
            sp.set_visible(False)
        txt(11.69, 4.17, "$F_2$ (ΔE$_{00}$)", ha="center", va="bottom", fontsize=5.8, color=GA_MUTED)
        # headline numbers: typographic 2 x 2 grid with hairline rules
        heads = [(f"{d['d16']:,}", "exact encoded Pareto vectors\n(darkly-16, complete front)"),
                 (f"{d['comp']:.0f}×", f"coarse ε-cover compression\n({d['d16']:,} → {len(cr)} palettes)"),
                 (f"{d['n_cert_covers']}/{d['n_covers']}", "ε-covers with certified\ncoverage"),
                 (f"{d['n_complete']} + {d['n_fronts'] - d['n_complete']}", "complete + certified partial\nexact fronts")]
        for k, (big, small) in enumerate(heads):
            x, y = 8.90 + (k % 2) * 1.58, 1.66 - (k // 2) * 0.78
            txt(x, y, big, fontsize=20, weight="bold", color=GA_NAVY if k % 2 == 0 else GA_TEAL, va="baseline")
            txt(x, y - 0.10, small, fontsize=6.8, color=GA_MUTED, va="top", linespacing=1.15)
        hline(8.90, 11.92, 1.22, color=GA_RULE, lw=0.6)
        fig.add_artist(plt.Line2D([10.40 / W] * 2, [0.46 / H, 1.98 / H], color=GA_RULE, lw=0.6))

        # ---------------- limitations footer
        hline(0.10, 11.92, 0.30, color=GA_RULE, lw=0.6)
        txt(6.0, 0.15, "Scope: encoded objectives  ·  simulated CVD, no user study  ·  modeled, not measured, "
            "OLED power  ·  annotated contrast checks, not full WCAG conformance  ·  3 Bootswatch dashboards",
            ha="center", va="center", fontsize=6.6, color=GA_MUTED)

        meta = {"pdf": {"CreationDate": None, "ModDate": None}, "png": {}}
        for ext in ("pdf", "png"):
            fig.savefig(OUT / f"graphical_abstract.{ext}", dpi=300, facecolor=GA_PAPER, metadata=meta[ext])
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
    if "--graphical-abstract" in sys.argv:          # rebuild only the graphical abstract (F1-F3 untouched)
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        OUT.mkdir(parents=True, exist_ok=True)
        plot_graphical_abstract(plt)
        print("graphical abstract written to", OUT.relative_to(ROOT))
        sys.exit(0)
    rows = plot()
    for (r, cid), (pts, pend) in sorted(rows.items(), key=lambda kv: (kv[0][1], kv[0][0])):
        print(f"{cid:10s} {r}: vectors {pts:5d} pending {pend}")
    print("F1, F2, F3 and the graphical abstract written to", OUT.relative_to(ROOT))
