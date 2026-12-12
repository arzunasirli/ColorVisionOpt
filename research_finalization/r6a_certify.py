"""R6A certification (CP-SAT environment) of the K=16 FINE epsilon-covers produced by r6a_enumerate.

    PYTHONPATH=. math13/.venv/bin/python -B -m research_finalization.r6a_certify --budget 300 --project-python .venv/bin/python

Reuses unchanged: math13.cpsat_model.Model, math13b.coverage (encoded and standard raw exact-epsilon queries), the reviewed R5
refinement (research_finalization.refine_raw_coverage, run as a subprocess only when the standard raw query returns a
counterexample), and research_finalization.verify_recovered.classify. Nothing in an accepted directory is written.

Per cover, in this priority order (so the key certificates are never starved by the per-representative checks):
  A. integrity: SHA-256, structure, zero pending / unresolved boxes, child-box closure under the FINE E2/E3 (proves the
     tolerance used), no duplicate vectors, mutual nondominance, every witness through both evaluators;
  B. coverage: encoded and standard raw exact-epsilon (INFEASIBLE required);
  C. refinement (only if the standard raw query returned a counterexample): separate certificate;
  D. controls: seeded leave-one-out sample (each must give a verified counterexample or be reported redundant) and a corrupted witness;
  E. per-representative classification (witness, CP-SAT attainability, CP-SAT nondominance) over the remaining time, spread evenly
     across the covers; representatives not reached are reported as NOT_CHECKED, never as verified.
Only INFEASIBLE (coverage / dominator) and verified feasible assignments (attainer) count. UNKNOWN / timeout / budget end do not.
A cover is "coverage certified" when integrity ok, encoded CERTIFIED_COVERED, raw (standard or refined) CERTIFIED_COVERED and controls pass.
"""
from __future__ import annotations

import argparse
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
from math13b import coverage as cov
from research_finalization import verify_recovered as vr

ROOT = Path(__file__).resolve().parents[1]
R6A = ROOT / "research_finalization" / "r6a"
TOL = "fine"
PER_CALL = 30.0
LOO_SAMPLE = 8


def sha(p):
    return vr.sha256(p)


def integrity(cid, path, inp):
    tol = inp["tolerances"][TOL]
    st = json.loads(Path(path).read_text())
    done = {tuple(b): r for b, r in st["done"]}
    pts = [(tuple(v), tuple(a)) for v, a in st["points"]]
    vecs = [v for v, _ in pts]
    raw = vr.load_raw(cid)
    M = Model(raw)
    bad = 0
    for v, a in pts:
        try:
            verify_assignment(raw, M.inst, a, claimed=v)
        except (VerificationError, KeyError, ValueError):
            bad += 1
    missing = 0
    for (b2, b3), r in done.items():
        if r.get("status") == "CERTIFIED":
            z = r["vector"]
            for child in ((z[1] - tol["E2"] - 1, b3), (b2, z[2] - tol["E3"] - 1)):
                missing += child not in done
    unresolved = sum(1 for r in done.values() if r.get("status") == "UNRESOLVED")
    out = {"instance": cid, "tolerance": TOL, "state": str(Path(path).relative_to(ROOT)), "sha256": sha(path),
           "tolerance_used": {"eps1": tol["eps1"], "eps2": tol["eps2"], "eps3": tol["eps3"], "E2": tol["E2"], "E3": tol["E3"]},
           "representatives": len(pts), "distinct": len(set(vecs)), "pending_boxes": len(st["pending"]),
           "unresolved_boxes": unresolved, "finished_boxes": len(done), "children_missing_from_done": missing,
           "witnesses_failing_two_evaluators": bad,
           "mutually_nondominated": not any(vr.oracle.dominates(u, v) for u in vecs for v in vecs), "stats": st["stats"]}
    out["ok"] = (out["representatives"] == out["distinct"] and out["pending_boxes"] == 0 and unresolved == 0 and missing == 0
                 and bad == 0 and out["mutually_nondominated"] and tol["E2"] == 100000 and tol["E3"] == 1794)
    return out


