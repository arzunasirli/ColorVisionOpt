"""R6E benchmark: original linear inheritance lookup vs the indexed lookup, on the three R6C K=16 checkpoints.

    PYTHONPATH=src:. .venv/bin/python -B -m research_finalization.r6e_benchmark --solves 50

Part A (no solver): lookup latency of both implementations on IDENTICAL boxes (the workload of r6e_validate: all pending boxes plus
derived unfinished boxes), index construction time, incremental insertion cost, extra memory, checkpoint reload time.
Part B (real MILP solver, bounded): original Enumerator and IndexedEnumerator are resumed from the same checkpoint with the same box
solver construction and the same number of box solves; wall time, solver time and throughput are measured and the results compared.
The checkpoints are only read; nothing is saved. Part B's wall time is capped at 300 s in total (a run is skipped, and reported as such,
if the cap would be exceeded).
"""
from __future__ import annotations

import argparse
import json
import platform
import random
import resource
import statistics
import time
import tracemalloc
from pathlib import Path

import numpy as np

from math7 import pareto_boxes as pb
from research_finalization.r6b_enumerate import make_enumerator
from research_finalization.r6e_indexed import IndexedEnumerator, InheritanceIndex, linear_lookup
from research_finalization.r6e_validate import ROOT, workload

OUT = ROOT / "research_finalization" / "r6e"
INSTANCES = ("darkly-16", "flatly-16", "lux-16")
LINEAR_QUERIES = 600
CAP_S = 300.0


def pct(xs, q):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(q * len(xs)))]


def stat(xs):
    return {"n": len(xs), "median_us": round(statistics.median(xs) * 1e6, 2), "mean_us": round(statistics.fmean(xs) * 1e6, 2),
            "p95_us": round(pct(xs, 0.95) * 1e6, 2), "max_us": round(max(xs) * 1e6, 2), "total_s": round(sum(xs), 4)}


def rss_mb():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2**20


def part_a(cid):
    path = ROOT / "research_finalization" / "r6c" / "state" / f"{cid}.r6c.json"
    st = json.loads(path.read_text())
    items = [(tuple(b), r) for b, r in st["done"]]
    done = dict(items)
    wl = workload(st, done, random.Random(20260601), 1000)
    lin_boxes = wl[:LINEAR_QUERIES]
    # index construction (3 repeats) and per-insert cost
    builds = []
    for _ in range(3):
        ix = InheritanceIndex()
        t = time.perf_counter()
        for b, r in items:
            ix.add(b, r)
        builds.append(time.perf_counter() - t)
    ix = InheritanceIndex()
    per = []
    for b, r in items:
        t = time.perf_counter()
        ix.add(b, r)
        per.append(time.perf_counter() - t)
    # extra memory of the index (tracemalloc; `items`/`done` already exist, so this is only the index)
    tracemalloc.start()
    base = tracemalloc.get_traced_memory()[0]
    ix_m = InheritanceIndex()
    for b, r in items:
        ix_m.add(b, r)
    mem = tracemalloc.get_traced_memory()[0] - base
    tracemalloc.stop()
    done_mem_est = None
    # reload times (constructor from an already parsed state)
    t = time.perf_counter()
    pb.Enumerator(None, st)
    reload_orig = time.perf_counter() - t
    t = time.perf_counter()
    IndexedEnumerator(None, st)
    reload_idx = time.perf_counter() - t
    # lookup latency, identical boxes
    lin_t, idx_t, lin_res, idx_res = [], [], [], []
    for b in lin_boxes:
        t = time.perf_counter()
        r = linear_lookup(done.items(), b)
        lin_t.append(time.perf_counter() - t)
        lin_res.append(None if r is None else (r[0], r[1]))
    for b in lin_boxes:
        t = time.perf_counter()
        r = ix.lookup(b)
        idx_t.append(time.perf_counter() - t)
        idx_res.append(None if r is None else (r[0], r[1]))
    same = sum(a != b for a, b in zip(lin_res, idx_res))
    all_t = []
    for b in wl:
        t = time.perf_counter()
        ix.lookup(b)
        all_t.append(time.perf_counter() - t)
    hit_idx = [i for i, r in enumerate(lin_res) if r is not None]
    miss_idx = [i for i, r in enumerate(lin_res) if r is None]
    sp = lambda ids: (round(statistics.median([lin_t[i] for i in ids]) / max(statistics.median([idx_t[i] for i in ids]), 1e-12), 1) if ids else None)
    ls, is_ = stat(lin_t), stat(idx_t)
    return {"state": str(path.relative_to(ROOT)), "done_boxes": len(items), "index_size": ix.size(),
            "lookup": {"workload_boxes_total": len(wl), "identical_boxes_timed_both": len(lin_boxes), "result_mismatches_on_timed_boxes": same,
                       "linear": ls, "indexed": is_, "indexed_on_full_workload": stat(all_t),
                       "speedup_median": round(ls["median_us"] / is_["median_us"], 1), "speedup_mean": round(ls["mean_us"] / is_["mean_us"], 1),
                       "speedup_total_time": round(ls["total_s"] / is_["total_s"], 1),
                       "speedup_median_hits": sp(hit_idx), "speedup_median_misses": sp(miss_idx),
                       "hits": len(hit_idx), "misses": len(miss_idx),
                       "index_build_s_median_of_3": round(statistics.median(builds), 3), "index_build_s_all": [round(x, 3) for x in builds],
                       "insert_us_mean": round(statistics.fmean(per) * 1e6, 2), "insert_us_median": round(statistics.median(per) * 1e6, 2),
                       "insert_us_p95": round(pct(per, 0.95) * 1e6, 2), "insert_us_mean_last_5000": round(statistics.fmean(per[-5000:]) * 1e6, 2),
                       "insert_us_max": round(max(per) * 1e6, 1), "index_extra_memory_mb": round(mem / 2**20, 2),
                       "reload_s_original_class": round(reload_orig, 3), "reload_s_indexed_class": round(reload_idx, 3)}}


