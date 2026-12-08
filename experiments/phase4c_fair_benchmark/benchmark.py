"""Run Phase 4C under one wall cap, recording each completed seed run."""

import argparse
from collections import defaultdict
import json
from pathlib import Path
import platform
import signal
from time import perf_counter

STARTED = perf_counter()

import numpy as np

from experiments.phase4b_nsga2 import nsga2, quality
from experiments.phase4b_nsga2.benchmark import accepted_sets, save_csv, save_json
from verification import enumeration_oracle as oracle
from . import search

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PHASE4B = ROOT / "experiments/phase4b_nsga2/results"
EXACT = "darkly-8"
SEEDS = tuple(range(10))
WALL_LIMIT = 300


def as_record(checkpoint):
    return {k: (v.tolist() if isinstance(v, np.ndarray) else v) for k, v in checkpoint.items()}


def verify_checkpoint(inst, checkpoint, cache):
    for vector, genotype in zip(checkpoint["objectives"], checkpoint["witnesses"], strict=True):
        key = bytes(genotype)
        if key not in cache:
            palette = {r: inst.candidates[i][genotype[i]] for i, r in enumerate(inst.roles)}
            check = oracle.evaluate(inst, palette)
            if not check.feasible:
                raise ValueError(f"Published witness is infeasible: {check.violations}")
            f1, f2, f3 = check.objectives
            cache[key] = (-f1, f2, f3)
        if tuple(vector) != cache[key]:
            raise ValueError("Independent encoded objectives disagree")


def match_prior(final, prior, inst):
    vectors = quality.minimization(final["objectives"]).tolist()
    expected = prior["archive"]
    if vectors != [p["objectives"] for p in expected]:
        raise ValueError("NSGA-II replay disagrees with the accepted final objective archive")
    for genotype, witness in zip(final["witnesses"], expected, strict=True):
        actual = [inst.candidates[i][a] for i, a in enumerate(genotype)]
        if actual != witness["candidate_ids_role_order"]:
            raise ValueError("NSGA-II replay disagrees with an accepted final witness")
    if any(final[k] != prior[k] for k in ("feasible_evaluations", "duplicate_evaluations")):
        raise ValueError("NSGA-II replay disagrees with accepted evaluation accounting")


def run_instance(cid, inst, path):
    from time import perf_counter
    prior = json.loads((PHASE4B / f"{cid}_runs.json").read_text())
    prior = {r["seed"]: r for r in prior["runs"]}
    evaluator = nsga2.Evaluator(inst)
    cache = {}
    with path.open("w") as stream:
        for method in search.METHODS:
            for seed in SEEDS:
                checkpoints, details = search.run(method, evaluator, seed)
                started = perf_counter()
                for checkpoint in checkpoints:
                    verify_checkpoint(inst, checkpoint, cache)
                if method == "nsga2":
                    match_prior(checkpoints[-1], prior[seed], inst)
                details["witness_check_s"] = perf_counter() - started
                row = {"instance": cid, "method": method, "seed": seed,
                       **details, "milestones": [as_record(c) for c in checkpoints]}
                stream.write(json.dumps(row, separators=(",", ":"), allow_nan=False) + "\n")
                stream.flush()
    return len(cache)


def metric_values(points, reference, normalized_reference, offset, scale, ref_point):
    normalized = (points - offset) / scale
    return {
        "hypervolume": quality.hypervolume(normalized, ref_point),
        "igd_plus": quality.igd_plus(normalized, normalized_reference),
        "outside_hv_box": int(np.count_nonzero(np.any(normalized >= ref_point, axis=1))),
        "reference_overlap": len(set(map(tuple, points)) & reference),
    }


