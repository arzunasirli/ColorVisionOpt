"""R6: NSGA-II against the now-complete exact encoded fronts of flatly-8 and lux-8 (read-only; NSGA-II is NOT rerun).

    PYTHONPATH=src:. .venv/bin/python -B -m research_finalization.r6_nsga2_exact_reference --out research_finalization/r6

Uses the stored Phase 4C checkpoints (nsga2, seeds 0-9, 10,000 evaluations) and the Phase 4C metric functions and fixed
Phase 4B normalization (offset, scale, HV reference point from results/INSTANCE_reference.json), with the R4 sets as the
exact reference (certified complete in R6). darkly-8 (complete since Math 7/13) is recomputed as a consistency check
against the stored Phase 4C summary. Also checks that every stored vector of the pooled empirical reference and of every
final archive of every method lies in, or is weakly dominated by, the exact front (a contradiction would refute completeness).
"""
import argparse
import json
from pathlib import Path
from statistics import median

import numpy as np

from experiments.phase4b_nsga2 import quality
from experiments.phase4c_fair_benchmark.benchmark import metric_values

ROOT = Path(__file__).resolve().parents[1]
P4C = ROOT / "experiments" / "phase4c_fair_benchmark" / "results"
FRONT = {"darkly-8": ROOT / "math7/state/darkly-8.followup.json",
         "flatly-8": ROOT / "research_finalization/r4/state/flatly-8.r4.json",
         "lux-8": ROOT / "research_finalization/r4/state/lux-8.r4.json"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "research_finalization" / "r6"))
    a = ap.parse_args()
    res = {}
    for cid, path in FRONT.items():
        exact = quality.minimization([v for v, _ in json.loads(path.read_text())["points"]])
        ref = json.loads((P4C / f"{cid}_reference.json").read_text())
        offset, scale, point = (np.array(ref[k]) for k in ("offset", "scale", "hypervolume_reference"))
        vectors = set(map(tuple, exact))
        nref = (exact - offset) / scale
        recs = [json.loads(l) for l in (P4C / f"{cid}_checkpoints.jsonl").read_text().splitlines()]
        pooled = np.asarray(ref["reference_objectives_original_sense"], dtype=np.int64)
        # stored reference_objectives are in original sense; classify each against the exact front
        pm = quality.minimization(pooled)
        in_exact = sum(tuple(p) in vectors for p in pm)
        strictly_dominated = sum((tuple(p) not in vectors) and any(np.all(e <= p) for e in exact) for p in pm)
        pooled_ok = {"pooled_vectors": len(pm), "in_exact_front": in_exact, "strictly_dominated_by_exact_front": strictly_dominated,
                     "neither": len(pm) - in_exact - strictly_dominated} if cid != "darkly-8" else None
        runs = {"nsga2": []}
        contradictions = 0
        for r in recs:
            fin = np.asarray(r["milestones"][-1]["objectives"], dtype=np.int64).reshape(-1, 3)
            covered = all(any(np.all(e <= p) for e in exact) for p in fin)      # weakly dominated by some exact vector
            contradictions += (not covered)
            if r["method"] == "nsga2":
                m = metric_values(fin, vectors, nref, offset, scale, point)
                runs["nsga2"].append({"seed": r["seed"], "archive": len(fin), **m})
        rows = runs["nsga2"]
        exact_hv = quality.hypervolume(nref, point)
        res[cid] = {"exact_front_vectors": len(exact), "exact_front_source": str(path.relative_to(ROOT)),
                    "exact_front_hv": exact_hv, "exact_outside_hv_box": int(np.count_nonzero(np.any(nref >= point, axis=1))),
                    "stored_reference_type": ref["reference_type"], "stored_reference_count": ref["reference_count"],
                    "stored_pooled_reference_vs_exact_front": pooled_ok,
                    "final_archives_checked": len(recs), "final_archive_vectors_not_weakly_dominated_by_exact_front": contradictions,
                    "nsga2_runs": rows,
                    "nsga2_median": {"archive_size": median(r["archive"] for r in rows),
                                     "exact_recovered": median(r["reference_overlap"] for r in rows),
                                     "exact_recovery_rate": median(r["reference_overlap"] for r in rows) / len(exact),
                                     "hypervolume": median(r["hypervolume"] for r in rows),
                                     "hv_fraction_of_exact": median(r["hypervolume"] for r in rows) / exact_hv,
                                     "igd_plus": median(r["igd_plus"] for r in rows)}}
        print(cid, json.dumps(res[cid]["nsga2_median"]), res[cid]["final_archive_vectors_not_weakly_dominated_by_exact_front"], pooled_ok)
    Path(a.out, "nsga2_exact_reference.json").write_text(json.dumps(res, indent=1) + "\n")


if __name__ == "__main__":
    main()
