"""Math 7 Part B: marginal vs pairwise vs aggregated threshold formulations (K = 8 and 16).

    PYTHONPATH=src .venv/bin/python -B -m math7.run_part_b

Subproblems per instance (no budgets): minimize F2 subject to F1 >= level for
  level = z*      (optimal separation rank, Math 5 certified payoff row (1,2,3): feasible),
  level = z* + 1  (infeasible by optimality of z*),
  level = floor(z*/2) (an easier feasible level).
All three formulations use identical objective, domains, constraints and HiGHS settings
(presolve on). Every integer solution is decoded and independently re-evaluated.
"""

from __future__ import annotations

import csv
import json
import math
import time

from benchmarks import common
from math7 import aggregation as ag
from solver_prototype import milp_prototype as solver
from triobjective import run_math5 as m5

eo = solver.oracle
RES = common.ROOT / "math7" / "results"
TIME_LIMIT = 120.0
ORDER = ["flatly-8", "darkly-8", "lux-8", "flatly-16", "darkly-16", "lux-16"]


def certify(m, inst, case, alpha, held, level, sol):
    """Normalized status with independent verification of any integer solution."""
    raw = sol["raw_status"]
    if raw == solver.RAW_INFEASIBLE:
        return "INFEASIBLE", None
    if raw not in (solver.RAW_OPTIMAL, solver.RAW_LIMIT) or sol["x"] is None:
        return ("UNKNOWN" if raw == solver.RAW_LIMIT else "ERROR"), None
    idx, problem = solver._decode(m, inst, sol["x"])
    if problem:
        return "NUMERICAL_FAILURE", None
    ids = tuple(inst.candidates[i][a] for i, a in enumerate(idx))
    point = m5.verify(case, inst, alpha, held, ids)
    ev = eo.evaluate(inst, dict(zip(inst.roles, ids)))
    if not ev.feasible or ev.objectives[0] < level:
        return "NUMERICAL_FAILURE", None
    f2 = ev.objectives[1]
    if sol["dual_bound"] is not None and math.ceil(sol["dual_bound"] - 1e-6) >= f2:
        return "OPTIMAL", point
    return "FEASIBLE", point


TOTAL_BUDGET = 120.0     # seconds for the whole Part B run (strict)
LP_LIMIT, MILP_LIMIT = 4.0, 8.0


def subproblems():
    """Most informative first: z* and z*+1 for every instance, then the easier level."""
    out = []
    for kinds in (("z*", "z*+1"), ("floor(z*/2)",)):
        for cid in ORDER:
            z_star = next(r for r in common.math5_record(cid)["payoff_table"]
                          if r["order"] == [1, 2, 3])["objectives"][0]
            levels = {"z*": z_star, "z*+1": z_star + 1, "floor(z*/2)": z_star // 2}
            out += [(cid, k, levels[k]) for k in kinds]
    return out


def run():
    rows = []
    start = time.perf_counter()
    remaining = lambda: TOTAL_BUDGET - (time.perf_counter() - start)
    for cid, kind, level in subproblems():
        case, inst, alpha, held = common.instance(cid)
        if True:  # one block per subproblem
            values = {}
            for form, build in ag.BUILDERS.items():
                base = {"instance": cid, "K": case.metadata["candidate_count"], "level_kind": kind, "level": level,
                        "formulation": form}
                if remaining() <= 0.5:
                    rows.append({**base, "milp_status": "NOT_RUN (total budget exhausted)"})
                    continue
                t0 = time.perf_counter()
                m = build(inst, level)
                build_s = time.perf_counter() - t0
                lp = ag.solve(m, relax=True, time_limit=max(0.1, min(LP_LIMIT, remaining())))
                mip_limit = max(0.1, min(MILP_LIMIT, remaining()))
                mip = ag.solve(m, relax=False, time_limit=mip_limit)
                status, point = certify(m, inst, case, alpha, held, level, mip)
                values[form] = (status, None if point is None else point["F2_encoded"])
                rows.append({**base, **ag.size(m), "build_s": build_s, "milp_time_limit_s": mip_limit,
                             "lp_status": {0: "OPTIMAL", 2: "INFEASIBLE"}.get(lp["raw_status"], f"raw{lp['raw_status']}"),
                             "lp_value": lp["fun"] if lp["raw_status"] == 0 else None, "lp_s": lp["runtime_s"],
                             "milp_status": status, "milp_value": None if point is None else point["F2_encoded"],
                             "milp_dual_bound": mip["dual_bound"], "milp_nodes": mip["nodes"],
                             "milp_s": mip["runtime_s"], "verified": point is not None,
                             "F1_rank": None if point is None else point["F1_rank"]})
                print(f"{cid} {kind}={level} {form:10s} rows={rows[-1]['constraints']:6d} "
                      f"LP={rows[-1]['lp_status']}:{rows[-1]['lp_value']} MILP={status}:{rows[-1]['milp_value']} "
                      f"nodes={mip['nodes']} {mip['runtime_s']:.2f}s", flush=True)
            certified = {v for s, v in values.values() if s == "OPTIMAL"}
            if len(certified) > 1:
                raise ValueError(f"certified formulations disagree on {cid} {kind}")
            if any(s == "INFEASIBLE" for s, _ in values.values()) and certified:
                raise ValueError(f"formulations disagree on feasibility for {cid} {kind}")
    RES.mkdir(parents=True, exist_ok=True)
    with (RES / "part_b_formulations.csv").open("w", newline="") as handle:
        w = csv.DictWriter(handle, fieldnames=list(dict.fromkeys(k for r in rows for k in r)))
        w.writeheader()
        w.writerows(rows)
    meta = {"total_budget_s": TOTAL_BUDGET, "lp_limit_s": LP_LIMIT, "milp_limit_s": MILP_LIMIT,
            "wall_s": time.perf_counter() - start, "presolve": True, "rows": rows}
    (RES / "part_b_formulations.json").write_text(json.dumps(meta, indent=1) + "\n")
    print(f"Part B wall time {meta['wall_s']:.1f}s of {TOTAL_BUDGET}s budget")
    return rows


if __name__ == "__main__":
    run()
