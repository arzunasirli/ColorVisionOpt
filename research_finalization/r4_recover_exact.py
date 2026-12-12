"""R4 recovery driver (project environment): bounded continuation of the K=8 exact-front boxes for flatly-8 and lux-8.

    PYTHONPATH=src:. .venv/bin/python -B -m research_finalization.r4_recover_exact INSTANCE \
        --scratch FILE --seconds 360 --out-dir research_finalization/r4

Reuses, unchanged: math7.pareto_boxes.Enumerator and milp_box_solver, math7.run_part_a (verifier, FALLBACKS), and the
recovery mechanism of math7.followup_darkly8 (DeadlineSolver, aggregated backends, re-opening of UNRESOLVED boxes).
Generalised only in the instance id, input checkpoint and output location. Nothing under math7/ is written.

1. integrity: the scratch checkpoint (R2B continuation copy) must load to the recorded summary and must preserve every
   accepted vector, its witness, and every accepted finished-box record (byte-identical JSON) of math7/state/INSTANCE.json.
2. the scratch file is copied unchanged to OUT/state/INSTANCE.start.json (historical), then continued in OUT/state/INSTANCE.r4.json.
3. UNRESOLVED boxes are re-opened (aggregated threshold rows, presolve on, then off) and queued with the pending boxes;
   the run stops at the wall budget; a checkpoint is written at least every CHUNK seconds.
Completion is only reported if the Enumerator itself reports no pending and no unresolved boxes; certification is separate.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import resource
import shutil
import sys
import time
from collections import Counter
from pathlib import Path

from benchmarks import common
from math7 import followup_darkly8 as fu
from math7 import pareto_boxes as pb
from math7 import run_part_a as A
from triobjective import run_math5 as m5

ROOT = Path(__file__).resolve().parents[1]
EXPECTED = {"flatly-8": {"points": 1229, "pending": 116, "unresolved": 7, "box_solves": 2102,
                         "accepted": {"points": 1175, "pending": 128, "unresolved": 5}},
            "lux-8": {"points": 778, "pending": 143, "unresolved": 14, "box_solves": 1314,
                      "accepted": {"points": 714, "pending": 133, "unresolved": 11}}}
STAGE_LIMIT = 20.0
CHUNK = 30.0
PROTECTED = ("math", "triobjective", "paper", "verification", "experiments", "benchmarks", "external_validation",
             "oled_model", "data", "results", "figures")


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def counts(e):
    return {"points": len(e.points), "pending": len(e.pending), "unresolved": len(e.unresolved()),
            "done_boxes": len(e.done), "box_solves": e.stats["box_solves"]}


def integrity(cid, scratch):
    acc_path = A.STATE / f"{cid}.json"
    acc, st = json.loads(acc_path.read_text()), json.loads(Path(scratch).read_text())
    exp = EXPECTED[cid]
    adone = {tuple(b): json.dumps(r, sort_keys=True) for b, r in acc["done"]}
    sdone = {tuple(b): json.dumps(r, sort_keys=True) for b, r in st["done"]}
    apts = {tuple(v): tuple(a) for v, a in acc["points"]}
    spts = {tuple(v): tuple(a) for v, a in st["points"]}
    case, inst, alpha, held = common.instance(cid)
    bad = sum(m5.vec(m5.verify(case, inst, alpha, held, a, v)) != v for v, a in spts.items())
    vecs = list(spts)
    unres = sum(1 for _, r in st["done"] if r["status"] == "UNRESOLVED")
    out = {"scratch_sha256": sha(scratch), "accepted_sha256": sha(acc_path),
           "scratch_points": len(st["points"]), "scratch_distinct": len(spts), "scratch_pending": len(st["pending"]),
           "scratch_unresolved": unres, "scratch_box_solves": st["stats"]["box_solves"],
           "matches_r2b_record": (len(spts), len(st["pending"]), unres, st["stats"]["box_solves"]) ==
                                 (exp["points"], exp["pending"], exp["unresolved"], exp["box_solves"]),
           "accepted_points": len(apts), "accepted_pending": len(acc["pending"]),
           "accepted_vectors_preserved": all(v in spts for v in apts),
           "accepted_witnesses_preserved": all(spts.get(v) == a for v, a in apts.items()),
           "accepted_finished_box_records_preserved": all(sdone.get(b) == r for b, r in adone.items()),
           "added_vs_accepted": len(set(spts) - set(apts)), "removed_vs_accepted": len(set(apts) - set(spts)),
           "all_witnesses_pass_project_evaluator": bad == 0,
           "mutually_nondominated": not any(m5.dominates(u, v) for u in vecs for v in vecs)}
    out["ok"] = all(out[k] for k in ("matches_r2b_record", "accepted_vectors_preserved", "accepted_witnesses_preserved",
                                     "accepted_finished_box_records_preserved", "all_witnesses_pass_project_evaluator",
                                     "mutually_nondominated")) and out["removed_vs_accepted"] == 0
    return out


def run(cid, scratch, seconds, out_dir):
    out_dir = Path(out_dir).resolve()
    rel = out_dir.relative_to(ROOT).parts if ROOT in out_dir.parents else ()
    if rel and rel[0] in PROTECTED:
        raise SystemExit(f"refusing to write in accepted directory {rel[0]}")
    (out_dir / "state").mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    acc_sha0 = sha(A.STATE / f"{cid}.json")
    integ = integrity(cid, scratch)
    print(json.dumps({"integrity": {k: v for k, v in integ.items()}}), flush=True)
    if not integ["ok"]:
        raise SystemExit("integrity check failed; nothing was run")
    start_copy, work = out_dir / "state" / f"{cid}.start.json", out_dir / "state" / f"{cid}.r4.json"
    if start_copy.exists():
        if sha(start_copy) != integ["scratch_sha256"]:
            raise SystemExit("existing start copy differs from the scratch checkpoint")
    else:
        shutil.copyfile(scratch, start_copy)
    src = work if work.exists() else start_copy       # resume an interrupted R4 run, never restart from the accepted file
    state = json.loads(src.read_text())
    deadline = t0 + seconds
    case, inst, alpha, held = common.instance(cid)
    box_solver = pb.milp_box_solver(
        fu.DeadlineSolver(deadline), inst, A.verifier(case, inst, alpha, held), STAGE_LIMIT,
        fallback_backends=(("aggregated", fu.aggregated_backend(True)),
                           ("aggregated+presolve_off", fu.aggregated_backend(False))))
    e = pb.Enumerator(box_solver, state)
    start_points = {tuple(v) for v, _ in json.loads(start_copy.read_text())["points"]}
    before = counts(e)
    target = list(e.unresolved())
    for b in target:                                    # same re-opening step as math7.followup_darkly8
        del e.done[b]
        e._push(b)
    timeline, stop = [], "time_limit"
    done_before = set(e.done)
    while True:
        left = deadline - time.perf_counter()
        if left <= 0:
            stop = "time_limit"
            break
        stop = e.run(max_seconds=min(CHUNK, left))
        e.save(work)
        c = counts(e)
        timeline.append({"t_s": round(time.perf_counter() - t0, 1), **c})
        print(json.dumps(timeline[-1]), flush=True)
        if stop != "time_limit":
            break
    e.save(work)
    after = counts(e)
    new_records = [r for b, r in e.done.items() if b not in done_before or b in target]
    status = Counter((r["status"], r.get("source", "").split(":")[0]) for r in new_records)
    notes = Counter(n.split(" with ")[0] if " with " in n else n for r in new_records for n in r.get("notes", []))
    fallback = sum(1 for r in new_records if any("certified by fallback" in n for n in r.get("notes", [])))
    res = {"instance": cid, "budget_s": seconds, "wall_s": round(time.perf_counter() - t0, 1), "stop": stop,
           "complete": e.complete(), "integrity": integ, "reopened_unresolved": [list(b) for b in target],
           "before": before, "after": after, "timeline": timeline,
           "new_vectors_this_run": len(set(e.points) - start_points),
           "box_status_counts_new_or_reopened": {f"{k[0]}/{k[1]}": v for k, v in status.items()},
           "boxes_certified_by_aggregated_fallback": fallback,
           "unresolved_notes": dict(Counter(n for b in e.unresolved() for n in e.done[b].get("notes", [])[-1:])),
           "solver_stats": e.stats, "peak_rss_mb": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2**20, 1),
           "accepted_checkpoint_sha256_unchanged": sha(A.STATE / f"{cid}.json") == acc_sha0,
           "start_copy_sha256": sha(start_copy), "r4_state_sha256": sha(work),
           "pending_boxes": [list(b) for _, b in sorted(e.pending)], "unresolved_boxes": [list(b) for b in e.unresolved()]}
    (out_dir / f"{cid}_recovery.json").write_text(json.dumps(res, indent=1, default=str) + "\n")
    print(json.dumps({k: res[k] for k in ("instance", "wall_s", "stop", "complete", "before", "after", "new_vectors_this_run")}, indent=1))
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("instance", choices=sorted(EXPECTED))
    ap.add_argument("--scratch", required=True)
    ap.add_argument("--seconds", type=float, default=360.0)
    ap.add_argument("--out-dir", default=str(ROOT / "research_finalization" / "r4"))
    a = ap.parse_args()
    run(a.instance, a.scratch, a.seconds, a.out_dir)


if __name__ == "__main__":
    main()
