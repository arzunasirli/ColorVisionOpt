"""R1: independent CP-SAT verification of the epsilon-cover representatives added by Math 10B recovery.

Run from the repository root with the isolated CP-SAT environment:

    PYTHONPATH=. math13/.venv/bin/python -B -m research_finalization.verify_recovered --out DIR

Reads (never writes): math10/state/*.json, math10b/state/*.recovery.json, triobjective/instances/*.json.
Writes only to --out (default research_finalization/results). It refuses an --out inside an accepted
research directory. It reuses math13.cpsat_model unchanged.

What is checked, per added representative (a vector present in the recovered state, absent from the original):
  1. stored witness: two independent evaluators agree on feasibility and on the claimed vector;
  2. attainability: CP-SAT finds a feasible assignment with exactly that vector (INFEASIBLE means a bad witness);
  3. nondominance: CP-SAT searches for a feasible vector that Pareto-dominates it; INFEASIBLE proves nondominance.
Only INFEASIBLE (dominator search) and a verified feasible assignment (attainer search) count as success.
UNKNOWN, a timeout or an exhausted budget is recorded as unresolved and never counted as verified.

This establishes individual nondominance of stored vectors. It is NOT global epsilon-coverage certification
(that is Math 13B) and says nothing about completeness of the sets.
"""

from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import platform
import random
import resource
import subprocess
import sys
import time
from pathlib import Path

import ortools

from math13.cpsat_model import CERTIFIED, INFEASIBLE, Model, VerificationError, verify_assignment
from math13.run_math13 import reduce_instance
from verification import enumeration_oracle as oracle

ROOT = Path(__file__).resolve().parents[1]
RUNS = (("flatly-16", "coarse"), ("lux-16", "coarse"), ("flatly-16", "medium"), ("lux-16", "medium"))
EXPECTED_ADDED = {("flatly-16", "coarse"): 38, ("lux-16", "coarse"): 37,
                  ("flatly-16", "medium"): 117, ("lux-16", "medium"): 104}
PER_CALL_S = 10.0
BUDGET_S = 1500.0
PROTECTED = ("math", "triobjective", "paper", "verification", "experiments", "benchmarks", "external_validation",
             "oled_model", "data", "results", "figures")


