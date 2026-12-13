"""Math 10B: targeted recovery of the four unresolved Math 10 boxes and resumption (strict 300 s).

    PYTHONPATH=src .venv/bin/python -B -m math10b.recover

1. Diagnose each unresolved box stage by stage with the accepted Math 10 representative definition
   (unchanged objectives, tolerances and constraints), recording every solver call's raw status,
   normalized status and notes, first with the original default backend and then with exact
   variants: presolve off, presolve off + exact coefficient reduction, Math 7 aggregated conflict
   rows (presolve on/off) and, for separation stages, the marginal MILP.
2. Resume the affected checkpoints from copies (originals untouched), coarse first, then medium.
   A box is started only if at least MARGIN seconds remain, so no box is cut short by the deadline.
3. Verify representatives (inside the box solver), Theorem 4 residual coverage of known vectors,
   and recompute the affected comparison metrics.
"""

from __future__ import annotations

import csv
import json
import shutil
import time
from pathlib import Path

from benchmarks import backends, common
from math10 import eps_pareto as ep
from math10 import run_math10 as r10
from math7 import pareto_boxes as pb
from math7 import run_part_a as A7
from math7.followup_darkly8 import DeadlineSolver, aggregated_backend
from solver_prototype import milp_prototype as solver

HERE = Path(__file__).resolve().parent
RES, STATE = HERE / "results", HERE / "state"
BUDGET = 300.0
CALL_LIMIT = 10.0
MARGIN = 15.0
RUNS = [("flatly-16", "coarse"), ("lux-16", "coarse"), ("flatly-16", "medium"), ("lux-16", "medium")]


def variants():
    return (("presolve_off", backends.make_backend(presolve=False)),
            ("presolve_off+exact_reduction", backends.make_backend(presolve=False, reduce_coefficients=True)),
            ("aggregated", aggregated_backend(True)),
            ("aggregated+presolve_off", aggregated_backend(False)))


class Clock:
    def __init__(self):
        self.start = time.perf_counter()
        self.deadline = self.start + BUDGET

    def left(self):
        return self.deadline - time.perf_counter()

    def elapsed(self):
        return time.perf_counter() - self.start


def scalar_info(r):
    return {"status": r.status, "incumbent": r.incumbent, "bound": r.bound, "calls": len(r.solves),
            "raw_statuses": [s.raw_status for s in r.solves], "per_call_status": [s.status for s in r.solves],
            "notes": sorted({n for s in r.solves for n in s.notes} | set(r.notes)), "runtime_s": r.runtime}


def diagnose(cid, tname, box, clock):
    """Stage-by-stage replay of the representative for one box, per backend."""
    _, inst, _, _ = common.instance(cid)
    lv = r10.levels_raw(cid)
    tol = ep.tolerance(tname)
    slv = DeadlineSolver(clock.deadline)
    b2, b3 = box
    out = []
    for name, be in (("default", None),) + variants():
        if clock.left() <= MARGIN:
            out.append({"backend": name, "status": "NOT_RUN"})
            continue
        rec = {"backend": name}
        s1 = slv.METHODS["threshold"](inst, b2, b3, CALL_LIMIT, be)
        rec["stage1"] = scalar_info(s1)
        if s1.status == solver.OPTIMAL:
            tau = ep.threshold_rank(lv, s1.incumbent, tol.eps1)
            s2 = slv.minimize_cost(inst, 1, 0, b2, b3, tau, CALL_LIMIT, be)
            rec["stage2"] = scalar_info(s2)
            if s2.status == solver.OPTIMAL:
                s3 = slv.minimize_cost(inst, 0, 1, s2.incumbent, b3, tau, CALL_LIMIT, be)
                rec["stage3"] = scalar_info(s3)
                if s3.status == solver.OPTIMAL:
                    s4 = slv.METHODS["threshold"](inst, s2.incumbent, s3.incumbent, CALL_LIMIT, be)
                    rec["stage4"] = scalar_info(s4)
                    if s4.status == solver.OPTIMAL:
                        rec["vector"] = list(s4.objectives)
        rec["certified"] = "vector" in rec
        out.append(rec)
    return out


