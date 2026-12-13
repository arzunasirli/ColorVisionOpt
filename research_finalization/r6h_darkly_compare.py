"""R6H part 5: stored-result comparisons enabled by the independently certified complete darkly-16 exact front (read-only; NOTHING is rerun).

    PYTHONPATH=src:. .venv/bin/python -B -m research_finalization.r6h_darkly_compare

Uses: r6g/state/darkly-16.r6g.json (exact front, 3,990), the stored epsilon-cover states (math10 coarse/medium, r6a fine), the stored Phase 4C
NSGA-II checkpoints (seeds 0-9) and the Phase 4C metric functions with the stored Phase 4B normalization and hypervolume reference point
(darkly-16_reference.json), exactly as r6_nsga2_exact_reference did for K=8. Exact recovery percentages are computed for darkly-16 ONLY.
"""
import json
from pathlib import Path
from statistics import median

import numpy as np

from experiments.phase4b_nsga2 import quality
from experiments.phase4c_fair_benchmark.benchmark import metric_values

ROOT = Path(__file__).resolve().parents[1]
P4C = ROOT / "experiments" / "phase4c_fair_benchmark" / "results"
EXACT = ROOT / "research_finalization/r6g/state/darkly-16.r6g.json"
COVERS = {"coarse": ROOT / "math10/state/darkly-16-coarse.json", "medium": ROOT / "math10/state/darkly-16-medium.json",
          "fine": ROOT / "research_finalization/r6a/state/darkly-16-fine.json"}
K8 = {"darkly": ROOT / "math7/state/darkly-8.followup.json", "flatly": ROOT / "research_finalization/r4/state/flatly-8.r4.json",
      "lux": ROOT / "research_finalization/r4/state/lux-8.r4.json"}
R6H = ROOT / "research_finalization" / "r6h"


def vecs(path):
    return {tuple(v) for v, _ in json.loads(Path(path).read_text())["points"]}


def main():
    exact_v = vecs(EXACT)
    exact = quality.minimization(sorted(exact_v))
    ref = json.loads((P4C / "darkly-16_reference.json").read_text())
    offset, scale, point = (np.array(ref[k]) for k in ("offset", "scale", "hypervolume_reference"))
    nref = (exact - offset) / scale
    min_set = set(map(tuple, exact))
    out = {"exact_front": {"state": str(EXACT.relative_to(ROOT)), "vectors": len(exact_v)}}
    # --- epsilon covers
    cov = {}
    for k, p in COVERS.items():
        v = vecs(p)
        cov[k] = {"state": str(p.relative_to(ROOT)), "representatives": len(v), "compression_ratio_exact_over_reps": round(len(exact_v) / len(v), 2),
                  "reps_in_exact_front": len(v & exact_v),
                  "reps_weakly_dominated_by_exact_vector": sum(any(e[0] >= r[0] and e[1] <= r[1] and e[2] <= r[2] for e in exact_v) for r in v)}
    out["epsilon_covers"] = cov
    # --- NSGA-II and every other stored method
    recs = [json.loads(l) for l in (P4C / "darkly-16_checkpoints.jsonl").read_text().splitlines()]
    runs, contradictions = [], 0
    for r in recs:
        fin = np.asarray(r["milestones"][-1]["objectives"], dtype=np.int64).reshape(-1, 3)
        contradictions += not all(any(np.all(e <= p) for e in exact) for p in fin)
        if r["method"] == "nsga2":
            runs.append({"seed": r["seed"], "archive": len(fin), **metric_values(fin, min_set, nref, offset, scale, point)})
    exact_hv = quality.hypervolume(nref, point)
    pooled = quality.minimization(np.asarray(ref["reference_objectives_original_sense"], dtype=np.int64))
    in_exact = sum(tuple(p) in min_set for p in pooled)
    out["nsga2"] = {"runs": runs, "final_archives_checked": len(recs), "archive_vectors_not_weakly_dominated_by_exact_front": int(contradictions),
                    "exact_front_hv": exact_hv, "exact_outside_hv_box": int(np.count_nonzero(np.any(nref >= point, axis=1))),
                    "stored_reference": {"type": ref["reference_type"], "count": len(pooled), "in_exact_front": in_exact,
                                         "strictly_dominated_by_exact_front": sum((tuple(p) not in min_set) and any(np.all(e <= p) for e in exact) for p in pooled)},
                    "median": {"archive_size": median(r["archive"] for r in runs), "exact_recovered": median(r["reference_overlap"] for r in runs),
                               "exact_recovery_rate": median(r["reference_overlap"] for r in runs) / len(exact_v),
                               "hypervolume": median(r["hypervolume"] for r in runs), "hv_fraction_of_exact": median(r["hypervolume"] for r in runs) / exact_hv,
                               "igd_plus": median(r["igd_plus"] for r in runs)}}
    out["stored_reference_note"] = "darkly-16 stored Phase 4C reference was matched_pooled_empirical; IGD+/recovery here use the exact front as reference"
    k8 = {k: len(vecs(p)) for k, p in K8.items()}
    out["k8_vs_k16"] = {"darkly": {"k8_exact": k8["darkly"], "k16_exact": len(exact_v), "ratio": round(len(exact_v) / k8["darkly"], 2)},
                        "flatly": {"k8_exact": k8["flatly"], "k16": "incomplete; see certificates (lower bound only, no ratio)"},
                        "lux": {"k8_exact": k8["lux"], "k16": "incomplete; see certificates (lower bound only, no ratio)"}}
    (R6H / "darkly16_comparison.json").write_text(json.dumps(out, indent=1, default=str) + "\n")
    print(json.dumps({k: out[k] for k in ("exact_front", "epsilon_covers", "k8_vs_k16")}, default=str))
    print(json.dumps({k: v for k, v in out["nsga2"].items() if k != "runs"}, default=str))


if __name__ == "__main__":
    main()
