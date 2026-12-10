"""Math 11 experiments (strict 300 s total), cached-witness (warm-start) setting.

    PYTHONPATH=src .venv/bin/python -B -m math11.run_math11

Methods (same objectives, constraints, domains, tolerances, fallbacks and child/inheritance rules):
  math10    : accepted Math 10 representative (math10.eps_pareto.milp_eps_solver)
  internal  : separation searches warm-started only by the internal stage-3 incumbent (ablation)
  hybrid_ea : internal + verified NSGA-II witnesses (Phase 4C seed 0 final archive) as lower bounds
  nsga2     : the verified seed-0 archive alone (uncertified approximation reference)
Hybrid end-to-end time = recorded NSGA-II search time (Phase 4C) + witness verification + enumeration.
Predeclared: K=8 (darkly, flatly, lux) x {coarse, medium} to completion (cap 40 s per run);
darkly-16 coarse to completion; flatly-16 and lux-16 coarse with a matched 20 s end-to-end budget
per method from a fresh start (interruption-time comparison). A box is started only if >= 3 s remain.
"""

from __future__ import annotations

import csv
import json
import time
from pathlib import Path

from benchmarks import backends, common
from math10 import eps_pareto as ep
from math10 import run_math10 as r10
from math11 import hybrid as hy
from math7 import pareto_boxes as pb
from math7 import run_part_a as A7
from math7.followup_darkly8 import DeadlineSolver
from triobjective import run_math5 as m5

HERE = Path(__file__).resolve().parent
RES = HERE / "results"
ROOT = common.ROOT
BUDGET = 300.0
CALL_LIMIT = 10.0
MARGIN = 3.0
P4C = ROOT / "experiments" / "phase4c_fair_benchmark" / "results"
METHODS = ("math10", "internal", "hybrid_ea")
COMPLETE_RUNS = [(c, t) for c in ("darkly-8", "flatly-8", "lux-8") for t in ("coarse", "medium")] + [("darkly-16", "coarse")]
MATCHED_RUNS = [("flatly-16", "coarse"), ("lux-16", "coarse")]
MATCHED_BUDGET = 20.0
COMPLETE_CAP = 40.0


class Clock:
    def __init__(self):
        self.start = time.perf_counter()

    def left(self):
        return BUDGET - (time.perf_counter() - self.start)

    def elapsed(self):
        return time.perf_counter() - self.start


def nsga_archive(cid):
    for line in (P4C / f"{cid}_checkpoints.jsonl").read_text().splitlines():
        rec = json.loads(line)
        if rec["method"] == "nsga2" and rec["seed"] == 0:
            last = max(rec["milestones"], key=lambda m: m["evaluations"])
            return last, rec
    raise ValueError(cid)


def witness_pool(cid):
    """Verified pool from the seed-0 archive; returns (pool, recorded search s, verification s)."""
    case, inst, alpha, held = common.instance(cid)
    last, _ = nsga_archive(cid)
    entries = [((-v[0], v[1], v[2]), tuple(inst.candidates[i][a] for i, a in enumerate(w)))
               for v, w in zip(last["objectives"], last["witnesses"])]
    t0 = time.perf_counter()
    pool = hy.WitnessPool(inst, entries, A7.verifier(case, inst, alpha, held))
    return pool, last["search_s"], time.perf_counter() - t0


def make_solver(method, cid, tname, deadline, pool):
    case, inst, alpha, held = common.instance(cid)
    lv, tol = r10.levels_raw(cid), ep.tolerance(tname)
    verify = A7.verifier(case, inst, alpha, held)
    fb = (("presolve_off", backends.make_backend(presolve=False)),)
    if method == "math10":
        return ep.milp_eps_solver(DeadlineSolver(deadline), inst, lv, tol.eps1, verify, CALL_LIMIT, fb)
    return hy.hybrid_eps_solver(inst, lv, tol.eps1, verify, deadline, CALL_LIMIT, fb,
                                pool=pool if method == "hybrid_ea" else None, internal=True)


def enumerate_run(method, cid, tname, deadline, pool):
    tol = ep.tolerance(tname)
    solve = make_solver(method, cid, tname, deadline, pool)
    e = ep.EpsEnumerator(solve, tol.E2, tol.E3)
    t0 = time.perf_counter()
    stop = "complete"
    while e.pending:
        if deadline - time.perf_counter() < MARGIN:
            stop = "time_limit"
            break
        e.step()
    if stop == "complete" and e.unresolved():
        stop = "unresolved_boxes"
    return e, stop, time.perf_counter() - t0, getattr(solve, "stats", {})


def known_vectors(cid):
    refs, _ = r10.references(cid)
    return set(refs["phase4c_reference"]) | set(refs["math5_sampled"]) | set(refs.get("math7", []))


def coverage_of(reps, known, cid, tname):
    rep = ep.coverage_report(list(reps), sorted(known), r10.levels_raw(cid), ep.tolerance(tname))
    return rep["uncovered"], rep["max_normalized_error"]


