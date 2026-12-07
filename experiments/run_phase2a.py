"""Analyze the accepted Phase 1C instances with the existing epsilon solver."""

import argparse
from collections import defaultdict
import csv
from dataclasses import dataclass
from importlib.metadata import version
import json
from pathlib import Path
import platform

import numpy as np

from colorvisionopt.color_metrics import delta_e_2000, hex_to_srgb
from experiments.build_phase1b import ROOT, ROLES, hash_file, write_json
from experiments.run_phase1c import FIDELITY_SCALE, PRIMARY, corrected_labs, palette_metrics
from solver_prototype import milp_prototype as solver


SOURCE = ROOT / "data/derived/phase1c"
OUTPUT = ROOT / "results/generated/phase2a"
METHODS = ("threshold", "marginal")
BUDGET_COUNT = 12


@dataclass(frozen=True)
class Case:
    metadata: dict
    graph: dict
    model: object
    domains: dict
    levels: tuple


def load_cases():
    manifest = json.loads((SOURCE / "instances.json").read_text())
    if tuple(manifest["primary_scenarios"]) != PRIMARY or manifest["fidelity_scale"] != FIDELITY_SCALE:
        raise ValueError("Unexpected Phase 1C scenario order or fidelity scale")
    domains, entries, scenario_counts = defaultdict(dict), defaultdict(dict), defaultdict(int)
    with (SOURCE / "candidates.csv").open(newline="") as stream:
        for row in csv.DictReader(stream):
            key = (row["theme"], int(row["candidate_count"]))
            domains[key].setdefault(row["role"], {})[row["candidate_id"]] = row["srgb_hex"]
    with (SOURCE / "pairwise_distances.csv").open(newline="") as stream:
        for row in csv.DictReader(stream):
            if row["scenario"] not in PRIMARY:
                raise ValueError("Unexpected non-primary scenario in rank data")
            key = (row["theme"], int(row["candidate_count"]))
            pair = (row["edge_id"], row["left_candidate"], row["right_candidate"])
            scenario_counts[key, pair] += 1
            entries[key][pair] = min(entries[key].get(pair, float("inf")), float(row["delta_e2000"]))
    for metadata in manifest["instances"]:
        key = (metadata["theme"], metadata["candidate_count"])
        graph = json.loads((SOURCE / metadata["graph"]).read_text())
        model = solver.load_instance(str(SOURCE / metadata["solver_input"]))
        if model.power_constant or model.pair_power or any(cost for role in model.power for cost in role):
            raise ValueError("Phase 2A requires disabled power")
        if model.roles != ROLES:
            raise ValueError("Unexpected role ordering")
        scales = {edge["id"]: edge["normalization_delta_e"] for edge in graph["separation_edges"]}
        normalized = {pair: value / scales[pair[0]] for pair, value in entries[key].items()}
        levels = tuple(sorted(set(normalized.values())))
        # Verify the stored integer ranks against all published primary distance coefficients.
        for graph_edge, encoded in zip(graph["separation_edges"], model.edges, strict=True):
            if (model.roles[encoded.i], model.roles[encoded.j]) != (graph_edge["left"], graph_edge["right"]):
                raise ValueError("Rank edge ordering differs from the graph")
            for i, left in enumerate(model.candidates[encoded.i]):
                for j, right in enumerate(model.candidates[encoded.j]):
                    pair = (graph_edge["id"], left, right)
                    if scenario_counts[key, pair] != len(PRIMARY) or levels[encoded.table[i][j]] != normalized[pair]:
                        raise ValueError(f"Inconsistent separation encoding for {key} {pair}")
        yield Case(metadata, graph, model, domains[key], levels)


