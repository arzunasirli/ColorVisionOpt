"""R6H independent certification (CP-SAT environment) of the flatly-16 and lux-16 sets produced by r6h_enumerate.

    PYTHONPATH=. math13/.venv/bin/python -B -m research_finalization.r6h_certify --budget 900

Order: (A) candidate validity (both evaluators, no duplicates, mutual nondominance); (B) global full-domain `find_uncovered` query for each
set (limit 100 s); (C) individual certification (witness, CP-SAT attainability, CP-SAT nondominance) of ONLY vectors without an earlier verified
record (exact instance-vector identity; sources: r6g closure, r6f, r6c, r6b certificates and the earlier phases), round-robin, stopping early
enough to leave time for (D) the leave-one-out negative control of every set whose query was INFEASIBLE. Unchecked vectors are listed by identity.
Only INFEASIBLE and verified feasible assignments count; UNKNOWN, a timeout or a budget end never do. The enumerator completion flag is
recorded separately from the independent label.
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
R6H = ROOT / "research_finalization" / "r6h"
INSTANCES = ("flatly-16", "lux-16")
QUERY_LIMIT, LOO_LIMIT, LOO_SAMPLE, PER_CALL = 100.0, 40.0, 4, 30.0
LOO_RESERVE = LOO_LIMIT * LOO_SAMPLE + 10.0
PRIOR = ("research_finalization/r6g/closure.json", "research_finalization/r6f/certificates.json", "research_finalization/r6c/certificates.json",
         "research_finalization/r6b/certificates.json", *b.EARLIER)


def prior_verified(cid):
    found, srcs = set(), {}
    for rel in PRIOR:
        p = ROOT / rel
        if p.exists():
            n = len(found)
            b.collect_verified(json.loads(p.read_text()), cid, found)
            srcs[rel] = len(found) - n
    return found, srcs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--budget", type=float, default=900.0)
    a = ap.parse_args()
    t0 = time.perf_counter()
    deadline = t0 + a.budget
    lines = []

    def log(m):
        line = f"[{time.perf_counter() - t0:6.1f}s] {m}"
        lines.append(line)
        print(line, flush=True)

    enum = json.loads((R6H / "enumeration.json").read_text())
    doc = {"phase": "R6H", "environment": {"python": platform.python_version(), "ortools": ortools.__version__, "budget_s": a.budget,
                                           "query_limit_s": QUERY_LIMIT, "per_call_s": PER_CALL, "driver_sha256": vr.sha256(Path(__file__))},
           "instances": {}}
    work = {}
    for cid in INSTANCES:
        path = ROOT / enum["instances"][cid]["state"]
        if vr.sha256(path) != enum["instances"][cid]["state_sha256"]:
            raise SystemExit(f"{cid}: checkpoint hash differs from enumeration.json")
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
                                   "unresolved_boxes": sum(1 for _, r in st["done"] if r["status"] == "UNRESOLVED")}}
        log(f"{cid}: {len(vecs)} vectors, witnesses failing {bad}, mutually nondominated {mutual}, pending {len(st['pending'])}")
        if bad == 0 and mutual:
            q = b.global_query(M, vecs, min(QUERY_LIMIT, max(1.0, deadline - time.perf_counter())), deadline)
            row["global_query"] = q
            row["independent_completeness"] = q["status"] == INFEASIBLE
            row["counterexample_verified"] = bool(q["status"] == CERTIFIED and q.get("counterexample_weakly_dominated_by_a_member") is False)
            log(f"{cid}: global query {q['status']} {q['raw_statuses']} {q['runtime_s']}s counterexample {q.get('counterexample')}")
        else:
            row["global_query"] = {"status": "NOT_RUN", "note": "candidate set invalid"}
            row["independent_completeness"] = False
            row["counterexample_verified"] = False
        ev, srcs = prior_verified(cid)
        row["reused_earlier_verified"] = {"vectors": sum(1 for v in vecs if v in ev), "sources_all_instance_records": srcs}
        work[cid] = {"raw": raw, "M": M, "vecs": vecs, "wit": wit, "ev": ev, "todo": [v for v in vecs if v not in ev], "records": [], "row": row}
        doc["instances"][cid] = row
    reserve = LOO_RESERVE * sum(1 for c in INSTANCES if work[c]["row"]["independent_completeness"])
    cert_end = deadline - reserve - 2
    pos = {c: 0 for c in INSTANCES}
    progressed = True
    while progressed and time.perf_counter() < cert_end:
        progressed = False
        for cid in INSTANCES:
            w = work[cid]
            for _ in range(10):
                if pos[cid] >= len(w["todo"]) or time.perf_counter() >= cert_end:
                    break
                v = w["todo"][pos[cid]]
                w["records"].append(vr.classify(w["raw"], w["M"], v, w["wit"][v], per_call=PER_CALL, deadline=deadline))
                pos[cid] += 1
                progressed = True
    log(f"individual certification stopped at {time.perf_counter() - t0:.1f}s (positions {pos}, of {[len(work[c]['todo']) for c in INSTANCES]})")
    for cid in INSTANCES:
        w, row, vecs = work[cid], work[cid]["row"], work[cid]["vecs"]
        if row["independent_completeness"]:
            rows = []
            for k in random.Random(0).sample(range(len(vecs)), min(LOO_SAMPLE, len(vecs))):
                r = b.global_query(w["M"], vecs[:k] + vecs[k + 1:], min(LOO_LIMIT, max(1.0, deadline - time.perf_counter())), deadline)
                drop = vecs[k]
                if r["status"] == CERTIFIED:
                    ok = b.weakly_dominates(drop, tuple(r["counterexample"])) and not r["counterexample_weakly_dominated_by_a_member"]
                    rows.append({"removed": list(drop), "verdict": "COUNTEREXAMPLE", "verified": bool(ok)})
                elif r["status"] == INFEASIBLE:
                    rows.append({"removed": list(drop), "verdict": "REDUNDANT_REPRESENTATIVE", "verified": True})
                else:
                    rows.append({"removed": list(drop), "verdict": "UNRESOLVED", "verified": False})
            row["leave_one_out"] = {"sampled": len(rows), "rows": rows, "counterexamples": sum(x["verdict"] == "COUNTEREXAMPLE" for x in rows),
                                    "unresolved": sum(x["verdict"] == "UNRESOLVED" for x in rows),
                                    "pass": all(x["verified"] for x in rows) and any(x["verdict"] == "COUNTEREXAMPLE" for x in rows)}
            log(f"{cid}: leave-one-out pass={row['leave_one_out']['pass']}")
        recs = w["records"]
        done = {tuple(r["vector"]) for r in recs}
        unchecked = [list(v) for v in w["todo"] if v not in done]
        row["individual_certification"] = {
            "vectors": len(vecs), "reused_by_identity": len(vecs) - len(w["todo"]), "newly_checked": len(recs),
            "newly_verified": sum(bool(r["verified"]) for r in recs), "dominated": sum(bool(r.get("dominated")) for r in recs),
            "unresolved_checks": sum(bool(r["unresolved"]) for r in recs),
            "verified_total": len(vecs) - len(w["todo"]) + sum(bool(r["verified"]) for r in recs), "unchecked": len(unchecked),
            "unchecked_vectors": unchecked, "records": recs}
        c = row["individual_certification"]
        all_ok = c["verified_total"] == c["vectors"] and not c["dominated"] and not c["unresolved_checks"]
        if row["independent_completeness"] and all_ok and row.get("leave_one_out", {}).get("pass"):
            row["label"] = "complete independently certified front (encoded Pareto)"
        elif row["independent_completeness"]:
            row["label"] = "complete by global query; individual checks or control incomplete"
        elif all_ok and row["counterexample_verified"]:
            row["label"] = "certified partial front (a verified feasible counterexample shows it is incomplete)"
        elif all_ok:
            row["label"] = "certified partial front (completeness unverified)"
        else:
            row["label"] = "partial front; individual checks incomplete"
        log(f"{cid}: individual {({k: v for k, v in c.items() if k not in ('records', 'unchecked_vectors')})} -> {row['label']}")
    doc["wall_s"] = round(time.perf_counter() - t0, 1)
    doc["peak_rss_mb"] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2**20, 1)
    (R6H / "certificates.json").write_text(json.dumps(doc, indent=1, default=str) + "\n")
    (R6H / "certification.log").write_text("\n".join(lines) + "\n")
    log(f"wall {doc['wall_s']} s; peak RSS {doc['peak_rss_mb']} MB")


if __name__ == "__main__":
    main()
