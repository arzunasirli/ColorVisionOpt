"""R2B: bounded checkpoint-continuation checks for matrix rows 6 and 7, on ISOLATED COPIES of accepted checkpoints.

    PYTHONPATH=src:. .venv/bin/python -B -m research_finalization.continuation_check --scratch DIR --out FILE \
        [--row6-seconds 90] [--row7-seconds 75]

This is a continuation test, not a fresh reproduction and not an attempt to finish any front or cover. For each
checkpoint it (1) loads the accepted state and checks its summary against the accepted counts, (2) runs at most a few
dozen boxes under a hard wall limit on a COPY, (3) proves that every accepted point, witness and finished-box record is
unchanged, (4) re-verifies all new points with the project's independent evaluator (m5.verify), (5) checks mutual
nondominance, and (6) reloads the saved copy and confirms the round trip. For epsilon-covers it also runs the existing
Theorem-4 residual check (known vectors left uncovered must lie inside open boxes).
Refuses a scratch directory inside the repository. Never writes to accepted state directories.
"""

from __future__ import annotations

import argparse
import json
import resource
import shutil
import sys
import time
from pathlib import Path

from benchmarks import common
from math7 import pareto_boxes as pb
from math7 import run_part_a as A7
from math10 import eps_pareto as ep
from math10 import run_math10 as r10
from math10b import recover as rec
from triobjective import run_math5 as m5

ROOT = Path(__file__).resolve().parents[1]
ROW6 = {"flatly-8": {"points": 1175, "pending": 128, "unresolved": 5, "box_solves": 2000},
        "lux-8": {"points": 714, "pending": 133, "unresolved": 11, "box_solves": 1196}}
ROW7 = {("flatly-16", "medium"): {"points": 183, "pending": 49, "unresolved": 0},
        ("lux-16", "medium"): {"points": 149, "pending": 53, "unresolved": 0}}


def snapshot(e):
    return {"points": dict(e.points), "done": {b: json.dumps(r, sort_keys=True) for b, r in e.done.items()}}


def audit(cid, e, before, accepted_state_text, saved_path, cls, make):
    case, inst, alpha, held = common.instance(cid)
    kept = all(v in e.points and e.points[v] == a for v, a in before["points"].items())
    unchanged = all(b in e.done and json.dumps(e.done[b], sort_keys=True) == r for b, r in before["done"].items())
    new = [v for v in e.points if v not in before["points"]]
    reverified = all(m5.vec(m5.verify(case, inst, alpha, held, tuple(e.points[v]), tuple(v))) == tuple(v) for v in new)
    old_reverified = all(m5.vec(m5.verify(case, inst, alpha, held, tuple(a), tuple(v))) == tuple(v)
                         for v, a in before["points"].items())
    vecs = list(e.points)
    nondom = not any(m5.dominates(u, v) for u in vecs for v in vecs)
    e2 = make(json.loads(saved_path.read_text()))
    roundtrip = (e2.summary() == e.summary()) and set(e2.points) == set(e.points)
    return {"accepted_points_and_witnesses_retained": kept, "accepted_box_records_unchanged": unchanged,
            "accepted_witnesses_reverified": old_reverified, "new_points": len(new), "new_points_reverified": reverified,
            "mutually_nondominated": nondom, "checkpoint_roundtrip": roundtrip}


def row6(cid, scratch, seconds, max_solves):
    case, inst, alpha, held = common.instance(cid)
    src = ROOT / "math7" / "state" / f"{cid}.json"
    dst = scratch / f"{cid}.json"
    shutil.copyfile(src, dst)
    text = src.read_text()
    solve = A7.milp_solver(case, inst, alpha, held)
    e = pb.Enumerator(solve, json.loads(text))
    s0 = e.summary()
    exp = ROW6[cid]
    loaded_ok = (s0["points"], s0["pending_boxes"], s0["unresolved_boxes"], s0["box_solves"]) == \
        (exp["points"], exp["pending"], exp["unresolved"], exp["box_solves"])
    before = snapshot(e)
    t0 = time.perf_counter()
    stop = e.run(max_box_solves=max_solves, max_seconds=seconds, checkpoint=dst)
    e.save(dst)
    wall = time.perf_counter() - t0
    out = {"instance": cid, "kind": "continuation_on_copy", "loaded_summary_matches_accepted": loaded_ok,
           "accepted": exp, "before": {k: s0[k] for k in ("points", "pending_boxes", "unresolved_boxes", "box_solves")},
           "stop": stop, "wall_s": round(wall, 1), "limits": {"max_box_solves": max_solves, "max_seconds": seconds}}
    s1 = e.summary()
    out["after"] = {k: s1[k] for k in ("points", "pending_boxes", "unresolved_boxes", "box_solves")}
    out["new_box_solves"] = s1["box_solves"] - s0["box_solves"]
    out["complete"] = e.complete()
    out.update(audit(cid, e, before, text, dst, pb.Enumerator, lambda st: pb.Enumerator(solve, st)))
    out["accepted_file_sha256_unchanged"] = src.read_text() == text
    return out


