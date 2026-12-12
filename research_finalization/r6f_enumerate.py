"""R6F: bounded continuation of the K=16 exact enumerations with the accepted IndexedEnumerator (R6E), from the certified R6C checkpoints.

    PYTHONPATH=src:. .venv/bin/python -B -m research_finalization.r6f_enumerate --budget 1800 --out research_finalization/r6f

Unchanged and reused: r6b_enumerate.make_enumerator (Math 7 milp_box_solver, aggregated/presolve fallbacks, independent evaluator in every
box solve), the Math 7 box ordering/child rule/record format (inherited by IndexedEnumerator), r6e_indexed.IndexedEnumerator (not modified).
Only the orchestration differs from r6c_enumerate: the solver is taken from make_enumerator and handed to IndexedEnumerator; checkpoints
are written every CHUNK seconds (not every 20 solves, which the faster loop would make save-bound); solver and non-solver time, index growth
and RSS are recorded per slot.

Budget: one pooled budget. Round 1 gives each instance BASE_SLICE seconds (darkly, flatly, lux). Later slices are BASE_SLICE scaled by the
instance's measured discovery rate (new vectors/s in its previous slice) relative to the mean of the unfinished instances, clipped to
[0.5, 2] (so every unfinished instance keeps an execution opportunity), never above the remaining budget. A finished instance leaves the
rotation and its time goes to the others. A box is started only if >= MARGIN s remain in the slice. No automatic extension.
"""
from __future__ import annotations

import argparse
import json
import resource
import shutil
import time
from collections import Counter
from pathlib import Path

from research_finalization.r6b_enumerate import CHUNK, INSTANCES, MARGIN, make_enumerator
from research_finalization.r6c_enumerate import sha
from research_finalization.r6e_indexed import IndexedEnumerator

ROOT = Path(__file__).resolve().parents[1]
R6C = ROOT / "research_finalization" / "r6c"
BASE_SLICE = 150.0
STAT_KEYS = ("box_solves", "solver_calls", "inherited", "inherited_infeasible", "duplicate_vectors")


def rss_mb():
    return round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2**20, 1)


def counts(e):
    return {"points": len(e.points), "pending": len(e.pending), "unresolved": len(e.unresolved()), "done_boxes": len(e.done),
            **{k: e.stats[k] for k in STAT_KEYS}, "solve_time_s": e.stats["solve_time_s"]}


