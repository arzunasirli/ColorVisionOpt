"""Math 9: CVD model sensitivity and hypothetical PowerTutor coefficient sensitivity.

    PYTHONPATH=src .venv/bin/python -B -m math9.run_math9

Strict total wall budget 180 s. Order: (A1) CVD re-evaluation, (B1) OLED re-evaluation, then the
limited reoptimizations (A2, B2); anything not run is recorded as NOT_RUN. Reused read-only:
the accepted K=8/16 instances (triobjective/instances), Math 5 representative palettes and fronts,
Phase 3A renders, the existing solver and Math 6 presolve-off backend.

A. CVD variants are defined in math9/cvd_models.py. WCAG contrast does not depend on the CVD model;
   the critical floor (status pairs, 5 Delta E00) does.
   Regret (limited reoptimization, common conditions): for an accepted representative p and variant v,
   z*_v(p) = max worst-case separation under v subject to v's hard constraints AND F2 <= F2(p),
   F3 <= F3(p) (the same fidelity and power budgets p uses); regret = z*_v(p) - sep_v(p).
B. Hypothetical perturbations of (C_R, C_G, C_B, M): nominal, one-at-a-time +-10 % / +-20 %, and all
   16 sign corners at +-10 % and +-20 % (49 scenarios, fixed before running). They are NOT confidence
   intervals or measured device uncertainty. The nominal historical model remains primary.
"""

from __future__ import annotations

import csv
import itertools
import json
import math
import time
from pathlib import Path

import numpy as np
from PIL import Image

from benchmarks import backends, common
from colorvisionopt.color_metrics import delta_e_2000, hex_to_srgb
from experiments.build_phase1b import ROLES
from math9 import cvd_models as cvd
from oled_model import powertutor_model as pt
from solver_prototype import milp_prototype as solver
from triobjective import run_math5 as m5

HERE = Path(__file__).resolve().parent
RES = HERE / "results"
ROOT = common.ROOT
BUDGET = 180.0
CALL_LIMIT = 10.0
IDS = ["flatly-8", "darkly-8", "lux-8", "flatly-16", "darkly-16", "lux-16"]
REPS = ["minimum_deviation", "balanced", "maximum_separation", "minimum_power"]
SELECTED = ROOT / "triobjective" / "results" / "math5_selected_palettes.json"
ALT = ("BRETTEL", "M80", "M50")


class Clock:
    def __init__(self, budget):
        self.start, self.budget = time.perf_counter(), budget

    def left(self):
        return self.budget - (time.perf_counter() - self.start)

    def elapsed(self):
        return time.perf_counter() - self.start


def hex_rgb_array(hexes):
    return np.array([hex_to_srgb(h) for h in hexes])


def palettes(cid):
    """original + the four accepted representatives as candidate-id tuples in ROLES order."""
    sel = json.loads(SELECTED.read_text())["palettes"][cid]
    out = {"original": tuple("c00" for _ in ROLES)}
    out.update({name: tuple(sel[name]["candidate_ids"][r] for r in ROLES) for name in REPS})
    return out


# ---------------------------------------------------------------------------
# A. CVD sensitivity
# ---------------------------------------------------------------------------


def graph_for(cid):
    return common.cases()[cid].graph


def evaluate_palette(cid, ids, variant):
    """Full-precision worst-case normalized separation and critical-floor violations under a variant."""
    case = common.cases()[cid]
    graph = graph_for(cid)
    rgb = hex_rgb_array([case.domains[r][c] for r, c in zip(ROLES, ids)])
    lab = cvd.labs(rgb, variant)
    worst, worst_at, below = math.inf, None, set()
    for edge in graph["separation_edges"]:
        i, j = ROLES.index(edge["left"]), ROLES.index(edge["right"])
        for scen, values in lab.items():
            d = float(delta_e_2000(values[i], values[j]))
            n = d / edge["normalization_delta_e"]
            if n < worst:
                worst, worst_at = n, (edge["id"], scen)
            floor = edge["critical_floor_delta_e"]
            if floor is not None and d < floor:
                below.add(f"{edge['id']}@{scen}")
    return {"separation": worst, "worst_edge": worst_at[0], "worst_scenario": worst_at[1],
            "critical_violations": sorted(below)}


