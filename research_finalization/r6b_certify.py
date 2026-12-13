"""R6B certification (CP-SAT environment) of the K=16 exact-enumeration results of r6b_enumerate.

    PYTHONPATH=. math13/.venv/bin/python -B -m research_finalization.r6b_certify --budget 300

Reads research_finalization/r6b/state/*.json (never modified). Per instance, in priority order:
  A. candidate-set validity: every stored witness through both evaluators; no duplicate vectors; mutual nondominance.
  B. GLOBAL completeness query: math13.cpsat_model.Model.find_uncovered over the FULL feasible domain (no budget constraints, only role
     exclusivity and conflict clauses; weak dominance, so a vector equal to or dominated by a member is covered). It is run even if the
     MILP checkpoint still has pending or unresolved boxes, because it does not depend on that state.
       INFEASIBLE -> independent completeness evidence (with A: the set IS the encoded Pareto set);
       feasible   -> verified counterexample (two evaluators, not weakly dominated by any member): the set is NOT complete;
       UNKNOWN / timeout -> completeness unverified.
     The MILP checkpoint is never relabelled by this result.
  C. only for a set with INFEASIBLE: leave-one-out negative control (seeded sample; verified counterexample or reported redundant).
  D. individual certification (witness, CP-SAT attainability, CP-SAT nondominance) of every vector, spread across the instances over the
     remaining time. Vectors with a verified record from earlier phases (R1, R5, R6A) are reused by exact (instance, vector) identity and are not
     rerun. Vectors not reached are written out by identity (`unchecked_vectors`) so a closure can resume only the missing checks.
Only INFEASIBLE (dominator / uncovered queries) and verified feasible assignments (attainer) count. Never UNKNOWN, timeouts or a budget end.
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
from research_finalization import verify_recovered as vr

ROOT = Path(__file__).resolve().parents[1]
R6B = ROOT / "research_finalization" / "r6b"
INSTANCES = ("darkly-16", "flatly-16", "lux-16")
QUERY_LIMIT = 40.0
LOO_LIMIT = 30.0
LOO_SAMPLE = 4
PER_CALL = 30.0
EARLIER = ("research_finalization/r6a/certificates_final.json", "research_finalization/r5/certificates/certificates.json",
           "research_finalization/results/results.json")


def weakly_dominates(p, v):
    return p[0] >= v[0] and p[1] <= v[1] and p[2] <= v[2]


def collect_verified(node, cid, found, inside=False):
    """Every dict with a 'vector' and verified == True found under a key that names this instance (exact vector identity)."""
    if isinstance(node, dict):
        if inside and node.get("verified") is True and "vector" in node:
            found.add(tuple(node["vector"]))
        for k, v in node.items():
            collect_verified(v, cid, found, inside or (isinstance(k, str) and k.startswith(cid)))
    elif isinstance(node, list):
        for v in node:
            collect_verified(v, cid, found, inside)


def earlier_verified(cid):
    found, sources = set(), {}
    for rel in EARLIER:
        path = ROOT / rel
        if not path.exists():
            continue
        before = len(found)
        collect_verified(json.loads(path.read_text()), cid, found)
        sources[rel] = len(found) - before
    return found, sources


def global_query(M, vecs, limit, deadline):
    rec = M.find_uncovered(vecs, time_limit=limit, deadline=deadline)
    out = {"status": rec.status, "raw_statuses": rec.raw_statuses, "runtime_s": round(rec.runtime_s, 2), "limit_s": limit,
           "note": rec.note, "counterexample": list(rec.vector) if rec.vector else None,
           "counterexample_assignment": list(rec.assignment) if rec.assignment else None}
    if rec.vector:
        out["counterexample_weakly_dominated_by_a_member"] = any(weakly_dominates(p, rec.vector) for p in vecs)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--budget", type=float, default=300.0)
    a = ap.parse_args()
    t0 = time.perf_counter()
    deadline = t0 + a.budget
    lines = []

    def log(m):
        line = f"[{time.perf_counter() - t0:6.1f}s] {m}"
        lines.append(line)
        print(line, flush=True)

    enum = json.loads((R6B / "enumeration.json").read_text())
    doc = {"phase": "R6B", "environment": {"python": platform.python_version(), "ortools": ortools.__version__, "budget_s": a.budget,
                                           "query_limit_s": QUERY_LIMIT, "per_call_s": PER_CALL,
                                           "cpsat_model_sha256": vr.sha256(ROOT / "math13" / "cpsat_model.py"),
                                           "driver_sha256": vr.sha256(Path(__file__))}, "instances": {}}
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
        mutual = not any(weakly_dominates(u, v) for u in vecs for v in vecs if u != v)
        st = json.loads(path.read_text())
        row = {"instance": cid, "state": str(path.relative_to(ROOT)), "state_sha256": vr.sha256(path), "vectors": len(vecs),
               "duplicates": len(pts) - len(vecs), "witnesses_failing_two_evaluators": bad, "mutually_nondominated": mutual,
               "milp_checkpoint": {"complete": enum["instances"][cid]["complete"], "pending_boxes": len(st["pending"]),
                                   "unresolved_boxes": sum(1 for _, r in st["done"] if r["status"] == "UNRESOLVED"), "stats": st["stats"]}}
        log(f"{cid}: {len(vecs)} vectors, witnesses failing {bad}, mutually nondominated {mutual}, pending {len(st['pending'])}")
        # global completeness query (the set must be a valid candidate)
        if bad == 0 and mutual:
            lim = min(QUERY_LIMIT, max(1.0, deadline - time.perf_counter()))
            q = global_query(M, vecs, lim, deadline)
            row["global_query"] = q
            row["independent_completeness"] = q["status"] == INFEASIBLE
            row["counterexample_verified"] = bool(q["status"] == CERTIFIED and q.get("counterexample_weakly_dominated_by_a_member") is False)
            log(f"{cid}: global query {q['status']} {q['raw_statuses']} {q['runtime_s']}s")
            if q["status"] == INFEASIBLE:
                rng = random.Random(0)
                loo = []
                for k in rng.sample(range(len(vecs)), min(LOO_SAMPLE, len(vecs))):
                    sub = vecs[:k] + vecs[k + 1:]
                    r = global_query(M, sub, min(LOO_LIMIT, max(1.0, deadline - time.perf_counter())), deadline)
                    drop = vecs[k]
                    if r["status"] == CERTIFIED:
                        ok = weakly_dominates(drop, tuple(r["counterexample"])) and not r["counterexample_weakly_dominated_by_a_member"]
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
        ev, srcs = earlier_verified(cid)
        reuse = [v for v in vecs if v in ev]
        row["reused_earlier_verified"] = {"vectors": len(reuse), "sources_all_instance_records": srcs}
        work[cid] = {"raw": raw, "M": M, "vecs": vecs, "wit": wit, "reuse": set(reuse), "todo": [v for v in vecs if v not in ev],
                     "records": [], "row": row}
        doc["instances"][cid] = row
    # D: individual certification of the vectors without an earlier verified record, round-robin chunks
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
        if row["independent_completeness"] and all_ok:
            row["label"] = "complete independently certified front"
        elif row["independent_completeness"]:
            row["label"] = "complete by global query; individual checks incomplete"
        elif all_ok and row.get("counterexample_verified"):
            row["label"] = "certified partial front (a verified feasible counterexample shows it is incomplete)"
        elif all_ok:
            row["label"] = "certified partial front (completeness unverified)"
        else:
            row["label"] = "partial front; individual checks incomplete"
        log(f"{cid}: individual {({k: v for k, v in c.items() if k not in ('records', 'unchecked_vectors')})} -> {row['label']}")
    doc["wall_s"] = round(time.perf_counter() - t0, 1)
    doc["peak_rss_mb"] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2**20, 1)
    (R6B / "certificates.json").write_text(json.dumps(doc, indent=1, default=str) + "\n")
    (R6B / "certification.log").write_text("\n".join(lines) + "\n")
    log(f"wall {doc['wall_s']} s; peak RSS {doc['peak_rss_mb']} MB")


if __name__ == "__main__":
    main()
