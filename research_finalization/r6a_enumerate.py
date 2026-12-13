"""R6A: K=16 FINE additive epsilon-covers (darkly-16, flatly-16, lux-16), isolated from every accepted artifact.

    PYTHONPATH=src:. .venv/bin/python -B -m research_finalization.r6a_enumerate --budget 900 --out research_finalization/r6a

Reuses unchanged: math10.eps_pareto (EpsEnumerator, milp_eps_solver, the FINE tolerance), math10.run_math10.levels_raw,
the Math 10B exact fallback variants (presolve off, presolve off + exact coefficient reduction, aggregated rows with presolve
on/off), math7.run_part_a.verifier (independent evaluator inside every box solve) and math7.followup_darkly8.DeadlineSolver.
Nothing new algorithmically. Every cover starts from an EMPTY state: medium/coarse covers are not reused as evidence of fine coverage.

Budget (one pooled enumeration budget): pass 1 visits darkly-16, flatly-16, lux-16 in that order, each with a share of
remaining/(instances not yet visited); an instance that completes returns its unused time to the pool. Pass 2 divides what is
left equally among the still-incomplete instances. A box is started only if >= MARGIN seconds remain in the instance's slot, and
solver calls are capped by the global deadline, so no box is cut short by a slot end. Checkpoints every 10 box solves.
Stop reasons: complete | time_limit | unresolved_boxes. No automatic extension.
"""
from __future__ import annotations

import argparse
import json
import resource
import time
from pathlib import Path

from benchmarks import common
from math10 import eps_pareto as ep
from math10 import run_math10 as r10
from math7 import run_part_a as A7
from math7.followup_darkly8 import DeadlineSolver
from math10b.recover import variants

ROOT = Path(__file__).resolve().parents[1]
INSTANCES = ("darkly-16", "flatly-16", "lux-16")
CALL_LIMIT = 10.0
MARGIN = 15.0
EXPECTED_FINE = {"eps1": 0.5, "eps2": 0.10, "eps3_uW_per_pixel": 0.0558, "E2": 100000, "E3": 1794}


def check_tolerance():
    tol = ep.tolerance("fine")
    got = {"eps1": tol.eps1, "eps2": tol.eps2, "eps3_mW_per_pixel": tol.eps3, "eps3_uW_per_pixel": tol.eps3 * 1000,
           "E2": tol.E2, "E3": tol.E3}
    ok = (tol.eps1 == 0.5 and tol.eps2 == 0.10 and abs(tol.eps3 * 1000 - 0.0558) < 5e-5 and tol.E2 == 100000 and tol.E3 == 1794)
    if not ok:
        raise SystemExit(f"fine tolerance differs from the accepted definition: {got}")
    return got


def make_solver(cid, global_deadline):
    case, inst, alpha, held = common.instance(cid)
    tol = ep.tolerance("fine")
    return ep.milp_eps_solver(DeadlineSolver(global_deadline), inst, r10.levels_raw(cid), tol.eps1,
                              A7.verifier(case, inst, alpha, held), CALL_LIMIT, variants()), tol


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--budget", type=float, default=900.0)
    ap.add_argument("--out", default=str(ROOT / "research_finalization" / "r6a"))
    a = ap.parse_args()
    out = Path(a.out).resolve()
    if out.name != "r6a" or ROOT not in out.parents:
        raise SystemExit("output must be research_finalization/r6a (isolated)")
    (out / "state").mkdir(parents=True, exist_ok=True)
    tol_info = check_tolerance()
    t0 = time.perf_counter()
    gdl = t0 + a.budget
    enums, log, rows = {}, [], {c: {"slots": []} for c in INSTANCES}

    def say(m):
        line = f"[{time.perf_counter() - t0:7.1f}s] {m}"
        log.append(line)
        print(line, flush=True)

    for cid in INSTANCES:
        sp = out / "state" / f"{cid}-fine.json"
        solve, tol = make_solver(cid, gdl)
        state = json.loads(sp.read_text()) if sp.exists() else None
        enums[cid] = (ep.EpsEnumerator(solve, tol.E2, tol.E3, state), sp, tol)
    stops = {c: "not_started" for c in INSTANCES}

    def slot(cid, seconds):
        e, sp, tol = enums[cid]
        end = min(gdl, time.perf_counter() + seconds)
        s0, c0, p0 = e.stats["box_solves"], e.stats["solver_calls"], len(e.points)
        ts = time.perf_counter()
        stop = "complete"
        while e.pending:
            if end - time.perf_counter() <= MARGIN:
                stop = "time_limit"
                break
            e.run(max_box_solves=10, max_seconds=max(0.0, end - time.perf_counter()))
            e.save(sp)
        e.save(sp)
        if stop == "complete" and e.unresolved():
            stop = "unresolved_boxes"
        stops[cid] = stop
        rec = {"allotted_s": round(seconds, 1), "used_s": round(time.perf_counter() - ts, 1), "stop": stop,
               "points": len(e.points), "pending": len(e.pending), "unresolved": len(e.unresolved()),
               "new_points": len(e.points) - p0, "box_solves": e.stats["box_solves"] - s0,
               "solver_calls": e.stats["solver_calls"] - c0}
        rows[cid]["slots"].append(rec)
        say(f"{cid}: {json.dumps(rec)}")

    for p in (1, 2):
        todo = [c for c in INSTANCES if stops[c] not in ("complete", "unresolved_boxes")]
        for i, cid in enumerate(todo):
            left = gdl - time.perf_counter()
            if left <= MARGIN:
                break
            share = left / (len(INSTANCES) - INSTANCES.index(cid)) if p == 1 else left / (len(todo) - i)
            slot(cid, share)
    doc = {"phase": "R6A", "fine_tolerance": tol_info, "expected_fine_definition": EXPECTED_FINE, "budget_s": a.budget,
           "call_limit_s": CALL_LIMIT, "start_margin_s": MARGIN, "wall_s": round(time.perf_counter() - t0, 1),
           "peak_rss_mb": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2**20, 1), "instances": {}}
    for cid, (e, sp, tol) in enums.items():
        doc["instances"][cid] = {"state": str(sp.relative_to(ROOT)), "stop": stops[cid], "complete": e.complete(),
                                 "summary": e.summary(), "slots": rows[cid]["slots"],
                                 "pending_boxes": [list(b) for _, b in sorted(e.pending)],
                                 "unresolved_boxes": [{"box": list(b), "notes": e.done[b].get("notes", [])[-3:]}
                                                      for b in e.unresolved()],
                                 "solve_time_s": e.stats["solve_time_s"]}
    (out / "enumeration.json").write_text(json.dumps(doc, indent=1, default=str) + "\n")
    (out / "enumeration.log").write_text("\n".join(log) + "\n")
    say(f"done; wall {doc['wall_s']} s; peak RSS {doc['peak_rss_mb']} MB")


if __name__ == "__main__":
    main()