def variant_instance(cid, variant):
    """Accepted instance with separation ranks and critical conflicts recomputed under `variant`."""
    case = common.cases()[cid]
    graph = graph_for(cid)
    raw = json.loads((ROOT / "triobjective" / "instances" / f"{cid}.json").read_text())
    ids = {r: raw["roles"][r] for r in ROLES}
    lab = {r: cvd.labs(hex_rgb_array([case.domains[r][c] for c in ids[r]]), variant) for r in ROLES}
    tables, floor_conf = [], set()
    for edge in graph["separation_edges"]:
        a, b = edge["left"], edge["right"]
        worst = np.min([delta_e_2000(lab[a][s][:, None], lab[b][s][None, :]) for s in lab[a]], axis=0)
        tables.append(worst / edge["normalization_delta_e"])
        if edge["critical_floor_delta_e"] is not None:
            for i, j in np.argwhere(worst < edge["critical_floor_delta_e"]):
                floor_conf.add(tuple(sorted(((a, ids[a][i]), (b, ids[b][j])))))
    # WCAG conflicts are model independent: keep every accepted conflict that is a contrast conflict.
    contrast_pairs = {frozenset((c["foreground"], c["background"])) for c in graph["contrast_contexts"]}
    wcag = {tuple(sorted(map(tuple, c))) for c in raw["conflicts"] if frozenset((c[0][0], c[1][0])) in contrast_pairs}
    levels = np.unique(np.concatenate([t.ravel() for t in tables]))
    raw["edges"] = [{"roles": e["roles"], "separation": {
        x: {y: int(np.searchsorted(levels, tables[k][i, j])) for j, y in enumerate(ids[e["roles"][1]])}
        for i, x in enumerate(ids[e["roles"][0]])}} for k, e in enumerate(raw["edges"])]
    raw["conflicts"] = [list(map(list, c)) for c in sorted(wcag | floor_conf)]
    return solver.parse_instance(raw), levels


def reoptimize(inst, eps2, eps3, clock):
    """Certified max separation under budgets; presolve-off retry; never read uncertified as infeasible."""
    if clock.left() <= 0.5:
        return None, "NOT_RUN"
    r = solver.maximize_separation_threshold(inst, eps2, eps3, min(CALL_LIMIT, clock.left()))
    if r.status not in (solver.OPTIMAL, solver.INFEASIBLE) and clock.left() > 0.5:
        r = solver.maximize_separation_threshold(inst, eps2, eps3, min(CALL_LIMIT, clock.left()),
                                                 backends.make_backend(presolve=False))
    return r, r.status


def kendall_tau_b(x, y):
    n0 = conc = disc = tx = ty = 0
    for i, j in itertools.combinations(range(len(x)), 2):
        n0 += 1
        a, b = np.sign(x[i] - x[j]), np.sign(y[i] - y[j])
        tx += a == 0
        ty += b == 0
        conc += a * b > 0
        disc += a * b < 0
    denom = math.sqrt((n0 - tx) * (n0 - ty))
    return None if denom == 0 else (conc - disc) / denom


def part_a_evaluate():
    rows = []
    accepted = json.loads(SELECTED.read_text())["palettes"]
    for cid in IDS:
        for name, ids in palettes(cid).items():
            for v in cvd.VARIANTS:
                e = evaluate_palette(cid, ids, v)
                rows.append({"instance": cid, "palette": name, "variant": v, **e,
                             "critical_violations": ";".join(e["critical_violations"]),
                             "n_critical_violations": len(e["critical_violations"])})
            if name != "original":   # the primary variant must reproduce the accepted Math 5 value exactly
                m100 = next(r for r in rows if (r["instance"], r["palette"], r["variant"]) == (cid, name, "M100"))
                if not math.isclose(m100["separation"], accepted[cid][name]["separation_normalized"], abs_tol=1e-12):
                    raise ValueError(f"M100 does not reproduce the accepted separation for {cid} {name}")
    ranks = []
    for cid in IDS:
        names = list(palettes(cid))
        base = [next(r for r in rows if (r["instance"], r["palette"], r["variant"]) == (cid, n, "M100"))["separation"]
                for n in names]
        for v in ALT:
            alt = [next(r for r in rows if (r["instance"], r["palette"], r["variant"]) == (cid, n, v))["separation"]
                   for n in names]
            ranks.append({"instance": cid, "variant": v, "kendall_tau_b": kendall_tau_b(base, alt),
                          "best_M100": names[int(np.argmax(base))], "best_variant": names[int(np.argmax(alt))]})
    return rows, ranks


