"""R6H: pooled continuation of the flatly-16 and lux-16 exact enumerations with the CP-SAT box solver and the unchanged IndexedEnumerator.

    PYTHONPATH=. math13/.venv/bin/python -B -m research_finalization.r6h_enumerate --budget 1749 --out research_finalization/r6h

Unchanged and reused: r6e_indexed.IndexedEnumerator (box ordering, inheritance, child rules, checkpoint format) and
r6g_recover.cpsat_box_solver (math13 Model.lex_order((1,2,3), eps2=b2, eps3=b3): every stage must be OPTIMAL, vector verified by
two evaluators; INFEASIBLE only if stage 1 of the original bounded problem is proven INFEASIBLE; anything else UNRESOLVED).
The MILP stack and CP-SAT live in different virtual environments, so one process cannot use both; CP-SAT was chosen after a 51 s throwaway
probe (disclosed in the report and deducted from the 1,800 s pool, hence 1,749 s here).

* Isolated copies of the latest R6F checkpoints (hash checked against r6f and merged r6g certificates) -> r6h/state/ID.start.json; work files
  r6h/state/ID.r6h.json. Any UNRESOLVED box is removed from `done` and requeued through the enumerator's own `_push` (as in R6G).
* Slots: base slice BASE_SLICE s in order flatly, lux; later slices scaled by the previous discovery rate (new vectors/s) relative to the mean
  of unfinished instances, clipped to [0.5, 2]; an instance whose queue empties leaves the rotation and its time goes to the other.
  A box is started only if >= MARGIN s remain in the slot; solver stage limits are capped by the global deadline. Checkpoint every CHUNK s.
  No automatic extension.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import resource
import shutil
import time
from pathlib import Path

from math13.cpsat_model import Model
from research_finalization import verify_recovered as vr
from research_finalization.r6e_indexed import IndexedEnumerator
from research_finalization.r6g_recover import cpsat_box_solver

ROOT = Path(__file__).resolve().parents[1]
INSTANCES = ("flatly-16", "lux-16")
BASE_SLICE, MARGIN, CHUNK = 150.0, 5.0, 30.0
STAT_KEYS = ("box_solves", "solver_calls", "inherited", "inherited_infeasible", "duplicate_vectors")


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def rss_mb():
    return round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2**20, 1)


def counts(e):
    return {"points": len(e.points), "pending": len(e.pending), "unresolved": len(e.unresolved()), "done_boxes": len(e.done),
            **{k: e.stats[k] for k in STAT_KEYS}, "solve_time_s": e.stats["solve_time_s"]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--budget", type=float, default=1749.0)
    ap.add_argument("--out", default=str(ROOT / "research_finalization" / "r6h"))
    a = ap.parse_args()
    out = Path(a.out).resolve()
    if out.name != "r6h" or ROOT not in out.parents:
        raise SystemExit("output must be research_finalization/r6h (isolated)")
    (out / "state").mkdir(parents=True, exist_ok=True)
    fcert = json.loads((ROOT / "research_finalization/r6f/certificates.json").read_text())["instances"]
    fenum = json.loads((ROOT / "research_finalization/r6f/enumeration.json").read_text())["instances"]
    gcert = json.loads((ROOT / "research_finalization/r6g/certificates.json").read_text())["instances"]
    integ = {}
    for c in INSTANCES:
        src = ROOT / fenum[c]["state"]
        h = sha(src)
        integ[c] = {"state": fenum[c]["state"], "sha256": h, "matches_r6f_certificate": h == fcert[c]["state_sha256"],
                    "matches_r6g_merged_record": h == gcert[c]["r6f_state_sha256"],
                    "r6g_vectors": gcert[c]["vectors"], "r6g_verified": gcert[c]["verified"], "r6g_unchecked": gcert[c]["unchecked"], "r6g_label": gcert[c]["label"]}
        print(json.dumps({c: integ[c]}), flush=True)
        if not (integ[c]["matches_r6f_certificate"] and integ[c]["matches_r6g_merged_record"] and gcert[c]["unchecked"] == 0
                and gcert[c]["verified"] == gcert[c]["vectors"]):
            raise SystemExit(f"{c}: checkpoint or merged certificate mismatch; nothing was run")
    t0 = time.perf_counter()
    gdl = t0 + a.budget
    log, enums, slots, timeline = [], {}, {c: [] for c in INSTANCES}, {c: [] for c in INSTANCES}
    stops = {c: "not_started" for c in INSTANCES}
    before, start_vecs, save_s, requeued = {}, {}, {c: 0.0 for c in INSTANCES}, {}

    def say(m):
        line = f"[{time.perf_counter() - t0:7.1f}s] {m}"
        log.append(line)
        print(line, flush=True)

    for cid in INSTANCES:
        start, work = out / "state" / f"{cid}.start.json", out / "state" / f"{cid}.r6h.json"
        if start.exists():
            if sha(start) != integ[cid]["sha256"]:
                raise SystemExit(f"{cid}: existing start copy differs from the R6F checkpoint")
        else:
            shutil.copyfile(ROOT / integ[cid]["state"], start)
        resumed = work.exists()
        st = json.loads((work if resumed else start).read_text())
        e = IndexedEnumerator(cpsat_box_solver(Model(vr.load_raw(cid)), gdl), st)
        if not resumed:
            if (len(e.points), len(e.pending)) != (integ[cid]["r6g_vectors"], fenum[cid]["after"]["pending"]):
                raise SystemExit(f"{cid}: reloaded state differs from the R6F counts")
            requeued[cid] = []
            for bx in sorted(e.unresolved(), key=lambda b: (b[0] is None, b)):
                requeued[cid].append({"box": list(bx), "r6f_record": e.done[bx]})
                del e.done[bx]
                e._push(bx)
        before[cid] = counts(e)
        start_vecs[cid] = {tuple(v): tuple(w) for v, w in json.loads(start.read_text())["points"]}
        enums[cid] = (e, work)
        say(f"{cid}: {'resumed r6h' if resumed else 'from r6f'}; {json.dumps(before[cid])}; requeued unresolved: {[r['box'] for r in requeued.get(cid, [])]}")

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
            if len(todo) == 1:
                w = 2.0                                # the other instance finished: its time is redistributed
            sl = min(left, BASE_SLICE * w)
            say(f"round {rnd}: {cid} slice {sl:.0f}s (weight {w:.2f}, previous discovery rate {rate[cid]} vectors/s)")
            rate[cid] = slot(cid, sl)["points_per_s"]
    doc = {"phase": "R6H", "budget_s": a.budget, "pool_s": 1800.0, "probe_s_deducted": 51.0, "base_slice_s": BASE_SLICE, "start_margin_s": MARGIN,
           "checkpoint_interval_s": CHUNK, "initialization": "resume from the latest R6F checkpoints (isolated copies); IndexedEnumerator unmodified; CP-SAT box solver",
           "wall_s": round(time.perf_counter() - t0, 1), "peak_rss_mb": rss_mb(), "rounds": rnd, "instances": {}}
    for cid, (e, work) in enums.items():
        pts = {tuple(v): tuple(w) for v, w in e.points.items()}
        pres = all(v in pts and pts[v] == w for v, w in start_vecs[cid].items())
        doc["instances"][cid] = {"integrity": integ[cid], "before": before[cid], "after": counts(e), "stop": stops[cid], "complete": e.complete(),
                                 "requeued_unresolved": [{**r, "r6h_record": e.done.get(tuple(r["box"]))} for r in requeued.get(cid, [])],
                                 "r6f_vectors_and_witnesses_preserved": bool(pres), "state": str(work.relative_to(ROOT)), "state_sha256": sha(work),
                                 "start_copy_sha256": sha(out / "state" / f"{cid}.start.json"), "slots": slots[cid], "timeline": timeline[cid],
                                 "index_final": e.index.size(), "checkpoint_save_s_total": round(save_s[cid], 2),
                                 "unresolved_boxes": [list(b) for b in e.unresolved()],
                                 "unresolved_notes": {str(list(b)): e.done[b].get("notes") for b in e.unresolved()}}
    (out / "enumeration.json").write_text(json.dumps(doc, indent=1, default=str) + "\n")
    (out / "enumeration.log").write_text("\n".join(log) + "\n")
    say(f"done; wall {doc['wall_s']} s; peak RSS {doc['peak_rss_mb']} MB")


if __name__ == "__main__":
    main()
