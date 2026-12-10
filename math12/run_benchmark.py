"""Math 12 benchmark: full vs dynamic conflict constraints (strict 300 s; settings in PROOFS.md section 4).

    PYTHONPATH=src .venv/bin/python -B -m math12.run_benchmark

Order: K=32, K=64 (primary), then K=16 (control); themes flatly, darkly, lux; subproblems S1-S3 (Math 8);
formulations full_pairwise, full_aggregated, dynamic_A, dynamic_B. Per (subproblem, formulation)
wall budget 15 s including building, rebuilding and checking; per call 10 s. Rows are appended to
results/runs.jsonl as they finish. Every certified value is verified at full precision (Math 8 verify)
and compared across formulations and with the Math 8 recorded optimum where one exists.
"""

from __future__ import annotations

import csv
import json
import math
import time
from bisect import bisect_left
from pathlib import Path

from math12 import cg
from math7 import aggregation as ag
from math8 import run_benchmark as rb
from solver_prototype import milp_prototype as solver

HERE = Path(__file__).resolve().parent
RES = HERE / "results"
BUDGET = 300.0
RUN_BUDGET = 15.0
CALL_LIMIT = 10.0
ORDER = (32, 64, 16)
FORMS = ("full_pairwise", "full_aggregated", "dynamic_A", "dynamic_B")


def math8_optima():
    rows = [json.loads(line) for line in (rb.RES / "benchmark_runs.jsonl").read_text().splitlines()]
    return {(r["instance"], r["subproblem"]): r["milp_value"] for r in rows if r["status"] == "OPTIMAL"}


def run_full(form, inst, levels, domains, graph, level, eps3, deadline):
    t0 = time.perf_counter()
    m = (rb.pairwise_model if form == "full_pairwise" else rb.aggregated_model)(inst, level, eps3)
    build = time.perf_counter() - t0
    sol = ag.solve(m, time_limit=max(0.05, min(CALL_LIMIT, deadline - time.perf_counter())))
    status, obj, note = rb.classify(m, inst, levels, domains, graph, level, eps3, sol)
    size = ag.size(m)
    return {"status": status, "value": None if obj is None else obj[1], "milp_calls": 1, "iterations": 1,
            "initial_rows": size["constraints"], "final_rows": size["constraints"], "peak_nonzeros": size["nonzeros"],
            "rows_added": 0, "check_s": 0.0, "build_s": build, "solve_s": sol["runtime_s"], "nodes": sol["nodes"],
            "note": note, "end_to_end_s": time.perf_counter() - t0}


def run_dynamic(form, inst, levels, domains, graph, level, eps3, deadline):
    t0 = time.perf_counter()
    accept = lambda idx: rb.verify(inst, levels, domains, graph, idx, level, eps3)[1] is None
    r = cg.dynamic(inst, level, eps3, form[-1], deadline, CALL_LIMIT, accept)
    return {"status": r.status, "value": r.value, "milp_calls": r.milp_calls, "iterations": r.iterations,
            "initial_rows": r.initial_rows, "final_rows": r.final_rows, "peak_nonzeros": r.peak_nonzeros,
            "rows_added": r.rows_added, "max_violated_in_iteration": r.max_violated_in_iteration,
            "check_s": r.check_s, "build_s": r.build_s, "solve_s": r.solve_s, "note": "; ".join(r.notes),
            "bound": r.bound, "end_to_end_s": time.perf_counter() - t0}


def run():
    RES.mkdir(parents=True, exist_ok=True)
    jsonl = RES / "runs.jsonl"
    jsonl.write_text("")
    start = time.perf_counter()
    left = lambda: BUDGET - (time.perf_counter() - start)
    m8 = math8_optima()
    rows = []
    for k in ORDER:
        for theme in rb.THEMES:
            raw, inst, levels, domains, graph = rb.load(theme, k)
            f3_orig = inst.power_constant + sum(inst.power[r][0] for r in range(len(inst.roles)))
            for sid, lam, frac in rb.SUBPROBLEMS:
                level = bisect_left(levels, lam)
                eps3 = None if frac is None else math.floor(f3_orig * frac)
                group = []
                for form in FORMS:
                    base = {"instance": f"{theme}-{k}", "K": k, "theme": theme, "subproblem": sid, "level_rank": level,
                            "eps3": eps3, "formulation": form}
                    if left() < 1.0:
                        row = {**base, "status": "NOT_RUN"}
                    else:
                        deadline = time.perf_counter() + min(RUN_BUDGET, left())
                        fn = run_full if form.startswith("full") else run_dynamic
                        row = {**base, **fn(form, inst, levels, domains, graph, level, eps3, deadline)}
                        row["math8_optimum"] = m8.get((f"{theme}-{k}", sid))
                    group.append(row)
                    rows.append(row)
                    with jsonl.open("a") as handle:
                        handle.write(json.dumps(row) + "\n")
                certified = {r["value"] for r in group if r.get("status") == solver.OPTIMAL}
                infeasible = any(r.get("status") == solver.INFEASIBLE for r in group)
                if len(certified) > 1 or (certified and infeasible):
                    raise ValueError(f"formulations disagree on {theme}-{k} {sid}: {[(r['formulation'], r.get('status'), r.get('value')) for r in group]}")
                if certified and group[0].get("math8_optimum") is not None and certified != {group[0]["math8_optimum"]}:
                    raise ValueError(f"disagreement with the Math 8 certified optimum on {theme}-{k} {sid}")
            print(f"[{BUDGET - left():6.1f}s] {theme}-{k}: " + ", ".join(
                f"{r['subproblem']}/{r['formulation']}={r.get('status')}({r.get('end_to_end_s', 0):.2f}s,{r.get('iterations', '-')}it)"
                for r in rows if r["instance"] == f"{theme}-{k}"), flush=True)
    with (RES / "runs.csv").open("w", newline="") as handle:
        w = csv.DictWriter(handle, fieldnames=list(dict.fromkeys(key for r in rows for key in r)))
        w.writeheader()
        w.writerows(rows)
    meta = {"budget_s": BUDGET, "wall_s": BUDGET - left(), "run_budget_s": RUN_BUDGET, "call_limit_s": CALL_LIMIT,
            "order": ORDER, "forms": FORMS, "initial_subset": "empty conflict subset (assignment and budget rows only)",
            "presolve": True}
    (RES / "meta.json").write_text(json.dumps(meta, indent=1) + "\n")
    print(f"total {meta['wall_s']:.1f}s of {BUDGET}s", flush=True)


if __name__ == "__main__":
    run()
