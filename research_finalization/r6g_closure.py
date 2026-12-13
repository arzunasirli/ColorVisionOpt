"""R6G part 1: close the outstanding individual certification of the R6F candidate sets (darkly-16: 769, flatly-16: 67 vectors).

    PYTHONPATH=. math13/.venv/bin/python -B -m research_finalization.r6g_closure --budget 300

Only vectors listed in r6f/certificates.json `unchecked_vectors` (exact instance-vector identity) are checked, with the unchanged
verify_recovered.classify (witness through both evaluators, CP-SAT attainability, CP-SAT nondominance). The 4,000 successful R6F
records are not rerun and are not modified; the new records are written to r6g/closure.json.
"""
from __future__ import annotations

import argparse
import json
import resource
import time
from pathlib import Path

from math13.cpsat_model import Model
from research_finalization import verify_recovered as vr

ROOT = Path(__file__).resolve().parents[1]
R6F, R6G = ROOT / "research_finalization" / "r6f", ROOT / "research_finalization" / "r6g"
TARGETS = ("darkly-16", "flatly-16")
PER_CALL = 30.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--budget", type=float, default=300.0)
    a = ap.parse_args()
    t0 = time.perf_counter()
    deadline = t0 + a.budget
    cert = json.loads((R6F / "certificates.json").read_text())
    enum = json.loads((R6F / "enumeration.json").read_text())
    lines = []

    def log(m):
        line = f"[{time.perf_counter() - t0:6.1f}s] {m}"
        lines.append(line)
        print(line, flush=True)

    work = {}
    for cid in TARGETS:
        state = ROOT / enum["instances"][cid]["state"]
        ok = vr.sha256(state) == enum["instances"][cid]["state_sha256"] == cert["instances"][cid]["state_sha256"]
        if not ok:
            raise SystemExit(f"{cid}: R6F checkpoint hash mismatch; nothing was run")
        wit = {}
        for v, w in vr.load_points(state):
            wit.setdefault(v, w)
        todo = [tuple(v) for v in cert["instances"][cid]["individual_certification"]["unchecked_vectors"]]
        done_before = {tuple(r["vector"]) for r in cert["instances"][cid]["individual_certification"]["records"]}
        assert not set(todo) & done_before and all(v in wit for v in todo)
        raw = vr.load_raw(cid)
        work[cid] = {"raw": raw, "M": Model(raw), "wit": wit, "todo": todo, "records": [], "state_sha256": vr.sha256(state)}
        log(f"{cid}: {len(todo)} unchecked vectors, R6F checkpoint hash verified")
    pos = {c: 0 for c in TARGETS}
    progressed = True
    while progressed and time.perf_counter() < deadline - 2:
        progressed = False
        for cid in TARGETS:
            w = work[cid]
            for _ in range(10):
                if pos[cid] >= len(w["todo"]) or time.perf_counter() >= deadline - 2:
                    break
                v = w["todo"][pos[cid]]
                w["records"].append(vr.classify(w["raw"], w["M"], v, w["wit"][v], per_call=PER_CALL, deadline=deadline))
                pos[cid] += 1
                progressed = True
    doc = {"phase": "R6G-closure", "budget_s": a.budget, "per_call_s": PER_CALL, "instances": {}}
    for cid, w in work.items():
        recs = w["records"]
        done = {tuple(r["vector"]) for r in recs}
        unchecked = [list(v) for v in w["todo"] if v not in done]
        s = {"targets": len(w["todo"]), "checked": len(recs), "verified": sum(bool(r["verified"]) for r in recs),
             "dominated": sum(bool(r.get("dominated")) for r in recs), "unresolved": sum(bool(r["unresolved"]) for r in recs),
             "witness_failures": sum(not r["witness_verified"] for r in recs), "unchecked": len(unchecked)}
        doc["instances"][cid] = {"r6f_state_sha256": w["state_sha256"], "summary": s, "unchecked_vectors": unchecked, "records": recs}
        log(f"{cid}: {s}")
    doc["wall_s"] = round(time.perf_counter() - t0, 1)
    doc["peak_rss_mb"] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2**20, 1)
    (R6G / "closure.json").write_text(json.dumps(doc, indent=1, default=str) + "\n")
    (R6G / "closure.log").write_text("\n".join(lines) + "\n")
    log(f"wall {doc['wall_s']} s; peak RSS {doc['peak_rss_mb']} MB")


if __name__ == "__main__":
    main()
