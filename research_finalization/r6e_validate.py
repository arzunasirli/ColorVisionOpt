"""R6E correctness validation of the indexed inheritance lookup on the three stored R6C checkpoints. No solver is called.

    PYTHONPATH=src:. .venv/bin/python -B -m research_finalization.r6e_validate

For each K=16 checkpoint (r6c/state/ID.r6c.json):
  1. Replay of the pop sequence. `done` is written in insertion order and an entry is inserted at the end of its own `step`, so the order of
     `done` IS the chronological pop order, and the finished boxes visible to pop p are exactly done[:p]. For every p the indexed lookup on
     done[:p] is compared with the decision stored for that pop (solved -> no inheritance; inherited_infeasible -> INFEASIBLE;
     inherited -> CERTIFIED with the stored vector). All pops are checked. Which superset was used as the *source* is not compared (the
     index may pick another valid one); status and vector are.
  2. The original linear rule is run on the same prefix done[:p] for a random sample of inherited and solved pops and compared with the
     indexed lookup and with the stored decision.
  3. Final-state differential: the same workload (pending boxes plus child boxes of certified records that are not yet finished) is
     looked up with the linear rule over the full `done` and with the index.
  4. Reload: IndexedEnumerator/Enumerator built from the stored state; the saved state is identical to the stored one; the index rebuilt
     by reload answers a workload exactly like the index built by incremental insertion in step 1.
Any mismatch is counted; nothing is relabelled or hidden.
"""
from __future__ import annotations

import hashlib
import json
import platform
import random
import time
from itertools import islice
from pathlib import Path

import numpy as np

from math7 import pareto_boxes as pb
from research_finalization.r6e_indexed import IndexedEnumerator, InheritanceIndex, linear_lookup

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "research_finalization" / "r6e"
INSTANCES = ("darkly-16", "flatly-16", "lux-16")
SAMPLE_INHERITED, SAMPLE_SOLVED, WORKLOAD = 600, 300, 1000


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def decision(r):
    s = r.get("source", "")
    if s.startswith("inherited_infeasible"):
        return pb.INFEASIBLE, None
    if s.startswith("inherited:"):
        return pb.CERTIFIED, tuple(r["vector"])
    return None


def norm(h):
    return None if h is None else (h[0], None if h[1] is None else tuple(h[1]))


def workload(st, done, rng, n):
    """Boxes that are not finished: every pending box (the real next pops), plus boxes derived from the finished ones that are NOT in
    `done`: (a) a finished box with one bound moved by -3..+3 (boundary cases), (b) a random (b2, b3) pair of bounds seen in `done`
    (mostly misses and large-box hits), (c) the vector-based children of certified records that are not finished (none exist in a
    consistent state: every child is finished or pending, so (c) is empty and is reported by the count only)."""
    boxes = [tuple(b) for b in st["pending"]]
    seen = set(boxes)
    keys = list(done)
    b2s = sorted({b[0] for b in keys if b[0] is not None})
    b3s = sorted({b[1] for b in keys if b[1] is not None})
    tries = 0
    while len(boxes) < len(st["pending"]) + n and tries < 50 * n:
        tries += 1
        if tries % 2:
            b = keys[rng.randrange(len(keys))]
            d = rng.randint(-3, 3)
            c = (b[0] if b[0] is None else b[0] + d, b[1]) if rng.random() < 0.5 else (b[0], b[1] if b[1] is None else b[1] + d)
        else:
            c = (rng.choice(b2s), rng.choice(b3s))
        if c not in done and c not in seen and (c[0] is None or c[0] >= 0) and (c[1] is None or c[1] >= 0):
            seen.add(c)
            boxes.append(c)
    return boxes