def score_instance(cid, path, output, scales, sampled, certified):
    records = [json.loads(line) for line in path.read_text().splitlines()]
    exact = cid == EXACT
    accepted = quality.minimization(certified)
    samples = quality.minimization(sampled)
    finals = [np.asarray(r["milestones"][-1]["objectives"], dtype=np.int64).reshape(-1, 3)
              for r in records]
    pooled = quality.front(np.concatenate([accepted, samples, *finals]))
    if exact and (len(accepted) != 666 or set(map(tuple, pooled)) != set(map(tuple, accepted))):
        raise ValueError("A recorded vector contradicts the complete Darkly-8 reference")
    if len(accepted) and not set(map(tuple, accepted)) <= set(map(tuple, pooled)):
        raise ValueError("A recorded vector contradicts a certified Pareto vector")
    reference = accepted if exact else pooled
    vectors = set(map(tuple, reference))
    offset = np.array(scales["envelope_min"])
    scale = np.array(scales["normalization_denominator"])
    point = np.array(scales["hypervolume_reference_point"])
    if not np.array_equal(point, quality.REFERENCE_POINT):
        raise ValueError("Unexpected accepted HV reference point")
    normalized_reference = (reference - offset) / scale
    partial = (accepted - offset) / scale if len(accepted) and not exact else None
    reference_type = "complete_encoded" if exact else "matched_pooled_empirical"
    data = {
        "instance": cid, "objective_transform": ["-F1_rank", "F2_encoded", "F3_encoded"],
        "normalization_source": "Phase 4B fixed envelope",
        "offset": offset.tolist(), "scale": scale.tolist(),
        "hypervolume_reference": point.tolist(), "reference_type": reference_type,
        "reference_count": len(reference), "accepted_partial_count": 0 if exact else len(accepted),
        "reference_objectives_original_sense": quality.minimization(reference).tolist(),
        "math5_sampled_objectives": sampled,
        "accepted_partial_objectives": [] if exact else certified,
        "math5_sampled_metrics": metric_values(samples, vectors, normalized_reference, offset, scale, point),
    }
    if len(accepted):
        data["math7_reference_metrics"] = metric_values(
            accepted, vectors, normalized_reference, offset, scale, point
        )
    save_json(output / f"{cid}_reference.json", data)
    rows = []
    for record in records:
        for c in record["milestones"]:
            pts = np.asarray(c["objectives"], dtype=np.int64).reshape(-1, 3)
            values = metric_values(pts, vectors, normalized_reference, offset, scale, point)
            rows.append({
                "instance": cid, "method": record["method"], "seed": record["seed"],
                **{k: c[k] for k in ("evaluations", "feasible_evaluations", "feasible_rate",
                                     "duplicate_evaluations", "archive_size", "search_s")},
                "reference_type": reference_type, **values,
                "exact_recovered": values["reference_overlap"] if exact else None,
                "exact_recovery_rate": values["reference_overlap"] / len(reference) if exact else None,
                "partial_certified_overlap": len(set(map(tuple, pts)) & set(map(tuple, accepted)))
                    if partial is not None else None,
                "igd_plus_to_partial": quality.igd_plus((pts - offset) / scale, partial)
                    if partial is not None else None,
                "archive_processing_s": record["archive_processing_s"] if c["evaluations"] == search.BUDGET else None,
                "witness_check_s": record["witness_check_s"] if c["evaluations"] == search.BUDGET else None,
                "restarts": record.get("restarts") if c["evaluations"] == search.BUDGET else None,
                "accepted_moves": record.get("accepted_moves") if c["evaluations"] == search.BUDGET else None,
            })
    return rows


def summarize(rows):
    groups = defaultdict(list)
    for row in rows:
        groups[row["instance"], row["method"], row["evaluations"]].append(row)
    metrics = ("feasible_rate", "duplicate_evaluations", "archive_size", "search_s", "hypervolume",
               "igd_plus", "exact_recovered", "exact_recovery_rate", "partial_certified_overlap",
               "igd_plus_to_partial", "outside_hv_box", "archive_processing_s", "witness_check_s",
               "restarts", "accepted_moves")
    summary = []
    for (cid, method, count), group in groups.items():
        for metric in metrics:
            values = [r[metric] for r in group if r[metric] is not None]
            q1, med, q3 = np.quantile(values, (.25, .50, .75)) if values else (None, None, None)
            summary.append({
                "instance": cid, "method": method, "evaluations": count, "metric": metric,
                "runs": len(group), "defined_runs": len(values),
                "runs_with_feasible_archive": sum(x["archive_size"] > 0 for x in group),
                "minimum": min(values) if values else None, "q1": q1, "median": med, "q3": q3,
                "iqr": q3 - q1 if values else None, "maximum": max(values) if values else None,
            })
    return summary


