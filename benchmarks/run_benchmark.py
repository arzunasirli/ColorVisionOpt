"""Math 6, objectives 2-3: baselines versus the exact MILP on identical epsilon subproblems.

    PYTHONPATH=src .venv/bin/python -B -m benchmarks.run_benchmark

Subproblems: all 150 Math 5 grid cells (6 instances x 5 x 5 budgets). Reference per cell:
the certified Math 5 two-stage result (z*, G*), the Math 6 resolution of the three
previously uncertified cells, or a proven INFEASIBLE status. Methods: random search and
local search (10 seeds each, E evaluations per run) and greedy (deterministic, one run).
Every returned assignment is validated independently with triobjective.run_math5.verify.

All power values are MODELED historical Nexus One (PowerTutor) values, not measurements.
"""

from __future__ import annotations

import csv
import json
import platform
import statistics
import time
from importlib.metadata import version

from benchmarks import baselines, common
from experiments.build_phase1b import ROLES
from solver_prototype import milp_prototype as solver
from triobjective import run_math5 as m5

SEEDS = list(range(10))
BUDGET = 10_000
METHODS = ("random_search", "local_search", "greedy")
FIELDS = ["instance", "eps2_index", "eps3_index", "eps2", "eps3", "reference_status", "z_star", "G_star",
          "exact_runtime_s", "method", "seed", "feasible", "F1_rank", "F2_encoded", "F3_encoded", "G",
          "separation_normalized", "fidelity_weighted_delta_e2000", "power_mW_per_pixel",
          "rank_gap", "separation_gap", "G_rel_gap", "optimal", "evaluations", "runtime_s"]


def references():
    resolved = {}
    path = common.RESULTS / "uncertified_resolution.json"
    for r in json.loads(path.read_text()):
        best = min((a for a in r["attempts"] if a["certified"]), key=lambda a: a["runtime_s"], default=None)
        resolved[(r["instance"], r["eps2_index"], r["eps3_index"])] = r, best
    for rec in common.math5()["instances"]:
        for cell in rec["cells"]:
            key = (rec["id"], cell["eps2_index"], cell["eps3_index"])
            if cell["status"] == solver.INFEASIBLE:
                yield rec, cell, "INFEASIBLE", None, None, cell["runtime_s"]
            elif cell["certified"]:
                yield rec, cell, "CERTIFIED", cell["stage1"]["incumbent"], cell["stage2"]["incumbent"], cell["runtime_s"]
            elif key in resolved and resolved[key][0]["resolved"]:
                r, best = resolved[key]
                yield rec, cell, "CERTIFIED_MATH6", r["certified_value"][0], r["certified_value"][1], best["runtime_s"]
            else:
                yield rec, cell, "UNCERTIFIED", None, None, cell["runtime_s"]


