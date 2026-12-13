"""Count independent-verification RECORDS versus UNIQUE objective vectors (stdlib only, read-only).

    python3 research_finalization/count_unique_vectors.py [--out FILE]

A "record" is one stored (set, vector) that an independent CP-SAT run proved nondominated:
  Math 13 (historical): math7 flatly-8 + lux-8 partial sets, math7 darkly-8 complete front (followup state),
                        and the 15 original math10 cover states            -> 3,289 records
  R1 (this phase):      vectors added by Math 10B recovery (present in math10b/state, absent from math10/state)  -> 296
Total 3,585 records.
R5 (adopted covers): vectors added when the flatly-16 and lux-16 medium covers were completed
  (present in research_finalization/r5/state, absent from math10b/state)  -> +223 records, 3,808 in all.
R4 (adopted exact-front vectors): vectors of the flatly-8 and lux-8 R4 states (research_finalization/r4/state/*.r4.json) that
  are absent from the accepted math7/state sets -> +841 records (505 + 336), 4,649 in all. Each is independently attained and
  nondominated (r4/certification.json). R6 then certifies both R4 sets as COMPLETE encoded Pareto fronts (no new records).
The same objective vector can be a record in several sets (e.g. a coarse and a medium cover of the
same instance, or a cover member that is also on the exact front), so unique vectors per instance are fewer.
Records are NOT inflated by the recovered sets re-listing the 216 original K=16 vectors: those are counted once, in Math 13.
"""

import argparse
import json
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def pts(path):
    return [tuple(v) for v, _ in json.loads(Path(path).read_text())["points"]]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    hist, added = [], []      # (instance, set-name, vector)
    for cid, f in (("flatly-8", "flatly-8.json"), ("lux-8", "lux-8.json"), ("darkly-8", "darkly-8.followup.json")):
        hist += [(cid, f"math7:{cid}", v) for v in pts(ROOT / "math7/state" / f)]
    for p in sorted((ROOT / "math10/state").glob("*.json")):
        cid = p.stem.rsplit("-", 1)[0]
        hist += [(cid, f"math10:{p.stem}", v) for v in pts(p)]
    for cid, tol in (("flatly-16", "coarse"), ("lux-16", "coarse"), ("flatly-16", "medium"), ("lux-16", "medium")):
        orig = set(pts(ROOT / "math10/state" / f"{cid}-{tol}.json"))
        rec = pts(ROOT / "math10b/state" / f"{cid}-{tol}.recovery.json")
        added += [(cid, f"math10b:{cid}-{tol}", v) for v in rec if v not in orig]

    r5 = []
    for cid in ("flatly-16", "lux-16"):
        f = ROOT / "research_finalization/r5/state" / f"{cid}-medium.recovery.json"
        if f.exists():
            prev = set(pts(ROOT / "math10b/state" / f"{cid}-medium.recovery.json"))
            r5 += [(cid, f"r5:{cid}-medium", v) for v in pts(f) if v not in prev]

    r4 = []
    for cid in ("flatly-8", "lux-8"):
        prev = set(pts(ROOT / "math7/state" / f"{cid}.json"))
        r4 += [(cid, f"r4:{cid}", v) for v in pts(ROOT / "research_finalization/r4/state" / f"{cid}.r4.json") if v not in prev]

    def uniq(rows):
        by = defaultdict(set)
        for cid, _, v in rows:
            by[cid].add(v)
        return {k: len(v) for k, v in sorted(by.items())}, sum(len(v) for v in by.values())

    uh, th = uniq(hist)
    ua, ta = uniq(added)
    uall, tall = uniq(hist + added)
    u5, t5 = uniq(r5)
    uall5, tall5 = uniq(hist + added + r5)
    out = {"records": {"historical_math13": len(hist), "r1_added": len(added), "total": len(hist) + len(added)},
           "unique_instance_vectors": {"historical_math13": th, "r1_added": ta, "all": tall},
           "unique_by_instance": {"historical_math13": uh, "r1_added": ua, "all": uall},
           "r1_added_vectors_new_to_historical_set": len({(c, v) for c, _, v in added} - {(c, v) for c, _, v in hist}),
           "r5": {"records_added": len(r5), "records_total": len(hist) + len(added) + len(r5),
                  "unique_instance_vectors_added": t5, "unique_instance_vectors_all": tall5, "unique_by_instance_all": uall5,
                  "r5_vectors_new_to_historical_and_r1": len({(c, v) for c, _, v in r5} - {(c, v) for c, _, v in hist + added})},
           "note": "unique = distinct (instance, objective vector); a vector in several sets is one unique vector"}
    uall4, tall4 = uniq(hist + added + r5 + r4)
    u4, t4 = uniq(r4)
    out["r4"] = {"records_added": len(r4), "records_total": len(hist) + len(added) + len(r5) + len(r4),
                 "unique_instance_vectors_added": t4, "unique_instance_vectors_all": tall4, "unique_by_instance_all": uall4,
                 "r4_vectors_new_to_all_earlier_sets": len({(c, v) for c, _, v in r4} - {(c, v) for c, _, v in hist + added + r5}),
                 "r4_added_by_instance": {c: sum(1 for x in r4 if x[0] == c) for c in ("flatly-8", "lux-8")}}
    print(json.dumps(out, indent=1))
    if a.out:
        Path(a.out).write_text(json.dumps(out, indent=1) + "\n")


if __name__ == "__main__":
    main()
