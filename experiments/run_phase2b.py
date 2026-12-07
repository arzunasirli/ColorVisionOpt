"""Run one-factor sensitivity checks on the six accepted bi-objective instances."""

from copy import deepcopy
from dataclasses import replace
from importlib.metadata import version
import math

import numpy as np

from colorvisionopt.color_metrics import delta_e_2000, hex_to_srgb
from experiments.build_phase1b import ROOT, ROLES, candidate_tables, hash_file, write_json
from experiments.diagnose_phase2b import epsilon_without_presolve
from experiments.run_phase1c import (
    FIDELITY_SCALE, PRIMARY, SENSITIVITY, corrected_labs, json_conflicts, palette_metrics, solver_contract,
)
from experiments.run_phase2a import (
    SOURCE, best_at_budget, load_cases, solver, stage_record, write_csv,
)


OUTPUT = ROOT / "results/generated/phase2b"
VARIANTS = {
    "baseline": (5, "equal", "brettel"),
    "floor_3": (3, "equal", "brettel"),
    "floor_10": (10, "equal", "brettel"),
    "pixel_weights": (5, "solid_pixel_area", "brettel"),
    "machado_proxy": (5, "equal", "machado_tritanomaly_proxy"),
}


def graph_for(base, variant):
    floor, weight_rule, tritan = VARIANTS[variant]
    graph = deepcopy(base.graph)
    pixels = sum(node["solid_pixels"] for node in graph["nodes"])
    for node in graph["nodes"]:
        node["fidelity_weight"] = node["solid_pixels"] / pixels if weight_rule == "solid_pixel_area" else 1 / len(ROLES)
    for edge in graph["separation_edges"]:
        if edge["critical_floor_delta_e"] is not None:
            edge["critical_floor_delta_e"] = floor
    return graph, tritan


def tritan_labs(lab, source):
    return {**lab, "tritanopia": lab[SENSITIVITY]} if source == "machado_tritanomaly_proxy" else lab


def inputs_for(base):
    palette = {role: [base.domains[role][candidate] for candidate in ids]
               for role, ids in zip(base.model.roles, base.model.candidates, strict=True)}
    rgb = np.array([[hex_to_srgb(color) for color in palette[role]] for role in ROLES])
    lab, _ = corrected_labs(rgb)
    return palette, rgb, lab


def make_case(base, variant, inputs):
    graph, tritan = graph_for(base, variant)
    palette, rgb, lab = inputs
    count = base.metadata["candidate_count"]
    scenario_labs = tritan_labs(lab, tritan)
    active = {name: scenario_labs[name] for name in PRIMARY}
    candidates, fidelity, distances, contrasts = candidate_tables(
        base.metadata["theme"], count, palette, active, rgb, graph["separation_edges"], graph["contrast_contexts"],
    )
    weights = {node["role"]: node["fidelity_weight"] for node in graph["nodes"]}
    fidelity = [
        (theme, size, role, candidate, delta, weights[role], delta * weights[role])
        for theme, size, role, candidate, delta, _, _ in fidelity
    ]
    contract, levels, families = solver_contract(count, graph, (candidates, fidelity, distances, contrasts))
    model = solver.parse_instance({**contract, "conflicts": json_conflicts(set().union(*families.values()))})
    if graph["contrast_contexts"] != base.graph["contrast_contexts"]:
        raise ValueError("WCAG changed during sensitivity analysis")
    if variant == "baseline" and model != base.model:
        raise ValueError("Baseline coefficients differ from the accepted Phase 1C input")
    return replace(base, graph=graph, model=model, levels=tuple(levels)), tritan, families


