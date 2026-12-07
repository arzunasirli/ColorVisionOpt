"""Replay the recorded threshold-search failures through the existing SciPy backend."""

from hashlib import sha256
from importlib.metadata import version
import json
import math
import re
from unittest.mock import patch

from scipy import optimize

from experiments.build_phase1b import ROOT, write_json
from experiments.run_phase2a import OUTPUT as PHASE2A, load_cases, solver, validate


OUTPUT = ROOT / "results/generated/phase2b"


def finite(value):
    if value is None:
        return None
    return float(value) if math.isfinite(value) else str(value)


def audit_vector(model, case, vector):
    if vector is None:
        return None
    columns = {col: [case.model.roles[i], case.model.candidates[i][j]] for (i, j), col in model.x_index.items()}
    entries = []
    if len(vector) != model.n or any(not math.isfinite(v) for v in vector):
        return {"vector": [finite(v) for v in vector], "auditable": False}
    feasibility_tol = solver.HIGHS_VERBATIM_OPTIONS["primal_feasibility_tolerance"]
    for row_id, (terms, lower, upper) in enumerate(model.rows):
        value = math.fsum(coef * vector[col] for col, coef in terms.items())
        excess = max(lower - value, value - upper, 0.0)
        if excess == 0:
            continue
        if row_id < len(case.model.roles):
            family = "one_color_per_role"
        elif row_id < len(case.model.roles) + len(case.model.conflicts):
            family = "hard_incompatibility"
        elif row_id == len(case.model.roles) + len(case.model.conflicts):
            family = "encoded_fidelity_budget"
        else:
            family = "separation_threshold_conflict"
        entries.append({
            "row": row_id, "family": family, "activity": value, "lower": finite(lower), "upper": finite(upper),
            "violation": excess, "beyond_primal_tolerance": excess > feasibility_tol,
            "coefficients": [[col, coef] for col, coef in terms.items()],
        })
    return {
        "vector": [float(v) for v in vector], "auditable": True,
        "role_sums": {role: math.fsum(vector[col] for col, label in columns.items() if label[0] == role)
                      for role in case.model.roles},
        "violated_rows": entries,
        "max_row_violation": max((row["violation"] for row in entries), default=0.0),
        "bound_violations": [
            {"column": i, "violation": max(lo - value, value - hi)}
            for i, (value, lo, hi) in enumerate(zip(vector, model.lb, model.ub, strict=True)) if not lo <= value <= hi
        ],
        "max_distance_to_integer": max(abs(vector[i] - round(vector[i])) for i in columns),
    }


def replay(model, case, limit, presolve):
    captured = {}
    original = optimize.milp

    def capture(*args, **kwargs):
        kwargs["options"] = {**kwargs["options"], "presolve": presolve}
        raw = original(*args, **kwargs)
        captured.update({
            "scipy_status": int(raw.status), "scipy_success": bool(raw.success), "scipy_message": str(raw.message),
            "objective": finite(raw.fun), "mip_dual_bound": finite(getattr(raw, "mip_dual_bound", None)),
            "mip_gap": finite(getattr(raw, "mip_gap", None)), "mip_node_count": finite(getattr(raw, "mip_node_count", None)),
            "options": kwargs["options"], "vector_audit": audit_vector(model, case, raw.x),
        })
        return raw

    with patch.object(optimize, "milp", capture):
        result = solver._run(model, case.model, solver.scipy_backend, limit)
    return {
        **captured, "backend_status_code": result.raw_status, "prototype_status": result.status,
        "prototype_notes": list(result.notes), "runtime_s": result.runtime,
    }


def epsilon_without_presolve(model, budget, limit):
    original = optimize.milp

    def milp(*args, **kwargs):
        kwargs["options"] = {**kwargs["options"], "presolve": False}
        return original(*args, **kwargs)

    with patch.object(optimize, "milp", milp):
        return solver.epsilon_constraint(model, eps2=budget, method="threshold", time_limit=limit)


def build(output=OUTPUT):
    accepted = PHASE2A / "analysis.json"
    runs = json.loads(accepted.read_text())["runs"]
    cases = {case.metadata["id"]: case for case in load_cases()}
    marginal = {(row["instance"], row["budget_index"]): row for row in runs if row["method"] == "marginal"}
    diagnostics = []
    for row in runs:
        if row["method"] != "threshold":
            continue
        match = re.search(r"search stopped at level (\d+) after a NUMERICAL_FAILURE", " ".join(row["stage1"]["notes"]))
        if not match:
            continue
        rank, budget = int(match.group(1)), row["budget_encoded"]
        case = cases[row["instance"]]
        other = marginal[row["instance"], row["budget_index"]]
        model = solver.build_threshold_model(case.model, rank, eps2=budget)
        recovered = epsilon_without_presolve(case.model, budget, row["time_limit_s"])
        verified = None if recovered.assignment is None else validate(case, recovered.assignment, budget, recovered.objectives)
        diagnostics.append({
            "instance": row["instance"], "budget_index": row["budget_index"], "budget_encoded": budget,
            "threshold_rank": rank, "threshold_normalized": case.levels[rank],
            "accepted_threshold_search": {key: row["stage1"][key] for key in ("status", "notes", "raw_statuses", "incumbent", "bound")},
            "accepted_marginal": {"certified": other["encoded_certified"], "separation_rank_upper_bound": other["stage1"]["bound"],
                                  "proves_target_infeasible": other["stage1"]["bound"] < rank and other["stage1"]["status"] == solver.OPTIMAL},
            "column_roles_and_candidates": [[case.model.roles[i], case.model.candidates[i][j]]
                                            for (i, j), col in sorted(model.x_index.items(), key=lambda item: item[1])],
            "variables": model.n, "constraints": len(model.rows),
            "presolve_on": replay(model, case, row["time_limit_s"], True),
            "presolve_off": replay(model, case, row["time_limit_s"], False),
            "full_budget_presolve_off": {
                "status": recovered.status, "encoded_certified": recovered.certified,
                "runtime_s": recovered.runtime, "rank": recovered.stage1.incumbent, "rank_bound": recovered.stage1.bound,
                "verified_palette": None if verified is None else verified["assignment"],
                "matches_accepted_marginal_objectives": recovered.objectives is not None and tuple(recovered.objectives[:2]) == (
                    other["palette"]["encoded_rank"], other["palette"]["encoded_fidelity"],
                ),
            },
        })
    if len(diagnostics) != 6:
        raise ValueError(f"Expected six recorded threshold failures, found {len(diagnostics)}")
    output.mkdir(parents=True, exist_ok=True)
    write_json(output / "threshold_diagnostics.json", {
        "scipy_version": version("scipy"), "phase2a_analysis_sha256": sha256(accepted.read_bytes()).hexdigest(),
        "integrality_decoder_tolerance": solver.INT_TOL, "bound_rounding_guard": solver.BOUND_GUARD,
        "replay_note": "Each replay reconstructs the recorded failing rank and budget. Presolve is the single option varied.",
        "cases": diagnostics,
    })
    for row in diagnostics:
        print(row["instance"], row["budget_index"], row["presolve_on"]["prototype_status"],
              row["presolve_off"]["prototype_status"])


if __name__ == "__main__":
    build()