def part_a_reoptimize(rows, clock):
    out = []
    for cid in IDS:
        raw = json.loads((ROOT / "triobjective" / "instances" / f"{cid}.json").read_text())
        base = solver.parse_instance(raw)
        for v in ALT:
            if clock.left() <= 0.5:
                out.extend({"instance": cid, "variant": v, "palette": n, "status": "NOT_RUN"} for n in REPS)
                continue
            inst, levels = variant_instance(cid, v)
            for name in REPS:
                ids = palettes(cid)[name]
                ev = solver.oracle.evaluate(base, dict(zip(ROLES, ids)))
                eps2, eps3 = ev.objectives[1], ev.objectives[2]
                r, status = reoptimize(inst, eps2, eps3, clock)
                score = next(x for x in rows if (x["instance"], x["palette"], x["variant"]) == (cid, name, v))
                feasible_under_v = solver.oracle.evaluate(inst, dict(zip(ROLES, ids)), eps2, eps3).admissible
                rec = {"instance": cid, "variant": v, "palette": name, "status": status, "eps2": eps2, "eps3": eps3,
                       "palette_separation": score["separation"], "palette_feasible_under_variant": feasible_under_v}
                if r is not None and r.assignment is not None:
                    new = tuple(r.assignment)
                    under = evaluate_palette(cid, new, v)
                    if under["critical_violations"] or not math.isclose(under["separation"], levels[r.incumbent], abs_tol=1e-12):
                        raise ValueError("reoptimized assignment fails full-precision verification")
                    if not solver.oracle.evaluate(inst, dict(zip(ROLES, new)), eps2, eps3).admissible:
                        raise ValueError("reoptimized assignment violates constraints or budgets")
                    rec.update({"bound_separation": float(levels[r.bound]), "best_separation": float(levels[r.incumbent]),
                                "regret": float(levels[r.incumbent]) - score["separation"],
                                "reoptimized_separation_under_M100": evaluate_palette(cid, new, "M100")["separation"],
                                "reoptimized_candidate_ids": json.dumps(dict(zip(ROLES, new)))})
                out.append(rec)
    return out


# ---------------------------------------------------------------------------
# B. OLED coefficient sensitivity
# ---------------------------------------------------------------------------

NOMINAL = (pt.C_R, pt.C_G, pt.C_B, pt.MODULATION)


def scenarios():
    out = [("nominal", (1.0, 1.0, 1.0, 1.0))]
    for mag in (0.1, 0.2):
        for k, name in enumerate(("R", "G", "B", "M")):
            for sign in (-1, 1):
                f = [1.0] * 4
                f[k] += sign * mag
                out.append((f"oat_{name}{'+' if sign > 0 else '-'}{int(mag * 100)}", tuple(f)))
        for signs in itertools.product((-1, 1), repeat=4):
            f = tuple(1 + s * mag for s in signs)
            out.append((f"corner{int(mag * 100)}_" + "".join("+" if s > 0 else "-" for s in signs), f))
    return out


def admissibility(factors):
    """Positivity and exact nonnegativity/convexity of u over the RGB cube: M <= 9 / sum(1/C_k)."""
    cr, cg, cb, mod = (c * f for c, f in zip(NOMINAL, factors))
    limit = 9 / (1 / cr + 1 / cg + 1 / cb)
    vertices = {v: u_value(np.array(v, float), (cr, cg, cb, mod)) for v in itertools.product((0, 1), repeat=3)}
    return {"all_positive": min(cr, cg, cb, mod) > 0, "modulation_limit": limit, "modulation": mod,
            "nonnegative_and_convex": mod <= limit, "max_vertex": "".join(map(str, max(vertices, key=vertices.get))),
            "u_max": max(vertices.values())}


def u_value(x, coeffs):
    cr, cg, cb, mod = coeffs
    return float(cr * x[0] ** 2 + cg * x[1] ** 2 + cb * x[2] ** 2 - mod * (x.sum() / 3) ** 2)


def moments_rgb(rgb01):
    """Mean features (x_r^2, x_g^2, x_b^2, mean^2); modeled mean u = coeffs . (m0, m1, m2, -m3)."""
    x = np.asarray(rgb01, float).reshape(-1, 3)
    return np.array([np.mean(x[:, 0] ** 2), np.mean(x[:, 1] ** 2), np.mean(x[:, 2] ** 2),
                     np.mean((x.sum(axis=1) / 3) ** 2)])


def image_moments(path):
    return moments_rgb(np.asarray(Image.open(ROOT / path).convert("RGB"), float) / 255)


def power(moments, factors):
    cr, cg, cb, mod = (c * f for c, f in zip(NOMINAL, factors))
    return pt.MAX_BRIGHTNESS * float(cr * moments[0] + cg * moments[1] + cb * moments[2] - mod * moments[3])