def timeout(_signum, _frame):
    raise SystemExit("Phase 4C reached the 300-second wall limit; completed runs remain on disk.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=HERE / "results")
    output = parser.parse_args().output
    output.mkdir(parents=True, exist_ok=True)
    if any(output.iterdir()):
        parser.error("Use an empty output directory")
    signal.signal(signal.SIGALRM, timeout)
    signal.setitimer(signal.ITIMER_REAL, max(0.001, WALL_LIMIT - (perf_counter() - STARTED)))
    try:
        from experiments.phase4b_nsga2.benchmark import IDS
        from triobjective.run_math5 import sha256

        path = PHASE4B / "references.json"
        fixed_scales = json.loads(path.read_text())
        math7_path = ROOT / "math7/results/part_a_fronts.json"
        math7 = json.loads(math7_path.read_text())
        followup = json.loads((ROOT / "math7/results/followup_darkly8.json").read_text())
        if not followup["complete"] or any(followup["after"][k] for k in ("pending", "unresolved")):
            raise ValueError("Accepted Darkly-8 follow-up is incomplete")
        receipt = {
            "status": "running", "wall_limit_s": WALL_LIMIT, "sequential": True,
            "methods": search.METHODS, "seeds": SEEDS, "milestones": search.MILESTONES,
            "evaluation_budget": search.BUDGET, "fixed_scales_sha256": sha256(path),
            "math7_reference_sha256": sha256(math7_path),
            "preregistered_design_sha256": sha256(HERE / "DESIGN.md"),
            "phase4b_search_sha256": sha256(PHASE4B.parent / "nsga2.py"),
            "math5_results_sha256": sha256(ROOT / "triobjective/results/math5_results.json"),
            "python": platform.python_version(), "machine": platform.machine(),
            "numpy": np.__version__, "instances": [],
        }
        save_json(output / "receipt.json", receipt)
        rows = []
        for cid in IDS:
            began = perf_counter()
            source = ROOT / "triobjective/instances" / f"{cid}.json"
            inst = oracle.parse_instance(json.loads(source.read_text()))
            _, sampled, certified = accepted_sets(cid, math7, inst)
            raw = output / f"{cid}_checkpoints.jsonl"
            prior_hash = sha256(PHASE4B / f"{cid}_runs.json")
            verified = run_instance(cid, inst, raw)
            rows.extend(score_instance(cid, raw, output, fixed_scales[cid], sampled, certified))
            save_csv(output / "checkpoints.csv", rows)
            receipt["instances"].append({
                "instance": cid, "source_sha256": sha256(source), "phase4b_runs_sha256": prior_hash,
                "elapsed_s": perf_counter() - began, "witnesses_verified": verified,
                "runs": 30, "evaluations": 300_000, "matching_phase4b_replays": 10,
            })
            save_json(output / "receipt.json", receipt)
            print(f"{cid}: 30 runs, 300,000 evaluations, 10 Phase 4B matches, "
                  f"{perf_counter() - began:.1f} s.", flush=True)
        summary = summarize(rows)
        save_csv(output / "summary.csv", summary)
        from .figures import convergence
        convergence(output, summary, IDS)
        receipt.update(status="completed", total_runs=len(IDS) * 30,
                       evaluations=len(IDS) * 30 * search.BUDGET,
                       measured_wall_s=perf_counter() - STARTED)
        save_json(output / "receipt.json", receipt)
        print(f"Completed in {receipt['measured_wall_s']:.2f} s.", flush=True)
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)


if __name__ == "__main__":
    main()
