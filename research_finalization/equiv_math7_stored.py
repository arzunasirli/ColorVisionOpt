"""Same assertions as math7_tests.PartAStoredResults.test_full_run_points_..., with the instance id taken from the
file stem before the first dot (darkly-8.followup -> darkly-8). Read-only."""
import json, sys
from pathlib import Path
sys.path[:0] = ["src", "."]
from benchmarks import common
from triobjective import run_math5 as m5
from math7 import pareto_boxes as pb
for path in sorted(Path("math7/state").glob("*.json")):
    state = json.loads(path.read_text()); cid = path.stem.split(".")[0]
    case, inst, alpha, held = common.instance(cid)
    vecs = [tuple(v) for v, _ in state["points"]]
    nd = not any(m5.dominates(u, v) for u in vecs for v in vecs)
    ok = all(m5.vec(m5.verify(case, inst, alpha, held, tuple(i), tuple(v))) == tuple(v) for v, i in state["points"])
    complete = not state["pending"] and not any(r["status"] == pb.UNRESOLVED for _, r in state["done"])
    sampled = {m5.vec(p) for p in common.math5_record(cid)["front"]}
    sub = sampled <= set(vecs) if complete else None
    print(path.name, "points", len(vecs), "mutually_nondominated", nd, "witnesses_reverified", ok, "complete", complete, "sampled_subset", sub, flush=True)
