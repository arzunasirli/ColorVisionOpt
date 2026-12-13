"""R6A closure (CP-SAT environment): finish ONLY the checks that R6A left open for flatly-16 and lux-16 (fine covers).

    PYTHONPATH=. math13/.venv/bin/python -B -m research_finalization.r6a_closure --budget 600

Reads r6a/certificates.json (historical, never modified) and the R6A checkpoints. Writes r6a/closure.json and the merged
r6a/certificates_final.json. Nothing is re-enumerated and no global coverage certificate is rerun.

1. Leave-one-out controls: the ORIGINAL seeded sample is regenerated exactly as r6a_certify does (random.Random(0).sample over the
   state's representative order) and checked row by row against the stored sample (same removed vectors, same order). Only rows whose
   stored verdict is not a resolved, verified one (UNRESOLVED / NOT_RUN) are re-queried, with a larger per-query limit. The sample is
   not changed. A counterexample is re-verified by two evaluators and the cuts; INFEASIBLE means "redundant representative"; UNKNOWN
   or a timeout stays UNRESOLVED and is never success.
2. Representatives: those whose VECTOR has no verified record in certificates.json are classified (witness by two evaluators,
   CP-SAT attainability, CP-SAT nondominance). Identity is the (vector, witness) pair, not an array position; the 410 verified
   records are kept untouched and not rerun.
A cover is "fully certified" only if integrity, encoded coverage, refined raw coverage, ALL representatives individually verified
(0 dominated, 0 unresolved), every leave-one-out query resolved and verified (>= 1 counterexample), and the corrupted-witness control pass.
"""
from __future__ import annotations

import argparse
import json
import platform
import random
import resource
import time
from pathlib import Path

import ortools

from math13.cpsat_model import CERTIFIED, INFEASIBLE, Model
from math13b import coverage as cov
from research_finalization import verify_recovered as vr
from research_finalization import r6a_certify as c6

ROOT = Path(__file__).resolve().parents[1]
R6A = ROOT / "research_finalization" / "r6a"
TOL = "fine"
CLOSE = ("flatly-16", "lux-16")
LOO_LIMIT = 120.0
PER_CALL = c6.PER_CALL


def loo_query(model, reps, k, inp, tol, levels, limit, deadline):
    sub = reps[:k] + reps[k + 1:]
    cl = cov.cuts(sub, levels, tol, inp, "encoded")
    rec = cov.find_uncovered(model, cl, limit, deadline)
    row = {"removed": list(reps[k]), "cpsat": rec.raw_statuses, "runtime_s": round(rec.runtime_s, 2), "limit_s": limit}
    if rec.status == CERTIFIED:
        ce = cov.check_counterexample(model, rec, sub, cl, levels, tol)
        ce["covered_by_removed_rep"] = cov.covers_encoded(reps[k], tuple(ce["vector"]), levels, tol)
        row.update(verdict="COUNTEREXAMPLE", verified=bool(ce["violates_every_cut"] and ce["encoded_uncovered_by_set"]
                                                           and ce["covered_by_removed_rep"]), counterexample_vector=ce["vector"])
    elif rec.status == INFEASIBLE:
        row.update(verdict="REDUNDANT_REPRESENTATIVE", verified=True)
    else:
        row.update(verdict="UNRESOLVED", verified=False, note=rec.note)
    return row


