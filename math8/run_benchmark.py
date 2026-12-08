"""Math 8: scalability of the marginal, pairwise and aggregated formulations.

    PYTHONPATH=src .venv/bin/python -B -m math8.run_benchmark

Shared subproblem (identical for all formulations): minimize F2 (fidelity) subject to the hard
constraints, F1 >= rank(lambda) and optionally F3 <= eps3, where lambda is a normalized
worst-case separation threshold (so the same perceptual requirement applies at every K):
  S1: lambda = 1.0, no power budget
  S2: lambda = 2.0, F3 <= F3(original palette)           (epsilon-constrained tri-objective)
  S3: lambda = 2.0, F3 <= floor(F3(original palette) / 2) (epsilon-constrained tri-objective)
Each (instance, subproblem, formulation) gets an LP relaxation and a MILP solve with the same
HiGHS settings (presolve on, rel/abs gap 0) and per-call limit min(10 s, remaining budget).
Strict total wall budget: 300 s, measured from the start of the run, including model building
and verification. K = 64 is attempted only if every K = 32 run finished inside the budget with
no timeouts for the threshold formulations and the process peak RSS stayed below 4 GB.

Statuses are kept separate: OPTIMAL (verified, bound closes), FEASIBLE (verified, gap open),
INFEASIBLE (HiGHS kInfeasible proof), TIMEOUT (limit, no incumbent), NUMERICAL_FAILURE
(invalid solution), ERROR, NOT_RUN (budget). Uncertified results are never read as infeasible.
Power values are MODELED historical Nexus One (PowerTutor) values; CVD separation is simulated.
"""

from __future__ import annotations

import csv
import json
import math
import resource
import time
import tracemalloc
from bisect import bisect_left

import numpy as np

from benchmarks import common
from colorvisionopt.color_metrics import hex_to_srgb
from experiments.build_phase1b import ROLES
from experiments.run_phase1c import FIDELITY_SCALE, corrected_labs, palette_metrics
from math7 import aggregation as ag
from math8 import instances as gen
from solver_prototype import milp_prototype as solver

eo = solver.oracle
ROOT = common.ROOT
RES = ROOT / "math8" / "results"
BUDGET = 300.0
CALL_LIMIT = 10.0
THEMES = ("flatly", "darkly", "lux")
SUBPROBLEMS = (("S1", 1.0, None), ("S2", 2.0, 1.0), ("S3", 2.0, 0.5))
FORMS = ("marginal", "pairwise", "aggregated")


# ---------------------------------------------------------------------------
# Instances
# ---------------------------------------------------------------------------


def load(theme, k):
    """(raw, oracle Instance, levels, domains_hex per role as lists, graph)."""
    graph = json.loads((gen.GRAPHS / f"{theme}.json").read_text())
    if k in (8, 16):
        cid = f"{theme}-{k}"
        raw = json.loads((ROOT / "triobjective" / "instances" / f"{cid}.json").read_text())
        case = common.cases()[cid]
        levels = list(case.levels)
        domains = {r: [case.domains[r][c] for c in raw["roles"][r]] for r in ROLES}
    else:
        path = gen.OUT / f"{theme}-{k}.json"
        if not path.exists():
            gen.generate(k)
        data = json.loads(path.read_text())
        levels, domains = data.pop("levels"), data.pop("domains_hex")
        raw = data
    return raw, eo.parse_instance(raw), levels, domains, graph


def marginal_model(inst, level, eps3):
    m = solver.build_separation_model(inst, None, eps3)
    m.ub[m.z_col] = max(m.ub[m.z_col], level)
    m.lb[m.z_col] = level
    m.c = [0.0] * m.n
    for (r, a), col in m.x_index.items():
        m.c[col] = inst.fidelity[r][a]
    m.kind = "cost"
    m.meta = {"min_f1": level, "w2": 1, "w3": 0, "eps2": None, "eps3": eps3}
    return m


def pairwise_model(inst, level, eps3):
    return solver.build_cost_model(inst, 1, 0, None, eps3, level)


