"""R4 certification driver (CP-SAT environment): independent checks of the R4 recovery results.

    PYTHONPATH=. math13/.venv/bin/python -B -m research_finalization.r4_certify --out research_finalization/r4 --budget 300

Per instance (flatly-8, lux-8), reading math7/state/ID.json (accepted), r4/state/ID.start.json (R2B scratch) and
r4/state/ID.r4.json (final R4 state); nothing is modified:
  A. actual vector differences: final vs accepted, final vs start (added / removed / witness changed);
  B. every vector added relative to the ACCEPTED set is classified with research_finalization.verify_recovered.classify:
     stored witness (two evaluators), attainability (CP-SAT feasible), nondominance (CP-SAT dominator search INFEASIBLE);
  C. status of the final state: pending, unresolved, mutual nondominance, preservation of accepted vectors/witnesses/records;
  D. only if the final state has zero pending AND zero unresolved boxes: CP-SAT search for a feasible vector not weakly
     dominated by any stored vector. INFEASIBLE is required; anything else is NOT a completeness certificate.
UNKNOWN, timeouts and an exhausted budget are recorded as unresolved and never counted as success.
Front status labels: complete_independently_certified | partial_certified (verified vectors, boxes remain) | uncertified.
"""
from __future__ import annotations

import argparse
import json
import platform
import resource
import time
from pathlib import Path

import ortools

from math13.cpsat_model import CERTIFIED, INFEASIBLE, Model
from research_finalization import verify_recovered as vr

ROOT = Path(__file__).resolve().parents[1]
INSTANCES = ("flatly-8", "lux-8")
PER_CALL = 20.0


def front_label(complete_state, completeness_status, all_added_verified):
    """Pure labelling rule. Completeness needs a closed box state AND an INFEASIBLE uncovered-vector search."""
    if complete_state and completeness_status == INFEASIBLE and all_added_verified:
        return "complete_independently_certified"
    if all_added_verified:
        return "partial_certified"
    return "uncertified"


def certify(cid, out_dir, deadline, log):
    acc_path = ROOT / "math7" / "state" / f"{cid}.json"
    start_path, r4_path = out_dir / "state" / f"{cid}.start.json", out_dir / "state" / f"{cid}.r4.json"
    acc, start, final = vr.load_points(acc_path), vr.load_points(start_path), vr.load_points(r4_path)
    fs = json.loads(r4_path.read_text())
    acc_state = json.loads(acc_path.read_text())
    d_acc, d_start = vr.vector_diff(acc, final), vr.vector_diff(start, final)
    raw = vr.load_raw(cid)
    M = Model(raw)
    wit = d_acc["recovered_witness"]
    added = d_acc["added"]
    done = {tuple(b): json.dumps(r, sort_keys=True) for b, r in fs["done"]}
    preserved_records = all(done.get(tuple(b)) == json.dumps(r, sort_keys=True) for b, r in acc_state["done"])
    unresolved = sum(1 for _, r in fs["done"] if r["status"] == "UNRESOLVED")
    vecs = [v for v, _ in final]
    t0 = time.perf_counter()
    recs, unresolved_checks = [], 0
    for i, v in enumerate(added):
        if time.perf_counter() >= deadline:
            recs.append({"vector": list(v), "verified": False, "unresolved": True, "note": "budget exhausted"})
            unresolved_checks += 1
            continue
        r = vr.classify(raw, M, v, wit[v], per_call=PER_CALL, deadline=deadline)
        recs.append(r)
        unresolved_checks += bool(r["unresolved"])
    log(f"{cid}: classified {len(added)} added vectors in {time.perf_counter() - t0:.1f}s")
    verified = sum(bool(r["verified"]) for r in recs)
    dominated = sum(bool(r.get("dominated")) for r in recs)
    all_ok = verified == len(recs)
    complete_state = (not fs["pending"]) and unresolved == 0
    completeness = {"attempted": False, "status": None}
    if complete_state:
        rec = M.find_uncovered(vecs, time_limit=PER_CALL * 3, deadline=deadline)
        completeness = {"attempted": True, "status": rec.status, "raw_statuses": rec.raw_statuses,
                        "counterexample": list(rec.vector) if rec.vector else None, "runtime_s": rec.runtime_s}
        log(f"{cid}: uncovered-vector search {rec.status} {rec.raw_statuses}")
    return {"instance": cid, "state_sha256": vr.sha256(r4_path),
            "final_points": d_acc["recovered_points"], "final_distinct": d_acc["recovered_distinct"],
            "accepted_points": d_acc["original_points"], "start_points": d_start["original_points"],
            "added_vs_accepted": len(d_acc["added"]), "removed_vs_accepted": len(d_acc["removed"]),
            "witness_changed_vs_accepted": len(d_acc["witness_changed"]),
            "added_vs_start": len(d_start["added"]), "removed_vs_start": len(d_start["removed"]),
            "witness_changed_vs_start": len(d_start["witness_changed"]),
            "added_vs_accepted_by_vector_sample": [list(v) for v in added[:3]],
            "pending_boxes": len(fs["pending"]), "unresolved_boxes": unresolved, "finished_boxes": len(done),
            "accepted_finished_box_records_preserved": preserved_records,
            "mutually_nondominated": not any(vr.oracle.dominates(u, v) for u in vecs for v in vecs),
            "added_checked": len(recs), "added_verified": verified, "added_dominated": dominated,
            "added_unresolved_checks": unresolved_checks, "completeness_query": completeness,
            "label": front_label(complete_state, completeness["status"], all_ok and unresolved_checks == 0 and not dominated),
            "records": recs}


