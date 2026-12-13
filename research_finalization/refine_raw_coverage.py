"""R5: refined raw exact-epsilon coverage certificate (CP-SAT env), used only when the standard Math 13B raw query
returns a counterexample that may be an artefact of its conservative rounding slack.

    PYTHONPATH=. math13/.venv/bin/python -B -m research_finalization.refine_raw_coverage \
        --instance lux-16 --state STATE.json --tolerance medium --project-python .venv/bin/python --out FILE

Loop: ask CP-SAT for a feasible assignment that is not covered by any representative under the standard conservative raw
cuts, plus the exclusions collected so far. A returned assignment is (1) verified by two evaluators, then (2) evaluated in
UNROUNDED DOUBLE-PRECISION units by raw_eval_server (project env). This is floating-point arithmetic, not exact or
arbitrary-precision arithmetic. If a representative raw-covers it with a margin that is negative beyond a floating-point
safety allowance in every coordinate (see float_safe_covered) the single assignment is excluded by a no-good clause and the
loop continues; this is sound because the exclusion is justified by an independent evaluation with a safety margin. If no representative raw-covers it, it is a genuine raw
counterexample: certification fails. INFEASIBLE with k exclusions proves that every feasible assignment is raw-covered:
either by the conservative cut (which implies true coverage) or because it is one of the k verified exclusions.
UNKNOWN, timeouts, an exhausted budget or the iteration cap are NOT certification.
This is a refinement of the existing treatment, reported separately from the standard certificate.
"""
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

from math13.cpsat_model import CERTIFIED, INFEASIBLE, Model, verify_assignment
from math13b import coverage as cov

ROOT = Path(__file__).resolve().parents[1]
STRICT = -1e-12
REL_SAFETY = 1e-9      # a margin must also beat 1e-9 times the magnitude of the quantities compared (>= 6 orders above double rounding)


def float_safe_covered(raw_y, margins, tol):
    """True iff every coordinate margin (raw units; negative = covered) beats max(1e-12, REL_SAFETY * magnitude).
    The magnitude is the largest absolute value among the compared terms, rebuilt from the margin:
    separation  y0 - eps1 - r0 = m0 ;  fidelity  r1 - (y1 + eps2) = m1 ;  power  r2 - (y2 + eps3) = m2."""
    r0 = raw_y[0] - tol["eps1"] - margins[0]
    r1 = margins[1] + raw_y[1] + tol["eps2"]
    r2 = margins[2] + raw_y[2] + tol["eps3"]
    mags = (max(abs(raw_y[0]), tol["eps1"], abs(r0)), max(abs(raw_y[1]), tol["eps2"], abs(r1)), max(abs(raw_y[2]), tol["eps3"], abs(r2)))
    return all(m < -max(1e-12, REL_SAFETY * g) for m, g in zip(margins, mags))