def render_moments(cid, name):
    theme = cid.split("-")[0]
    path = (f"experiments/phase3a/renders/{theme}-original.png" if name == "original"
            else f"experiments/phase3a/renders/{cid}-{name}.png")
    return image_moments(path)


def part_b_evaluate():
    admiss = {name: admissibility(f) for name, f in scenarios()}
    mom = {(cid, n): render_moments(cid, n) for cid in IDS for n in palettes(cid)}
    rows = []
    for cid in IDS:
        names = list(palettes(cid))
        nominal = [power(mom[(cid, n)], (1, 1, 1, 1)) for n in names]
        for sname, f in scenarios():
            values = [power(mom[(cid, n)], f) for n in names]
            orig = values[0]
            for n, v, v0 in zip(names, values, nominal):
                rows.append({"instance": cid, "scenario": sname, "palette": n, "full_render_mW_per_pixel": v,
                             "relative_change_vs_nominal": v / v0 - 1,
                             "percent_change_vs_original": 100 * (v / orig - 1)})
    ranking = []
    for cid in IDS:
        names = list(palettes(cid))
        nominal = [power(mom[(cid, n)], (1, 1, 1, 1)) for n in names]
        sign0 = [np.sign(v - nominal[0]) for v in nominal]
        for sname, f in scenarios():
            values = [power(mom[(cid, n)], f) for n in names]
            ranking.append({"instance": cid, "scenario": sname, "kendall_tau_b": kendall_tau_b(nominal, values),
                            "order_unchanged": list(np.argsort(values, kind="stable")) == list(np.argsort(nominal, kind="stable")),
                            "min_power_palette": names[int(np.argmin(values))],
                            "sign_flips_vs_original": int(sum(np.sign(v - values[0]) != s for v, s in zip(values, sign0)))})
    return rows, ranking, admiss


def perturbed_power_tables(cid, factors):
    """Math 5 area-weighted integer power coefficients under perturbed coefficients (same Q and p_ref)."""
    case = common.cases()[cid]
    theme = case.metadata["theme"]
    alpha, _, _ = m5.theme_power_inputs(theme)
    full = power(image_moments(f"data/derived/phase1a/{theme}-dashboard.png"), factors)
    orig = {r: hex_rgb_array([case.domains[r]["c00"]])[0] for r in ROLES}
    held = full - sum(alpha[r] * power(moments_rgb(orig[r]), factors) for r in ROLES)
    raw = json.loads((ROOT / "triobjective" / "instances" / f"{cid}.json").read_text())
    raw["power"] = {r: {c: round(m5.Q * alpha[r] * power(moments_rgb(hex_rgb_array([case.domains[r][c]])), factors) / m5.P_REF)
                        for c in raw["roles"][r]} for r in ROLES}
    raw["power_constant"] = round(m5.Q * held / m5.P_REF)
    return solver.parse_instance(raw), alpha, held


def front_reselection(cid, factors):
    """Re-apply the Math 5 balanced rule to the stored Math 5 front with perturbed power (no solver)."""
    rec = common.math5_record(cid)
    case = common.cases()[cid]
    inst, alpha, held = perturbed_power_tables(cid, factors)
    front = []
    for p in rec["front"]:
        colors = {r: hex_rgb_array([case.domains[r][p["candidate_ids"][r]]]) for r in ROLES}
        f3 = held + sum(alpha[r] * power(moments_rgb(colors[r]), factors) for r in ROLES)
        idx = tuple(inst.candidates[i].index(p["candidate_ids"][r]) for i, r in enumerate(ROLES))
        f3_int = inst.power_constant + sum(inst.power[i][a] for i, a in enumerate(idx))
        front.append({**p, "power_mW_per_pixel_area_weighted": f3, "F3_encoded": f3_int})
    vecs = [(p["F1_rank"], p["F2_encoded"], p["F3_encoded"]) for p in front]
    dominated = sum(any(m5.dominates(u, v) for u in vecs) for v in vecs)
    reps = m5.representatives({"payoff_table": rec["payoff_table"], "front": front})
    return {"balanced_candidate_ids": reps["balanced"]["candidate_ids"], "front_points": len(front),
            "front_points_now_dominated": dominated}


