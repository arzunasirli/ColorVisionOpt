"""R6B: bounded EXACT Pareto enumeration for the K=16 instances (darkly-16, flatly-16, lux-16), isolated from accepted artifacts.

    PYTHONPATH=src:. .venv/bin/python -B -m research_finalization.r6b_enumerate --budget 900 --out research_finalization/r6b

Reuses unchanged: math7.pareto_boxes.Enumerator and milp_box_solver (lexicographic max F1, min F2, min F3 per box, independent
evaluator inside every box solve), math7.run_part_a.verifier, math7.followup_darkly8.DeadlineSolver and aggregated_backend (the recovery
mechanism that resolved the K=8 numerical failures). Exact fallback order per stage: default, aggregated rows (presolve on), aggregated rows
(presolve off), presolve off. No new algorithm.

Initialization: EMPTY exact-enumeration state, root box (None, None). A complete fine epsilon-cover is NOT a complete exact front,
and the Enumerator has no warm-start that preserves its coverage invariant (every unexplored vector lies in a pending box), so none is used.

Budget: one pooled enumeration budget. Pass 1 visits darkly-16, flatly-16, lux-16 in order with remaining/(instances not yet visited);
an instance that completes returns its unused time. Pass 2 splits what is left among instances that are not complete. A box is started
only if >= MARGIN seconds remain in the slot; solver calls are capped by the global deadline. Checkpoint at least every CHUNK seconds
or 20 box solves. Stops: complete | time_limit | unresolved_boxes. No automatic extension.
"""
from __future__ import annotations

import argparse
import json
import resource
import time
from collections import Counter
from pathlib import Path

from benchmarks import backends, common
from math7 import pareto_boxes as pb
from math7 import run_part_a as A
from math7.followup_darkly8 import DeadlineSolver, aggregated_backend

ROOT = Path(__file__).resolve().parents[1]
INSTANCES = ("darkly-16", "flatly-16", "lux-16")
STAGE_LIMIT = 20.0
MARGIN = 15.0
CHUNK = 30.0


def make_enumerator(cid, deadline, state):
    case, inst, alpha, held = common.instance(cid)
    solver = pb.milp_box_solver(
        DeadlineSolver(deadline), inst, A.verifier(case, inst, alpha, held), STAGE_LIMIT,
        fallback_backends=(("aggregated", aggregated_backend(True)), ("aggregated+presolve_off", aggregated_backend(False)),
                           ("presolve_off", backends.make_backend(presolve=False))))
    return pb.Enumerator(solver, state)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--budget", type=float, default=900.0)
    ap.add_argument("--out", default=str(ROOT / "research_finalization" / "r6b"))
    a = ap.parse_args()
    out = Path(a.out).resolve()
    if out.name != "r6b" or ROOT not in out.parents:
        raise SystemExit("output must be research_finalization/r6b (isolated)")
    (out / "state").mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    gdl = t0 + a.budget
    log, enums, slots, stops, timeline = [], {}, {c: [] for c in INSTANCES}, {c: "not_started" for c in INSTANCES}, {c: [] for c in INSTANCES}

    def say(m):
        line = f"[{time.perf_counter() - t0:7.1f}s] {m}"
        log.append(line)
        print(line, flush=True)

    for cid in INSTANCES:
        sp = out / "state" / f"{cid}.json"
        enums[cid] = (make_enumerator(cid, gdl, json.loads(sp.read_text()) if sp.exists() else None), sp)

    def slot(cid, seconds):
        e, sp = enums[cid]
        end = min(gdl, time.perf_counter() + seconds)
        c0, s0, p0, ts = e.stats["solver_calls"], e.stats["box_solves"], len(e.points), time.perf_counter()
        stop = "complete"
        while e.pending:
            left = end - time.perf_counter()
            if left <= MARGIN:
                stop = "time_limit"
                break
            e.run(max_box_solves=20, max_seconds=min(CHUNK, left))
            e.save(sp)
            timeline[cid].append({"t_s": round(time.perf_counter() - t0, 1), "points": len(e.points), "pending": len(e.pending),
                                  "unresolved": len(e.unresolved()), "box_solves": e.stats["box_solves"]})
        e.save(sp)
        if stop == "complete" and e.unresolved():
            stop = "unresolved_boxes"
        stops[cid] = stop
        rec = {"allotted_s": round(seconds, 1), "used_s": round(time.perf_counter() - ts, 1), "stop": stop, "points": len(e.points),
               "pending": len(e.pending), "unresolved": len(e.unresolved()), "new_points": len(e.points) - p0,
               "box_solves": e.stats["box_solves"] - s0, "solver_calls": e.stats["solver_calls"] - c0}
        slots[cid].append(rec)
        say(f"{cid}: {json.dumps(rec)}")

    for p in (1, 2):
        todo = [c for c in INSTANCES if stops[c] not in ("complete", "unresolved_boxes")]
        for i, cid in enumerate(todo):
            left = gdl - time.perf_counter()
            if left <= MARGIN:
                break
            slot(cid, left / (len(INSTANCES) - INSTANCES.index(cid)) if p == 1 else left / (len(todo) - i))
    doc = {"phase": "R6B", "budget_s": a.budget, "stage_limit_s": STAGE_LIMIT, "start_margin_s": MARGIN,
           "initialization": "empty exact-enumeration state (root box); no warm start",
           "wall_s": round(time.perf_counter() - t0, 1),
           "peak_rss_mb": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2**20, 1), "instances": {}}
    for cid, (e, sp) in enums.items():
        notes = Counter(n.split(" with ")[0] for b in e.unresolved() for n in e.done[b].get("notes", [])[-1:])
        fb = sum(1 for r in e.done.values() if any("certified by fallback" in n for n in r.get("notes", [])))
        doc["instances"][cid] = {"state": str(sp.relative_to(ROOT)), "stop": stops[cid], "complete": e.complete(), "summary": e.summary(),
                                 "slots": slots[cid], "timeline": timeline[cid], "boxes_certified_by_fallback": fb,
                                 "pending_boxes": len(e.pending), "unresolved_boxes": [list(b) for b in e.unresolved()],
                                 "unresolved_last_notes": dict(notes)}
    (out / "enumeration.json").write_text(json.dumps(doc, indent=1, default=str) + "\n")
    (out / "enumeration.log").write_text("\n".join(log) + "\n")
    say(f"done; wall {doc['wall_s']} s; peak RSS {doc['peak_rss_mb']} MB")


if __name__ == "__main__":
    main()
