"""Run the fixed Phase 4B design sequentially and report recorded comparisons."""

import argparse
from collections import defaultdict
import csv
from importlib.metadata import version
import json
import os
from pathlib import Path
import platform
import signal
from time import perf_counter

STARTED = perf_counter()

import numpy as np

from benchmarks import common
from triobjective import run_math5 as m5
from verification import enumeration_oracle as oracle

from . import nsga2, quality

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
IDS = ("flatly-8", "darkly-8", "lux-8", "flatly-16", "darkly-16", "lux-16")
SEEDS = tuple(range(10))
WALL_LIMIT = 300


def save_json(path, obj):
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(obj, separators=(",", ":"), allow_nan=False) + "\n")
    temp.replace(path)


def save_csv(path, rows):
    columns = list(dict.fromkeys(key for row in rows for key in row))
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def accepted_sets(instance_id, source, inst):
    math5 = common.math5_record(instance_id)
    sampled = [m5.vec(p) for p in math5["front"]]
    for point in math5["front"]:
        check = oracle.evaluate(inst, point["candidate_ids"])
        if not check.feasible or check.objectives != m5.vec(point):
            raise ValueError("Invalid Math 5 reference witness")
    certified = []
    record = source.get(instance_id)
    if record:
        name = f"{instance_id}.followup.json" if instance_id == "darkly-8" else f"{instance_id}.json"
        state = json.loads((ROOT / "math7/state" / name).read_text())
        certified = sorted({tuple(obj) for obj, _ in state["points"]})
        if set(certified) != set(map(tuple, record["vectors"])):
            raise ValueError("Math 7 state and front export disagree")
        for point, palette in state["points"]:
            check = oracle.evaluate(inst, dict(zip(inst.roles, palette, strict=True)))
            if not check.feasible or check.objectives != tuple(point):
                raise ValueError("Invalid Math 7 reference witness")
    return math5, sampled, certified


def run_instance(cid, output, raw_csv_rows, references, meta):
    started = perf_counter()
    case, inst, alpha, held = common.instance(cid)
    path = ROOT / "triobjective/instances" / f"{cid}.json"
    independent = oracle.parse_instance(json.loads(path.read_text()))
    assert inst.roles == independent.roles and inst.candidates == independent.candidates
    math5, sampled, certified = accepted_sets(cid, references, independent)
    evaluator = nsga2.Evaluator(inst)
    cache = {}
    runs = []
    records = [{
        "instance": cid, "method": "math5_sampled", "seed": None,
        "scope": "sampled MILP front with payoff endpoints",
        "historical_runtime_s": math5["runtime_s"], "objectives": sampled,
    }]
    if certified:
        exact = cid == "darkly-8"
        if exact and (len(certified) != 666 or not set(sampled) <= set(certified)):
            raise ValueError("Unexpected complete Darkly-8 reference")
        records.append({
            "instance": cid, "method": "math7_complete" if exact else "math7_partial", "seed": None,
            "scope": "complete encoded front" if exact else "partial certified set",
            "objectives": certified,
        })
    for seed in SEEDS:
        result = nsga2.search(evaluator, seed)
        verification_started = perf_counter()
        archive = []
        for point, genotype in zip(result.points, result.witnesses, strict=True):
            obj = (-int(point[0]), int(point[1]), int(point[2]))
            palette = tuple(inst.candidates[r][a] for r, a in enumerate(genotype))
            if palette not in cache:
                checked = oracle.evaluate(independent, dict(zip(independent.roles, palette, strict=True)))
                if not checked.feasible or obj != checked.objectives:
                    raise ValueError(f"{cid} seed {seed}: encoded verification failed")
                fresh = m5.verify(case, inst, alpha, held, palette, objectives=obj)
                cache[palette] = (checked.objectives, fresh)
            verified, full = cache[palette]
            if obj != verified:
                raise ValueError("Unexpected objective vector for verified palette")
            archive.append({
                "objectives": obj, "candidate_ids_role_order": palette,
                "separation_normalized": full["separation_normalized"],
                "fidelity_weighted_delta_e2000": full["fidelity_weighted_delta_e2000"],
                "modeled_nexus_one_power_mW_per_pixel": full["power_mW_per_pixel_area_weighted"],
            })
        row = {
            "instance": cid, "method": "nsga2", "seed": seed,
            "scope": "full multiobjective search",
            "evaluations": result.evaluations, "feasible_evaluations": result.feasible_evaluations,
            "feasible_evaluation_rate": result.feasible_evaluations / result.evaluations,
            "duplicate_evaluations": result.duplicate_evaluations,
            "first_feasible_evaluation": result.first_feasible_evaluation,
            "search_runtime_s": result.runtime_s,
            "verification_runtime_s": perf_counter() - verification_started,
            "archive_size": len(archive),
        }
        raw_csv_rows.append(row)
        runs.append({**row, "archive": archive})
        save_json(output / f"{cid}_runs.json", {"role_order": inst.roles,
                  "instance_sha256": m5.sha256(path), "runs": runs})
        save_csv(output / "nsga2_runs.csv", raw_csv_rows)
        records.append({**row, "objectives": [w["objectives"] for w in archive]})
    meta["instances_completed"].append({
        "instance": cid, "wall_s": perf_counter() - started,
        "independently_verified_distinct_witnesses": len(cache),
    })
    save_json(output / "receipt.json", meta)
    print(f"{cid}: 10/10 seeds, 100,000 evaluations, "
          f"median archive {np.median([r['archive_size'] for r in runs]):g}, "
          f"{perf_counter() - started:.1f} s elapsed for instance.", flush=True)
    return records