def part_b_reselect():
    out = []
    for cid in IDS:
        nominal = front_reselection(cid, (1, 1, 1, 1))
        accepted = json.loads(SELECTED.read_text())["palettes"][cid]["balanced"]["candidate_ids"]
        if nominal["balanced_candidate_ids"] != accepted or nominal["front_points_now_dominated"]:
            raise ValueError(f"nominal reselection does not reproduce the accepted balanced palette for {cid}")
        for sname, f in scenarios():
            r = front_reselection(cid, f)
            out.append({"instance": cid, "scenario": sname, "balanced_changed": r["balanced_candidate_ids"] != accepted,
                        "front_points": r["front_points"], "front_points_now_dominated": r["front_points_now_dominated"]})
    return out


def part_b_min_power(clock):
    """Re-solve the minimum-power endpoint (min F3, then max F1, then min F2) under the +-20 % corners."""
    corners = [(n, f) for n, f in scenarios() if n.startswith("corner20_")]
    out = []
    for cid in IDS:
        accepted = tuple(json.loads(SELECTED.read_text())["palettes"][cid]["minimum_power"]["candidate_ids"][r] for r in ROLES)
        for sname, f in corners:
            if clock.left() <= 0.5:
                out.append({"instance": cid, "scenario": sname, "status": "NOT_RUN"})
                continue
            inst, _, _ = perturbed_power_tables(cid, f)
            r = solver.lexicographic_optimum(inst, (3, 1, 2), time_limit=min(CALL_LIMIT, clock.left()))
            if not r.certified and clock.left() > 0.5:
                r = solver.lexicographic_optimum(inst, (3, 1, 2), time_limit=min(CALL_LIMIT, clock.left()),
                                                 backend=backends.make_backend(presolve=False))
            rec = {"instance": cid, "scenario": sname, "status": r.status, "certified": r.certified}
            if r.certified:
                old = solver.oracle.evaluate(inst, dict(zip(ROLES, accepted)))
                if not old.feasible:
                    raise ValueError("accepted minimum-power palette became infeasible")
                new = r.objectives
                rec.update({"selection_changed": tuple(r.assignment) != accepted,
                            "objectives_changed": new != old.objectives,
                            "accepted_F3_under_scenario": old.objectives[2], "new_F3": new[2],
                            "relative_power_regret_of_accepted": (old.objectives[2] - new[2]) / new[2] if new[2] else 0.0})
            out.append(rec)
    return out


# ---------------------------------------------------------------------------


def write_csv(name, rows):
    with (RES / name).open("w", newline="") as handle:
        w = csv.DictWriter(handle, fieldnames=list(dict.fromkeys(k for r in rows for k in r)))
        w.writeheader()
        w.writerows(rows)


def run():
    RES.mkdir(parents=True, exist_ok=True)
    clock = Clock(BUDGET)
    stages = {}

    def done(name):
        stages[name] = round(clock.elapsed(), 2)
        print(f"[{clock.elapsed():6.1f}s] {name} done", flush=True)

    a_rows, a_ranks = part_a_evaluate()
    write_csv("cvd_evaluation.csv", a_rows)
    write_csv("cvd_rankings.csv", a_ranks)
    done("A1 CVD re-evaluation")
    b_rows, b_ranks, admiss = part_b_evaluate()
    write_csv("oled_full_render_power.csv", b_rows)
    write_csv("oled_rankings.csv", b_ranks)
    (RES / "oled_admissibility.json").write_text(json.dumps(
        {"scenarios": {n: {"factors": f, **admiss[n]} for n, f in scenarios()}}, indent=1, default=float) + "\n")
    done("B1 OLED re-evaluation")
    b_sel = part_b_reselect()
    write_csv("oled_balanced_reselection.csv", b_sel)
    done("B1b OLED front reselection")
    regret = part_a_reoptimize(a_rows, clock)
    write_csv("cvd_regret.csv", regret)
    done("A2 CVD limited reoptimization")
    mp = part_b_min_power(clock)
    write_csv("oled_min_power_reoptimization.csv", mp)
    done("B2 OLED minimum-power reoptimization")
    meta = {"budget_s": BUDGET, "wall_s": clock.elapsed(), "stage_finish_s": stages,
            "cvd_variants": cvd.VARIANTS, "oled_scenarios": len(scenarios()),
            "inputs_sha256": {p: m5.sha256(ROOT / p) for p in (
                "triobjective/results/math5_selected_palettes.json", "triobjective/results/math5_results.json",
                "experiments/phase3a/results.json")}}
    (RES / "meta.json").write_text(json.dumps(meta, indent=1) + "\n")
    print(f"total {meta['wall_s']:.1f}s of {BUDGET}s", flush=True)


if __name__ == "__main__":
    run()