def sha256(path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_raw(cid: str) -> dict:
    return json.loads((ROOT / "triobjective" / "instances" / f"{cid}.json").read_text())


def load_points(path) -> list:
    """Stored points as [(vector tuple, assignment tuple), ...]; keeps duplicates so they can be detected."""
    return [(tuple(v), tuple(a)) for v, a in json.loads(Path(path).read_text())["points"]]


def state_paths(cid: str, tol: str) -> tuple:
    return ROOT / "math10" / "state" / f"{cid}-{tol}.json", ROOT / "math10b" / "state" / f"{cid}-{tol}.recovery.json"


def vector_diff(original: list, recovered: list) -> dict:
    """Actual per-vector set differences between two stored point lists."""
    O, R = {}, {}
    for v, a in original:
        O.setdefault(v, a)
    for v, a in recovered:
        R.setdefault(v, a)
    common = set(O) & set(R)
    return {"original_points": len(original), "original_distinct": len(O),
            "recovered_points": len(recovered), "recovered_distinct": len(R),
            "added": sorted(set(R) - set(O)), "removed": sorted(set(O) - set(R)),
            "common": len(common), "witness_changed": sorted(v for v in common if O[v] != R[v]),
            "recovered_witness": R}


def classify(raw: dict, M: Model, vec: tuple, names: tuple, per_call: float = PER_CALL_S, deadline=None) -> dict:
    """Three separate checks for one stored (vector, witness). Never promotes an unresolved result."""
    rec = {"vector": list(vec), "witness": list(names)}
    try:
        verify_assignment(raw, M.inst, names, claimed=vec)
        rec["witness_verified"], rec["witness_error"] = True, None
    except (VerificationError, KeyError, ValueError) as e:
        rec["witness_verified"], rec["witness_error"] = False, str(e)[:200]

    att = M.find_attainer(vec, time_limit=per_call, deadline=deadline)
    rec.update(attainer_status=att.status, attainer_raw=att.raw_statuses, attainer_s=att.runtime_s,
               attainer_vector=list(att.vector) if att.vector else None)
    rec["attained"] = att.status == CERTIFIED and att.vector == tuple(vec)

    dom = M.find_dominator(vec, time_limit=per_call, deadline=deadline)
    rec.update(dominator_status=dom.status, dominator_raw=dom.raw_statuses, dominator_s=dom.runtime_s,
               dominator_vector=list(dom.vector) if dom.vector else None)
    rec["nondominated_proven"] = dom.status == INFEASIBLE
    rec["dominated"] = dom.status == CERTIFIED
    rec["unresolved"] = (att.status not in (CERTIFIED, INFEASIBLE)) or (dom.status not in (CERTIFIED, INFEASIBLE))
    rec["verified"] = bool(rec["witness_verified"] and rec["attained"] and rec["nondominated_proven"])
    return rec


def summarize(records: list) -> dict:
    return {"checked": len(records),
            "witness_verified": sum(r["witness_verified"] for r in records),
            "attained": sum(r["attained"] for r in records),
            "nondominated_proven": sum(r["nondominated_proven"] for r in records),
            "dominated": sum(r["dominated"] for r in records),
            "unresolved": sum(r["unresolved"] for r in records),
            "fully_verified": sum(r["verified"] for r in records)}


def run_added(deadline: float, per_call: float, log) -> dict:
    out = {}
    for cid, tol in RUNS:
        orig_p, rec_p = state_paths(cid, tol)
        diff = vector_diff(load_points(orig_p), load_points(rec_p))
        raw = load_raw(cid)
        M = Model(raw)
        key = f"{cid}-{tol}"
        entry = {"instance": cid, "tolerance": tol, "inputs_sha256": {str(orig_p.relative_to(ROOT)): sha256(orig_p),
                                                                     str(rec_p.relative_to(ROOT)): sha256(rec_p)},
                 **{k: diff[k] for k in ("original_points", "original_distinct", "recovered_points",
                                          "recovered_distinct", "common")},
                 "added_count": len(diff["added"]), "removed_count": len(diff["removed"]),
                 "expected_added": EXPECTED_ADDED[(cid, tol)], "removed": [list(v) for v in diff["removed"]],
                 "witness_changed_count": len(diff["witness_changed"])}
        entry["matches_expected"] = entry["added_count"] == entry["expected_added"] and not diff["removed"]
        stored = [v for v, _ in load_points(rec_p)]
        entry["union_mutually_nondominated"] = not any(oracle.dominates(u, v) for u in stored for v in stored)
        records = []
        t0 = time.perf_counter()
        for v in diff["added"]:
            records.append(classify(raw, M, v, diff["recovered_witness"][v], per_call, deadline))
        entry["wall_s"] = time.perf_counter() - t0
        entry["summary"] = summarize(records)
        entry["records"] = records
        out[key] = entry
        log(f"{key}: added {entry['added_count']} (expected {entry['expected_added']}), removed {entry['removed_count']}, "
            f"{entry['summary']}")
    return out


def run_controls(deadline: float, per_call: float, log, seed: int = 0) -> dict:
    ctl = {}
    # A. reduced real instance (first 2 candidates per role) against the exhaustive oracle.
    raw = reduce_instance(load_raw("flatly-16"), 2)
    M = Model(raw)
    inst = M.inst
    vecs = {}
    for idx in itertools.product(*[range(len(inst.candidates[r])) for r in range(len(inst.roles))]):
        names = tuple(inst.candidates[r][a] for r, a in enumerate(idx))
        ev = oracle.evaluate(inst, dict(zip(inst.roles, names)))
        if ev.feasible:
            vecs.setdefault(ev.objectives, names)
    allv = list(vecs)
    front = {v for v in allv if not any(oracle.dominates(u, v) for u in allv)}
    rng = random.Random(seed)
    nonfront = sorted(set(allv) - front)
    sample = sorted(front) + rng.sample(nonfront, min(60, len(nonfront)))
    rows, mism = [], 0
    for v in sample:
        r = classify(raw, M, v, vecs[v], per_call, deadline)
        want = v in front
        r["oracle_nondominated"] = want
        r["agrees_with_oracle"] = (r["nondominated_proven"] and want) or (r["dominated"] and not want)
        mism += not r["agrees_with_oracle"]
        rows.append(r)
    ctl["reduced_oracle"] = {"instance": "flatly-16 (first 2 candidates per role)", "feasible_distinct_vectors": len(allv),
                             "oracle_front": len(front), "checked": len(rows), "front_checked": len(front),
                             "dominated_checked": len(rows) - len(front), "mismatches": mism,
                             "summary": summarize(rows)}
    log(f"control reduced oracle: {ctl['reduced_oracle']}")

    # B. deliberately dominated vectors on a real recovered instance: a stored vector made strictly worse.
    full = load_raw("flatly-16")
    MF = Model(full)
    pts = load_points(state_paths("flatly-16", "coarse")[1])[:5]
    degraded = []
    for v, names in pts:
        for label, w in (("F2+1", (v[0], v[1] + 1, v[2])), ("F3+1", (v[0], v[1], v[2] + 1)), ("F1-1", (v[0] - 1, v[1], v[2]))):
            dom = MF.find_dominator(w, time_limit=per_call, deadline=deadline)
            att = MF.find_attainer(w, time_limit=per_call, deadline=deadline)
            ok = dom.status == CERTIFIED and dom.vector is not None and oracle.dominates(dom.vector, w)
            degraded.append({"stored": list(v), "degraded": list(w), "kind": label, "dominator_status": dom.status,
                             "dominator_vector": list(dom.vector) if dom.vector else None,
                             "attainer_status": att.status, "detected_dominated": ok})
    ctl["degraded_real"] = {"cases": len(degraded), "detected_dominated": sum(d["detected_dominated"] for d in degraded),
                            "rows": degraded}
    log(f"control degraded vectors: {ctl['degraded_real']['detected_dominated']}/{len(degraded)} detected as dominated")
    return ctl


def environment() -> dict:
    def git(*a):
        try:
            return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True, timeout=20).stdout.strip()
        except Exception:
            return "unavailable"
    return {"python": platform.python_version(), "ortools": ortools.__version__, "platform": platform.platform(),
            "machine": platform.machine(), "git_head": git("rev-parse", "HEAD"), "git_branch": git("branch", "--show-current"),
            "git_dirty_paths": git("status", "--porcelain").splitlines()[:20], "cp_sat_workers": 8,
            "per_call_s": PER_CALL_S, "budget_s": BUDGET_S,
            "driver_sha256": sha256(Path(__file__)),
            "cpsat_model_sha256": sha256(ROOT / "math13" / "cpsat_model.py")}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "research_finalization" / "results"))
    ap.add_argument("--budget", type=float, default=BUDGET_S)
    ap.add_argument("--per-call", type=float, default=PER_CALL_S)
    args = ap.parse_args(argv)
    out = Path(args.out).resolve()
    rel = out.relative_to(ROOT).parts if ROOT in out.parents else ()
    if rel and rel[0].startswith(PROTECTED):
        raise SystemExit(f"refusing to write inside accepted directory {rel[0]}")
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    lines = []

    def log(msg):
        line = f"[{time.perf_counter() - t0:7.1f}s] {msg}"
        lines.append(line)
        print(line, flush=True)

    deadline = t0 + args.budget
    doc = {"environment": environment(), "claim_scope": (
        "individual nondominance and attainability of stored vectors only; not global epsilon-coverage and not "
        "completeness of any set")}
    doc["added_representatives"] = run_added(deadline, args.per_call, log)
    doc["controls"] = run_controls(deadline, args.per_call, log)
    allrec = [r for e in doc["added_representatives"].values() for r in e["records"]]
    doc["totals"] = {"added_expected": sum(EXPECTED_ADDED.values()),
                     "added_actual": sum(e["added_count"] for e in doc["added_representatives"].values()),
                     "removed_actual": sum(e["removed_count"] for e in doc["added_representatives"].values()),
                     **summarize(allrec)}
    doc["wall_s"] = time.perf_counter() - t0
    doc["peak_rss_mb"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2**20   # macOS: bytes
    (out / "results.json").write_text(json.dumps(doc, indent=1) + "\n")
    (out / "run_log.txt").write_text("\n".join(lines) + "\n")
    log(f"totals {doc['totals']}; wall {doc['wall_s']:.1f}s; peak RSS {doc['peak_rss_mb']:.0f} MB")
    return 0 if doc["totals"]["fully_verified"] == doc["totals"]["added_actual"] else 1


if __name__ == "__main__":
    sys.exit(main())
