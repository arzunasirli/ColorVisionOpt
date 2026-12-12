"""R6F certification (CP-SAT environment) of the K=16 exact-enumeration results of r6f_enumerate.

    PYTHONPATH=. math13/.venv/bin/python -B -m research_finalization.r6f_certify --budget 600

Same checks and success rules as r6b_certify (imported helpers, unchanged), applied to the R6F states:
  A. candidate-set validity (both evaluators for every witness, no duplicates, mutual nondominance);
  B. GLOBAL completeness query (Math 13 find_uncovered, full feasible domain). INFEASIBLE -> independent completeness evidence;
     feasible -> verified counterexample, partial-front label kept; UNKNOWN/timeout -> unverified;
  C. leave-one-out negative control only for a set whose query is INFEASIBLE;
  D. individual certification (witness, CP-SAT attainability, CP-SAT nondominance) of ONLY the genuinely new vectors. Every vector with a
     verified record from R6C (by exact instance-vector identity) or from earlier phases is reused and not rerun. Vectors not reached are
     listed by identity in `unchecked_vectors`.
Only INFEASIBLE and verified feasible assignments count. UNKNOWN, timeouts and a budget end never do.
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

from math13.cpsat_model import CERTIFIED, INFEASIBLE, Model, VerificationError, verify_assignment
from research_finalization import r6b_certify as b
from research_finalization import verify_recovered as vr

ROOT = Path(__file__).resolve().parents[1]
R6F = ROOT / "research_finalization" / "r6f"
INSTANCES = b.INSTANCES
QUERY_LIMIT = 100.0
LOO_LIMIT = 40.0
LOO_SAMPLE = 4
PER_CALL = 30.0
SOURCES = ("research_finalization/r6c/certificates.json", "research_finalization/r6b/certificates.json", *b.EARLIER)


def verified_before(cid):
    found, srcs = set(), {}
    for rel in SOURCES:
        p = ROOT / rel
        if p.exists():
            n = len(found)
            b.collect_verified(json.loads(p.read_text()), cid, found)
            srcs[rel] = len(found) - n
    return found, srcs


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

    enum = json.loads((R6F / "enumeration.json").read_text())
    doc = {"phase": "R6F", "environment": {"python": platform.python_version(), "ortools": ortools.__version__, "budget_s": a.budget,
                                           "query_limit_s": QUERY_LIMIT, "per_call_s": PER_CALL,
                                           "driver_sha256": vr.sha256(Path(__file__)), "r6c_certificates_sha256": vr.sha256(ROOT / SOURCES[0])},
           "instances": {}}
    work = {}
    for cid in INSTANCES:
        path = ROOT / enum["instances"][cid]["state"]
        raw = vr.load_raw(cid)
        M = Model(raw)
        pts = vr.load_points(path)
        wit = {}
        for v, w in pts:
            wit.setdefault(v, w)
        vecs = sorted(wit, key=lambda v: (-v[0], v[1], v[2]))
        bad = 0
        for v in vecs:
            try:
                verify_assignment(raw, M.inst, wit[v], claimed=v)
            except (VerificationError, KeyError, ValueError):
                bad += 1
        mutual = not any(b.weakly_dominates(u, v) for u in vecs for v in vecs if u != v)
        st = json.loads(path.read_text())
        row = {"instance": cid, "state": str(path.relative_to(ROOT)), "state_sha256": vr.sha256(path), "vectors": len(vecs),
               "duplicates": len(pts) - len(vecs), "witnesses_failing_two_evaluators": bad, "mutually_nondominated": mutual,
               "milp_checkpoint": {"complete": enum["instances"][cid]["complete"], "pending_boxes": len(st["pending"]),
                                   "unresolved_boxes": sum(1 for _, r in st["done"] if r["status"] == "UNRESOLVED"), "stats": st["stats"]}}
        log(f"{cid}: {len(vecs)} vectors, witnesses failing {bad}, mutually nondominated {mutual}, pending {len(st['pending'])}")
        if bad == 0 and mutual:
            q = b.global_query(M, vecs, min(QUERY_LIMIT, max(1.0, deadline - time.perf_counter())), deadline)
            row["global_query"] = q
            row["independent_completeness"] = q["status"] == INFEASIBLE
            row["counterexample_verified"] = bool(q["status"] == CERTIFIED and q.get("counterexample_weakly_dominated_by_a_member") is False)
            log(f"{cid}: global query {q['status']} {q['raw_statuses']} {q['runtime_s']}s")
            if q["status"] == INFEASIBLE:
                loo = []
                for k in random.Random(0).sample(range(len(vecs)), min(LOO_SAMPLE, len(vecs))):
                    r = b.global_query(M, vecs[:k] + vecs[k + 1:], min(LOO_LIMIT, max(1.0, deadline - time.perf_counter())), deadline)
                    drop = vecs[k]
                    if r["status"] == CERTIFIED:
                        ok = b.weakly_dominates(drop, tuple(r["counterexample"])) and not r["counterexample_weakly_dominated_by_a_member"]
                        loo.append({"removed": list(drop), "verdict": "COUNTEREXAMPLE", "verified": bool(ok)})
                    elif r["status"] == INFEASIBLE:
                        loo.append({"removed": list(drop), "verdict": "REDUNDANT_REPRESENTATIVE", "verified": True})
                    else:
                        loo.append({"removed": list(drop), "verdict": "UNRESOLVED", "verified": False})
                row["leave_one_out"] = {"sampled": len(loo), "rows": loo, "counterexamples": sum(x["verdict"] == "COUNTEREXAMPLE" for x in loo),
                                        "unresolved": sum(x["verdict"] == "UNRESOLVED" for x in loo),
                                        "pass": all(x["verified"] for x in loo) and any(x["verdict"] == "COUNTEREXAMPLE" for x in loo)}
                log(f"{cid}: leave-one-out pass={row['leave_one_out']['pass']}")
        else:
            row["global_query"] = {"status": "NOT_RUN", "note": "candidate set invalid"}
            row["independent_completeness"] = False
        ev, srcs = verified_before(cid)
        reuse = [v for v in vecs if v in ev]
        r6c_cert = json.loads((ROOT / SOURCES[0]).read_text())["instances"][cid]
        row["reused_earlier_verified"] = {"vectors": len(reuse), "sources_all_instance_records": srcs,
                                          "r6c_vectors": r6c_cert["vectors"]}
        work[cid] = {"raw": raw, "M": M, "vecs": vecs, "wit": wit, "reuse": set(reuse), "todo": [v for v in vecs if v not in ev],
                     "records": [], "row": row}
        doc["instances"][cid] = row
    pos = {c: 0 for c in INSTANCES}
    progressed = True
    while progressed and time.perf_counter() < deadline - 2:
        progressed = False
        for cid in INSTANCES:
            w = work[cid]
            for _ in range(10):
                if pos[cid] >= len(w["todo"]) or time.perf_counter() >= deadline - 2:
                    break
                v = w["todo"][pos[cid]]
                w["records"].append(vr.classify(w["raw"], w["M"], v, w["wit"][v], per_call=PER_CALL, deadline=deadline))
                pos[cid] += 1
                progressed = True
    for cid, w in work.items():
        row, recs = w["row"], w["records"]
        done = {tuple(r["vector"]) for r in recs}
        unchecked = [list(v) for v in w["todo"] if v not in done]
        row["individual_certification"] = {
            "vectors": len(w["vecs"]), "reused_by_identity": len(w["reuse"]), "newly_checked": len(recs),
            "newly_verified": sum(bool(r["verified"]) for r in recs), "dominated": sum(bool(r.get("dominated")) for r in recs),
            "unresolved_checks": sum(bool(r["unresolved"]) for r in recs),
            "verified_total": len(w["reuse"]) + sum(bool(r["verified"]) for r in recs), "unchecked": len(unchecked),
            "unchecked_vectors": unchecked, "records": recs}
        c = row["individual_certification"]
        all_ok = c["verified_total"] == c["vectors"] and not c["dominated"] and not c["unresolved_checks"]
        if row["independent_completeness"] and all_ok and row.get("leave_one_out", {}).get("pass"):
            row["label"] = "complete independently certified front"
        elif row["independent_completeness"]:
            row["label"] = "complete by global query; individual checks or control incomplete"
        elif all_ok and row.get("counterexample_verified"):
            row["label"] = "certified partial front (a verified feasible counterexample shows it is incomplete)"
        elif all_ok:
            row["label"] = "certified partial front (completeness unverified)"
        else:
            row["label"] = "partial front; individual checks incomplete"
        log(f"{cid}: individual {({k: v for k, v in c.items() if k not in ('records', 'unchecked_vectors')})} -> {row['label']}")
    doc["wall_s"] = round(time.perf_counter() - t0, 1)
    doc["peak_rss_mb"] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2**20, 1)
    (R6F / "certificates.json").write_text(json.dumps(doc, indent=1, default=str) + "\n")
    (R6F / "certification.log").write_text("\n".join(lines) + "\n")
    log(f"wall {doc['wall_s']} s; peak RSS {doc['peak_rss_mb']} MB")


if __name__ == "__main__":
    main()