def aggregated_model(inst, level, eps3):
    return ag.aggregate(pairwise_model(inst, level, eps3))


BUILD = {"marginal": marginal_model, "pairwise": pairwise_model, "aggregated": aggregated_model}


# ---------------------------------------------------------------------------
# Verification
# ---------------------------------------------------------------------------


def verify(inst, levels, domains, graph, idx, level, eps3):
    """Encoded check with the oracle evaluator plus a full-precision recomputation of the palette."""
    names = {r: inst.candidates[i][a] for i, (r, a) in enumerate(zip(inst.roles, idx))}
    ev = eo.evaluate(inst, names, None, eps3)
    if not ev.admissible or ev.objectives[0] < level:
        return None, "encoded constraint violated"
    original = [domains[r][0] for r in ROLES]
    selected = [domains[r][a] for r, a in zip(ROLES, idx)]
    palette = {r: (o, s) for r, o, s in zip(ROLES, original, selected)}
    rgb = np.array([[hex_to_srgb(c) for c in palette[r]] for r in ROLES])
    lab, _ = corrected_labs(rgb)
    m = palette_metrics(graph, palette, rgb, lab, ["c01"] * len(ROLES))
    if m["failed_contrast_contexts"] or m["status_pairs_below_floor"]:
        return None, "full-precision hard constraint violated"
    if not math.isclose(m["worst_separation"]["normalized_delta_e"], levels[ev.objectives[0]], abs_tol=1e-12):
        return None, "separation rank disagrees with full precision"
    if abs(m["normal_vision_weighted_fidelity_delta_e2000"] - ev.objectives[1] / FIDELITY_SCALE) > len(ROLES) / (2 * FIDELITY_SCALE) + 1e-12:
        return None, "fidelity encoding error bound exceeded"
    return ev.objectives, None


def classify(m, inst, levels, domains, graph, level, eps3, sol):
    raw = sol["raw_status"]
    if raw == solver.RAW_INFEASIBLE:
        return "INFEASIBLE", None, None
    if raw == solver.RAW_LIMIT and sol["x"] is None:
        return "TIMEOUT", None, None
    if raw not in (solver.RAW_OPTIMAL, solver.RAW_LIMIT) or sol["x"] is None:
        return "ERROR", None, f"raw status {raw}"
    idx, problem = solver._decode(m, inst, sol["x"])
    if problem:
        return "NUMERICAL_FAILURE", None, problem
    obj, problem = verify(inst, levels, domains, graph, idx, level, eps3)
    if problem:
        return "NUMERICAL_FAILURE", None, problem
    bound = sol["dual_bound"]
    if bound is not None and math.ceil(bound - 1e-6) >= obj[1]:
        return "OPTIMAL", obj, None
    return ("FEASIBLE" if raw == solver.RAW_LIMIT else "FEASIBLE_UNCLOSED"), obj, None


# ---------------------------------------------------------------------------
# Run
# ---------------------------------------------------------------------------


def peak_rss_mb():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2 ** 20   # bytes on macOS


