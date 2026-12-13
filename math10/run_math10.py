"""Math 10 experiments: certified additive epsilon-Pareto sets (strict 300 s total budget).

    PYTHONPATH=src .venv/bin/python -B -m math10.run_math10

Order (priority): V reduced real instances vs oracle (all three tolerances) -> D darkly-8 at
coarse, medium, fine vs the complete 666-vector front -> F other instances (K=8 medium, K=16
coarse, then remaining combinations while budget lasts). Every run has its own wall limit,
every solver call min(10 s, remaining), checkpoints every 10 box solves (resumable from
math10/state/), and progress output. Stored Math 5 / Math 7 / Phase 4C results are reused.
"""

from __future__ import annotations

import csv
import json
import statistics
import time
from pathlib import Path

from benchmarks import backends, common
from math10 import eps_pareto as ep
from math7 import pareto_boxes as pb
from math7 import run_part_a as A7
from math7.followup_darkly8 import DeadlineSolver
from solver_prototype import milp_prototype as solver
from triobjective import run_math5 as m5

eo = solver.oracle
HERE = Path(__file__).resolve().parent
RES, STATE = HERE / "results", HERE / "state"
ROOT = common.ROOT
BUDGET = 300.0
CALL_LIMIT = 10.0
P4C = ROOT / "experiments" / "phase4c_fair_benchmark" / "results"
PLAN = ([("darkly-8", t, 60.0) for t in ("coarse", "medium", "fine")]
        + [(c, "medium", 40.0) for c in ("flatly-8", "lux-8")]
        + [(c, "coarse", 30.0) for c in ("flatly-16", "darkly-16", "lux-16")]
        + [(c, "coarse", 30.0) for c in ("flatly-8", "lux-8")]
        + [(c, "medium", 30.0) for c in ("flatly-16", "darkly-16", "lux-16")]
        + [(c, "fine", 30.0) for c in ("flatly-8", "lux-8")])


class Clock:
    def __init__(self):
        self.start = time.perf_counter()

    def left(self):
        return BUDGET - (time.perf_counter() - self.start)

    def elapsed(self):
        return time.perf_counter() - self.start


def levels_raw(cid):
    graph = common.cases()[cid].graph
    if {e["normalization_delta_e"] for e in graph["separation_edges"]} != {10.0}:
        raise ValueError("raw separation mapping assumes normalization 10 on every edge")
    return [10.0 * v for v in common.cases()[cid].levels]


def fallbacks():
    return (("presolve_off", backends.make_backend(presolve=False)),)


def run_box_enumeration(cid, inst, tol, deadline, state_path=None, verify=None):
    case, _, alpha, held = common.instance(cid)
    verify = verify or A7.verifier(case, inst, alpha, held)
    solve = ep.milp_eps_solver(DeadlineSolver(deadline), inst, levels_raw(cid), tol.eps1, verify, CALL_LIMIT, fallbacks())
    state = json.loads(state_path.read_text()) if state_path is not None and state_path.exists() else None
    e = ep.EpsEnumerator(solve, tol.E2, tol.E3, state)
    t0 = time.perf_counter()
    stop = "complete"
    while e.pending:
        if time.perf_counter() >= deadline - 0.5:
            stop = "time_limit"
            break
        e.run(max_box_solves=10, max_seconds=max(0.0, deadline - time.perf_counter()))
        if state_path is not None:
            e.save(state_path)
    if stop == "complete" and e.unresolved():
        stop = "unresolved_boxes"
    return e, stop, time.perf_counter() - t0


# ---------------------------------------------------------------------------
# Reference sets reused from accepted artifacts
# ---------------------------------------------------------------------------


def references(cid):
    ref = json.loads((P4C / f"{cid}_reference.json").read_text())
    out = {"phase4c_reference": [tuple(v) for v in ref["reference_objectives_original_sense"]],
           "phase4c_reference_type": ref["reference_type"],
           "math5_sampled": [m5.vec(p) for p in common.math5_record(cid)["front"]]}
    path = ROOT / "math7" / "state" / (f"{cid}.followup.json" if cid == "darkly-8" else f"{cid}.json")
    if path.exists():
        st = json.loads(path.read_text())
        out["math7"] = [tuple(v) for v, _ in st["points"]]
        out["math7_complete"] = (not st["pending"]) and not any(r["status"] == pb.UNRESOLVED for _, r in st["done"])
    nsga = []
    for line in (P4C / f"{cid}_checkpoints.jsonl").read_text().splitlines():
        rec = json.loads(line)
        if rec["method"] == "nsga2":
            last = max(rec["milestones"], key=lambda m: m["evaluations"])
            # Phase 4C stores archives in minimization coordinates (-F1, F2, F3); convert to (F1, F2, F3).
            if any(v[0] > 0 for v in last["objectives"]):
                raise ValueError("unexpected sign convention in the Phase 4C archive")
            nsga.append([(-v[0], v[1], v[2]) for v in last["objectives"]])
    if any(v[0] < 0 for v in out["phase4c_reference"]):
        raise ValueError("unexpected sign convention in the Phase 4C reference")
    out["nsga2_final_archives"] = nsga
    return out, ref


