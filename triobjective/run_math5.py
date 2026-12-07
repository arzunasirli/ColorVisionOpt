"""Math 5: three-objective optimization with the historical PowerTutor Nexus One model.

Run from the repository root (reads existing modules and data; writes only triobjective/):

    PYTHONPATH=src .venv/bin/python -B -m triobjective.run_math5

Reused without modification:
  * experiments.run_phase2a.load_cases / validate: Phase 1C instances and the
    independent full-precision check of separation, fidelity and hard constraints;
  * solver_prototype.milp_prototype: payoff table and epsilon-constraint solver;
  * oled_model.powertutor_model: the Math 4C model (Q = 1e5, s = 255).

F1 = exact separation rank (maximize), F2 = existing fidelity encoding
(1e6 per weighted Delta E 2000, minimize), F3 = sum_i round(Q * alpha_i * s * u(c_i) / p_ref)
+ round(Q * H / p_ref) with p_ref = s * u(white) (minimize). All power values are
MODELED historical Nexus One content-dependent power, not measurements.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
import platform
import time
from importlib.metadata import version
from pathlib import Path

from experiments import run_phase2a as p2a
from experiments.build_phase1b import ROLES
from oled_model import evaluate_powertutor as ev
from oled_model import powertutor_model as pt
from solver_prototype import milp_prototype as solver

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "triobjective" / "results"
INSTANCE_OUT = ROOT / "triobjective" / "instances"
SOURCE = ROOT / "data" / "derived" / "phase1c"

Q = 100_000
S = pt.MAX_BRIGHTNESS
P_REF = S * pt.WHITE_UNIT_POWER          # mW per pixel per Q units
GRID = 5
TIME_LIMIT = 20.0                        # seconds per solver call (whole epsilon or payoff row)
GRID_METHOD = "threshold"
CROSS_CHECK_METHOD = "marginal"


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def hex_rgb(value):
    return tuple(int(value[i:i + 2], 16) for i in (1, 3, 5))


# ---------------------------------------------------------------------------
# Power coefficients
# ---------------------------------------------------------------------------


def theme_power_inputs(theme):
    """Area fractions, blended fraction and the blended term H (mW/pixel at s) of the original render."""
    with (ROOT / "data/derived/phase1a/pixel_areas.csv").open(newline="") as handle:
        rows = [r for r in csv.DictReader(handle) if r["theme"] == theme]
    alpha = {r["role"]: float(r["fraction_of_viewport"]) for r in rows if r["classification"] == "role"}
    beta = sum(float(r["fraction_of_viewport"]) for r in rows if r["classification"] in ("blended", "unmapped"))
    with (ROOT / "data/derived/phase1a/color_roles.csv").open(newline="") as handle:
        original = {r["role"]: (int(r["r"]), int(r["g"]), int(r["b"]))
                    for r in csv.DictReader(handle) if r["theme"] == theme}
    full = S * ev.image_mean_unit_power(f"data/derived/phase1a/{theme}-dashboard.png")[0]
    held = full - S * sum(a * pt.unit_power(original[k]) for k, a in alpha.items())
    if not 0 <= held <= pt.held_pixel_bound(beta, S) + 1e-15:
        raise ValueError(f"blended term outside the model range for {theme}")
    return alpha, beta, held


def build_model(case, alpha, held):
    """Phase 1C solver input with the zero placeholders replaced by PowerTutor costs."""
    raw = json.loads((SOURCE / case.metadata["solver_input"]).read_text())
    if any(v for role in raw["power"].values() for v in role.values()):
        raise ValueError("expected the disabled zero-power placeholder")
    raw["power"] = {role: {cid: round(Q * alpha[role] * S * pt.unit_power(hex_rgb(case.domains[role][cid])) / P_REF)
                           for cid in raw["roles"][role]} for role in raw["roles"]}
    raw["power_constant"] = round(Q * held / P_REF)
    raw["description"] = ("Math 5 three-objective instance. Separation: exact order rank. Fidelity: 1e6 per "
                          "weighted Delta E 2000. Power: modeled historical Nexus One (PowerTutor) content power, "
                          f"Q={Q} units of p_ref={P_REF!r} mW/pixel at brightness {S}.")
    return raw, solver.parse_instance(raw)


# ---------------------------------------------------------------------------
# Independent verification
# ---------------------------------------------------------------------------


def verify(case, inst, alpha, held, assignment, objectives=None, eps2=None, eps3=None):
    """Full-precision check of F1 and F2 and hard constraints (Phase 2A validator) plus independent F3."""
    checked = p2a.validate(case, assignment, budget=eps2, objectives=objectives)
    colors = {role: hex_rgb(case.domains[role][cid]) for role, cid in zip(ROLES, assignment, strict=True)}
    idx = tuple(inst.candidates[i].index(cid) for i, cid in enumerate(assignment))
    f3_int = sum(inst.power[i][a] for i, a in enumerate(idx)) + inst.power_constant
    recomputed = sum(round(Q * alpha[r] * S * pt.unit_power(colors[r]) / P_REF) for r in ROLES) + round(Q * held / P_REF)
    if f3_int != recomputed:
        raise ValueError("encoded power differs from independent recomputation")
    if objectives is not None and objectives[2] != f3_int:
        raise ValueError("solver F3 disagrees with independent evaluation")
    if eps3 is not None and f3_int > eps3:
        raise ValueError("assignment exceeds the power budget")
    f3 = pt.interface_power(alpha, colors, held_term=held, brightness=S)
    rounding = (len(ROLES) + 1) * P_REF / (2 * Q)
    if abs(f3 - f3_int * P_REF / Q) > rounding + 1e-15:
        raise ValueError("encoded power exceeds its rounding bound")
    return {
        "candidate_ids": dict(zip(ROLES, assignment, strict=True)),
        "assignment_hex": {r: case.domains[r][c] for r, c in zip(ROLES, assignment, strict=True)},
        "F1_rank": checked["encoded_rank"], "F2_encoded": checked["encoded_fidelity"], "F3_encoded": f3_int,
        "separation_normalized": checked["worst_separation"]["normalized_delta_e"],
        "worst_separation_delta_e2000": checked["worst_separation"]["delta_e2000"],
        "worst_edge": checked["worst_separation"]["edge_id"], "worst_scenario": checked["worst_separation"]["scenario"],
        "fidelity_weighted_delta_e2000": checked["normal_vision_weighted_fidelity_delta_e2000"],
        "power_mW_per_pixel_area_weighted": f3,
        "nexus_one_screen_mW_area_weighted": pt.BASE_POWER_MW + pt.NEXUS_ONE_PIXELS * f3,
        "failed_contrast_contexts": checked["failed_contrast_contexts"],
        "status_pairs_below_floor": checked["status_pairs_below_floor"],
    }


def vec(p):
    return (p["F1_rank"], p["F2_encoded"], p["F3_encoded"])


def dominates(u, v):
    return u != v and u[0] >= v[0] and u[1] <= v[1] and u[2] <= v[2]


def nondominated(points):
    unique = {}
    for p in points:
        key = vec(p)
        if key not in unique or (p["certified"] and not unique[key]["certified"]):
            unique[key] = {**p, "sources": sorted(set(unique.get(key, {}).get("sources", [])) | set(p["sources"]))}
        else:
            unique[key]["sources"] = sorted(set(unique[key]["sources"]) | set(p["sources"]))
    keys = list(unique)
    front = [unique[k] for k in keys if not any(dominates(o, k) for o in keys)]
    return sorted(front, key=lambda p: (-p["F1_rank"], p["F2_encoded"], p["F3_encoded"]))


# ---------------------------------------------------------------------------
# Experiment
# ---------------------------------------------------------------------------


def scalar_record(r):
    if r is None:
        return None
    return {"status": r.status, "incumbent": r.incumbent, "bound": r.bound, "gap_abs": r.gap_abs,
            "gap_rel": r.gap_rel, "calls": len(r.solves), "raw_statuses": [s.raw_status for s in r.solves],
            "runtime_s": r.runtime, "notes": list(r.notes)}


def payoff(case, inst, alpha, held, method):
    rows = []
    for row in solver.payoff_table(inst, method, TIME_LIMIT):
        point = None
        if row.assignment is not None:
            point = verify(case, inst, alpha, held, row.assignment, row.objectives)
        rows.append({"order": list(row.order), "status": row.status, "certified": row.certified,
                     "objectives": None if row.objectives is None else list(row.objectives),
                     "steps": [scalar_record(s) for s in row.steps], "notes": list(row.notes), "point": point})
    return rows


def budgets(lo, hi, count=GRID):
    return sorted({lo + round(k * (hi - lo) / (count - 1)) for k in range(count)})


def run_instance(case):
    theme = case.metadata["theme"]
    alpha, beta, held = theme_power_inputs(theme)
    raw, inst = build_model(case, alpha, held)
    INSTANCE_OUT.mkdir(parents=True, exist_ok=True)
    (INSTANCE_OUT / f"{case.metadata['id']}.json").write_text(json.dumps(raw, indent=1) + "\n")
    coeffs = [v for role in inst.power for v in role]

    t0 = time.perf_counter()
    pay = payoff(case, inst, alpha, held, GRID_METHOD)
    cross = payoff(case, inst, alpha, held, CROSS_CHECK_METHOD)
    for a, b in zip(pay, cross):
        if a["certified"] and b["certified"] and a["objectives"] != b["objectives"]:
            raise ValueError("certified payoff rows disagree between formulations")
    if not all(r["certified"] for r in pay):
        raise ValueError("payoff endpoints were not certified; widen the time limit")
    f2 = [r["objectives"][1] for r in pay]
    f3 = [r["objectives"][2] for r in pay]
    # Same rule as solver.range_weights: (w2, w3) = (R3, R2), zero ranges replaced by 1.
    weights = ((max(f3) - min(f3)) or 1, (max(f2) - min(f2)) or 1)
    grid2, grid3 = budgets(min(f2), max(f2)), budgets(min(f3), max(f3))

    cells, points = [], []
    for r in pay:
        points.append({**r["point"], "certified": True, "sources": [f"payoff{tuple(r['order'])}"]})
    for i, eps2 in enumerate(grid2):
        for j, eps3 in enumerate(grid3):
            res = solver.epsilon_constraint(inst, eps2, eps3, *weights, method=GRID_METHOD, time_limit=TIME_LIMIT)
            point = None
            if res.assignment is not None:
                point = verify(case, inst, alpha, held, res.assignment, res.objectives, eps2, eps3)
                points.append({**point, "certified": res.certified, "sources": [f"cell({i},{j})"]})
            cells.append({"eps2_index": i, "eps3_index": j, "eps2": eps2, "eps3": eps3, "status": res.status,
                          "certified": res.certified, "runtime_s": res.runtime,
                          "stage1": scalar_record(res.stage1), "stage2": scalar_record(res.stage2),
                          "notes": list(res.notes), "point": point})
    front = nondominated(points)
    runtime = time.perf_counter() - t0
    return {
        "id": case.metadata["id"], "theme": theme, "candidate_count": case.metadata["candidate_count"],
        "power_inputs": {"blended_fraction": beta, "held_term_mW_per_pixel": held,
                         "power_constant_encoded": inst.power_constant,
                         "coefficient_range_encoded": [min(coeffs), max(coeffs)],
                         "held_bound_mW_per_pixel": pt.held_pixel_bound(beta, S),
                         "held_bound_encoded": Q * beta},
        "payoff_table": pay, "payoff_cross_check_marginal": cross, "weights": list(weights),
        "eps2_grid": grid2, "eps3_grid": grid3, "cells": cells, "front": front,
        "original": original_record(case, inst, alpha, held),
        "runtime_s": runtime,
    }


def original_record(case, inst, alpha, held):
    """The original palette may violate hard constraints; evaluate it without requiring feasibility."""
    checked = p2a.validate(case, ("c00",) * len(ROLES), baseline=True)
    colors = {role: hex_rgb(case.domains[role]["c00"]) for role in ROLES}
    f3 = pt.interface_power(alpha, colors, held_term=held, brightness=S)
    return {"candidate_ids": {r: "c00" for r in ROLES}, "F1_rank": checked["encoded_rank"],
            "F2_encoded": checked["encoded_fidelity"],
            "F3_encoded": sum(inst.power[i][0] for i in range(len(ROLES))) + inst.power_constant,
            "separation_normalized": checked["worst_separation"]["normalized_delta_e"],
            "fidelity_weighted_delta_e2000": checked["normal_vision_weighted_fidelity_delta_e2000"],
            "power_mW_per_pixel_area_weighted": f3, "feasible": checked["encoded_conflicts_violated"] == 0,
            "failed_contrast_contexts": checked["failed_contrast_contexts"],
            "status_pairs_below_floor": checked["status_pairs_below_floor"]}


# ---------------------------------------------------------------------------
# Representatives, Phase 2A comparison and secondary check
# ---------------------------------------------------------------------------


RESOLUTION_NOTE = ("Unrendered palettes: modeled f3 differences below 2 * (held bound + rounding bound) "
                   "are not resolvably ordered.")


def resolution(result):
    rounding = (len(ROLES) + 1) * P_REF / (2 * Q)
    return 2 * (result["power_inputs"]["held_bound_mW_per_pixel"] + rounding)


def representatives(result):
    pay = {tuple(r["order"]): r["point"] for r in result["payoff_table"]}
    reps = {"maximum_separation": pay[(1, 2, 3)], "minimum_deviation": pay[(2, 1, 3)], "minimum_power": pay[(3, 1, 2)]}
    certified = [p for p in result["front"] if p["certified"]]
    ideal = (max(p["separation_normalized"] for p in certified), min(p["fidelity_weighted_delta_e2000"] for p in certified),
             min(p["power_mW_per_pixel_area_weighted"] for p in certified))
    worst = (min(p["separation_normalized"] for p in certified), max(p["fidelity_weighted_delta_e2000"] for p in certified),
             max(p["power_mW_per_pixel_area_weighted"] for p in certified))

    def distance(p):
        d = [(ideal[0] - p["separation_normalized"]) / ((ideal[0] - worst[0]) or 1),
             (p["fidelity_weighted_delta_e2000"] - ideal[1]) / ((worst[1] - ideal[1]) or 1),
             (p["power_mW_per_pixel_area_weighted"] - ideal[2]) / ((worst[2] - ideal[2]) or 1)]
        return (math.sqrt(sum(x * x for x in d)), vec(p))

    reps["balanced"] = min(certified, key=distance)
    return reps


def compare_phase2a(case, inst, alpha, held, front):
    analysis = json.loads((ROOT / "results/generated/phase2a/analysis.json").read_text())
    rows = []
    seen = set()
    for row in analysis["sampled_front"]:
        if row["instance"] != case.metadata["id"] or row["palette"] is None:
            continue
        ids = tuple(row["palette"]["candidate_ids"][r] for r in ROLES)
        if ids in seen:
            continue
        seen.add(ids)
        p = verify(case, inst, alpha, held, ids)
        dominated_by = [vec(f) for f in front if dominates(vec(f), vec(p))]
        same_f1_f2 = [f for f in front if f["F1_rank"] >= p["F1_rank"] and f["F2_encoded"] <= p["F2_encoded"]]
        best_power = min((f["power_mW_per_pixel_area_weighted"] for f in same_f1_f2), default=None)
        rows.append({"candidate_ids": dict(zip(ROLES, ids)), "vector": list(vec(p)),
                     "power_mW_per_pixel": p["power_mW_per_pixel_area_weighted"],
                     "dominated_by_math5_front": bool(dominated_by),
                     "lowest_power_with_no_worse_F1_F2": best_power,
                     "power_reduction_mW_per_pixel": None if best_power is None else p["power_mW_per_pixel_area_weighted"] - best_power})
    return rows


def lut_secondary():
    with (ROOT / "oled_model/data/lee_song_2020_table2.csv").open(newline="") as handle:
        lut = {(int(r["R"]), int(r["G"]), int(r["B"])) for r in csv.DictReader(handle)}
    out = {}
    with (SOURCE / "candidates.csv").open(newline="") as handle:
        rows = list(csv.DictReader(handle))
    for key in sorted({(r["theme"], r["candidate_count"]) for r in rows}):
        sub = [r for r in rows if (r["theme"], r["candidate_count"]) == key]
        per_role = {}
        for r in sub:
            e = per_role.setdefault(r["role"], {"candidates": 0, "in_lut": 0, "original_in_lut": False})
            e["candidates"] += 1
            e["in_lut"] += hex_rgb(r["srgb_hex"]) in lut
            if r["is_original"] == "1":
                e["original_in_lut"] = hex_rgb(r["srgb_hex"]) in lut
        empty = [role for role, e in per_role.items() if e["in_lut"] == 0]
        out[f"{key[0]}-{key[1]}"] = {"per_role": per_role, "roles_without_lut_candidates": empty,
                                     "status": "STRUCTURALLY_INFEASIBLE (empty restricted domains); not solved, not relaxed"
                                     if empty else "solvable"}
    return out


def run():
    OUT.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()
    results, selected = [], {}
    for case in p2a.load_cases():
        r = run_instance(case)
        alpha, _, held = theme_power_inputs(case.metadata["theme"])
        inst = solver.parse_instance(json.loads((INSTANCE_OUT / f"{r['id']}.json").read_text()))
        r["phase2a_comparison"] = compare_phase2a(case, inst, alpha, held, r["front"])
        reps = representatives(r)
        r["representatives"] = {k: vec(v) for k, v in reps.items()}
        r["resolution_mW_per_pixel"] = resolution(r)
        selected[r["id"]] = {k: {"candidate_ids": v["candidate_ids"], "assignment_hex": v["assignment_hex"],
                                 "encoded": list(vec(v)), "separation_normalized": v["separation_normalized"],
                                 "fidelity_weighted_delta_e2000": v["fidelity_weighted_delta_e2000"],
                                 "power_mW_per_pixel_area_weighted": v["power_mW_per_pixel_area_weighted"],
                                 "full_render_power": "pending render by Phase 2B"} for k, v in reps.items()}
        results.append(r)
        print(f"{r['id']}: {len(r['front'])} nondominated points, "
              f"{sum(c['certified'] for c in r['cells'])}/{len(r['cells'])} cells certified, {r['runtime_s']:.1f}s", flush=True)
    meta = {
        "label": "MODELED historical HTC Nexus One content-dependent display power (PowerTutor, commit 6ba2d63f); not measured",
        "Q": Q, "brightness": S, "p_ref_mW_per_pixel": P_REF,
        "rounding_bound_mW_per_pixel": (len(ROLES) + 1) * P_REF / (2 * Q),
        "grid": f"{GRID}x{GRID} epsilon budgets on F2 and F3 between payoff-table extremes",
        "grid_method": GRID_METHOD, "payoff_cross_check_method": CROSS_CHECK_METHOD,
        "time_limit_seconds_per_call": TIME_LIMIT, "complete_front_claimed": False,
        "certification": "A point is certified Pareto-optimal for the ENCODED model when both epsilon stages "
                         "(or all lexicographic steps) are OPTIMAL. Certification does not extend to full renders.",
        "resolution_note": RESOLUTION_NOTE,
        "balanced_rule": "certified front point minimizing the Euclidean distance to the ideal point in unrounded "
                         "(normalized separation, weighted Delta E, modeled mW/pixel), each scaled by its range over "
                         "certified front points; ties broken by encoded vector",
        "environment": {"python": platform.python_version(), "scipy": version("scipy"), "numpy": version("numpy"),
                        "machine": platform.machine()},
        "inputs_sha256": {p: sha256(ROOT / p) for p in (
            "data/derived/phase1c/instances.json", "data/derived/phase1c/candidates.csv",
            "data/derived/phase1c/pairwise_distances.csv", "data/derived/phase1a/pixel_areas.csv",
            "data/derived/phase1a/color_roles.csv", "results/generated/phase2a/analysis.json",
            "solver_prototype/milp_prototype.py", "oled_model/powertutor_model.py", "experiments/run_phase2a.py")},
        "total_runtime_s": None,
    }
    meta["total_runtime_s"] = time.perf_counter() - started
    doc = {"meta": meta, "instances": results, "secondary_lut": lut_secondary()}
    (OUT / "math5_results.json").write_text(json.dumps(doc, indent=1) + "\n")
    (OUT / "math5_selected_palettes.json").write_text(json.dumps({"meta": {k: meta[k] for k in (
        "label", "Q", "brightness", "resolution_note", "balanced_rule")}, "palettes": selected}, indent=1) + "\n")
    return doc


if __name__ == "__main__":
    doc = run()
    print(f"total {doc['meta']['total_runtime_s']:.1f}s")
