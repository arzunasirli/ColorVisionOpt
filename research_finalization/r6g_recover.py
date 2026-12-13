"""R6G part 2/3: targeted recovery of the six UNRESOLVED darkly-16 boxes with the independent CP-SAT lexicographic machinery,
integrated through the unchanged IndexedEnumerator, then the independent global completeness query.

    PYTHONPATH=. math13/.venv/bin/python -B -m research_finalization.r6g_recover --budget 600

* Isolated copy: r6f/state/darkly-16.r6f.json (hash checked against r6f/certificates.json) -> r6g/state/darkly-16.start.json; work file
  r6g/state/darkly-16.r6g.json. The six UNRESOLVED records are removed from `done` and their boxes re-queued through the enumerator's own
  `_push`; nothing else in the state is edited and no vector is inserted by hand.
* Box solver (`cpsat_box_solver`): math13 Model.lex_order((1,2,3), eps2=b2, eps3=b3): max F1, then min F2 at that F1, then min F3 at that
  F1 and F2, each stage required OPTIMAL (CP-SAT integer model, original bounds F2<=b2, F3<=b3), the vector independently verified by
  verify_assignment (two evaluators). INFEASIBLE is returned only if stage 1 of the ORIGINAL bounded problem is proven INFEASIBLE.
  Anything else (not optimal, a later stage infeasible, time) is UNRESOLVED. The same solver handles child boxes the enumerator cannot
  inherit.
* Enumerator: r6e_indexed.IndexedEnumerator, unmodified; box ordering, inheritance and child rules are the Math 7 ones.
* Counterexample loop: if the global query still returns a verified uncovered vector c, the box (c2, c3) is queued in the enumerator
  (its lex optimum is a globally nondominated vector that weakly dominates c, so it is not covered) and the query is repeated.
* Budget: one 600 s budget for recovery + certification of new vectors + global checks. No extension.
"""
from __future__ import annotations

import argparse
import json
import random
import resource
import shutil
import time
from pathlib import Path

from math13.cpsat_model import CERTIFIED, INFEASIBLE, Model, VerificationError, verify_assignment
from math7.pareto_boxes import BoxOutcome, contains
from math7 import pareto_boxes as pb
from research_finalization import r6b_certify as b
from research_finalization import verify_recovered as vr
from research_finalization.r6e_indexed import IndexedEnumerator

ROOT = Path(__file__).resolve().parents[1]
R6F, R6G = ROOT / "research_finalization" / "r6f", ROOT / "research_finalization" / "r6g"
CID = "darkly-16"
STAGE_LIMIT = 60.0
QUERY_LIMIT = 100.0
LOO_LIMIT = 40.0
LOO_SAMPLE = 4
PER_CALL = 30.0
RECOVERY_END = 330.0        # s from start: recovery of the six boxes and their children stops here
LOOP_RESERVE = 170.0        # a counterexample-driven round starts only if this much time remains (global query + control)
PRIOR = ("research_finalization/r6g/closure.json", "research_finalization/r6f/certificates.json",
         "research_finalization/r6c/certificates.json", "research_finalization/r6b/certificates.json", *b.EARLIER)