def math6_aggregates():
    groups = defaultdict(list)
    with (ROOT / "benchmarks/results/baseline_runs.csv").open(newline="") as stream:
        for r in csv.DictReader(stream):
            groups[r["instance"], r["method"], r["seed"]].append(r)
    by_instance = defaultdict(list)
    for (cid, method, seed), rows in sorted(groups.items()):
        if len(rows) != 25 or len({(r["eps2_index"], r["eps3_index"]) for r in rows}) != 25:
            raise ValueError("Unexpected historical grid coverage")
        points = [tuple(int(r[k]) for k in ("F1_rank", "F2_encoded", "F3_encoded"))
                  for r in rows if r["feasible"] == "True"]
        by_instance[cid].append({
            "instance": cid, "method": f"math6_{method}", "seed": int(seed) if seed else None,
            "scope": "retained incumbents across 25 historical epsilon cells",
            "evaluations": sum(int(r["evaluations"]) for r in rows),
            "historical_runtime_s": sum(float(r["runtime_s"]) for r in rows),
            "feasible_cells_with_return": len(points),
            "objectives": points,
        })
    return by_instance


def compare(all_records, output):
    rows = []
    metadata = {}
    legacy = math6_aggregates()
    for cid, recs in all_records.items():
        recs = recs + legacy[cid]
        approximations = [quality.front(quality.minimization(r["objectives"])) for r in recs]
        envelope = np.concatenate(approximations)
        minimum, maximum = envelope.min(axis=0), envelope.max(axis=0)
        scale = np.maximum(maximum - minimum, 1)
        certified = next((p for r, p in zip(recs, approximations, strict=True)
                          if r["method"] in {"math7_complete", "math7_partial"}), None)
        exact = cid == "darkly-8"
        reference = certified if exact else quality.front(envelope)
        if exact:
            if not np.array_equal(reference, quality.front(envelope)):
                raise ValueError("A found objective vector contradicts the complete Darkly-8 front")
        ref_kind = "complete_encoded_darkly8" if exact else "pooled_empirical"
        ref = (reference - minimum) / scale
        ref_set = set(map(tuple, reference))
        certified_set = set(map(tuple, certified)) if certified is not None else set()
        metadata[cid] = {
            "objective_transform": ["-F1_rank", "F2_encoded", "F3_encoded"],
            "envelope_min": minimum.tolist(), "envelope_max": maximum.tolist(),
            "normalization_denominator": scale.tolist(),
            "hypervolume_reference_point": quality.REFERENCE_POINT,
            "igd_reference_type": ref_kind, "igd_reference_size": len(reference),
            "igd_reference_vectors_original_sense": quality.minimization(reference).tolist(),
            "certified_reference_size": len(certified_set),
        }
        for record, points in zip(recs, approximations, strict=True):
            pp = (points - minimum) / scale
            keys = set(map(tuple, points))
            rows.append({
                **{k: v for k, v in record.items() if k != "objectives"},
                "unique_nondominated_vectors": len(points),
                "normalized_hypervolume": quality.hypervolume(pp),
                "igd_plus": quality.igd_plus(pp, ref),
                "igd_reference_type": ref_kind,
                "empirical_reference_overlap": None if exact else len(keys & ref_set),
                "exact_vectors_recovered": len(keys & ref_set) if exact else None,
                "exact_recovery_rate": len(keys & ref_set) / len(ref_set) if exact else None,
                "certified_reference_overlap": len(keys & certified_set) if certified_set else None,
                "igd_plus_to_certified_subset": (
                    quality.igd_plus(pp, (certified - minimum) / scale)
                    if certified is not None and not exact else None
                ),
            })
    save_csv(output / "comparison_runs.csv", rows)
    save_json(output / "references.json", metadata)
    return rows, metadata