def metrics(vectors, cid, env, reference_norm):
    lv = levels_raw(cid)
    pts = ep.normalize(ep.physical(vectors, lv), env)
    return {"size": len(vectors), "hypervolume": ep.hypervolume(pts) if pts else 0.0,
            "igd_plus": ep.igd_plus(pts, reference_norm)}


# ---------------------------------------------------------------------------


def stage_validation(clock):
    rows = []
    for cid in ("flatly-8", "darkly-8", "lux-8"):
        case, _, alpha, held = common.instance(cid)
        for keep in (2, 3):
            inst = eo.parse_instance(A7.reduced(A7.raw_instance(cid), keep))
            N = {p.objectives for p in eo.pareto_front(inst).points}
            for tname in ep.TOLERANCES:
                tol = ep.tolerance(tname)
                e, stop, wall = run_box_enumeration(cid, inst, tol, time.perf_counter() + min(15.0, clock.left()),
                                                    verify=A7.verifier(case, inst, alpha, held))
                R = set(e.points)
                rep = ep.coverage_report(R, N, levels_raw(cid), tol)
                rows.append({"instance": cid, "keep": keep, "tolerance": tname, "exact_front": len(N), "representatives": len(R),
                             "complete": e.complete(), "stop": stop, "subset_of_exact_front": R <= N,
                             "uncovered_exact_vectors": rep["uncovered"], "max_normalized_error": rep["max_normalized_error"],
                             "box_solves": e.stats["box_solves"], "milp_calls": e.stats["solver_calls"], "wall_s": wall})
        print(f"[{clock.elapsed():6.1f}s] V {cid} validated", flush=True)
    return rows


def stage_runs(clock):
    rows = []
    STATE.mkdir(parents=True, exist_ok=True)
    for cid, tname, limit in PLAN:
        tol = ep.tolerance(tname)
        if clock.left() <= 1.0:
            rows.append({"instance": cid, "tolerance": tname, "stop": "NOT_RUN (total budget)"})
            continue
        _, inst, _, _ = common.instance(cid)
        deadline = time.perf_counter() + min(limit, clock.left())
        e, stop, wall = run_box_enumeration(cid, inst, tol, deadline, STATE / f"{cid}-{tname}.json")
        rows.append({"instance": cid, "tolerance": tname, "E2": tol.E2, "E3": tol.E3, "stop": stop,
                     "certified_complete_coverage": e.complete(), "representatives": len(e.points),
                     "pending_boxes": len(e.pending), "unresolved_boxes": len(e.unresolved()),
                     "box_solves": e.stats["box_solves"], "milp_calls": e.stats["solver_calls"],
                     "inherited": e.stats["inherited"], "duplicate_vectors": e.stats["duplicate_vectors"],
                     "solver_time_s": e.stats["solve_time_s"], "wall_s_this_run": wall,
                     "representative_vectors": json.dumps(sorted(map(list, e.points)))})
        print(f"[{clock.elapsed():6.1f}s] {cid} {tname}: {stop}, {len(e.points)} reps, pending={len(e.pending)} "
              f"unresolved={len(e.unresolved())}, solves={e.stats['box_solves']}", flush=True)
    return rows