def cpsat_box_solver(M, deadline):
    def solve(b2, b3):
        t = time.perf_counter()
        try:
            rec = M.lex_order((1, 2, 3), eps2=b2, eps3=b3, time_limit=STAGE_LIMIT, deadline=deadline)
        except (RuntimeError, VerificationError) as e:
            return BoxOutcome(pb.UNRESOLVED, calls=1, runtime_s=time.perf_counter() - t, notes=[f"CP-SAT {type(e).__name__}: {str(e)[:120]}"])
        note = f"CP-SAT lex {rec.raw_statuses}" + (f" ({rec.note})" if rec.note else "")
        if rec.status == CERTIFIED and contains((b2, b3), rec.vector):
            return BoxOutcome(pb.CERTIFIED, tuple(rec.vector), tuple(rec.assignment), len(rec.raw_statuses), rec.runtime_s, [note])
        if rec.status == INFEASIBLE:
            return BoxOutcome(pb.INFEASIBLE, calls=len(rec.raw_statuses), runtime_s=rec.runtime_s, notes=[note])
        return BoxOutcome(pb.UNRESOLVED, calls=len(rec.raw_statuses), runtime_s=rec.runtime_s, notes=[note])
    return solve


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--budget", type=float, default=600.0)
    a = ap.parse_args()
    t0 = time.perf_counter()
    deadline = t0 + a.budget
    lines = []

    def log(m):
        line = f"[{time.perf_counter() - t0:6.1f}s] {m}"
        lines.append(line)
        print(line, flush=True)

    fcert = json.loads((R6F / "certificates.json").read_text())["instances"][CID]
    src = ROOT / fcert["state"]
    if vr.sha256(src) != fcert["state_sha256"]:
        raise SystemExit("R6F darkly checkpoint does not match its certificate; nothing was run")
    start, work = R6G / "state" / f"{CID}.start.json", R6G / "state" / f"{CID}.r6g.json"
    if not start.exists():
        shutil.copyfile(src, start)
    assert vr.sha256(start) == fcert["state_sha256"]
    raw = vr.load_raw(CID)
    M = Model(raw)
    st = json.loads((work if work.exists() else start).read_text())
    e = IndexedEnumerator(cpsat_box_solver(M, deadline), st)
    start_pts = {tuple(v): tuple(w) for v, w in json.loads(start.read_text())["points"]}
    unres = sorted(e.unresolved(), key=pb.order)
    old = {list(bx).__repr__(): e.done[bx] for bx in unres}
    log(f"start: {len(e.points)} vectors, pending {len(e.pending)}, unresolved {len(unres)}: {unres}")
    for bx in unres:
        del e.done[bx]
        e._push(bx)
    before = {"points": len(e.points), "pending": len(e.pending), "done_boxes": len(e.done)}
    n0 = {k: e.stats[k] for k in ("box_solves", "solver_calls", "inherited", "inherited_infeasible")}
    step_log = []

    def run_until(end):
        while e.pending and time.perf_counter() < end - 1:
            top = e.pending[0][1]
            t = time.perf_counter()
            p0, s0 = len(e.points), e.stats["box_solves"]
            e.step()
            rec = e.done.get(top)
            if e.stats["box_solves"] != s0 or top in unres:
                step_log.append({"box": list(top), "status": rec["status"] if rec else "REQUEUED", "source": rec.get("source") if rec else None,
                                 "vector": rec.get("vector") if rec else None, "new_vector": len(e.points) > p0,
                                 "notes": rec.get("notes") if rec else None, "s": round(time.perf_counter() - t, 2)})
            if rec and rec["status"] == pb.UNRESOLVED:
                log(f"box {top} UNRESOLVED again: {rec.get('notes')}")
                # leave it unresolved (never dropped); continue with the rest of the queue
            if len(step_log) % 10 == 0:
                e.save(work)
        e.save(work)

    run_until(t0 + RECOVERY_END)
    log(f"recovery stop: pending {len(e.pending)}, unresolved {len(e.unresolved())}, vectors {len(e.points)} (+{len(e.points) - before['points']})")
    for bx in unres:
        r = e.done.get(bx)
        log(f"  six-box {bx}: {r['status'] if r else 'pending'} {r.get('source') if r else ''} {r.get('vector') if r else ''}")

    # ---- certification of new vectors and global query (loop while a verified counterexample remains) -------------
    prior = set()
    for rel in PRIOR:
        p = ROOT / rel
        if p.exists():
            b.collect_verified(json.loads(p.read_text()), CID, prior)
    new_records, rounds, status_hist = [], [], []
    certified_new = set()

    def certify_new():
        pts = {tuple(v): tuple(w) for v, w in e.points.items()}
        todo = [v for v in sorted(pts, key=lambda v: (-v[0], v[1], v[2])) if v not in prior and v not in certified_new]
        for v in todo:
            if time.perf_counter() >= deadline - 2:
                break
            r = vr.classify(raw, M, v, pts[v], per_call=PER_CALL, deadline=deadline)
            new_records.append(r)
            if r["verified"]:
                certified_new.add(v)
        return pts

    def vectors():
        pts = {tuple(v): tuple(w) for v, w in e.points.items()}
        return sorted(pts, key=lambda v: (-v[0], v[1], v[2])), pts

    q = None
    while True:
        pts = certify_new()
        vecs, pts = vectors()
        bad = sum(1 for v in vecs if not _attests(raw, M, pts[v], v))
        mutual = not any(b.weakly_dominates(u, v) for u in vecs for v in vecs if u != v)
        if bad or not mutual:
            log(f"candidate set invalid (witness failures {bad}, mutually nondominated {mutual}); no query")
            q = {"status": "NOT_RUN"}
            break
        q = b.global_query(M, vecs, min(QUERY_LIMIT, max(1.0, deadline - time.perf_counter())), deadline)
        rounds.append({"t_s": round(time.perf_counter() - t0, 1), "vectors": len(vecs), "pending": len(e.pending), "unresolved": len(e.unresolved()),
                       "query": {k: q[k] for k in ("status", "raw_statuses", "runtime_s", "counterexample", "counterexample_weakly_dominated_by_a_member") if k in q}})
        log(f"global query on {len(vecs)} vectors: {q['status']} {q['raw_statuses']} {q['runtime_s']}s counterexample {q.get('counterexample')}")
        if q["status"] != CERTIFIED or q.get("counterexample_weakly_dominated_by_a_member") is not False:
            break
        if deadline - time.perf_counter() < LOOP_RESERVE:
            log("remaining budget below the loop reserve; stopping with the verified counterexample")
            break
        c = q["counterexample"]
        box = (c[1], c[2])
        if box in e.done:
            log(f"counterexample box {box} is already finished ({e.done[box]['status']}); anomaly, loop stopped")
            rounds[-1]["anomaly"] = "counterexample box already in done"
            break
        e._push(box)
        log(f"queued box {box} from the verified counterexample {c}")
        run_until(min(deadline - 120.0, time.perf_counter() + 150.0))
    vecs, pts = vectors()

    loo = None
    if q["status"] == INFEASIBLE:
        rows = []
        for k in random.Random(0).sample(range(len(vecs)), min(LOO_SAMPLE, len(vecs))):
            r = b.global_query(M, vecs[:k] + vecs[k + 1:], min(LOO_LIMIT, max(1.0, deadline - time.perf_counter())), deadline)
            drop = vecs[k]
            if r["status"] == CERTIFIED:
                ok = b.weakly_dominates(drop, tuple(r["counterexample"])) and not r["counterexample_weakly_dominated_by_a_member"]
                rows.append({"removed": list(drop), "verdict": "COUNTEREXAMPLE", "verified": bool(ok)})
            elif r["status"] == INFEASIBLE:
                rows.append({"removed": list(drop), "verdict": "REDUNDANT_REPRESENTATIVE", "verified": True})
            else:
                rows.append({"removed": list(drop), "verdict": "UNRESOLVED", "verified": False})
        loo = {"sampled": len(rows), "rows": rows, "counterexamples": sum(x["verdict"] == "COUNTEREXAMPLE" for x in rows),
               "unresolved": sum(x["verdict"] == "UNRESOLVED" for x in rows),
               "pass": all(x["verified"] for x in rows) and any(x["verdict"] == "COUNTEREXAMPLE" for x in rows)}
        log(f"leave-one-out: {loo['counterexamples']} counterexamples of {loo['sampled']}, pass={loo['pass']}")

    verified_all = prior | certified_new
    unchecked = [list(v) for v in vecs if v not in verified_all]
    dominated = sum(bool(r.get("dominated")) for r in new_records)
    unresolved_checks = sum(bool(r["unresolved"]) for r in new_records)
    all_ok = not unchecked and not dominated and not unresolved_checks
    infeasible = q["status"] == INFEASIBLE
    if infeasible and all_ok and loo and loo["pass"]:
        label = "complete independently certified front (encoded Pareto)"
    elif infeasible:
        label = "complete by global query; individual checks or negative control incomplete"
    elif all_ok and q["status"] == CERTIFIED:
        label = "certified partial front (a verified feasible counterexample shows it is incomplete)"
    elif all_ok:
        label = "certified partial front (completeness unverified)"
    else:
        label = "partial front; individual checks incomplete"
    pres = all(v in pts and pts[v] == w for v, w in start_pts.items())
    final_unres = [list(x) for x in e.unresolved()]
    doc = {"phase": "R6G-recovery", "budget_s": a.budget, "instance": CID, "wall_s": round(time.perf_counter() - t0, 1),
           "peak_rss_mb": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2**20, 1),
           "r6f_state_sha256": fcert["state_sha256"], "state": str(work.relative_to(ROOT)), "state_sha256": vr.sha256(work),
           "six_boxes": [{"box": list(bx), "r6f_record": old[list(bx).__repr__()], "r6g_record": e.done.get(bx)} for bx in unres],
           "before": before, "after": {"points": len(e.points), "pending": len(e.pending), "unresolved": len(final_unres), "done_boxes": len(e.done)},
           "stats_delta": {k: e.stats[k] - n0[k] for k in n0}, "solve_time_cumulative_s": e.stats["solve_time_s"],
           "recovery_steps": step_log, "r6f_vectors_and_witnesses_preserved": bool(pres), "index_final": e.index.size(),
           "complete_milp_checkpoint_flag": e.complete(), "unresolved_boxes": final_unres,
           "new_vectors": [list(v) for v in vecs if v not in start_pts], "global_rounds": rounds, "global_query": q, "leave_one_out": loo,
           "independent_completeness": bool(infeasible), "individual_certification": {
               "vectors": len(vecs), "reused_by_identity": sum(1 for v in vecs if v in prior), "newly_checked": len(new_records),
               "newly_verified": sum(bool(r["verified"]) for r in new_records), "dominated": dominated, "unresolved_checks": unresolved_checks,
               "verified_total": sum(1 for v in vecs if v in verified_all), "unchecked": len(unchecked), "unchecked_vectors": unchecked,
               "records": new_records}, "label": label}
    (R6G / "recovery.json").write_text(json.dumps(doc, indent=1, default=str) + "\n")
    (R6G / "recovery.log").write_text("\n".join(lines) + "\n")
    log(f"label: {label}; wall {doc['wall_s']} s; peak RSS {doc['peak_rss_mb']} MB")


def _attests(raw, M, names, v):
    try:
        verify_assignment(raw, M.inst, names, claimed=v)
        return True
    except (VerificationError, KeyError, ValueError):
        return False


if __name__ == "__main__":
    main()