def row7(cid, tname, scratch, seconds):
    src = ROOT / "math10b" / "state" / f"{cid}-{tname}.recovery.json"
    text = src.read_text()
    rec.STATE = scratch                              # redirect: resume() reads/writes only the scratch copy
    dst = scratch / src.name
    shutil.copyfile(src, dst)
    exp = ROW7[(cid, tname)]
    tol = ep.tolerance(tname)
    lv = r10.levels_raw(cid)
    st0 = json.loads(text)
    e0 = ep.EpsEnumerator(lambda *a: None, tol.E2, tol.E3, st0)
    s0 = e0.summary()
    loaded_ok = (s0["points"], s0["pending_boxes"], s0["unresolved_boxes"]) == (exp["points"], exp["pending"], exp["unresolved"])
    resid0 = rec.residual_check(cid, tname, e0)
    before = snapshot(e0)
    clock = rec.Clock()
    clock.deadline = clock.start + seconds + rec.MARGIN
    t0 = time.perf_counter()
    e, row = rec.resume(cid, tname, clock, time.perf_counter() + seconds + rec.MARGIN)
    wall = time.perf_counter() - t0
    s1 = e.summary()
    out = {"instance": cid, "tolerance": tname, "kind": "continuation_on_copy", "loaded_summary_matches_accepted": loaded_ok,
           "accepted": exp, "before": {k: s0[k] for k in ("points", "pending_boxes", "unresolved_boxes")},
           "after": {k: s1[k] for k in ("points", "pending_boxes", "unresolved_boxes")}, "stop": row["stop"],
           "wall_s": round(wall, 1), "complete_cover": e.complete(), "residual_before": resid0}
    out["residual_after_theorem4"] = rec.residual_check(cid, tname, e)          # raises if Theorem 4 is violated
    out.update(audit(cid, e, before, text, dst, ep.EpsEnumerator, lambda st: ep.EpsEnumerator(lambda *a: None, tol.E2, tol.E3, st)))
    out["accepted_file_unchanged"] = src.read_text() == text
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scratch", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--row6-seconds", type=float, default=90)
    ap.add_argument("--row6-solves", type=int, default=150)
    ap.add_argument("--row7-seconds", type=float, default=75)
    a = ap.parse_args()
    scratch = Path(a.scratch).resolve()
    if ROOT in scratch.parents or scratch == ROOT:
        sys.exit("refusing: scratch directory must be outside the repository")
    scratch.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    doc = {"note": "continuation checks on copies; not fresh reproductions; no front or cover was completed", "row6": [], "row7": []}
    for cid in ROW6:
        doc["row6"].append(row6(cid, scratch, a.row6_seconds, a.row6_solves))
        print(json.dumps(doc["row6"][-1])[:600], flush=True)
    for (cid, tname) in ROW7:
        doc["row7"].append(row7(cid, tname, scratch, a.row7_seconds))
        print(json.dumps(doc["row7"][-1])[:600], flush=True)
    doc["wall_s"] = round(time.perf_counter() - t0, 1)
    doc["peak_rss_mb"] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2**20, 1)
    Path(a.out).write_text(json.dumps(doc, indent=1, default=str) + "\n")
    ok = all(r["accepted_points_and_witnesses_retained"] and r["accepted_box_records_unchanged"] and r["new_points_reverified"]
             and r["mutually_nondominated"] and r["checkpoint_roundtrip"] and r["loaded_summary_matches_accepted"]
             for r in doc["row6"] + doc["row7"])
    print("ALL CHECKS PASS" if ok else "CHECK FAILED", f"wall {doc['wall_s']} s, peak RSS {doc['peak_rss_mb']} MB")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