def row_for(method, cid, tname, e, stop, wall, stats, extra_s):
    known = known_vectors(cid)
    unc, err = coverage_of(e.points, known, cid, tname)
    return {"instance": cid, "tolerance": tname, "method": method, "stop": stop,
            "certified_complete": e.complete(), "representatives": len(e.points), "pending": len(e.pending),
            "unresolved": len(e.unresolved()), "box_solves": e.stats["box_solves"], "milp_calls": e.stats["solver_calls"],
            "solver_time_s": e.stats["solve_time_s"], "enumeration_wall_s": wall, "witness_overhead_s": extra_s,
            "end_to_end_s": wall + extra_s, "witness_lower_bounds_used": stats.get("witness_lower_bounds_used", 0),
            "internal_lower_bounds_used": stats.get("internal_lower_bounds_used", 0),
            "known_vectors": len(known), "known_uncovered": unc, "known_max_norm_error": err,
            "representative_vectors": json.dumps(sorted(map(list, e.points))),
            "box_records": json.dumps(sorted([[list(b), r["status"], r.get("vector")] for b, r in e.done.items()],
                                             key=lambda x: str(x)))}


def run():
    RES.mkdir(parents=True, exist_ok=True)
    clock = Clock()
    pools, witness_rows = {}, []
    for cid in sorted({c for c, _ in COMPLETE_RUNS + MATCHED_RUNS}):
        pool, search_s, verify_s = witness_pool(cid)
        pools[cid] = (pool, search_s + verify_s)
        known = known_vectors(cid)
        row = {"instance": cid, "archive_entries": len(nsga_archive(cid)[0]["objectives"]), "verified_witnesses": len(pool.items),
               "rejected": pool.rejected, "recorded_nsga2_search_s": search_s, "verification_s": verify_s}
        for tname in ("coarse", "medium"):
            unc, err = coverage_of([v for v, _ in pool.items], known, cid, tname)
            row[f"nsga2_known_uncovered_{tname}"], row[f"nsga2_known_max_norm_error_{tname}"] = unc, err
        witness_rows.append(row)
    print(f"[{clock.elapsed():6.1f}s] witnesses verified", flush=True)

    rows = []
    for cid, tname in COMPLETE_RUNS:
        for method in METHODS:
            if clock.left() < MARGIN + 1:
                rows.append({"instance": cid, "tolerance": tname, "method": method, "stop": "NOT_RUN"})
                continue
            extra = pools[cid][1] if method == "hybrid_ea" else 0.0
            deadline = time.perf_counter() + min(COMPLETE_CAP, clock.left())
            e, stop, wall, stats = enumerate_run(method, cid, tname, deadline, pools[cid][0])
            rows.append(row_for(method, cid, tname, e, stop, wall, stats, extra))
            print(f"[{clock.elapsed():6.1f}s] {cid} {tname} {method}: {stop} reps={len(e.points)} "
                  f"calls={e.stats['solver_calls']} wall={wall:.1f}s", flush=True)
    for cid, tname in MATCHED_RUNS:
        for method in METHODS:
            if clock.left() < MATCHED_BUDGET:
                rows.append({"instance": cid, "tolerance": tname, "method": method, "stop": "NOT_RUN"})
                continue
            extra = pools[cid][1] if method == "hybrid_ea" else 0.0
            deadline = time.perf_counter() + MATCHED_BUDGET - extra       # matched end-to-end budget
            e, stop, wall, stats = enumerate_run(method, cid, tname, deadline, pools[cid][0])
            rows.append({**row_for(method, cid, tname, e, stop, wall, stats, extra), "matched_budget_s": MATCHED_BUDGET})
            print(f"[{clock.elapsed():6.1f}s] {cid} {tname} {method} (matched {MATCHED_BUDGET}s): {stop} reps={len(e.points)} "
                  f"pending={len(e.pending)} known_uncovered={rows[-1]['known_uncovered']}", flush=True)

    def write(name, data):
        with (RES / name).open("w", newline="") as handle:
            w = csv.DictWriter(handle, fieldnames=list(dict.fromkeys(k for r in data for k in r)))
            w.writeheader()
            w.writerows(data)

    write("witnesses.csv", witness_rows)
    write("runs.csv", rows)
    meta = {"budget_s": BUDGET, "wall_s": clock.elapsed(), "call_limit_s": CALL_LIMIT, "start_margin_s": MARGIN,
            "matched_budget_s": MATCHED_BUDGET, "complete_cap_s": COMPLETE_CAP,
            "witness_source": "Phase 4C stored NSGA-II final archive, seed 0 (cached-witness / warm-start experiment)",
            "inputs_sha256": {p: m5.sha256(ROOT / p) for p in (
                "math10/results/runs.csv", "math7/state/darkly-8.followup.json",
                *(f"experiments/phase4c_fair_benchmark/results/{c}_checkpoints.jsonl" for c in pools))}}
    (RES / "meta.json").write_text(json.dumps(meta, indent=1) + "\n")
    print(f"total {meta['wall_s']:.1f}s of {BUDGET}s", flush=True)


if __name__ == "__main__":
    run()
