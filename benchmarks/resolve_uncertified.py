"""Math 6, objective 1: re-solve the uncertified Math 5 cells with exact, valid variants.

    PYTHONPATH=src .venv/bin/python -B -m benchmarks.resolve_uncertified

Each strategy solves the SAME epsilon subproblem (same objectives, weights,
budgets, constraints and domains). Every returned assignment is validated
independently (triobjective.run_math5.verify). A cell counts as resolved only
when a strategy certifies both stages; certified strategies must agree on
(z*, G*). Nothing is forced.
"""

from __future__ import annotations

import json
import time

from benchmarks import backends, common
from solver_prototype import milp_prototype as solver
from triobjective import run_math5 as m5

TIME_LIMIT = 60.0
STRATEGIES = [
    ("threshold", True, False),   # Math 5 configuration (reproduction)
    ("threshold", False, False),
    ("threshold", True, True),
    ("threshold", False, True),
    ("marginal", True, False),
    ("marginal", False, False),
    ("marginal", True, True),
    ("marginal", False, True),
]


def scalar(r):
    if r is None:
        return None
    return {"status": r.status, "incumbent": r.incumbent, "bound": r.bound, "gap_abs": r.gap_abs,
            "calls": len(r.solves), "raw_statuses": [s.raw_status for s in r.solves],
            "notes": list(r.notes) + [n for s in r.solves for n in s.notes], "runtime_s": r.runtime}


def uncertified_cells():
    for rec in common.math5()["instances"]:
        for cell in rec["cells"]:
            if cell["status"] not in (solver.OPTIMAL, solver.INFEASIBLE):
                yield rec, cell


def run():
    out = []
    for rec, cell in uncertified_cells():
        case, inst, alpha, held = common.instance(rec["id"])
        w2, w3 = rec["weights"]
        attempts = []
        for method, presolve, reduce_coefficients in STRATEGIES:
            backend = backends.make_backend(presolve, reduce_coefficients)
            t0 = time.perf_counter()
            res = solver.epsilon_constraint(inst, cell["eps2"], cell["eps3"], w2, w3, method=method,
                                            time_limit=TIME_LIMIT, backend=backend)
            point = None
            if res.assignment is not None:
                point = m5.verify(case, inst, alpha, held, res.assignment, res.objectives, cell["eps2"], cell["eps3"])
            attempts.append({"method": method, "presolve": presolve, "reduce_coefficients": reduce_coefficients,
                             "status": res.status, "certified": res.certified,
                             "objectives": None if res.objectives is None else list(res.objectives),
                             "stage1": scalar(res.stage1), "stage2": scalar(res.stage2),
                             "runtime_s": time.perf_counter() - t0, "notes": list(res.notes),
                             "verified_point": point})
        certified = [a for a in attempts if a["certified"]]
        values = {(a["stage1"]["incumbent"], a["stage2"]["incumbent"]) for a in certified}
        if len(values) > 1:
            raise ValueError(f"certified strategies disagree on {rec['id']} cell {cell['eps2_index'], cell['eps3_index']}")
        out.append({"instance": rec["id"], "eps2_index": cell["eps2_index"], "eps3_index": cell["eps3_index"],
                    "eps2": cell["eps2"], "eps3": cell["eps3"], "weights": [w2, w3],
                    "math5_status": cell["status"], "resolved": bool(certified),
                    "certified_value": None if not certified else list(values.pop()),
                    "certifying_strategies": [f"{a['method']}/presolve={a['presolve']}/reduce={a['reduce_coefficients']}"
                                              for a in certified],
                    "attempts": attempts})
        print(f"{rec['id']} cell ({cell['eps2_index']},{cell['eps3_index']}): "
              f"{'RESOLVED by ' + ', '.join(out[-1]['certifying_strategies']) if certified else 'UNRESOLVED'}", flush=True)
    common.RESULTS.mkdir(parents=True, exist_ok=True)
    (common.RESULTS / "uncertified_resolution.json").write_text(json.dumps(out, indent=1) + "\n")
    return out


if __name__ == "__main__":
    run()