def run(cid):
    path = ROOT / "research_finalization" / "r6c" / "state" / f"{cid}.r6c.json"
    st = json.loads(path.read_text())
    items = [(tuple(b), r) for b, r in st["done"]]
    done = dict(items)
    assert len(done) == len(items)
    rng = random.Random(20260601)
    inh = [p for p, (_, r) in enumerate(items) if decision(r) is not None]
    sol = [p for p, (_, r) in enumerate(items) if decision(r) is None]
    samp = set(rng.sample(inh, min(SAMPLE_INHERITED, len(inh)))) | set(rng.sample(sol, min(SAMPLE_SOLVED, len(sol))))

    ix = InheritanceIndex()
    rep = {"pops": 0, "inherited_checked": 0, "infeasible_checked": 0, "solved_checked": 0, "mismatches": 0, "mismatch_examples": []}
    lin = {"sampled_inherited": 0, "sampled_solved": 0, "mismatches": 0, "linear_vs_stored_mismatches": 0, "mismatch_examples": []}
    t0 = time.perf_counter()
    t_lin = 0.0
    for p, (b, r) in enumerate(items):
        exp = decision(r)
        h = ix.lookup(b)
        got = norm(h[:2] if h else None)
        rep["pops"] += 1
        key = "solved_checked" if exp is None else ("infeasible_checked" if exp[0] == pb.INFEASIBLE else "inherited_checked")
        rep[key] += 1
        if got != exp:
            rep["mismatches"] += 1
            if len(rep["mismatch_examples"]) < 5:
                rep["mismatch_examples"].append({"pos": p, "box": list(b), "stored": exp, "indexed": got})
        if p in samp:
            tl = time.perf_counter()
            ref = norm(linear_lookup(islice(items, p), b))
            t_lin += time.perf_counter() - tl
            lin["sampled_solved" if exp is None else "sampled_inherited"] += 1
            if ref != got:
                lin["mismatches"] += 1
                if len(lin["mismatch_examples"]) < 5:
                    lin["mismatch_examples"].append({"pos": p, "box": list(b), "linear": ref, "indexed": got})
            if ref != exp:
                lin["linear_vs_stored_mismatches"] += 1
        ix.add(b, r)
    rep["wall_s"] = round(time.perf_counter() - t0, 1)
    lin["linear_scan_s_total"] = round(t_lin, 1)
    lin["sampled_total"] = lin["sampled_inherited"] + lin["sampled_solved"]

    wl = workload(st, done, rng, WORKLOAD)
    diff = {"queries": len(wl), "mismatches": 0, "hits_infeasible": 0, "hits_certified": 0, "misses": 0, "mismatch_examples": []}
    invalid = 0
    for b in wl:
        ref = linear_lookup(done.items(), b)
        got = ix.lookup(b)
        if norm(ref[:2] if ref else None) != norm(got[:2] if got else None):
            diff["mismatches"] += 1
            if len(diff["mismatch_examples"]) < 5:
                diff["mismatch_examples"].append({"box": list(b), "linear": norm(ref[:2] if ref else None), "indexed": norm(got[:2] if got else None)})
        if got is None:
            diff["misses"] += 1
        else:
            diff["hits_infeasible" if got[0] == pb.INFEASIBLE else "hits_certified"] += 1
            s, r = got[2], done[got[2]]          # the indexed source must be a real finished superset with the stated status/vector
            ok = pb.superset(s, b) and s != b and r["status"] == got[0] and (got[0] == pb.INFEASIBLE or
                                                                              (tuple(r["vector"]) == tuple(got[1]) and pb.contains(b, got[1])))
            invalid += not ok
    diff["indexed_source_invalid"] = invalid
    diff["mismatches"] += invalid

    t1 = time.perf_counter()
    e = IndexedEnumerator(None, st)
    t_reload = time.perf_counter() - t1
    o = pb.Enumerator(None, st)
    same_state = json.dumps(e.to_state(), sort_keys=True) == json.dumps(o.to_state(), sort_keys=True) == json.dumps(st, sort_keys=True)
    rl = {"reload_s": round(t_reload, 2), "saved_state_identical_to_stored_and_to_original_class": bool(same_state), "mismatches": 0,
          "index_size_reload": e.index.size(), "index_size_incremental": ix.size()}
    rl["mismatches"] += int(not same_state) + int(e.index.size() != ix.size())
    for b in wl:
        a, c = e.index.lookup(b), ix.lookup(b)
        rl["mismatches"] += int(norm(a[:2] if a else None) != norm(c[:2] if c else None))
    return {"state": str(path.relative_to(ROOT)), "state_sha256": sha(path), "done_boxes": len(items), "pending_boxes": len(st["pending"]),
            "stored_decisions": {"solved": len(sol), "inherited_or_infeasible": len(inh)},
            "replay_all_pops_indexed_vs_stored": rep, "replay_linear_sample": lin, "final_state_differential": diff,
            "reload_roundtrip": rl}


def main():
    OUT.mkdir(exist_ok=True)
    t0 = time.perf_counter()
    doc = {"phase": "R6E", "environment": {"python": platform.python_version(), "numpy": np.__version__},
           "note": ("The pop order is reconstructible: `done` is in insertion order and each pop inserts its own record, so done[:p] is the "
                    "exact finished-box set visible to pop p. The stored decisions compared are status and vector, not the source box."),
           "instances": {}}
    for cid in INSTANCES:
        doc["instances"][cid] = run(cid)
        x = doc["instances"][cid]
        print(cid, "pops", x["replay_all_pops_indexed_vs_stored"]["pops"], "replay mismatches", x["replay_all_pops_indexed_vs_stored"]["mismatches"],
              "linear sample", x["replay_linear_sample"]["sampled_total"], x["replay_linear_sample"]["mismatches"],
              "differential", x["final_state_differential"]["queries"], x["final_state_differential"]["mismatches"],
              "reload", x["reload_roundtrip"]["mismatches"], flush=True)
    doc["mismatches_total"] = sum(x["replay_all_pops_indexed_vs_stored"]["mismatches"] + x["replay_linear_sample"]["mismatches"] +
                                  x["replay_linear_sample"]["linear_vs_stored_mismatches"] + x["final_state_differential"]["mismatches"] +
                                  x["reload_roundtrip"]["mismatches"] for x in doc["instances"].values())
    doc["wall_s"] = round(time.perf_counter() - t0, 1)
    (OUT / "validation.json").write_text(json.dumps(doc, indent=1) + "\n")
    print("mismatches_total", doc["mismatches_total"], "wall", doc["wall_s"])


if __name__ == "__main__":
    main()