def validate(case, tritan, assignment, cap, objectives, *, original=False):
    if len(assignment) != len(ROLES):
        raise ValueError("Assignment has the wrong number of roles")
    model = case.model
    indices = tuple(domain.index(candidate) for domain, candidate in zip(model.candidates, assignment, strict=True))
    palette = {role: [case.domains[role]["c00"], case.domains[role][candidate]]
               for role, candidate in zip(ROLES, assignment, strict=True)}
    rgb = np.array([[hex_to_srgb(color) for color in palette[role]] for role in ROLES])
    lab, _ = corrected_labs(rgb)
    chosen = ["c01"] * len(ROLES)
    brettel = palette_metrics(case.graph, palette, rgb, lab, chosen)
    machado = palette_metrics(case.graph, palette, rgb, tritan_labs(lab, "machado_tritanomaly_proxy"), chosen)
    active = machado if tritan == "machado_tritanomaly_proxy" else brettel
    rank = min(edge.table[indices[edge.i]][indices[edge.j]] for edge in model.edges)
    cost = sum(model.fidelity[i][a] for i, a in enumerate(indices))
    deltas = delta_e_2000(lab["normal"][:, 1], lab["normal"][:, 0])
    weights = [node["fidelity_weight"] for node in case.graph["nodes"]]
    expected_cost = sum(round(float(delta * weight) * FIDELITY_SCALE) for delta, weight in zip(deltas, weights, strict=True))
    if expected_cost != cost or not math.isclose(active["worst_separation"]["normalized_delta_e"], case.levels[rank], rel_tol=0, abs_tol=1e-12):
        raise ValueError("Full-precision evaluation differs from encoded coefficients")
    if abs(active["normal_vision_weighted_fidelity_delta_e2000"] - cost / FIDELITY_SCALE) > len(ROLES) / (2 * FIDELITY_SCALE) + 1e-12:
        raise ValueError("Fidelity exceeds the assignment rounding error bound")
    if objectives is not None and (rank, cost, 0) != tuple(objectives):
        raise ValueError("Solver objectives differ from independent evaluation")
    if cap is not None and cost > cap:
        raise ValueError("Encoded fidelity cap violated")
    infeasible = bool(active["failed_contrast_contexts"] or active["status_pairs_below_floor"])
    conflict = any(all(indices[i] == a for i, a in row) for row in model.conflicts)
    if infeasible != conflict or (infeasible and not original):
        raise ValueError("Independently verified hard-constraint failure")
    pixels = [node["solid_pixels"] for node in case.graph["nodes"]]
    return {
        "candidate_ids": dict(zip(ROLES, assignment, strict=True)), "assignment": active["assignment"],
        "encoded_rank": rank, "encoded_fidelity": cost,
        "normal_vision_weighted_fidelity_delta_e2000": active["normal_vision_weighted_fidelity_delta_e2000"],
        "worst_separation": active["worst_separation"],
        "equal_fidelity_delta_e2000": float(np.mean(deltas)),
        "area_fidelity_delta_e2000": float(np.average(deltas, weights=pixels)),
        "brettel_separation_delta_e2000": brettel["worst_separation"]["delta_e2000"],
        "machado_proxy_separation_delta_e2000": machado["worst_separation"]["delta_e2000"],
        "brettel_critical_violations": brettel["status_pairs_below_floor"],
        "machado_proxy_critical_violations": machado["status_pairs_below_floor"],
        "active_critical_violations": active["status_pairs_below_floor"],
        "failed_contrast_contexts": active["failed_contrast_contexts"], "contrast": active["contrast"],
    }


def epsilon(case, tritan, cap, time_limit):
    checked = lambda assignment, budget, objectives: validate(case, tritan, assignment, budget, objectives)
    attempts = []
    def record(method, solution):
        point = None if solution.assignment is None else checked(solution.assignment, cap, solution.objectives)
        attempts.append({
            "method": method, "budget_encoded": cap, "status": solution.status,
            "encoded_certified": solution.certified, "runtime_s": solution.runtime, "palette": point,
            "stage1": stage_record(solution.stage1, case, cap, checked),
            "stage2": stage_record(solution.stage2, case, cap, checked), "notes": solution.notes,
        })
    first = solver.epsilon_constraint(case.model, eps2=cap, method="threshold", time_limit=time_limit)
    record("threshold", first)
    if not first.certified and any("NUMERICAL_FAILURE" in note for note in first.stage1.notes):
        retry = epsilon_without_presolve(case.model, cap, time_limit)
        record("threshold_presolve_off", retry)
    if not any(attempt["encoded_certified"] for attempt in attempts):
        last = solver.epsilon_constraint(case.model, eps2=cap, method="marginal", time_limit=time_limit)
        record("marginal", last)
    best = best_at_budget(attempts)
    return {"encoded_cap": cap, "winner": best, "attempts": attempts}


def evaluate(case, tritan, time_limit):
    initial = solver.minimize_cost(case.model, 1, 0, time_limit=time_limit)
    checked = lambda assignment, budget, objectives: validate(case, tritan, assignment, budget, objectives)
    feasible = initial.assignment is not None
    points = {}
    if feasible:
        minimum = epsilon(case, tritan, initial.incumbent, time_limit)
        maximum = epsilon(case, tritan, None, time_limit)
        points = {"minimum_deviation": minimum, "maximum_separation": maximum}
        if maximum["winner"] is not None:
            high = maximum["winner"]["palette"]["encoded_fidelity"]
            halfway = (initial.incumbent + high) // 2
            points["relative_midpoint"] = epsilon(case, tritan, halfway, time_limit)
    return {
        "feasibility": "FEASIBLE" if feasible else initial.status,
        "feasibility_solve": stage_record(initial, case, None, checked),
        "original": validate(case, tritan, ("c00",) * len(ROLES), None, None, original=True),
        "points": points,
    }