def integrity(cid, cert):
    rec = cert["instances"][cid]
    src = ROOT / rec["state"]
    st = json.loads(src.read_text())
    unres = sum(1 for _, r in st["done"] if r["status"] == "UNRESOLVED")
    ind = rec["individual_certification"]
    return {"state": rec["state"], "sha256": sha(src), "recorded_sha256": rec["state_sha256"],
            "sha256_matches_r6c_certificate": sha(src) == rec["state_sha256"], "points": len(st["points"]), "pending": len(st["pending"]),
            "unresolved": unres, "certificate_label": rec["label"], "r6c_vectors_certified": ind["verified_total"],
            "counts_match_r6c_certificate": len(st["points"]) == rec["vectors"] == ind["verified_total"] and ind["unchecked"] == 0
            and len(st["pending"]) == rec["milp_checkpoint"]["pending_boxes"] and unres == rec["milp_checkpoint"]["unresolved_boxes"]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--budget", type=float, default=1800.0)
    ap.add_argument("--out", default=str(ROOT / "research_finalization" / "r6f"))
    a = ap.parse_args()
    out = Path(a.out).resolve()
    if out.name != "r6f" or ROOT not in out.parents:
        raise SystemExit("output must be research_finalization/r6f (isolated)")
    (out / "state").mkdir(parents=True, exist_ok=True)
    cert = json.loads((R6C / "certificates.json").read_text())
    integ = {c: integrity(c, cert) for c in INSTANCES}
    for c, i in integ.items():
        print(json.dumps({c: i}), flush=True)
        if not (i["sha256_matches_r6c_certificate"] and i["counts_match_r6c_certificate"]):
            raise SystemExit(f"{c}: R6C checkpoint does not match its certificate; nothing was run")
    t0 = time.perf_counter()
    gdl = t0 + a.budget
    log, enums, slots, timeline = [], {}, {c: [] for c in INSTANCES}, {c: [] for c in INSTANCES}
    stops = {c: "not_started" for c in INSTANCES}
    before, start_vecs, save_s = {}, {}, {c: 0.0 for c in INSTANCES}

    def say(m):
        line = f"[{time.perf_counter() - t0:7.1f}s] {m}"
        log.append(line)
        print(line, flush=True)

    for cid in INSTANCES:
        src = ROOT / integ[cid]["state"]
        start, work = out / "state" / f"{cid}.start.json", out / "state" / f"{cid}.r6f.json"
        if start.exists():
            if sha(start) != integ[cid]["sha256"]:
                raise SystemExit(f"{cid}: existing start copy differs from the R6C checkpoint")
        else:
            shutil.copyfile(src, start)
        resumed = work.exists()
        st = json.loads((work if resumed else start).read_text())
        solver = make_enumerator(cid, gdl, None).solve_box
        e = IndexedEnumerator(solver, st)
        before[cid] = counts(e)
        if not resumed and (before[cid]["points"], before[cid]["pending"], before[cid]["unresolved"]) != \
                (integ[cid]["points"], integ[cid]["pending"], integ[cid]["unresolved"]):
            raise SystemExit(f"{cid}: reloaded state differs from the R6C counts")
        start_vecs[cid] = {tuple(v): tuple(w) for v, w in json.loads(start.read_text())["points"]}
        enums[cid] = (e, work)
        say(f"{cid}: resumed from {'existing r6f' if resumed else 'r6c'} checkpoint: {json.dumps(before[cid])}; index {e.index.size()}")

    def save(cid):
        e, work = enums[cid]
        t = time.perf_counter()
        e.save(work)
        save_s[cid] += time.perf_counter() - t

    def slot(cid, seconds):
        e, work = enums[cid]
        end = min(gdl, time.perf_counter() + seconds)
        c0, ts, sv0, ix0 = counts(e), time.perf_counter(), save_s[cid], e.index.size()
        stop = "complete"
        while e.pending:
            left = end - time.perf_counter()
            if left <= MARGIN:
                stop = "time_limit"
                break
            e.run(max_seconds=min(CHUNK, left))
            save(cid)
            timeline[cid].append({"t_s": round(time.perf_counter() - t0, 1), "points": len(e.points), "pending": len(e.pending),
                                  "unresolved": len(e.unresolved()), "box_solves": e.stats["box_solves"], "done_boxes": len(e.done),
                                  "index": e.index.size(), "peak_rss_mb": rss_mb()})
        save(cid)
        if stop == "complete" and e.unresolved():
            stop = "unresolved_boxes"
        stops[cid] = stop
        used = time.perf_counter() - ts
        c1 = counts(e)
        d = {k: c1[k] - c0[k] for k in STAT_KEYS}
        solver_s = c1["solve_time_s"] - c0["solve_time_s"]
        rec = {"allotted_s": round(seconds, 1), "used_s": round(used, 2), "stop": stop, "points_before": c0["points"], "points_after": c1["points"],
               "new_points": c1["points"] - c0["points"], "pending_before": c0["pending"], "pending_after": c1["pending"],
               "unresolved": c1["unresolved"], "done_boxes_added": c1["done_boxes"] - c0["done_boxes"], **d,
               "solver_time_s": round(solver_s, 2), "checkpoint_save_s": round(save_s[cid] - sv0, 2),
               "non_solver_time_s": round(used - solver_s, 2), "non_solver_share": round((used - solver_s) / max(used, 1e-9), 4),
               "points_per_s": round((c1["points"] - c0["points"]) / max(used, 1e-9), 3),
               "box_solves_per_s": round(d["box_solves"] / max(used, 1e-9), 3),
               "index_before": ix0, "index_after": e.index.size(), "peak_rss_mb": rss_mb()}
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
            if mean and mean > 0 and rate[cid] is not None:
                w = min(2.0, max(0.5, rate[cid] / mean))
            sl = min(left, BASE_SLICE * w)
            say(f"round {rnd}: {cid} slice {sl:.0f}s (weight {w:.2f}, previous discovery rate {rate[cid]} vectors/s)")
            rate[cid] = slot(cid, sl)["points_per_s"]
    doc = {"phase": "R6F", "budget_s": a.budget, "base_slice_s": BASE_SLICE, "start_margin_s": MARGIN, "checkpoint_interval_s": CHUNK,
           "initialization": "resume from the certified R6C checkpoints (isolated copies); IndexedEnumerator (R6E, unmodified)",
           "wall_s": round(time.perf_counter() - t0, 1), "peak_rss_mb": rss_mb(), "rounds": rnd, "instances": {}}
    for cid, (e, work) in enumerate_items(enums):
        pts = {tuple(v): tuple(w) for v, w in e.points.items()}
        pres = all(v in pts and pts[v] == w for v, w in start_vecs[cid].items())
        fb = sum(1 for r in e.done.values() if any("certified by fallback" in n for n in r.get("notes", [])))
        doc["instances"][cid] = {"integrity": integ[cid], "before": before[cid], "after": counts(e), "stop": stops[cid], "complete": e.complete(),
                                 "r6c_vectors_and_witnesses_preserved": bool(pres), "state": str(work.relative_to(ROOT)),
                                 "state_sha256": sha(work), "start_copy_sha256": sha(out / "state" / f"{cid}.start.json"),
                                 "slots": slots[cid], "timeline": timeline[cid], "index_final": e.index.size(),
                                 "boxes_certified_by_fallback_total": fb, "checkpoint_save_s_total": round(save_s[cid], 2),
                                 "unresolved_boxes": [list(b) for b in e.unresolved()],
                                 "unresolved_last_notes": dict(Counter(n.split(" with ")[0] for b in e.unresolved() for n in e.done[b].get("notes", [])[-1:]))}
    (out / "enumeration.json").write_text(json.dumps(doc, indent=1, default=str) + "\n")
    (out / "enumeration.log").write_text("\n".join(log) + "\n")
    say(f"done; wall {doc['wall_s']} s; peak RSS {doc['peak_rss_mb']} MB")


def enumerate_items(enums):
    return enums.items()


if __name__ == "__main__":
    main()