def resume(cid, tname, clock, budget_end):
    """Re-open the unresolved box in a copy of the accepted checkpoint and continue enumeration."""
    src = r10.STATE / f"{cid}-{tname}.json"
    dst = STATE / f"{cid}-{tname}.recovery.json"
    if not dst.exists():
        shutil.copyfile(src, dst)
    case, inst, alpha, held = common.instance(cid)
    tol = ep.tolerance(tname)
    solve = ep.milp_eps_solver(DeadlineSolver(clock.deadline), inst, r10.levels_raw(cid), tol.eps1,
                               A7.verifier(case, inst, alpha, held), CALL_LIMIT, variants())
    e = ep.EpsEnumerator(solve, tol.E2, tol.E3, json.loads(dst.read_text()))
    reopened = e.unresolved()
    for b in reopened:
        del e.done[b]
        e._push(b)
    before = {"points": len(e.points), "pending": len(e.pending), "box_solves": e.stats["box_solves"]}
    steps, stop = 0, "complete"
    while e.pending:
        if min(clock.left(), budget_end - time.perf_counter()) <= MARGIN:
            stop = "time_limit"
            break
        e.step()
        steps += 1
        if steps % 5 == 0:
            e.save(dst)
    e.save(dst)
    if stop == "complete" and e.unresolved():
        stop = "unresolved_boxes"
    return e, {"instance": cid, "tolerance": tname, "reopened_boxes": json.dumps([list(b) for b in reopened]),
               "stop": stop, "certified_complete_coverage": e.complete(),
               "points_before": before["points"], "points_after": len(e.points),
               "pending_before": before["pending"], "pending_after": len(e.pending),
               "unresolved_after": len(e.unresolved()), "new_box_solves": e.stats["box_solves"] - before["box_solves"],
               "unresolved_after_detail": json.dumps({str(list(b)): e.done[b].get("notes") for b in e.unresolved()}),
               "representative_vectors": json.dumps(sorted(map(list, e.points)))}


def residual_check(cid, tname, e):
    refs, _ = r10.references(cid)
    lv = r10.levels_raw(cid)
    tol = ep.tolerance(tname)
    known = set(refs["phase4c_reference"]) | set(refs["math5_sampled"]) | set(refs.get("math7", []))
    open_boxes = [b for _, b in e.pending] + e.unresolved()
    uncovered = [n for n in known if not any(ep.covers(r, n, lv, tol) for r in e.points)]
    outside = [n for n in uncovered if not any(pb.contains(b, n) for b in open_boxes)]
    if outside:
        raise ValueError(f"Theorem 4 violated for {cid} {tname}")
    return {"known_vectors": len(known), "known_uncovered": len(uncovered), "uncovered_outside_open_boxes": len(outside),
            "open_boxes": len(open_boxes)}


def write_csv(name, rows):
    with (RES / name).open("w", newline="") as handle:
        w = csv.DictWriter(handle, fieldnames=list(dict.fromkeys(k for r in rows for k in r)))
        w.writeheader()
        w.writerows(rows)


def run():
    RES.mkdir(parents=True, exist_ok=True)
    STATE.mkdir(parents=True, exist_ok=True)
    clock = Clock()
    diagnostics = {}
    for cid, tname in RUNS:
        st = json.loads((r10.STATE / f"{cid}-{tname}.json").read_text())
        for b, r in st["done"]:
            if r["status"] == pb.UNRESOLVED:
                diagnostics[f"{cid}-{tname}:{b}"] = {"original_notes": r["notes"], "replay": diagnose(cid, tname, tuple(b), clock)}
        print(f"[{clock.elapsed():6.1f}s] diagnosed {cid} {tname}", flush=True)
    (RES / "diagnostics.json").write_text(json.dumps(diagnostics, indent=1) + "\n")
    rows = []
    for i, (cid, tname) in enumerate(RUNS):
        # Equal share of what remains across the runs still to go (coarse first).
        end = time.perf_counter() + clock.left() / (len(RUNS) - i)
        e, row = resume(cid, tname, clock, end)
        row.update(residual_check(cid, tname, e))
        rows.append(row)
        print(f"[{clock.elapsed():6.1f}s] {cid} {tname}: {row['stop']}, points {row['points_before']}->{row['points_after']}, "
              f"pending {row['pending_before']}->{row['pending_after']}, unresolved {row['unresolved_after']}", flush=True)
    write_csv("recovery_runs.csv", rows)
    wall = clock.elapsed()
    comparison(rows)
    meta = {"budget_s": BUDGET, "experiment_wall_s": wall, "call_limit_s": CALL_LIMIT, "start_margin_s": MARGIN,
            "independent_solver": "not available: OR-Tools CP-SAT, SCIP, CBC not installed; no new dependencies installed",
            "inputs_sha256": {f"math10/state/{c}-{t}.json": r10.m5.sha256(r10.STATE / f"{c}-{t}.json") for c, t in RUNS}}
    (RES / "meta.json").write_text(json.dumps(meta, indent=1) + "\n")
    print(f"total {wall:.1f}s of {BUDGET}s", flush=True)


def comparison(rows):
    """Recompute the affected Math 10 comparison metrics (flatly-16 and lux-16 epsilon sets only)."""
    out = []
    for row in rows:
        cid = row["instance"]
        refs, ref_json = r10.references(cid)
        lv = r10.levels_raw(cid)
        env = ep.envelope(ref_json, lv)
        ref_norm = ep.normalize(ep.physical(refs["phase4c_reference"], lv), env)
        vecs = [tuple(v) for v in json.loads(row["representative_vectors"])]
        out.append({"instance": cid, "set": f"eps_{row['tolerance']}_recovered", "certified_complete": row["certified_complete_coverage"],
                    **r10.metrics(vecs, cid, env, ref_norm)})
    write_csv("comparison_affected.csv", out)


if __name__ == "__main__":
    from math7.pin_guard import require_scratch
    require_scratch("math10b.recover")   # rewrites math10b/state recovery checkpoints and math10b/results
    run()