def fidelity_budgets(low, high, count=BUDGET_COUNT):
    if high < low or count < 2:
        raise ValueError("Invalid budget endpoints or count")
    return sorted({low + (i * (high - low) + (count - 1) // 2) // (count - 1) for i in range(count)})


def validate(case, assignment, budget=None, objectives=None, *, baseline=False):
    model = case.model
    if len(assignment) != len(ROLES):
        raise ValueError("Expected one candidate per role")
    indices = tuple(model.candidates[i].index(candidate) for i, candidate in enumerate(assignment))
    original = [case.domains[role]["c00"] for role in ROLES]
    selected = [case.domains[role][candidate] for role, candidate in zip(ROLES, assignment, strict=True)]
    palette = dict(zip(ROLES, zip(original, selected, strict=True), strict=True))
    rgb = np.array([[hex_to_srgb(color) for color in palette[role]] for role in ROLES])
    lab, _ = corrected_labs(rgb)
    metrics = palette_metrics(case.graph, palette, rgb, lab, ["c01"] * len(ROLES))
    metrics["candidate_ids"] = dict(zip(ROLES, assignment, strict=True))
    rank = min(edge.table[indices[edge.i]][indices[edge.j]] for edge in model.edges)
    cost = sum(model.fidelity[i][idx] for i, idx in enumerate(indices))
    errors = delta_e_2000(lab["normal"][:, 1], lab["normal"][:, 0])
    for error, node in zip(errors, case.graph["nodes"], strict=True):
        row = ROLES.index(node["role"])
        expected = round(float(error * node["fidelity_weight"]) * FIDELITY_SCALE)
        if expected != model.fidelity[row][indices[row]]:
            raise ValueError("Independently recomputed fidelity does not match the encoded cost")
    deviation = metrics["normal_vision_weighted_fidelity_delta_e2000"]
    precision = len(ROLES) / (2 * FIDELITY_SCALE)
    if abs(deviation - cost / FIDELITY_SCALE) > precision + 1e-12:
        raise ValueError("Fidelity exceeds its encoding error bound")
    if not np.isclose(metrics["worst_separation"]["normalized_delta_e"], case.levels[rank], rtol=0, atol=1e-12):
        raise ValueError("Full-precision separation does not match the encoded rank")
    if objectives is not None and tuple(objectives[:2]) != (rank, cost):
        raise ValueError("Solver objectives disagree with independent evaluation")
    if budget is not None and cost > budget:
        raise ValueError("Solver assignment exceeds the encoded fidelity budget")
    violations = sum(all(indices[i] == a for i, a in row) for row in model.conflicts)
    raw_infeasible = bool(metrics["failed_contrast_contexts"] or metrics["status_pairs_below_floor"])
    if bool(violations) != raw_infeasible or (raw_infeasible and not baseline):
        raise ValueError("Hard constraints disagree or a solver assignment violates them")
    return {
        **metrics, "encoded_rank": rank, "encoded_fidelity": cost,
        "encoded_conflicts_violated": violations,
        "unrounded_budget_excess": None if budget is None else max(0.0, deviation - budget / FIDELITY_SCALE),
    }


def stage_record(stage, case, budget, checked):
    if stage is None:
        return None
    palette = None
    if stage.assignment is not None:
        palette = checked(stage.assignment, budget, stage.objectives)
    return {
        "status": stage.status, "incumbent": stage.incumbent, "bound": stage.bound,
        "gap_abs": stage.gap_abs, "gap_rel": stage.gap_rel,
        "incumbent_normalized": case.levels[stage.incumbent] if stage.sense == "max" and stage.incumbent is not None else None,
        "bound_normalized": case.levels[stage.bound] if stage.sense == "max" and stage.bound is not None else None,
        "calls": len(stage.solves), "raw_statuses": [call.raw_status for call in stage.solves],
        "runtime_s": stage.runtime, "notes": list(stage.notes), "palette": palette,
    }


def nondominated(rows, coordinates):
    """Keep one representative per objective pair and drop weakly dominated pairs."""
    unique = {}
    for row in sorted(rows, key=lambda item: (not item["encoded_certified"], item["budget_encoded"], tuple(item["palette"]["candidate_ids"].values()))):
        unique.setdefault(coordinates(row), row)
    result = []
    best_separation = -float("inf")
    for (cost, separation), row in sorted(unique.items(), key=lambda item: (item[0][0], -item[0][1])):
        if separation > best_separation:
            result.append(row)
            best_separation = separation
    return result


def full_coords(row):
    point = row["palette"]
    return point["normal_vision_weighted_fidelity_delta_e2000"], point["worst_separation"]["normalized_delta_e"]


def encoded_coords(row):
    return row["palette"]["encoded_fidelity"], row["palette"]["encoded_rank"]


def best_at_budget(comparison):
    incumbents = [row for row in comparison if row["palette"] is not None]
    if not incumbents:
        return None

    def ordering(row):
        cost, rank = encoded_coords(row)
        return -rank, cost, not row["encoded_certified"], full_coords(row)[0], row["method"]

    best = min(incumbents, key=ordering)
    if any(row["encoded_certified"] and encoded_coords(row) != encoded_coords(best) for row in incumbents):
        raise ValueError("A verified incumbent contradicts a certification at the same budget")
    return best


def representatives(front):
    if not front:
        raise ValueError("Sampling returned no feasible palettes")
    low, high = front[0], front[-1]
    x0, y0 = full_coords(low)
    x1, y1 = full_coords(high)

    def ideal_distance(row):
        x, y = full_coords(row)
        return ((x - x0) / (x1 - x0 or 1)) ** 2 + ((y1 - y) / (y1 - y0 or 1)) ** 2

    return {"minimum_deviation": low, "balanced": min(front, key=ideal_distance), "maximum_separation": high}


def run_case(case, time_limit, budget_count):
    def endpoint(name):
        candidate_ids = case.metadata["optimized"][name]["candidate_ids"]
        return validate(case, tuple(candidate_ids[role] for role in ROLES))["encoded_fidelity"]

    budgets = fidelity_budgets(endpoint("minimum_fidelity"), endpoint("maximum_separation"), budget_count)
    baseline = validate(case, ("c00",) * len(ROLES), baseline=True)
    rows, winners = [], []
    for index, budget in enumerate(budgets):
        cache = {}

        def checked(assignment, limit, objectives):
            if assignment not in cache:
                cache[assignment] = validate(case, assignment, limit, objectives)
            elif tuple(objectives[:2]) != (cache[assignment]["encoded_rank"], cache[assignment]["encoded_fidelity"]):
                raise ValueError("Inconsistent solver objectives for one palette")
            return cache[assignment]

        order = METHODS if index % 2 == 0 else METHODS[::-1]
        for position, method in enumerate(order, start=1):
            result = solver.epsilon_constraint(case.model, eps2=budget, w2=1, w3=1, method=method, time_limit=time_limit)
            stage1 = stage_record(result.stage1, case, budget, checked)
            stage2 = stage_record(result.stage2, case, budget, checked)
            point = None if result.assignment is None else checked(result.assignment, budget, result.objectives)
            rows.append({
                "instance": case.metadata["id"], "theme": case.metadata["theme"], "candidate_count": case.metadata["candidate_count"],
                "budget_index": index, "budget_encoded": budget, "budget_weighted_delta_e2000": budget / FIDELITY_SCALE,
                "method": method, "run_order": position, "time_limit_s": time_limit, "status": result.status,
                "encoded_certified": result.certified, "unrounded_optimality_certified": False,
                "runtime_s": result.runtime, "stage1": stage1, "stage2": stage2, "palette": point, "notes": list(result.notes),
            })
        winner = best_at_budget(rows[-2:])
        if winner is not None:
            winners.append(winner)
    return baseline, rows, winners, nondominated(winners, encoded_coords), nondominated(winners, full_coords)


def flat_row(row):
    p, s1, s2 = row["palette"], row["stage1"], row["stage2"] or {}
    return {
        **{key: value for key, value in row.items() if key not in ("palette", "stage1", "stage2", "notes")},
        "stage1_status": s1["status"], "stage1_incumbent_rank": s1["incumbent"], "stage1_bound_rank": s1["bound"],
        "stage1_incumbent_normalized": s1["incumbent_normalized"], "stage1_bound_normalized": s1["bound_normalized"],
        "stage1_calls": s1["calls"], "stage1_runtime_s": s1["runtime_s"],
        "stage2_status": s2.get("status"), "stage2_incumbent": s2.get("incumbent"), "stage2_bound": s2.get("bound"),
        "encoded_rank": None if p is None else p["encoded_rank"], "encoded_fidelity": None if p is None else p["encoded_fidelity"],
        "separation_delta_e2000": None if p is None else p["worst_separation"]["delta_e2000"],
        "separation_normalized": None if p is None else p["worst_separation"]["normalized_delta_e"],
        "weighted_fidelity_delta_e2000": None if p is None else p["normal_vision_weighted_fidelity_delta_e2000"],
        "unrounded_budget_excess": None if p is None else p["unrounded_budget_excess"],
        "contrast_failures": None if p is None else p["failed_contrast_contexts"],
        "critical_failures": None if p is None else len(p["status_pairs_below_floor"]),
    }


def write_csv(path, rows):
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def build(output, time_limit=3.0, budget_count=BUDGET_COUNT, instance_ids=None):
    if time_limit <= 0 or budget_count < 2:
        raise ValueError("Use a positive time limit and at least two budgets")
    protected = [SOURCE.parent / name for name in ("phase1a", "phase1b", "phase1c")]
    protected.extend(ROOT / name for name in ("solver_prototype", "verification", "oled_model"))
    if any(output.resolve().is_relative_to(path) or path.is_relative_to(output.resolve()) for path in protected):
        raise ValueError("Use a separate Phase 2A output directory")
    # Complete the initial SciPy import outside the timed comparison.
    from scipy.optimize import milp  # noqa: F401

    results, winners, encoded, full, originals, selections = [], [], [], [], {}, {}
    cases = [case for case in load_cases() if instance_ids is None or case.metadata["id"] in instance_ids]
    if not cases:
        raise ValueError("No accepted instances match the requested IDs")
    for case in cases:
        baseline, rows, budget_winners, encoded_front, full_front = run_case(case, time_limit, budget_count)
        results.extend(rows)
        winners.extend(budget_winners)
        encoded.extend(encoded_front)
        full.extend(full_front)
        originals[case.metadata["id"]] = baseline
        if case.metadata["candidate_count"] == 16:
            selections[case.metadata["theme"]] = {
                "original": baseline,
                **{label: row["palette"] for label, row in representatives(full_front).items()},
            }
        print(f'{case.metadata["id"]}: {len(full_front)} retained at {len(rows) // 2} budgets', flush=True)

    output.mkdir(parents=True, exist_ok=True)
    write_csv(output / "solver_runs.csv", [flat_row(row) for row in results])
    write_csv(output / "sampled_front.csv", [flat_row(row) for row in full])
    write_csv(output / "encoded_front.csv", [flat_row(row) for row in encoded])
    write_json(output / "analysis.json", {
        "power": "disabled", "complete_front_claimed": False, "time_limit_seconds_per_method_and_budget": time_limit,
        "budget_count_requested": budget_count, "alternating_run_order": True,
        "fidelity_units_per_delta_e": FIDELITY_SCALE, "max_assignment_cost_rounding_delta_e": len(ROLES) / (2 * FIDELITY_SCALE),
        "separation_encoding": "exact ordering of distinct published normalized separation values",
        "front_sampling_method": "best verified lexicographic outcome across both formulations at each budget, with separate unrounded and encoded filters",
        "balanced_selection": "minimum squared distance to ideal after normalizing both objectives to the sampled endpoint ranges",
        "originals": originals, "selected_16_candidate_palettes": selections,
        "runs": results, "budget_winners": [flat_row(row) for row in winners], "sampled_front": full, "encoded_front": encoded,
    })
    input_files = [
        SOURCE / name for name in ("instances.json", "candidates.csv", "pairwise_distances.csv", "provenance.json")
    ] + [SOURCE / case.metadata["solver_input"] for case in cases] + [
        SOURCE / case.metadata["graph"] for case in cases
    ] + [ROOT / name for name in (
        "experiments/run_phase2a.py", "experiments/run_phase1c.py", "src/colorvisionopt/color_metrics.py",
        "src/colorvisionopt/brettel.py", "src/colorvisionopt/brettel_adapter.c", "vendor/libDaltonLens/libDaltonLens.c",
        "solver_prototype/milp_prototype.py", "verification/enumeration_oracle.py", "requirements-phase1a.lock",
    )]
    write_json(output / "provenance.json", {
        "files_sha256": {str(path.relative_to(ROOT)): hash_file(path) for path in input_files},
        "environment": {"python": platform.python_version(), "platform": platform.platform(), "scipy": version("scipy")},
    })


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument("--time-limit", type=float, default=3.0)
    parser.add_argument("--budget-count", type=int, default=BUDGET_COUNT)
    args = parser.parse_args()
    build(args.output, args.time_limit, args.budget_count)