def stage_compare(run_rows):
    out = []
    for cid in ("flatly-8", "darkly-8", "lux-8", "flatly-16", "darkly-16", "lux-16"):
        refs, ref_json = references(cid)
        lv = levels_raw(cid)
        env = ep.envelope(ref_json, lv)
        reference = refs["phase4c_reference"]
        ref_norm = ep.normalize(ep.physical(reference, lv), env)
        known = set(reference) | set(refs["math5_sampled"]) | set(refs.get("math7", []))
        sets = {"math5_sampled": refs["math5_sampled"]}
        if "math7" in refs:
            sets["math7_complete" if refs["math7_complete"] else "math7_partial"] = refs["math7"]
        for r in run_rows:
            if r["instance"] == cid and "representative_vectors" in r:
                sets[f"eps_{r['tolerance']}"] = [tuple(v) for v in json.loads(r["representative_vectors"])]
        for name, vecs in sets.items():
            row = {"instance": cid, "set": name, "reference_type": refs["phase4c_reference_type"], **metrics(vecs, cid, env, ref_norm)}
            for tname in ep.TOLERANCES:
                rep = ep.coverage_report(vecs, sorted(known), lv, ep.tolerance(tname))
                row[f"known_uncovered_at_{tname}"] = rep["uncovered"]
                row[f"known_max_norm_error_at_{tname}"] = rep["max_normalized_error"]
            row["known_reference_vectors"] = len(known)
            if name.startswith("eps_"):
                row.update(theorem4_check(cid, name[4:], vecs, sorted(known), lv))
            out.append(row)
        archives = [metrics(a, cid, env, ref_norm) for a in refs["nsga2_final_archives"] if a]
        out.append({"instance": cid, "set": "nsga2_final_archive_median_of_10", "reference_type": refs["phase4c_reference_type"],
                    "size": statistics.median(m["size"] for m in archives),
                    "hypervolume": statistics.median(m["hypervolume"] for m in archives),
                    "igd_plus": statistics.median(m["igd_plus"] for m in archives), "known_reference_vectors": len(known)})
    return out


def theorem4_check(cid, tname, reps, known, lv):
    """Every known vector not covered by the representatives must lie in a pending or unresolved box."""
    path = STATE / f"{cid}-{tname}.json"
    if not path.exists():
        return {}
    st = json.loads(path.read_text())
    open_boxes = [tuple(b) for b in st["pending"]] + [tuple(b) for b, r in st["done"] if r["status"] == pb.UNRESOLVED]
    tol = ep.tolerance(tname)
    unexplained = 0
    for n in known:
        if any(ep.covers(r, n, lv, tol) for r in reps):
            continue
        if not any(pb.contains(b, n) for b in open_boxes):
            unexplained += 1
    if unexplained:
        raise ValueError(f"Theorem 4 violated for {cid} {tname}: {unexplained} uncovered vectors outside open boxes")
    return {"open_boxes": len(open_boxes), "uncovered_known_outside_open_boxes": unexplained}


def write_csv(name, rows):
    with (RES / name).open("w", newline="") as handle:
        w = csv.DictWriter(handle, fieldnames=list(dict.fromkeys(k for r in rows for k in r)))
        w.writeheader()
        w.writerows(rows)


def run():
    RES.mkdir(parents=True, exist_ok=True)
    clock = Clock()
    v = stage_validation(clock)
    write_csv("validation_reduced.csv", v)
    runs = stage_runs(clock)
    write_csv("runs.csv", runs)
    wall = clock.elapsed()
    comp = stage_compare(runs)
    write_csv("comparison.csv", comp)
    meta = {"budget_s": BUDGET, "experiment_wall_s": wall, "comparison_post_processing_s": clock.elapsed() - wall,
            "call_limit_s": CALL_LIMIT,
            "tolerances": {n: {"eps1_dE00": t[0], "eps2_weighted_dE00": t[1], "eps3_mW_per_pixel": t[2],
                               "E2": ep.tolerance(n).E2, "E3": ep.tolerance(n).E3} for n, t in ep.TOLERANCES.items()},
            "encoding_error_bounds": {"fidelity": ep.DELTA2, "power_mW_per_pixel": ep.DELTA3},
            "inputs_sha256": {p: m5.sha256(ROOT / p) for p in (
                "math7/state/darkly-8.followup.json", "triobjective/results/math5_results.json",
                "experiments/phase4c_fair_benchmark/results/darkly-8_reference.json")}}
    (RES / "meta.json").write_text(json.dumps(meta, indent=1) + "\n")
    print(f"experiments {wall:.1f}s of {BUDGET}s (+{meta['comparison_post_processing_s']:.1f}s post-processing)", flush=True)


def compare_only():
    """Re-run the post-processing comparison from stored runs.csv (no solver calls)."""
    with (RES / "runs.csv").open(newline="") as handle:
        runs = list(csv.DictReader(handle))
    t0 = time.perf_counter()
    write_csv("comparison.csv", stage_compare(runs))
    meta = json.loads((RES / "meta.json").read_text())
    meta["comparison_post_processing_s"] = time.perf_counter() - t0
    meta["comparison_note"] = "Recomputed after correcting the Phase 4C NSGA-II archive sign convention (no solver calls)."
    (RES / "meta.json").write_text(json.dumps(meta, indent=1) + "\n")


if __name__ == "__main__":
    import sys
    from math7.pin_guard import require_scratch
    require_scratch("math10.run_math10")   # resumes from and rewrites math10/state and math10/results
    compare_only() if sys.argv[1:] == ["compare"] else run()