def record_integrity(out):
    """No solver: accepted finished-box records vs the final R4 state. Accepted UNRESOLVED records are re-opened by
    design, so they may be replaced; every other accepted record must be byte-identical."""
    res = {}
    for cid in INSTANCES:
        acc = json.loads((ROOT / "math7" / "state" / f"{cid}.json").read_text())
        fin = {tuple(b): r for b, r in json.loads((out / "state" / f"{cid}.r4.json").read_text())["done"]}
        reopened = [tuple(b) for b, r in acc["done"] if r["status"] == "UNRESOLVED"]
        solved = [tuple(b) for b in reopened if fin.get(tuple(b), {}).get("status") != "UNRESOLVED"]
        kept = [(b, r) for b, r in acc["done"] if r["status"] != "UNRESOLVED"]
        res[cid] = {"accepted_finished_boxes": len(acc["done"]), "accepted_unresolved_reopened": len(reopened),
                    "reopened_now_certified_or_infeasible": len(solved),
                    "reopened_still_unresolved": len(reopened) - len(solved),
                    "accepted_non_unresolved_records": len(kept),
                    "accepted_non_unresolved_records_byte_identical": all(
                        json.dumps(fin.get(tuple(b)), sort_keys=True) == json.dumps(r, sort_keys=True) for b, r in kept),
                    "accepted_pending_boxes_now_in_done_or_pending": all(
                        tuple(b) in fin for b in acc["pending"])}
    (out / "record_integrity.json").write_text(json.dumps(res, indent=1) + "\n")
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--records-only", action="store_true")
    ap.add_argument("--out", default=str(ROOT / "research_finalization" / "r4"))
    ap.add_argument("--budget", type=float, default=300.0)
    a = ap.parse_args()
    out = Path(a.out).resolve()
    if a.records_only:
        print(json.dumps(record_integrity(out), indent=1))
        return
    t0 = time.perf_counter()
    lines = []

    def log(m):
        line = f"[{time.perf_counter() - t0:6.1f}s] {m}"
        lines.append(line)
        print(line, flush=True)

    deadline = t0 + a.budget
    doc = {"phase": "R4", "environment": {"python": platform.python_version(), "ortools": ortools.__version__,
                                          "per_call_s": PER_CALL, "budget_s": a.budget}, "instances": {}}
    for cid in INSTANCES:
        doc["instances"][cid] = certify(cid, out, deadline, log)
    doc["wall_s"] = round(time.perf_counter() - t0, 1)
    doc["peak_rss_mb"] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2**20, 1)
    (out / "certification.json").write_text(json.dumps(doc, indent=1, default=str) + "\n")
    (out / "certification.log").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