def part_b(cid, n_solves, used):
    path = ROOT / "research_finalization" / "r6c" / "state" / f"{cid}.r6c.json"
    runs = {}
    for name in ("original", "indexed"):
        if used[0] > CAP_S - 45:
            return {"skipped": f"the {CAP_S:.0f} s cap would be exceeded before the {name} run"}
        st = json.loads(path.read_text())
        dl = time.perf_counter() + 600
        base = make_enumerator(cid, dl, st)
        e = base if name == "original" else IndexedEnumerator(base.solve_box, st)
        s0 = dict(e.stats)
        n0 = len(e.points)
        t = time.perf_counter()
        stop = e.run(max_box_solves=n_solves)
        wall = time.perf_counter() - t
        used[0] += wall
        d = {k: e.stats[k] - s0[k] for k in ("box_solves", "solver_calls", "inherited", "inherited_infeasible", "duplicate_vectors")}
        d["solve_time_s"] = e.stats["solve_time_s"] - s0["solve_time_s"]
        runs[name] = {"e": e, "wall_s": wall, "stop": stop, "delta": d, "pops": d["box_solves"] + d["inherited"] + d["inherited_infeasible"],
                      "new_points": len(e.points) - n0}
    a, b = runs["original"], runs["indexed"]
    ea, eb = a["e"], b["e"]
    same_pts = set(ea.points) == set(eb.points)
    same_done = set(ea.done) == set(eb.done) and all(ea.done[k]["status"] == eb.done[k]["status"] and
                                                       ea.done[k].get("vector") == eb.done[k].get("vector") for k in ea.done)
    same_pend = sorted(ea.pending) == sorted(eb.pending)
    out = {"matched_box_solves": n_solves, "identical_points": same_pts, "identical_done_status": same_done and same_pend,
           "identical_stat_deltas": {k: a["delta"][k] == b["delta"][k] for k in a["delta"] if k != "solve_time_s"}}
    for nm, r in (("original", a), ("indexed", b)):
        non = r["wall_s"] - r["delta"]["solve_time_s"]
        out[nm] = {"wall_s": round(r["wall_s"], 2), "box_solves": r["delta"]["box_solves"], "pops": r["pops"], "new_vectors": r["new_points"],
                   "solver_calls": r["delta"]["solver_calls"], "solve_time_s": round(r["delta"]["solve_time_s"], 2),
                   "non_solver_s": round(non, 2), "non_solver_share": round(non / r["wall_s"], 3),
                   "box_solves_per_s": round(r["delta"]["box_solves"] / r["wall_s"], 3), "pops_per_s": round(r["pops"] / r["wall_s"], 2),
                   "stop": r["stop"]}
    out["throughput_ratio_indexed_over_original"] = round(a["wall_s"] / b["wall_s"], 2)
    out["non_solver_time_ratio_original_over_indexed"] = round(out["original"]["non_solver_s"] / max(out["indexed"]["non_solver_s"], 1e-9), 1)
    out["solve_time_ratio_indexed_over_original"] = round(out["indexed"]["solve_time_s"] / max(out["original"]["solve_time_s"], 1e-9), 2)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--solves", type=int, default=50)
    a = ap.parse_args()
    t0 = time.perf_counter()
    OUT.mkdir(exist_ok=True)
    doc = {"phase": "R6E", "environment": {"python": platform.python_version(), "numpy": np.__version__, "machine": platform.machine(),
                                           "solves_per_run": a.solves, "cap_s": CAP_S}, "instances": {}}
    for cid in INSTANCES:
        doc["instances"][cid] = part_a(cid)
        x = doc["instances"][cid]["lookup"]
        print(cid, "lookup median us", x["linear"]["median_us"], "->", x["indexed"]["median_us"], "speedup", x["speedup_median"], "mismatches",
              x["result_mismatches_on_timed_boxes"], flush=True)
    used = [0.0]
    for cid in INSTANCES:
        r = part_b(cid, a.solves, used)
        doc["instances"][cid]["end_to_end"] = r
        print(cid, "end-to-end", json.dumps({k: v for k, v in r.items() if k in ("throughput_ratio_indexed_over_original", "identical_points", "identical_done_status", "skipped")}), flush=True)
    doc["end_to_end_total_solver_wall_s"] = round(used[0], 1)
    doc["wall_s"] = round(time.perf_counter() - t0, 1)
    doc["peak_rss_mb"] = round(rss_mb(), 1)
    (OUT / "benchmark.json").write_text(json.dumps(doc, indent=1) + "\n")
    print("end-to-end wall", doc["end_to_end_total_solver_wall_s"], "total", doc["wall_s"], "peak RSS MB", doc["peak_rss_mb"])


if __name__ == "__main__":
    main()
