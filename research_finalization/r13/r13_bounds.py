"""R13 m2/m3: partial-front lower bounds and epsilon-grid membership from stored verification records (read-only; no solver).

    PYTHONPATH=src:. .venv/bin/python -B research_finalization/r13/r13_bounds.py

(1) Lower bounds: union of the adopted partial front and every verified record (R7 `records()` convention) per instance, plus
    the Math 13 epsilon-grid front points whose CP-SAT dominator search was INFEASIBLE. Checks explicit record fields and
    mutual nondominance of each union.
(2) Grid sample (Math 5): whether every feasible cell vector and every selected palette lies on the adopted / verified sets.
"""
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "src")]
from research_finalization import r7_accounting as A          # noqa: E402

J = lambda p: json.loads((ROOT / p).read_text())
FRONT = {"darkly-8": "math7/state/darkly-8.followup.json", "flatly-8": "research_finalization/r4/state/flatly-8.r4.json",
         "lux-8": "research_finalization/r4/state/lux-8.r4.json", "darkly-16": "research_finalization/r6g/state/darkly-16.r6g.json",
         "flatly-16": "research_finalization/r6h/state/flatly-16.r6h.json", "lux-16": "research_finalization/r6h/state/lux-16.r6h.json"}


def vec(p):
    return (p["F1_rank"], p["F2_encoded"], p["F3_encoded"])


def dominated_members(points):
    U = np.array(sorted(points), dtype=np.int64)
    n = 0
    for u in U:
        n += bool(((U[:, 0] >= u[0]) & (U[:, 1] <= u[1]) & (U[:, 2] <= u[2]) & np.any(U != u, axis=1)).any())
    return n


def main():
    recs = A.records()
    ver = defaultdict(dict)
    for ph, c, v, ok in recs:
        if ok:
            ver[c].setdefault(v, set()).add(ph)
    m13 = J("math13/results/math13_results.json")
    m13_stored = {(s["instance"], s["source"]): (s["points"], s["proven_nondominated"], len(s["dominated"]), s["uncertified"])
                  for s in m13["stored_sets"]}
    grid_proven = {x["instance"]: {tuple(p["vector"]) for p in x["front"] if p["nondominated_proven"]} for x in m13["main"]}
    m5 = {r["id"]: r for r in J("triobjective/results/math5_results.json")["instances"]}
    sel = J("triobjective/results/math5_selected_palettes.json")["palettes"]
    out = {"lower_bounds": {}, "grid": {}, "math13_stored_sets": {f"{k[0]} | {k[1]}": v for k, v in m13_stored.items()}}
    for cid, st in FRONT.items():
        front = set(A.pts(st))
        extra = {v: p for v, p in ver[cid].items() if v not in front}
        grid_extra = grid_proven[cid] - front - set(extra)
        lb = {"adopted": len(front), "extra_verified_records": len(extra),
              "extra_first_phase": dict(Counter(min(p, key=A.PHASES.index) for p in extra.values())),
              "extra_only_math13_stored_set_convention": sum(1 for p in extra.values() if p == {"Math13 (historical)"}),
              "ledger_union": len(front) + len(extra),
              "math13_grid_vectors_not_in_ledger_union": sorted(grid_extra),
              "union_including_math13_grid": len(front) + len(extra) + len(grid_extra),
              "union_members_dominated_by_another_member": dominated_members(front | set(extra) | grid_extra)}
        out["lower_bounds"][cid] = lb
        r = m5[cid]
        cellv = {vec(c["point"]) for c in r["cells"] if c["point"]}
        sample = [vec(p) for p in r["front"]]
        known = front | set(extra)
        pal = {}
        for name in ("balanced", "maximum_separation", "minimum_deviation", "minimum_power"):
            e = sel[cid][name]["encoded"]
            v = tuple(e)
            pal[name] = {"vector": list(v), "on_adopted_front": v in front, "in_ledger_union": v in known,
                         "math13_proven_nondominated": v in grid_proven[cid]}
        out["grid"][cid] = {"feasible_cells": sum(1 for c in r["cells"] if c["point"]),
                            "highs_certified_cells": sum(1 for c in r["cells"] if c["point"] and c["certified"]),
                            "distinct_cell_vectors": len(cellv), "sample_points": len(sample),
                            "sample_on_adopted_front": sum(v in front for v in sample),
                            "sample_in_ledger_union": sum(v in known for v in sample),
                            "sample_math13_proven_nondominated": sum(v in grid_proven[cid] for v in sample),
                            "math13_cells_agree": f"{sum(bool(c['agree']) for c in next(x for x in m13['main'] if x['instance'] == cid)['cells'])}/25",
                            "selected_palettes": pal}
        print(cid, lb["adopted"], "+", lb["extra_verified_records"], "=", lb["ledger_union"], "| +grid", len(grid_extra), "=",
              lb["union_including_math13_grid"], "| dominated members", lb["union_members_dominated_by_another_member"],
              "| grid sample", out["grid"][cid]["sample_points"], "adopted", out["grid"][cid]["sample_on_adopted_front"],
              "math13-proven", out["grid"][cid]["sample_math13_proven_nondominated"])
    Path(__file__).with_name("r13_bounds.json").write_text(json.dumps(out, indent=1, default=list) + "\n")


if __name__ == "__main__":
    main()