def run():
    common.RESULTS.mkdir(parents=True, exist_ok=True)
    rows = []
    started = time.perf_counter()
    for rec, cell, ref_status, z_star, g_star, exact_rt in references():
        case, inst, alpha, held = common.instance(rec["id"])
        pay = [r["objectives"] for r in rec["payoff_table"]]
        s2 = max(p[1] for p in pay) - min(p[1] for p in pay)
        s3 = max(p[2] for p in pay) - min(p[2] for p in pay)
        runs = [(m, s) for m in ("random_search", "local_search") for s in SEEDS] + [("greedy", None)]
        for method, seed in runs:
            ev = baselines.Evaluator(inst, cell["eps2"], cell["eps3"], *rec["weights"], s2, s3)
            if method == "greedy":
                res = baselines.greedy(ev)
            else:
                res = getattr(baselines, method)(ev, BUDGET, seed)
            row = {"instance": rec["id"], "eps2_index": cell["eps2_index"], "eps3_index": cell["eps3_index"],
                   "eps2": cell["eps2"], "eps3": cell["eps3"], "reference_status": ref_status,
                   "z_star": z_star, "G_star": g_star, "exact_runtime_s": exact_rt, "method": method,
                   "seed": seed, "feasible": res.feasible, "evaluations": res.evaluations, "runtime_s": res.runtime_s}
            if res.feasible:
                if ref_status == "INFEASIBLE":
                    raise ValueError("a baseline found a feasible point in a proven infeasible cell")
                ids = tuple(inst.candidates[i][a] for i, a in enumerate(res.assignment))
                p = m5.verify(case, inst, alpha, held, ids, res.objectives, cell["eps2"], cell["eps3"])
                row.update({"F1_rank": p["F1_rank"], "F2_encoded": p["F2_encoded"], "F3_encoded": p["F3_encoded"],
                            "G": res.G, "separation_normalized": p["separation_normalized"],
                            "fidelity_weighted_delta_e2000": p["fidelity_weighted_delta_e2000"],
                            "power_mW_per_pixel": p["power_mW_per_pixel_area_weighted"]})
                if z_star is not None:
                    if res.objectives[0] > z_star or (res.objectives[0] == z_star and res.G < g_star):
                        raise ValueError("a baseline beat a certified optimum")
                    row["rank_gap"] = z_star - res.objectives[0]
                    row["separation_gap"] = case.levels[z_star] - p["separation_normalized"]
                    row["G_rel_gap"] = (res.G - g_star) / g_star if res.objectives[0] == z_star else None
                    row["optimal"] = (res.objectives[0], res.G) == (z_star, g_star)
            rows.append(row)
        print(f"{rec['id']} ({cell['eps2_index']},{cell['eps3_index']}) {ref_status}", flush=True)
    with (common.RESULTS / "baseline_runs.csv").open("w", newline="") as handle:
        w = csv.DictWriter(handle, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    meta = {"budget_evaluations_per_run": BUDGET, "seeds": SEEDS, "methods": METHODS,
            "label": "MODELED historical Nexus One power (PowerTutor); not measured",
            "runtime_s": time.perf_counter() - started,
            "environment": {"python": platform.python_version(), "machine": platform.machine(),
                            "scipy": version("scipy"), "numpy": version("numpy")}}
    (common.RESULTS / "baseline_meta.json").write_text(json.dumps(meta, indent=1) + "\n")
    summarize(rows)
    return rows


def _stats(values):
    values = [v for v in values if v is not None]
    if not values:
        return None, None, None
    return statistics.mean(values), (statistics.stdev(values) if len(values) > 1 else 0.0), values


def summarize(rows):
    """Per-instance and overall tables over certified cells; infeasible-cell sanity separately."""
    out = []
    groups = sorted({r["instance"] for r in rows}) + ["ALL"]
    for inst in groups:
        sel = [r for r in rows if inst in ("ALL", r["instance"])]
        cert = [r for r in sel if r["reference_status"].startswith("CERTIFIED")]
        cells = {(r["instance"], r["eps2_index"], r["eps3_index"]) for r in cert}
        exact_rt = {(r["instance"], r["eps2_index"], r["eps3_index"]): r["exact_runtime_s"] for r in cert}
        out.append({"instance": inst, "method": "exact_milp", "certified_cells": len(cells), "runs": len(cells),
                    "feasibility_rate": 1.0, "optimal_rate": 1.0, "rank_gap_mean": 0.0, "rank_gap_std": 0.0,
                    "separation_gap_mean": 0.0, "separation_gap_std": 0.0, "separation_gap_max": 0.0,
                    "runtime_mean_s": statistics.mean(exact_rt.values()) if exact_rt else None,
                    "runtime_std_s": statistics.stdev(exact_rt.values()) if len(exact_rt) > 1 else 0.0})
        for method in METHODS:
            m = [r for r in cert if r["method"] == method]
            feas = [r for r in m if r["feasible"]]
            rg_mean, rg_std, _ = _stats([r["rank_gap"] for r in feas])
            sg_mean, sg_std, sg = _stats([r["separation_gap"] for r in feas])
            gg_mean, _, _ = _stats([r["G_rel_gap"] for r in feas])
            fd_mean, fd_std, _ = _stats([r["fidelity_weighted_delta_e2000"] for r in feas])
            pw_mean, pw_std, _ = _stats([r["power_mW_per_pixel"] for r in feas])
            rt_mean, rt_std, _ = _stats([r["runtime_s"] for r in m])
            out.append({"instance": inst, "method": method, "certified_cells": len(cells), "runs": len(m),
                        "feasibility_rate": len(feas) / len(m) if m else None,
                        "optimal_rate": sum(bool(r.get("optimal")) for r in m) / len(m) if m else None,
                        "rank_gap_mean": rg_mean, "rank_gap_std": rg_std,
                        "separation_gap_mean": sg_mean, "separation_gap_std": sg_std,
                        "separation_gap_max": max(sg) if sg else None,
                        "G_rel_gap_mean_when_F1_optimal": gg_mean,
                        "fidelity_mean": fd_mean, "fidelity_std": fd_std,
                        "power_mean_mW_per_pixel": pw_mean, "power_std_mW_per_pixel": pw_std,
                        "runtime_mean_s": rt_mean, "runtime_std_s": rt_std})
    infeasible = [r for r in rows if r["reference_status"] == "INFEASIBLE"]
    keys = list(dict.fromkeys(k for row in out for k in row))
    with (common.RESULTS / "summary_by_instance.csv").open("w", newline="") as handle:
        w = csv.DictWriter(handle, fieldnames=keys)
        w.writeheader()
        w.writerows(out)
    best = per_cell_best(rows)
    with (common.RESULTS / "summary_best_of_seeds.csv").open("w", newline="") as handle:
        w = csv.DictWriter(handle, fieldnames=list(best[0]))
        w.writeheader()
        w.writerows(best)
    (common.RESULTS / "infeasible_cell_check.json").write_text(json.dumps({
        "infeasible_cells": len({(r["instance"], r["eps2_index"], r["eps3_index"]) for r in infeasible}),
        "baseline_runs_on_infeasible_cells": len(infeasible),
        "feasible_claims": sum(r["feasible"] for r in infeasible)}, indent=1) + "\n")
    return out


def per_cell_best(rows):
    """Best-of-10-seeds per certified cell and method (best = max F1, then min G)."""
    out = []
    cert = [r for r in rows if r["reference_status"].startswith("CERTIFIED")]
    for method in ("random_search", "local_search"):
        by_cell = {}
        for r in cert:
            if r["method"] != method:
                continue
            key = (r["instance"], r["eps2_index"], r["eps3_index"])
            by_cell.setdefault(key, []).append(r)
        hits = sum(any(r.get("optimal") for r in v) for v in by_cell.values())
        feas = sum(any(r["feasible"] for r in v) for v in by_cell.values())
        gaps = [min(r["separation_gap"] for r in v if r["feasible"]) for v in by_cell.values() if any(r["feasible"] for r in v)]
        out.append({"method": method, "certified_cells": len(by_cell), "cells_with_feasible_best": feas,
                    "cells_with_optimal_best": hits, "best_separation_gap_mean": statistics.mean(gaps) if gaps else None,
                    "best_separation_gap_max": max(gaps) if gaps else None})
    return out


if __name__ == "__main__":
    run()