def run():
    RES.mkdir(parents=True, exist_ok=True)
    jsonl = RES / "benchmark_runs.jsonl"
    jsonl.write_text("")
    start = time.perf_counter()
    remaining = lambda: BUDGET - (time.perf_counter() - start)
    rows = []
    plan = [(k, t) for k in (8, 16, 32) for t in THEMES]
    k64 = {"attempted": False, "reason": None}

    def run_instance(k, theme):
        t0 = time.perf_counter()
        raw, inst, levels, domains, graph = load(theme, k)
        sizes = [len(c) for c in inst.candidates]
        orig = tuple(0 for _ in sizes)
        f3_orig = inst.power_constant + sum(inst.power[r][0] for r in range(len(sizes)))
        out = []
        for sid, lam, frac in SUBPROBLEMS:
            level = bisect_left(levels, lam)
            eps3 = None if frac is None else math.floor(f3_orig * frac)
            values = {}
            for form in FORMS:
                base = {"instance": f"{theme}-{k}", "theme": theme, "K": k, "subproblem": sid,
                        "lambda_normalized": lam, "level_rank": level, "eps3": eps3, "formulation": form,
                        "min_candidates": min(sizes), "max_candidates": max(sizes),
                        "assignment_space_log10": sum(math.log10(s) for s in sizes)}
                if remaining() <= 0.5:
                    row = {**base, "status": "NOT_RUN"}
                else:
                    tracemalloc.start()
                    tb = time.perf_counter()
                    m = BUILD[form](inst, level, eps3)
                    build_s = time.perf_counter() - tb
                    build_peak = tracemalloc.get_traced_memory()[1] / 2 ** 20
                    tracemalloc.stop()
                    lp = ag.solve(m, relax=True, time_limit=max(0.05, min(CALL_LIMIT, remaining())))
                    mip_limit = max(0.05, min(CALL_LIMIT, remaining()))
                    mip = ag.solve(m, relax=False, time_limit=mip_limit)
                    status, obj, note = classify(m, inst, levels, domains, graph, level, eps3, mip)
                    values[form] = (status, None if obj is None else obj[1])
                    row = {**base, **ag.size(m), "build_s": build_s, "build_python_peak_mb": build_peak,
                           "lp_status": {0: "OPTIMAL", 2: "INFEASIBLE", 1: "TIMEOUT"}.get(lp["raw_status"], f"raw{lp['raw_status']}"),
                           "lp_value": lp["fun"] if lp["raw_status"] == 0 else None, "lp_s": lp["runtime_s"],
                           "milp_time_limit_s": mip_limit, "status": status,
                           "milp_value": None if obj is None else obj[1], "F1_rank": None if obj is None else obj[0],
                           "F3": None if obj is None else obj[2], "milp_dual_bound": mip["dual_bound"],
                           "milp_nodes": mip["nodes"], "milp_s": mip["runtime_s"], "verified": obj is not None,
                           "note": note, "process_peak_rss_mb": peak_rss_mb()}
                out.append(row)
                with jsonl.open("a") as handle:
                    handle.write(json.dumps(row) + "\n")
            certified = {v for s, v in values.values() if s == "OPTIMAL"}
            if len(certified) > 1 or (certified and any(s == "INFEASIBLE" for s, _ in values.values())):
                raise ValueError(f"formulations disagree on {theme}-{k} {sid}: {values}")
        print(f"[{time.perf_counter() - start:6.1f}s] {theme}-{k} done in {time.perf_counter() - t0:.1f}s: "
              + ", ".join(f"{r['subproblem']}/{r['formulation']}={r['status']}" for r in out), flush=True)
        return out

    for k, theme in plan:
        rows += run_instance(k, theme)
    k32 = [r for r in rows if r["K"] == 32]
    threshold_timeouts = [r for r in k32 if r["formulation"] != "marginal" and r["status"] in ("TIMEOUT", "NOT_RUN", "FEASIBLE")]
    if threshold_timeouts:
        k64["reason"] = f"{len(threshold_timeouts)} K=32 threshold runs timed out or were not run"
    elif peak_rss_mb() > 4096:
        k64["reason"] = "process peak RSS above 4 GB"
    elif remaining() < 30:
        k64["reason"] = f"only {remaining():.0f} s of budget left"
    else:
        k64["attempted"] = True
        for theme in THEMES:
            if remaining() <= 0.5:
                break
            rows += run_instance(64, theme)
    wall = time.perf_counter() - start
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with (RES / "benchmark_runs.csv").open("w", newline="") as handle:
        w = csv.DictWriter(handle, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)
    meta = {"budget_s": BUDGET, "call_limit_s": CALL_LIMIT, "wall_s": wall, "k64": k64,
            "process_peak_rss_mb": peak_rss_mb(), "subproblems": SUBPROBLEMS, "presolve": True}
    (RES / "benchmark_meta.json").write_text(json.dumps(meta, indent=1) + "\n")
    print(f"total wall {wall:.1f}s of {BUDGET}s; K=64: {k64}", flush=True)
    return rows, meta


if __name__ == "__main__":
    run()
