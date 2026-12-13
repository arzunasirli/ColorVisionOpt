"""R6I: close the last outstanding individual certification (flatly-16: the 460 vectors unchecked in r6h/certificates.json), then write merged records.

    PYTHONPATH=. math13/.venv/bin/python -B -m research_finalization.r6i_closure --budget 300

Targets are read by exact instance-vector identity from r6h/certificates.json `unchecked_vectors`; each is checked with the unchanged
verify_recovered.classify (witness through both evaluators, CP-SAT attainability, CP-SAT nondominance). Verified Flatly, Darkly and Lux
records are not rerun and no historical receipt is modified. Merged records go to r6i/certificates.json. No enumeration, no global query.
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
R6G, R6H, R6I = (ROOT / "research_finalization" / d for d in ("r6g", "r6h", "r6i"))
CID, PER_CALL = "flatly-16", 30.0


def _gq(q):
    return q["status"] if isinstance(q, dict) else q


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

    h = json.loads((R6H / "certificates.json").read_text())["instances"]
    he = json.loads((R6H / "enumeration.json").read_text())["instances"]
    g = json.loads((R6G / "certificates.json").read_text())["instances"]
    integ = {}
    for c in h:
        p = ROOT / he[c]["state"]
        integ[c] = {"state": he[c]["state"], "sha256": vr.sha256(p), "matches_enumeration": vr.sha256(p) == he[c]["state_sha256"],
                    "matches_certificate": vr.sha256(p) == h[c]["state_sha256"]}
        if not (integ[c]["matches_enumeration"] and integ[c]["matches_certificate"]):
            raise SystemExit(f"{c}: R6H checkpoint hash mismatch; nothing was run")
    log(f"R6H checkpoint hashes verified: {json.dumps({c: v['sha256'][:12] for c, v in integ.items()})}")
    old = h[CID]["individual_certification"]
    todo = [tuple(v) for v in old["unchecked_vectors"]]
    prior = {tuple(r["vector"]) for r in old["records"]}
    wit = {}
    for v, w in vr.load_points(ROOT / he[CID]["state"]):
        wit.setdefault(v, w)
    assert len(todo) == len(set(todo)) == 460 and not set(todo) & prior and all(v in wit for v in todo)
    assert old["reused_by_identity"] + old["newly_verified"] == 4843 == old["verified_total"]
    raw = vr.load_raw(CID)
    M = Model(raw)
    recs = []
    for v in todo:
        if time.perf_counter() >= deadline - 2:
            break
        recs.append(vr.classify(raw, M, v, wit[v], per_call=PER_CALL, deadline=deadline))
    done = {tuple(r["vector"]) for r in recs}
    unchecked = [list(v) for v in todo if v not in done]
    s = {"targets": len(todo), "checked": len(recs), "verified": sum(bool(r["verified"]) for r in recs),
         "dominated": sum(bool(r.get("dominated")) for r in recs), "unresolved": sum(bool(r["unresolved"]) for r in recs),
         "witness_failures": sum(not r["witness_verified"] for r in recs), "unchecked": len(unchecked)}
    log(f"{CID}: {s}")
    clos = {"phase": "R6I-closure", "budget_s": a.budget, "per_call_s": PER_CALL, "instance": CID, "r6h_state_sha256": integ[CID]["sha256"],
            "summary": s, "unchecked_vectors": unchecked, "records": recs}
    clos["wall_s"] = round(time.perf_counter() - t0, 1)
    clos["peak_rss_mb"] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2**20, 1)
    (R6I / "closure.json").write_text(json.dumps(clos, indent=1, default=str) + "\n")      # saved before the merge step
    # ---- merged records (historical receipts untouched)
    merged = {"phase": "R6I", "instances": {}}
    gd = g["darkly-16"]
    merged["instances"]["darkly-16"] = {"vectors": gd["vectors"], "verified": gd["verified"], "unchecked": gd["unchecked"], "global_query": gd["global_query"],
                                        "leave_one_out_pass": gd["leave_one_out_pass"], "label": gd["label"], "state": gd["r6g_state"],
                                        "state_sha256": gd["r6g_state_sha256"], "milp_checkpoint": gd["milp_checkpoint"], "source": "r6g/certificates.json (not rerun)"}
    for c in ("flatly-16", "lux-16"):
        x = h[c]["individual_certification"]
        verified = x["verified_total"] + (s["verified"] if c == CID else 0)
        unch = x["unchecked"] - (s["verified"] if c == CID else 0)
        q = h[c]["global_query"]
        all_ok = verified == h[c]["vectors"] and unch == 0 and x["dominated"] == 0 and x["unresolved_checks"] == 0 and (s["dominated"] + s["unresolved"] == 0 or c != CID)
        label = ("certified partial front (a verified feasible counterexample shows it is incomplete)" if all_ok and q["status"] == "CERTIFIED"
                 else "partial front; individual checks incomplete")
        merged["instances"][c] = {"vectors": h[c]["vectors"], "verified": verified, "unchecked": unch, "global_query": {k: q[k] for k in ("status", "raw_statuses", "runtime_s", "counterexample", "counterexample_weakly_dominated_by_a_member")},
                                  "independent_completeness": h[c]["independent_completeness"], "label": label, "state": he[c]["state"], "state_sha256": h[c]["state_sha256"],
                                  "milp_checkpoint": h[c]["milp_checkpoint"], "source": "r6h/certificates.json (global query not rerun)" + (" + r6i closure" if c == CID else "")}
    for c, r in merged["instances"].items():
        log(f"{c}: {r['verified']}/{r['vectors']} verified, unchecked {r['unchecked']}, query {_gq(r['global_query'])}, {r['label']}")
    (R6I / "certificates.json").write_text(json.dumps(merged, indent=1, default=str) + "\n")
    (R6I / "closure.log").write_text("\n".join(lines) + "\n")
    log(f"wall {clos['wall_s']} s; peak RSS {clos['peak_rss_mb']} MB")


if __name__ == "__main__":
    main()