def summarize(records):
    rows = []
    for record in records:
        for label, point in record["points"].items() or [("none", {"winner": None, "attempts": [], "encoded_cap": None})]:
            winner = point["winner"] or {}
            palette = winner.get("palette") or {}
            rows.append({
                "instance": record["instance"], "theme": record["theme"], "candidate_count": record["candidate_count"],
                "variant": record["variant"], "critical_floor_delta_e2000": record["critical_floor_delta_e2000"],
                "weight_scheme": record["weight_scheme"], "tritan_model": record["tritan_model"],
                "feasibility": record["feasibility"], "point": label, "encoded_cap": point["encoded_cap"],
                "solver_method": winner.get("method"), "solver_status": winner.get("status"),
                "encoded_certified": winner.get("encoded_certified", False), "unrounded_optimality_certified": False,
                "runtime_s": sum(a["runtime_s"] for a in point["attempts"]),
                "separation_delta_e2000": palette.get("worst_separation", {}).get("delta_e2000"),
                "active_fidelity_delta_e2000": palette.get("normal_vision_weighted_fidelity_delta_e2000"),
                "equal_fidelity_delta_e2000": palette.get("equal_fidelity_delta_e2000"),
                "area_fidelity_delta_e2000": palette.get("area_fidelity_delta_e2000"),
                "brettel_separation_delta_e2000": palette.get("brettel_separation_delta_e2000"),
                "machado_proxy_separation_delta_e2000": palette.get("machado_proxy_separation_delta_e2000"),
                "contrast_failures": palette.get("failed_contrast_contexts"),
                "active_critical_failures": len(palette["active_critical_violations"]) if palette else None,
                "brettel_critical_failures": len(palette["brettel_critical_violations"]) if palette else None,
            })
    return rows


def build(output=OUTPUT, time_limit=3.0, case_ids=None, variants=tuple(VARIANTS)):
    if time_limit <= 0:
        raise ValueError("Use a positive per-attempt time limit")
    records = []
    for base in load_cases():
        if case_ids is not None and base.metadata["id"] not in case_ids:
            continue
        inputs = inputs_for(base)
        for variant in variants:
            floor, weight_rule, _ = VARIANTS[variant]
            case, tritan, conflicts = make_case(base, variant, inputs)
            evidence = evaluate(case, tritan, time_limit)
            records.append({
                "instance": base.metadata["id"], "theme": base.metadata["theme"],
                "candidate_count": base.metadata["candidate_count"], "variant": variant,
                "critical_floor_delta_e2000": floor, "weight_scheme": weight_rule, "tritan_model": tritan,
                "fidelity_weights": {node["role"]: node["fidelity_weight"] for node in case.graph["nodes"]},
                "conflict_counts": {name: len(rows) for name, rows in conflicts.items()}, **evidence,
            })
            print(base.metadata["id"], variant, evidence["feasibility"], flush=True)
    output.mkdir(parents=True, exist_ok=True)
    write_csv(output / "sensitivity.csv", summarize(records))
    paths = [
        ROOT / "experiments/run_phase2b.py", ROOT / "experiments/diagnose_phase2b.py",
        ROOT / "experiments/run_phase1c.py", ROOT / "experiments/run_phase2a.py",
        ROOT / "solver_prototype/milp_prototype.py", ROOT / "requirements-phase1a.lock",
        *[SOURCE / name for name in ("instances.json", "candidates.csv", "pairwise_distances.csv", "provenance.json")],
        *sorted((SOURCE / "graphs").glob("*.json")), *sorted((SOURCE / "solver_inputs").glob("*.json")),
    ]
    write_json(output / "sensitivity.json", {
        "power": "disabled", "scipy_version": version("scipy"), "time_limit_s_per_attempt": time_limit,
        "fidelity_scale": FIDELITY_SCALE, "assignment_cost_rounding_bound_delta_e": len(ROLES) / (2 * FIDELITY_SCALE),
        "sampling": "encoded minimum-fidelity cap, unconstrained maximum separation, midpoint of the two endpoint costs",
        "retry_policy": "threshold; on stage-1 numerical failure, threshold with presolve disabled; marginal if still uncertified",
        "cross_scoring": "all palettes evaluated under both tritan models and both fidelity weight rules",
        "files_sha256": {str(path.relative_to(ROOT)): hash_file(path) for path in paths},
        "cases": records,
    })


if __name__ == "__main__":
    build()