def summarize(rows, output):
    groups = defaultdict(list)
    for r in rows:
        groups[r["instance"], r["method"]].append(r)
    fields = ("evaluations", "feasible_evaluation_rate", "duplicate_evaluations", "first_feasible_evaluation",
              "feasible_cells_with_return", "unique_nondominated_vectors", "normalized_hypervolume",
              "igd_plus", "exact_vectors_recovered", "exact_recovery_rate", "certified_reference_overlap",
              "igd_plus_to_certified_subset", "search_runtime_s", "verification_runtime_s", "historical_runtime_s")
    stats = []
    for (cid, method), members in groups.items():
        for field in fields:
            values = [r[field] for r in members if r.get(field) is not None]
            if not values:
                continue
            low, q1, median, q3, high = np.quantile(values, (0, .25, .5, .75, 1))
            smaller = ("runtime" in field or field.startswith("igd") or
                       field in {"evaluations", "duplicate_evaluations", "first_feasible_evaluation"})
            stats.append({
                "instance": cid, "method": method, "metric": field, "runs": len(values),
                "min": low, "q1": q1, "median": median, "q3": q3, "iqr": q3 - q1, "max": high,
                "best": low if smaller else high, "worst": high if smaller else low,
            })
    save_csv(output / "summary.csv", stats)
    save_json(output / "summary.json", stats)
    return stats


def timeout(_signum, _frame):
    raise SystemExit("Phase 4B stopped at the 300-second wall limit; completed run artifacts were saved.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=HERE / "results")
    args = parser.parse_args()
    output = args.output
    output.mkdir(parents=True, exist_ok=True)
    if any(output.iterdir()):
        parser.error("Use an empty output directory to preserve existing runs")
    signal.signal(signal.SIGALRM, timeout)
    signal.setitimer(signal.ITIMER_REAL, WALL_LIMIT - (perf_counter() - STARTED))
    try:
        audit_paths = ("triobjective/results/math5_results.json", "math7/results/part_a_fronts.json",
                       "math7/results/followup_darkly8.json", "benchmarks/results/baseline_runs.csv")
        meta = {
            "checkpoint": "ca31bcdebb1536a6adf064db1a2d0bff505dc6e8",
            "population": nsga2.POPULATION, "budget_per_seed": nsga2.BUDGET, "seeds": SEEDS,
            "crossover_probability": nsga2.CROSSOVER, "mutation_per_gene": "1 / number of roles",
            "rng": "NumPy default_rng (PCG64)",
            "wall_limit_s": WALL_LIMIT, "execution": "sequential",
            "thread_environment": {k: os.environ.get(k) for k in ("OPENBLAS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "OMP_NUM_THREADS")},
            "environment": {"python": platform.python_version(), "architecture": platform.machine(),
                            "os": platform.system(), "numpy": version("numpy"), "scipy": version("scipy"),
                            "colour-science": version("colour-science"), "matplotlib": version("matplotlib")},
            "accepted_reference_sha256": {p: m5.sha256(ROOT / p) for p in audit_paths},
            "instances_completed": [],
        }
        save_json(output / "receipt.json", meta)
        references = json.loads((ROOT / audit_paths[1]).read_text())
        followup = json.loads((ROOT / audit_paths[2]).read_text())
        if not followup["complete"] or followup["after"]["pending"] or followup["after"]["unresolved"]:
            raise ValueError("Darkly-8 follow-up did not close all boxes")
        records, raw_rows = {}, []
        for cid in IDS:
            records[cid] = run_instance(cid, output, raw_rows, references, meta)
        rows, refs = compare(records, output)
        stats = summarize(rows, output)
        meta.update(status="results_saved", fully_verified_runs=len(raw_rows),
                    total_nsga2_evaluations=sum(r["evaluations"] for r in raw_rows),
                    elapsed_before_figures_s=perf_counter() - STARTED)
        save_json(output / "receipt.json", meta)
        from .figures import make_figures
        make_figures(output, rows, stats, refs)
        meta.update(status="completed", elapsed_wall_s=perf_counter() - STARTED)
        save_json(output / "receipt.json", meta)
        print(f"Completed in {meta['elapsed_wall_s']:.1f} s.", flush=True)
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)


if __name__ == "__main__":
    main()