def exclusion_clause(m, x, names, assignment):
    """No-good clause removing exactly ONE full assignment (all roles at once), never an objective vector or a class."""
    m.AddBoolOr([x[r][names[r].index(c)].Not() for r, c in enumerate(assignment)])


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--instance", required=True)
    ap.add_argument("--state", required=True)
    ap.add_argument("--tolerance", default="medium")
    ap.add_argument("--project-python", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--max-iter", type=int, default=60)
    ap.add_argument("--budget", type=float, default=240.0)
    a = ap.parse_args(argv)
    t0 = time.perf_counter()
    deadline = t0 + a.budget
    cid = a.instance
    inp = cov.load_inputs()
    tol = inp["tolerances"][a.tolerance]
    levels = inp["levels_raw"][cid]
    raw = json.loads((ROOT / "triobjective" / "instances" / f"{cid}.json").read_text())
    model = Model(raw)
    reps = [tuple(p[0]) for p in json.loads(Path(a.state).read_text())["points"]]
    cl = cov.cuts(reps, levels, tol, inp, "raw")
    server = subprocess.Popen([a.project_python, "-B", "-m", "research_finalization.raw_eval_server", cid, a.state, a.tolerance],
                              cwd=ROOT, env={"PYTHONPATH": "src:.", "PATH": "/usr/bin:/bin", "MPLCONFIGDIR": str(ROOT / ".cache/matplotlib")},
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    ready = json.loads(server.stdout.readline())
    assert ready["ready"] and ready["representatives"] == len(reps)
    excluded, excluded_log, rows, verdict = [], [], [], "NOT_CERTIFIED"
    names = model.inst.candidates

    def extra(m, x, o):
        for k, (t, c2, c3) in enumerate(cl):
            b = [m.NewBoolVar(f"n{k}_{j}") for j in range(3)]
            m.Add(o[0] >= t + 1).OnlyEnforceIf(b[0])
            m.Add(o[1] <= c2).OnlyEnforceIf(b[1])
            m.Add(o[2] <= c3).OnlyEnforceIf(b[2])
            m.AddBoolOr(b)
        for asg in excluded:
            exclusion_clause(m, x, names, asg)

    for it in range(a.max_iter + 1):
        rec = model._feasibility(extra, time_limit=cov.CALL_LIMIT_S, deadline=deadline)
        if rec.status == INFEASIBLE:
            verdict = "CERTIFIED_COVERED_WITH_EXCLUSIONS"
            rows.append({"iteration": it, "cpsat": rec.raw_statuses, "runtime_s": rec.runtime_s})
            break
        if rec.status != CERTIFIED:
            rows.append({"iteration": it, "cpsat": rec.raw_statuses, "note": rec.note, "runtime_s": rec.runtime_s})
            verdict = "UNRESOLVED"
            break
        vec = verify_assignment(raw, model.inst, rec.assignment, claimed=rec.vector)
        server.stdin.write(json.dumps({"assignment": list(rec.assignment), "vector": list(vec)}) + "\n")
        server.stdin.flush()
        ev = json.loads(server.stdout.readline())
        covered = ev["best_margin"] < STRICT and float_safe_covered(ev["raw"], ev["margins"], tol)
        enc = any(cov.covers_encoded(r, vec, levels, tol) for r in reps)
        rows.append({"iteration": it, "vector": list(vec), "assignment": list(rec.assignment), "runtime_s": rec.runtime_s,
                     "encoded_covered_by_set": enc, "raw": ev["raw"], "best_covering_representative": ev["best_representative"],
                     "margins_raw_units": ev["margins"], "raw_covered_strictly": covered})
        if covered:
            excluded_log.append({"assignment": list(rec.assignment), "vector": list(vec), "covering_representative": ev["best_representative"],
                                 "margins_raw_units": ev["margins"], "raw_values": ev["raw"]})
        if not covered:
            verdict = "GENUINE_RAW_COUNTEREXAMPLE"
            break
        excluded.append(list(rec.assignment))
    else:
        verdict = "ITERATION_CAP_REACHED"
    server.stdin.close()
    server.wait(timeout=30)
    doc = {"instance": cid, "tolerance": a.tolerance, "state": a.state, "verdict": verdict, "exclusions": len(excluded),
           "excluded_assignments": excluded_log, "arithmetic": "unrounded IEEE double precision (not exact arithmetic); margins must beat max(1e-12, 1e-9 * magnitude)",
           "standard_raw_certificate": "fails when exclusions > 0 (conservative slack); this refinement is separate",
           "iterations": rows, "wall_s": time.perf_counter() - t0, "strict_margin": STRICT,
           "note": "every exclusion is ONE assignment verified by two evaluators and by an unrounded double-precision evaluation to be raw-covered with a floating-point safety margin"}
    Path(a.out).write_text(json.dumps(doc, indent=1) + "\n")
    print(verdict, "exclusions", len(excluded), f"wall {doc['wall_s']:.1f}s")
    return 0 if verdict == "CERTIFIED_COVERED_WITH_EXCLUSIONS" else 1


if __name__ == "__main__":
    sys.exit(main())
