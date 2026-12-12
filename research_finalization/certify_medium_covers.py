"""R5: integrity and independent CP-SAT certification of the completed K=16 medium epsilon-covers.

    PYTHONPATH=. math13/.venv/bin/python -B -m research_finalization.certify_medium_covers \
        --state-dir research_finalization/r5_candidates --out research_finalization/r5_results [--budget 540]

Inputs (read only): the two completed candidate checkpoints, the accepted Math 10B recovery states they continued, the
Math 10 originals, triobjective/instances, math13b/results/inputs.json. Nothing accepted is written.
It reuses math13.cpsat_model and math13b.coverage unchanged, and research_finalization.verify_recovered (R1).

A. integrity: SHA-256, state structure, accepted vectors/witnesses/finished-box records preserved, actual vector
   differences, zero pending and unresolved boxes, child-box closure under the medium E2/E3 (proves the tolerance used).
B. per added representative (CP-SAT): stored witness (two evaluators), attainability, nondominance (R1 `classify`).
C. global coverage by the completed cover, encoded and raw exact-epsilon (Math 13B), INFEASIBLE only.
D. controls: accepted partial cover must give a verified counterexample; seeded leave-one-out sample; medium cover
   against FINE tolerances; corrupted witness rejected.
Only INFEASIBLE (coverage / dominator search) and a verified feasible assignment (attainer) count as success.
UNKNOWN, timeouts and an exhausted budget are recorded as unresolved and fail the certification.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import random
import resource
import sys
import time
from pathlib import Path

import ortools

from math13.cpsat_model import CERTIFIED, INFEASIBLE, Model, VerificationError, verify_assignment
from math13b import coverage as cov
from research_finalization import verify_recovered as vr

ROOT = Path(__file__).resolve().parents[1]
RUNS = {
    "flatly-16": {"expected_sha256": "1744464b1a8bf1ca652a207084fde1d42c0dabf04b93e3052337b5530a0a7e6f",
                  "accepted_points": 183, "accepted_pending": 49, "expected_added": 108, "expected_final": 291},
    "lux-16": {"expected_sha256": "49b7e1db4e95511d98666649311e40c4a700c624cc28db9dfcfe335743f2db02",
               "accepted_points": 149, "accepted_pending": 53, "expected_added": 115, "expected_final": 264},
}
TOL = "medium"
PER_CALL = 30.0
PROTECTED = ("math", "triobjective", "paper", "verification", "experiments", "benchmarks", "external_validation",
             "oled_model", "data", "results", "figures")


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def key(b):
    return tuple(b)


def integrity(cid, cand_path, inp):
    acc_path = ROOT / "math10b" / "state" / f"{cid}-{TOL}.recovery.json"
    orig_path = ROOT / "math10" / "state" / f"{cid}-{TOL}.json"
    exp = RUNS[cid]
    cand, acc, orig = (json.loads(p.read_text()) for p in (cand_path, acc_path, orig_path))
    tol = inp["tolerances"][TOL]
    diff = vr.vector_diff(vr.load_points(acc_path), vr.load_points(cand_path))
    diff_orig = vr.vector_diff(vr.load_points(orig_path), vr.load_points(cand_path))
    done = {key(b): r for b, r in cand["done"]}
    acc_done = {key(b): json.dumps(r, sort_keys=True) for b, r in acc["done"]}
    preserved = all(b in done and json.dumps(done[b], sort_keys=True) == r for b, r in acc_done.items())
    unresolved = sum(1 for r in done.values() if r.get("status") == "UNRESOLVED")
    missing_children = 0
    for (b2, b3), r in done.items():
        if r.get("status") == "CERTIFIED":
            z = r["vector"]
            for child in ((z[1] - tol["E2"] - 1, b3), (b2, z[2] - tol["E3"] - 1)):
                if child not in done:
                    missing_children += 1
    raw = json.loads((ROOT / "triobjective" / "instances" / f"{cid}.json").read_text())
    model = Model(raw)
    witness_bad = 0
    for v, a in vr.load_points(cand_path):
        try:
            verify_assignment(raw, model.inst, a, claimed=v)
        except (VerificationError, KeyError, ValueError):
            witness_bad += 1
    return {
        "instance": cid, "tolerance": TOL, "candidate": str(cand_path.relative_to(ROOT)),
        "sha256": sha(cand_path), "expected_sha256": exp["expected_sha256"], "sha256_matches_r2b_record": sha(cand_path) == exp["expected_sha256"],
        "state_keys": sorted(cand), "tolerance_used": {"eps1": tol["eps1"], "E2": tol["E2"], "E3": tol["E3"]},
        "inputs_sha256": {str(p.relative_to(ROOT)): sha(p) for p in (acc_path, orig_path, ROOT / "triobjective" / "instances" / f"{cid}.json",
                                                                      ROOT / "math13b" / "results" / "inputs.json")},
        "accepted_points": diff["original_points"], "accepted_pending": len(acc["pending"]),
        "candidate_points": diff["recovered_points"], "candidate_distinct": diff["recovered_distinct"],
        "added_vs_accepted": len(diff["added"]), "removed_vs_accepted": len(diff["removed"]),
        "witness_changed_vs_accepted": len(diff["witness_changed"]),
        "added_vs_math10_original": len(diff_orig["added"]), "removed_vs_math10_original": len(diff_orig["removed"]),
        "pending_boxes": len(cand["pending"]), "unresolved_boxes": unresolved,
        "finished_boxes": len(done), "accepted_finished_box_records_preserved": preserved,
        "children_missing_from_done": missing_children, "witnesses_failing_two_evaluators": witness_bad,
        "mutually_nondominated": not any(vr.oracle.dominates(u, v) for u in [p for p, _ in vr.load_points(cand_path)]
                                         for v in [p for p, _ in vr.load_points(cand_path)]),
        "stats_accepted": acc["stats"], "stats_candidate": cand["stats"],
        "expected": exp,
        "ok": (sha(cand_path) == exp["expected_sha256"] and diff["original_points"] == exp["accepted_points"]
               and len(acc["pending"]) == exp["accepted_pending"] and len(diff["added"]) == exp["expected_added"]
               and not diff["removed"] and not diff["witness_changed"] and diff["recovered_points"] == exp["expected_final"]
               and diff["recovered_points"] == diff["recovered_distinct"] and not cand["pending"] and unresolved == 0
               and preserved and missing_children == 0 and witness_bad == 0),
        "_added": diff["added"], "_witness": diff["recovered_witness"],
    }


def run_controls(cid, cand_path, inp, deadline, seed=0):
    raw = json.loads((ROOT / "triobjective" / "instances" / f"{cid}.json").read_text())
    model = Model(raw)
    levels = inp["levels_raw"][cid]
    tol = inp["tolerances"][TOL]
    reps = [v for v, _ in vr.load_points(cand_path)]
    out = {}
    # (a) accepted partial cover (pending boxes): must give a verified counterexample in both notions.
    acc = f"math10b/state/{cid}-{TOL}.recovery.json"
    row = cov.verify_cover(cid, TOL, acc, inp, deadline, partial=True)
    out["accepted_partial_cover"] = {"encoded": row["encoded"]["verdict"], "raw": row["raw_exact_eps"]["verdict"],
                                     "encoded_ce_verified": row["encoded"].get("counterexample", {}).get("violates_every_cut"),
                                     "raw_ce_verified": row["raw_exact_eps"].get("counterexample", {}).get("violates_every_cut"),
                                     "ce_inside_pending_box": row["encoded"].get("counterexample", {}).get("inside_pending_box"),
                                     "pass": row["encoded"]["verdict"] == "COUNTEREXAMPLE" and row["raw_exact_eps"]["verdict"] == "COUNTEREXAMPLE"
                                     and bool(row["encoded"]["counterexample"]["violates_every_cut"])
                                     and bool(row["raw_exact_eps"]["counterexample"]["violates_every_cut"])}
    # (b) seeded leave-one-out sample: a verified counterexample, or INFEASIBLE (that representative is redundant).
    rng = random.Random(seed)
    sample = rng.sample(range(len(reps)), 20)
    loo, unresolved = [], 0
    for k in sample:
        sub = reps[:k] + reps[k + 1:]
        cl = cov.cuts(sub, levels, tol, inp, "encoded")
        rec = cov.find_uncovered(model, cl, PER_CALL, deadline)
        if rec.status == CERTIFIED:
            ce = cov.check_counterexample(model, rec, sub, cl, levels, tol)
            ce["covered_by_removed_rep"] = cov.covers_encoded(reps[k], tuple(ce["vector"]), levels, tol)
            loo.append({"removed": list(reps[k]), "verdict": "COUNTEREXAMPLE", "verified": bool(ce["violates_every_cut"] and ce["encoded_uncovered_by_set"] and ce["covered_by_removed_rep"])})
        elif rec.status == INFEASIBLE:
            loo.append({"removed": list(reps[k]), "verdict": "REDUNDANT_REPRESENTATIVE", "verified": True})
        else:
            unresolved += 1
            loo.append({"removed": list(reps[k]), "verdict": "UNRESOLVED", "verified": False})
    out["leave_one_out_sample"] = {"sampled": len(loo), "counterexamples": sum(x["verdict"] == "COUNTEREXAMPLE" for x in loo),
                                   "redundant": sum(x["verdict"] == "REDUNDANT_REPRESENTATIVE" for x in loo), "unresolved": unresolved,
                                   "all_counterexamples_verified": all(x["verified"] for x in loo if x["verdict"] == "COUNTEREXAMPLE"),
                                   "rows": loo, "pass": unresolved == 0 and any(x["verdict"] == "COUNTEREXAMPLE" for x in loo)
                                   and all(x["verified"] for x in loo)}
    # (c) medium representatives against the FINE tolerance: a medium cover is not a fine cover.
    fine = inp["tolerances"]["fine"]
    cl = cov.cuts(reps, levels, fine, inp, "encoded")
    rec = cov.find_uncovered(model, cl, PER_CALL, deadline)
    ce = cov.check_counterexample(model, rec, reps, cl, levels, fine) if rec.status == CERTIFIED else None
    out["medium_cover_against_fine_tolerance"] = {"status": rec.raw_statuses, "verdict": "COUNTEREXAMPLE" if rec.status == CERTIFIED else
                                                  ("COVERED" if rec.status == INFEASIBLE else "UNRESOLVED"),
                                                  "ce_verified": bool(ce and ce["violates_every_cut"] and ce["encoded_uncovered_by_set"]),
                                                  "pass": bool(ce and ce["violates_every_cut"] and ce["encoded_uncovered_by_set"])}
    # (d) corrupted witness is rejected by the two-evaluator check.
    pts = vr.load_points(cand_path)
    v0, a0 = pts[0]
    other = next(a for v, a in pts if a != a0)
    try:
        verify_assignment(raw, model.inst, other, claimed=v0)
        rejected = False
    except VerificationError:
        rejected = True
    out["corrupted_witness_rejected"] = {"pass": rejected}
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--state-dir", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--budget", type=float, default=540.0)
    a = ap.parse_args(argv)
    out = (ROOT / a.out).resolve() if not Path(a.out).is_absolute() else Path(a.out).resolve()
    rel = out.relative_to(ROOT).parts if ROOT in out.parents else ()
    if rel and rel[0].startswith(PROTECTED):
        raise SystemExit(f"refusing to write inside accepted directory {rel[0]}")
    out.mkdir(parents=True, exist_ok=True)
    sd = (ROOT / a.state_dir).resolve() if not Path(a.state_dir).is_absolute() else Path(a.state_dir).resolve()
    t0 = time.perf_counter()
    deadline = t0 + a.budget
    inp = cov.load_inputs()
    doc = {"phase": "R5", "scope": "individual attainability/nondominance of added vectors and global epsilon-coverage of two K=16 medium covers; "
           "encoded objectives; not a Pareto-front completeness claim",
           "environment": {"python": platform.python_version(), "ortools": ortools.__version__, "platform": platform.platform(),
                           "git_head": vr.environment()["git_head"], "per_call_s": PER_CALL, "budget_s": a.budget,
                           "coverage_py_sha256": sha(ROOT / "math13b" / "coverage.py"), "cpsat_model_sha256": sha(ROOT / "math13" / "cpsat_model.py"),
                           "driver_sha256": sha(Path(__file__))},
           "covers": {}}
    log_lines = []

    def log(m):
        line = f"[{time.perf_counter() - t0:6.1f}s] {m}"
        log_lines.append(line)
        print(line, flush=True)

    all_ok = True
    for cid in RUNS:
        cand_path = sd / f"{cid}-{TOL}.recovery.json"
        integ = integrity(cid, cand_path, inp)
        added, wit = integ.pop("_added"), integ.pop("_witness")
        log(f"{cid}: integrity ok={integ['ok']} added={integ['added_vs_accepted']} removed={integ['removed_vs_accepted']} "
            f"pending={integ['pending_boxes']} unresolved={integ['unresolved_boxes']} missing_children={integ['children_missing_from_done']}")
        raw = json.loads((ROOT / "triobjective" / "instances" / f"{cid}.json").read_text())
        model = Model(raw)
        recs = [vr.classify(raw, model, v, wit[v], PER_CALL, deadline) for v in added]
        summ = vr.summarize(recs)
        log(f"{cid}: added representatives {summ}")
        crow = cov.verify_cover(cid, TOL, str(cand_path), inp, deadline)
        log(f"{cid}: coverage encoded {crow['encoded']['verdict']} ({crow['encoded']['runtime_s']:.1f}s) "
            f"raw {crow['raw_exact_eps']['verdict']} ({crow['raw_exact_eps']['runtime_s']:.1f}s)")
        ctl = run_controls(cid, cand_path, inp, deadline)
        log(f"{cid}: controls " + ", ".join(f"{k}={v.get('pass')}" for k, v in ctl.items()))
        cert = {"integrity": integ, "added_representatives": {"summary": summ, "records": recs},
                "coverage": {"encoded": crow["encoded"], "raw_exact_eps": crow["raw_exact_eps"],
                             "representatives": crow["representatives"], "pending_boxes": crow["pending_boxes"],
                             "unresolved_boxes": crow["unresolved_boxes"], "witnesses_verified": crow["witnesses_verified"],
                             "E2": crow["E2"], "E3": crow["E3"]},
                "controls": ctl}
        cert["certified"] = bool(integ["ok"] and summ["fully_verified"] == len(added) == integ["expected"]["expected_added"] and summ["unresolved"] == 0
                                 and crow["encoded"]["verdict"] == "CERTIFIED_COVERED" and crow["raw_exact_eps"]["verdict"] == "CERTIFIED_COVERED"
                                 and all(v["pass"] for v in ctl.values()))
        all_ok &= cert["certified"]
        doc["covers"][cid] = cert
    doc["all_certified"] = all_ok
    doc["wall_s"] = time.perf_counter() - t0
    doc["peak_rss_mb"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2**20
    (out / "certificates.json").write_text(json.dumps(doc, indent=1) + "\n")
    (out / "run_log.txt").write_text("\n".join(log_lines) + "\n")
    log(f"ALL CERTIFIED={all_ok}; wall {doc['wall_s']:.1f}s; peak RSS {doc['peak_rss_mb']:.0f} MB")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
