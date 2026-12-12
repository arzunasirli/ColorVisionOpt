"""R6C: final bounded continuation of the K=16 exact enumerations from the certified R6B checkpoints.

    PYTHONPATH=src:. .venv/bin/python -B -m research_finalization.r6c_enumerate --budget 1800 --out research_finalization/r6c

Reuses unchanged r6b_enumerate.make_enumerator (Math 7 Enumerator + milp_box_solver; fallbacks: aggregated rows with presolve on/off,
presolve off; independent evaluator inside every box solve). No new algorithm, no warm start.

1. Integrity before anything runs: each R6B checkpoint must match the SHA-256 recorded in r6b/certificates.json; the R6B files are copied
   byte for byte to r6c/state/ID.start.json (historical, never changed) and the continuation works on r6c/state/ID.r6c.json.
2. The resumed state must reload to the R6B counts (points, pending, unresolved) before the first new box is solved.
3. Budget: one pooled budget. Round 1 gives each instance the same base slice (darkly, flatly, lux in that order). Later rounds scale each
   instance's slice by its measured progress in its previous slice (pending boxes closed per second), clipped to [0.5, 2] x base so every
   unfinished instance keeps an execution opportunity; slices never exceed the remaining budget. An instance that completes leaves the
   rotation and its time goes to the others. A box is only started if >= MARGIN seconds remain in the slice; solver calls are capped by the
   global deadline. Checkpoints at least every 30 s. No automatic extension.
Completion is reported only if the Enumerator reports no pending and no unresolved boxes; completeness is certified separately by r6c_certify.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import resource
import shutil
import time
from collections import Counter
from pathlib import Path

from research_finalization.r6b_enumerate import CHUNK, INSTANCES, MARGIN, make_enumerator

ROOT = Path(__file__).resolve().parents[1]
R6B = ROOT / "research_finalization" / "r6b"
BASE_SLICE = 150.0


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def counts(e):
    return {"points": len(e.points), "pending": len(e.pending), "unresolved": len(e.unresolved()), "done_boxes": len(e.done),
            "box_solves": e.stats["box_solves"], "solver_calls": e.stats["solver_calls"]}


def integrity(cid, cert):
    rec = cert["instances"][cid]
    src = ROOT / rec["state"]
    st = json.loads(src.read_text())
    ok_hash = sha(src) == rec["state_sha256"]
    return {"state": rec["state"], "sha256": sha(src), "recorded_sha256": rec["state_sha256"], "sha256_matches_r6b_certificate": ok_hash,
            "points": len(st["points"]), "pending": len(st["pending"]),
            "unresolved": sum(1 for _, r in st["done"] if r["status"] == "UNRESOLVED"),
            "r6b_vectors_certified": rec["individual_certification"]["verified_total"],
            "counts_match_r6b_certificate": len(st["points"]) == rec["vectors"] and rec["individual_certification"]["unchecked"] == 0}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--budget", type=float, default=1800.0)
    ap.add_argument("--out", default=str(ROOT / "research_finalization" / "r6c"))
    a = ap.parse_args()
    out = Path(a.out).resolve()
    if out.name != "r6c" or ROOT not in out.parents:
        raise SystemExit("output must be research_finalization/r6c (isolated)")
    (out / "state").mkdir(parents=True, exist_ok=True)
    cert = json.loads((R6B / "certificates.json").read_text())
    integ = {c: integrity(c, cert) for c in INSTANCES}
    for c, i in integ.items():
        print(json.dumps({c: i}), flush=True)
        if not (i["sha256_matches_r6b_certificate"] and i["counts_match_r6b_certificate"]):
            raise SystemExit(f"{c}: R6B checkpoint does not match its certificate; nothing was run")
    t0 = time.perf_counter()
    gdl = t0 + a.budget
    log, enums, slots, timeline = [], {}, {c: [] for c in INSTANCES}, {c: [] for c in INSTANCES}
    stops = {c: "not_started" for c in INSTANCES}
    before, start_vecs = {}, {}

    def say(m):
        line = f"[{time.perf_counter() - t0:7.1f}s] {m}"
        log.append(line)
        print(line, flush=True)

    for cid in INSTANCES:
        src = ROOT / integ[cid]["state"]
        start, work = out / "state" / f"{cid}.start.json", out / "state" / f"{cid}.r6c.json"
        if start.exists():
            if sha(start) != integ[cid]["sha256"]:
                raise SystemExit(f"{cid}: existing start copy differs from the R6B checkpoint")
        else:
            shutil.copyfile(src, start)
        st = json.loads((work if work.exists() else start).read_text())
        e = make_enumerator(cid, gdl, st)
        before[cid] = counts(e) if not work.exists() else {k: integ[cid][k] for k in ("points", "pending", "unresolved")}
        start_vecs[cid] = {tuple(v): tuple(w) for v, w in json.loads(start.read_text())["points"]}
        if not work.exists() and (before[cid]["points"], before[cid]["pending"], before[cid]["unresolved"]) != \
                (integ[cid]["points"], integ[cid]["pending"], integ[cid]["unresolved"]):
            raise SystemExit(f"{cid}: reloaded state differs from the R6B counts")
        enums[cid] = (e, work)

    def slot(cid, seconds):
        e, work = enums[cid]
        end = min(gdl, time.perf_counter() + seconds)
        p0, pend0, s0, c0, ts = len(e.points), len(e.pending), e.stats["box_solves"], e.stats["solver_calls"], time.perf_counter()
        stop = "complete"
        while e.pending:
            left = end - time.perf_counter()
            if left <= MARGIN:
                stop = "time_limit"
                break
            e.run(max_box_solves=20, max_seconds=min(CHUNK, left))
            e.save(work)
            timeline[cid].append({"t_s": round(time.perf_counter() - t0, 1), "points": len(e.points), "pending": len(e.pending),
                                  "unresolved": len(e.unresolved()), "box_solves": e.stats["box_solves"]})
        e.save(work)
        if stop == "complete" and e.unresolved():
            stop = "unresolved_boxes"
        stops[cid] = stop
        used = time.perf_counter() - ts
        rec = {"allotted_s": round(seconds, 1), "used_s": round(used, 1), "stop": stop, "points": len(e.points), "pending": len(e.pending),
               "unresolved": len(e.unresolved()), "new_points": len(e.points) - p0, "pending_closed_net": pend0 - len(e.pending),
               "box_solves": e.stats["box_solves"] - s0, "solver_calls": e.stats["solver_calls"] - c0,
               "points_per_s": round((len(e.points) - p0) / max(used, 1e-9), 3), "pending_closed_per_s": round((pend0 - len(e.pending)) / max(used, 1e-9), 3)}
        slots[cid].append(rec)
        say(f"{cid}: {json.dumps(rec)}")
        return rec

    rate = {c: None for c in INSTANCES}
    rnd = 0
    while gdl - time.perf_counter() > MARGIN:
        todo = [c for c in INSTANCES if stops[c] not in ("complete", "unresolved_boxes")]
        if not todo:
            break
        rnd += 1
        rates = [r for r in (rate[c] for c in todo) if r is not None]
        mean = sum(rates) / len(rates) if rates else None
        for cid in todo:
            left = gdl - time.perf_counter()
            if left <= MARGIN:
                break
            w = 1.0
            if mean is not None and mean > 0 and rate[cid] is not None:
                w = min(2.0, max(0.5, rate[cid] / mean))
            sl = min(left, BASE_SLICE * w)
            say(f"round {rnd}: {cid} slice {sl:.0f}s (weight {w:.2f}, previous pending-closed rate {rate[cid]})")
            rec = slot(cid, sl)
            rate[cid] = rec["pending_closed_per_s"]
    doc = {"phase": "R6C", "budget_s": a.budget, "base_slice_s": BASE_SLICE, "start_margin_s": MARGIN,
           "initialization": "resume from the certified R6B checkpoints (isolated copies)", "wall_s": round(time.perf_counter() - t0, 1),
           "peak_rss_mb": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2**20, 1), "rounds": rnd, "instances": {}}
    for cid, (e, work) in enums.items():
        pres = all(start_vecs[cid][v] == tuple(w) for v, w in ((tuple(v), w) for v, w in e.points.items() if tuple(v) in start_vecs[cid])) \
            and all(v in {tuple(x) for x in e.points} for v in start_vecs[cid])
        fb = sum(1 for r in e.done.values() if any("certified by fallback" in n for n in r.get("notes", [])))
        doc["instances"][cid] = {"integrity": integ[cid], "before": before[cid], "after": counts(e), "stop": stops[cid], "complete": e.complete(),
                                 "r6b_vectors_and_witnesses_preserved": bool(pres), "state": str(work.relative_to(ROOT)),
                                 "state_sha256": sha(work), "start_copy_sha256": sha(out / "state" / f"{cid}.start.json"),
                                 "slots": slots[cid], "timeline": timeline[cid], "boxes_certified_by_fallback_total": fb,
                                 "unresolved_boxes": [list(b) for b in e.unresolved()],
                                 "unresolved_last_notes": dict(Counter(n.split(" with ")[0] for b in e.unresolved() for n in e.done[b].get("notes", [])[-1:])),
                                 "solve_time_s_cumulative": e.stats["solve_time_s"]}
    (out / "enumeration.json").write_text(json.dumps(doc, indent=1, default=str) + "\n")
    (out / "enumeration.log").write_text("\n".join(log) + "\n")
    say(f"done; wall {doc['wall_s']} s; peak RSS {doc['peak_rss_mb']} MB")


if __name__ == "__main__":
    main()
