"""R6: independent global completeness certificate for the R4 flatly-8 and lux-8 sets (CP-SAT environment).

    PYTHONPATH=. math13/.venv/bin/python -B -m research_finalization.r6_completeness --out research_finalization/r6 --budget 560

Reuses math13.cpsat_model.Model.find_uncovered unchanged. For a set N of mutually nondominated, attainable vectors,
find_uncovered(N) searches the FULL feasible domain (the model is built without budget constraints; only role
exclusivity and conflict clauses) for a vector that no member of N weakly dominates, i.e. for every p in N
    F1 > p1  or  F2 < p2  or  F3 < p3.
A vector equal to a member of N, or dominated by one, is therefore excluded (weak dominance handles equality).
INFEASIBLE + attainable + mutually nondominated  =>  N is exactly the encoded Pareto set (independent of any MILP box state).
Checks per instance: (1) every witness passes both evaluators; (2) mutual nondominance; (3) the query; (4) negative control:
dropping one member must return a feasible, independently verified vector that the dropped member weakly dominates.
UNKNOWN, a timeout or an exhausted budget is NOT a certificate. The historical MILP checkpoints are not modified or relabelled.
"""
from __future__ import annotations

import argparse
import json
import platform
import resource
import time
from pathlib import Path

import ortools

from math13.cpsat_model import CERTIFIED, INFEASIBLE, Model, verify_assignment
from research_finalization import verify_recovered as vr

ROOT = Path(__file__).resolve().parents[1]
INSTANCES = ("flatly-8", "lux-8")


def weakly_dominates(p, v):
    return p[0] >= v[0] and p[1] <= v[1] and p[2] <= v[2]


def query(M, vecs, limit, deadline):
    rec = M.find_uncovered(vecs, time_limit=limit, deadline=deadline)
    out = {"status": rec.status, "raw_statuses": rec.raw_statuses, "runtime_s": round(rec.runtime_s, 2), "note": rec.note,
           "counterexample": list(rec.vector) if rec.vector else None,
           "counterexample_assignment": list(rec.assignment) if rec.assignment else None}
    if rec.vector:
        out["counterexample_weakly_dominated_by_any_member"] = any(weakly_dominates(p, rec.vector) for p in vecs)
    return out


def certify(cid, state_path, limit, ctrl_limit, deadline, log):
    raw = vr.load_raw(cid)
    M = Model(raw)
    pts = vr.load_points(state_path)
    wit = {}
    for v, a in pts:
        wit.setdefault(v, a)
    vecs = sorted(wit, key=lambda v: (-v[0], v[1], v[2]))
    bad = 0
    for v in vecs:
        try:
            verify_assignment(raw, M.inst, wit[v], claimed=v)
        except Exception:
            bad += 1
    mutual = not any(weakly_dominates(u, v) for u in vecs for v in vecs if u != v)
    log(f"{cid}: {len(vecs)} vectors, witnesses failing {bad}, mutually nondominated {mutual}")
    main = query(M, vecs, limit, deadline)
    log(f"{cid}: global query {main['status']} {main['raw_statuses']} {main['runtime_s']}s")
    drop = vecs[len(vecs) // 2]
    ctrl_set = [v for v in vecs if v != drop]
    ctrl = query(M, ctrl_set, ctrl_limit, deadline)
    ctrl["dropped"] = list(drop)
    ctrl["pass"] = bool(ctrl["status"] == CERTIFIED and ctrl["counterexample"] and weakly_dominates(drop, tuple(ctrl["counterexample"]))
                        and not ctrl["counterexample_weakly_dominated_by_any_member"])
    log(f"{cid}: negative control {ctrl['status']} pass={ctrl['pass']}")
    complete = main["status"] == INFEASIBLE and bad == 0 and mutual
    return {"instance": cid, "state": str(Path(state_path).relative_to(ROOT)), "state_sha256": vr.sha256(state_path),
            "vectors": len(vecs), "witnesses_failing_two_evaluators": bad, "mutually_nondominated": mutual,
            "model_budget_constraints": "none (full feasible domain)", "global_query": main, "negative_control": ctrl,
            "independent_encoded_pareto_completeness": bool(complete and ctrl["pass"]),
            "counterexample_verified": bool(main["status"] == CERTIFIED and main.get("counterexample_weakly_dominated_by_any_member") is False)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "research_finalization" / "r6"))
    ap.add_argument("--budget", type=float, default=560.0)
    ap.add_argument("--query-limit", type=float, default=200.0)
    ap.add_argument("--control-limit", type=float, default=60.0)
    a = ap.parse_args()
    out = Path(a.out)
    t0 = time.perf_counter()
    deadline = t0 + a.budget
    lines = []

    def log(m):
        line = f"[{time.perf_counter() - t0:6.1f}s] {m}"
        lines.append(line)
        print(line, flush=True)

    doc = {"phase": "R6", "environment": {"python": platform.python_version(), "ortools": ortools.__version__, "budget_s": a.budget,
                                          "query_limit_s": a.query_limit, "control_limit_s": a.control_limit}, "instances": {}}
    for cid in INSTANCES:
        doc["instances"][cid] = certify(cid, ROOT / "research_finalization" / "r4" / "state" / f"{cid}.r4.json",
                                        a.query_limit, a.control_limit, deadline, log)
    doc["wall_s"] = round(time.perf_counter() - t0, 1)
    doc["peak_rss_mb"] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2**20, 1)
    (out / "completeness.json").write_text(json.dumps(doc, indent=1) + "\n")
    (out / "completeness.log").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