def merge_loo(old_rows):
    ce = sum(r["verdict"] == "COUNTEREXAMPLE" for r in old_rows)
    unresolved = sum(r["verdict"] in ("UNRESOLVED", "NOT_RUN") for r in old_rows)
    return {"sampled": len(old_rows), "counterexamples": ce, "redundant": sum(r["verdict"] == "REDUNDANT_REPRESENTATIVE" for r in old_rows),
            "unresolved": unresolved, "rows": old_rows,
            "pass": unresolved == 0 and ce >= 1 and all(r["verified"] for r in old_rows)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--budget", type=float, default=600.0)
    a = ap.parse_args()
    t0 = time.perf_counter()
    deadline = t0 + a.budget
    lines = []

    def log(m):
        line = f"[{time.perf_counter() - t0:6.1f}s] {m}"
        lines.append(line)
        print(line, flush=True)

    hist = json.loads((R6A / "certificates.json").read_text())
    enum = json.loads((R6A / "enumeration.json").read_text())
    inp = cov.load_inputs()
    tol = inp["tolerances"][TOL]
    final = json.loads(json.dumps(hist))        # deep copy; the historical file is never written
    closure = {"phase": "R6A-closure", "budget_s": a.budget, "loo_limit_s": LOO_LIMIT, "per_call_s": PER_CALL,
               "environment": {"python": platform.python_version(), "ortools": ortools.__version__,
                               "historical_certificates_sha256": vr.sha256(R6A / "certificates.json"),
                               "driver_sha256": vr.sha256(Path(__file__))}, "covers": {}}
    # --- 1. leave-one-out queries first (the harder, previously unresolved ones)
    ctx = {}
    for cid in CLOSE:
        path = ROOT / enum["instances"][cid]["state"]
        raw = vr.load_raw(cid)
        model = Model(raw)
        reps, wit, _, _ = cov.load_cover(str(path.relative_to(ROOT)))
        levels = inp["levels_raw"][cid]
        sample = random.Random(0).sample(range(len(reps)), min(c6.LOO_SAMPLE, len(reps)))
        old = hist["covers"][cid]["controls"]["leave_one_out"]["rows"]
        if [list(reps[k]) for k in sample] != [r["removed"] for r in old]:
            raise SystemExit(f"{cid}: regenerated leave-one-out sample differs from the stored one; refusing to continue")
        ctx[cid] = (path, raw, model, reps, wit)
        new_rows = []
        todo = [i for i, r in enumerate(old) if r["verdict"] in ("UNRESOLVED", "NOT_RUN") or not r["verified"]]
        log(f"{cid}: re-querying {len(todo)} of {len(old)} stored leave-one-out rows (sample identity confirmed)")
        rows = [dict(r) for r in old]
        for i in todo:
            lim = max(1.0, min(LOO_LIMIT, deadline - time.perf_counter() - 1))
            r = loo_query(model, reps, sample[i], inp, tol, levels, lim, deadline)
            r["stored_verdict_before"] = old[i]["verdict"]
            rows[i] = r
            new_rows.append(r)
            log(f"{cid}: row {i} {old[i]['verdict']} -> {r['verdict']} verified={r['verified']} {r['cpsat']} {r['runtime_s']}s")
        loo = merge_loo(rows)
        final["covers"][cid]["controls"]["leave_one_out"] = loo
        closure["covers"][cid] = {"loo_requeried_rows": new_rows, "loo": {k: v for k, v in loo.items() if k != "rows"}}
    # --- 2. unchecked representatives, identified by vector
    for cid in CLOSE:
        path, raw, model, reps, wit = ctx[cid]
        old = hist["covers"][cid]["representative_checks"]["records"]
        verified_vecs = {tuple(r["vector"]) for r in old if r["verified"]}
        pts = vr.load_points(path)
        todo = [(v, a_) for v, a_ in pts if v not in verified_vecs]
        log(f"{cid}: {len(old)} historical records ({len(verified_vecs)} verified); {len(todo)} representatives unchecked by vector identity")
        new = []
        for v, a_ in todo:
            if time.perf_counter() >= deadline - 1:
                break
            new.append(vr.classify(raw, model, v, a_, per_call=PER_CALL, deadline=deadline))
        allrecs = [r for r in old if r["verified"]] + new
        by = {}
        for r in allrecs:
            by.setdefault(tuple(r["vector"]), []).append(r)
        covered_vecs = {v for v, _ in pts}
        dup = sum(len(x) > 1 for x in by.values())
        ok_set = set(by) == covered_vecs and not dup
        rc = {"representatives": len(pts), "checked": len(allrecs), "not_checked": len(covered_vecs - set(by)),
              "verified": sum(bool(r["verified"]) for r in allrecs), "dominated": sum(bool(r.get("dominated")) for r in allrecs),
              "unresolved": sum(bool(r["unresolved"]) for r in allrecs) + len(covered_vecs - set(by)),
              "records_identity_matches_state_exactly_once": ok_set, "newly_checked_in_closure": len(new),
              "newly_verified_in_closure": sum(bool(r["verified"]) for r in new),
              "all_verified": ok_set and len(allrecs) == len(pts) and all(r["verified"] for r in allrecs), "records": allrecs}
        final["covers"][cid]["representative_checks"] = rc
        closure["covers"][cid]["representative_checks"] = {k: v for k, v in rc.items() if k != "records"}
        closure["covers"][cid]["new_records"] = new
        log(f"{cid}: representatives {({k: v for k, v in rc.items() if k != 'records'})}")
    # --- 3. labels (only when every declared check is satisfied)
    for cid, w in final["covers"].items():
        rc, lo = w["representative_checks"], w["controls"]["leave_one_out"]
        full = bool(w["integrity"]["ok"] and w["coverage"]["encoded"]["verdict"] == "CERTIFIED_COVERED"
                    and w["raw_refinement"]["verdict"] == "CERTIFIED_COVERED_WITH_EXCLUSIONS" and rc["all_verified"]
                    and rc["dominated"] == 0 and rc["unresolved"] == 0 and lo["pass"] and w["controls"]["corrupted_witness_rejected"]["pass"])
        w["coverage_certified"] = bool(full)
        w["fully_certified"] = full
        w["label"] = "fully certified" if full else "coverage certified; checks incomplete"
    final["closure"] = {"historical_certificates_sha256": closure["environment"]["historical_certificates_sha256"],
                        "note": "merged view: historical verified records kept, only missing checks added; historical certificates.json unchanged"}
    closure["wall_s"] = round(time.perf_counter() - t0, 1)
    closure["peak_rss_mb"] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2**20, 1)
    closure["labels"] = {c: w["label"] for c, w in final["covers"].items()}
    (R6A / "closure.json").write_text(json.dumps(closure, indent=1, default=str) + "\n")
    (R6A / "certificates_final.json").write_text(json.dumps(final, indent=1, default=str) + "\n")
    (R6A / "closure.log").write_text("\n".join(lines) + "\n")
    log(f"labels {closure['labels']}; wall {closure['wall_s']} s; peak RSS {closure['peak_rss_mb']} MB")


if __name__ == "__main__":
    main()