def refine(cid, path, a, deadline):
    out = R6A / f"{cid}_raw_refinement.json"
    budget = max(10.0, min(120.0, deadline - time.perf_counter()))
    r = subprocess.run([sys.executable, "-B", "-m", "research_finalization.refine_raw_coverage", "--instance", cid, "--state", str(path),
                        "--tolerance", TOL, "--project-python", a.project_python, "--out", str(out), "--budget", str(budget)],
                       cwd=ROOT, env={"PYTHONPATH": ".", "PATH": "/usr/bin:/bin"}, capture_output=True, text=True)
    return json.loads(out.read_text()) if out.exists() else {"verdict": "NOT_RUN", "stderr": r.stderr[-400:]}


def controls(cid, path, inp, deadline, seed=0):
    raw = vr.load_raw(cid)
    model = Model(raw)
    levels = inp["levels_raw"][cid]
    tol = inp["tolerances"][TOL]
    reps, wit, _, _ = cov.load_cover(str(Path(path).relative_to(ROOT)))
    rng = random.Random(seed)
    loo, unresolved = [], 0
    for k in rng.sample(range(len(reps)), min(LOO_SAMPLE, len(reps))):
        if time.perf_counter() >= deadline:
            unresolved += 1
            loo.append({"removed": list(reps[k]), "verdict": "NOT_RUN", "verified": False})
            continue
        sub = reps[:k] + reps[k + 1:]
        cl = cov.cuts(sub, levels, tol, inp, "encoded")
        rec = cov.find_uncovered(model, cl, PER_CALL, deadline)
        if rec.status == CERTIFIED:
            ce = cov.check_counterexample(model, rec, sub, cl, levels, tol)
            ce["covered_by_removed_rep"] = cov.covers_encoded(reps[k], tuple(ce["vector"]), levels, tol)
            loo.append({"removed": list(reps[k]), "verdict": "COUNTEREXAMPLE",
                        "verified": bool(ce["violates_every_cut"] and ce["encoded_uncovered_by_set"] and ce["covered_by_removed_rep"])})
        elif rec.status == INFEASIBLE:
            loo.append({"removed": list(reps[k]), "verdict": "REDUNDANT_REPRESENTATIVE", "verified": True})
        else:
            unresolved += 1
            loo.append({"removed": list(reps[k]), "verdict": "UNRESOLVED", "verified": False})
    other = next(a for a in wit if tuple(a) != tuple(wit[0]))
    try:
        verify_assignment(raw, model.inst, tuple(other), claimed=tuple(reps[0]))
        rejected = False
    except VerificationError:
        rejected = True
    ce_n = sum(x["verdict"] == "COUNTEREXAMPLE" for x in loo)
    return {"leave_one_out": {"sampled": len(loo), "counterexamples": ce_n,
                              "redundant": sum(x["verdict"] == "REDUNDANT_REPRESENTATIVE" for x in loo), "unresolved": unresolved,
                              "rows": loo, "pass": unresolved == 0 and ce_n >= 1 and all(x["verified"] for x in loo)},
            "corrupted_witness_rejected": {"pass": rejected}}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--budget", type=float, default=300.0)
    ap.add_argument("--project-python", default=".venv/bin/python")
    a = ap.parse_args()
    t0 = time.perf_counter()
    deadline = t0 + a.budget
    lines = []

    def log(m):
        line = f"[{time.perf_counter() - t0:6.1f}s] {m}"
        lines.append(line)
        print(line, flush=True)

    enum = json.loads((R6A / "enumeration.json").read_text())
    inp = cov.load_inputs()
    covers = [c for c in ("darkly-16", "flatly-16", "lux-16") if enum["instances"][c]["complete"]]
    log(f"complete covers to certify: {covers}")
    doc = {"phase": "R6A", "environment": {"python": platform.python_version(), "ortools": ortools.__version__, "per_call_s": PER_CALL,
                                           "budget_s": a.budget, "coverage_py_sha256": sha(ROOT / "math13b" / "coverage.py"),
                                           "cpsat_model_sha256": sha(ROOT / "math13" / "cpsat_model.py"),
                                           "driver_sha256": sha(Path(__file__))}, "covers": {}, "not_complete": {}}
    for c in ("darkly-16", "flatly-16", "lux-16"):
        if c not in covers:
            doc["not_complete"][c] = {"stop": enum["instances"][c]["stop"], "summary": enum["instances"][c]["summary"],
                                      "note": "no coverage claim; checkpoint preserved"}
    work = {}
    # A-D for each cover
    for i, cid in enumerate(covers):
        path = ROOT / enum["instances"][cid]["state"]
        # leave 60% of the time for the A-D phases overall
        phase_end = t0 + a.budget * 0.6 * (i + 1) / len(covers)
        integ = integrity(cid, path, inp)
        log(f"{cid}: integrity ok={integ['ok']} reps={integ['representatives']} pending={integ['pending_boxes']} "
            f"unresolved={integ['unresolved_boxes']} missing_children={integ['children_missing_from_done']}")
        row = cov.verify_cover(cid, TOL, str(path.relative_to(ROOT)), inp, deadline)
        log(f"{cid}: encoded {row['encoded']['verdict']} ({row['encoded']['runtime_s']:.1f}s) raw {row['raw_exact_eps']['verdict']} ({row['raw_exact_eps']['runtime_s']:.1f}s)")
        refined = None
        if row["raw_exact_eps"]["verdict"] == "COUNTEREXAMPLE":
            refined = refine(cid, path, a, deadline)
            log(f"{cid}: standard raw query gave a counterexample; refined verdict {refined.get('verdict')} exclusions {refined.get('exclusions')}")
        ctl = controls(cid, path, inp, max(phase_end, time.perf_counter() + 20), seed=0)
        log(f"{cid}: controls LOO pass={ctl['leave_one_out']['pass']} ({ctl['leave_one_out']['counterexamples']} counterexamples, "
            f"{ctl['leave_one_out']['redundant']} redundant) corrupted rejected={ctl['corrupted_witness_rejected']['pass']}")
        raw_ok = row["raw_exact_eps"]["verdict"] == "CERTIFIED_COVERED" or (
            refined is not None and refined.get("verdict") == "CERTIFIED_COVERED_WITH_EXCLUSIONS")
        work[cid] = {"integrity": integ, "coverage": {k: row[k] for k in ("encoded", "raw_exact_eps", "representatives", "pending_boxes",
                                                                         "unresolved_boxes", "witnesses_verified", "E2", "E3")},
                     "raw_refinement": refined, "controls": ctl,
                     "raw_certificate_kind": ("standard" if row["raw_exact_eps"]["verdict"] == "CERTIFIED_COVERED" else
                                              ("refined (separate certificate)" if raw_ok else "none")),
                     "coverage_certified": bool(integ["ok"] and row["encoded"]["verdict"] == "CERTIFIED_COVERED" and raw_ok
                                                and all(v["pass"] for v in ctl.values())),
                     "records": [], "path": path}
    # E: per-representative classification over remaining time, round-robin chunks
    queues = {}
    for cid, w in work.items():
        pts = vr.load_points(w["path"])
        queues[cid] = [(v, a_) for v, a_ in pts]
    raw_by = {cid: vr.load_raw(cid) for cid in work}
    models = {cid: Model(raw_by[cid]) for cid in work}
    pos = {cid: 0 for cid in work}
    progressed = True
    while progressed and time.perf_counter() < deadline - 2:
        progressed = False
        for cid in work:
            for _ in range(10):
                if pos[cid] >= len(queues[cid]) or time.perf_counter() >= deadline - 2:
                    break
                v, a_ = queues[cid][pos[cid]]
                work[cid]["records"].append(vr.classify(raw_by[cid], models[cid], v, a_, per_call=PER_CALL, deadline=deadline))
                pos[cid] += 1
                progressed = True
    for cid, w in work.items():
        recs = w.pop("records")
        n = len(queues[cid])
        w.pop("path")
        w["representative_checks"] = {"representatives": n, "checked": len(recs), "not_checked": n - len(recs),
                                      "verified": sum(bool(r["verified"]) for r in recs), "dominated": sum(bool(r.get("dominated")) for r in recs),
                                      "unresolved": sum(bool(r["unresolved"]) for r in recs),
                                      "all_verified": len(recs) == n and all(r["verified"] for r in recs), "records": recs}
        log(f"{cid}: representative checks {({k: v for k, v in w['representative_checks'].items() if k != 'records'})}")
        doc["covers"][cid] = w
    doc["wall_s"] = round(time.perf_counter() - t0, 1)
    doc["peak_rss_mb"] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2**20, 1)
    (R6A / "certificates.json").write_text(json.dumps(doc, indent=1, default=str) + "\n")
    (R6A / "certification.log").write_text("\n".join(lines) + "\n")
    log(f"wall {doc['wall_s']} s; peak RSS {doc['peak_rss_mb']} MB")


if __name__ == "__main__":
    main()
