"""Math 13B: independent CP-SAT verification of Math 10 / 10B additive epsilon-coverage.

Run (isolated Math 13 environment; after extract_inputs.py):

    PYTHONPATH=. math13/.venv/bin/python -B -m math13b.coverage

For a representative set R and tolerance eps, CP-SAT searches for a feasible assignment
whose objective vector y is eps-covered by NO r in R. INFEASIBLE certifies coverage;
anything else (FEASIBLE witness, UNKNOWN, timeout) does not.

Two coverage notions are checked separately:

  ENCODED (Math 10 Theorem 2 / eps_pareto.covers, exactly):
      r covers y  iff  L[r1] >= L[y1] - eps1  and  r2 <= y2 + E2  and  r3 <= y3 + E3,
      with L = full-precision raw CIEDE2000 levels, E2 = floor(1e6 eps2), E3 = floor(eps3 Q/p_ref).
      Separation threshold t_r = max{k : L[r1] >= L[k] - eps1} is computed with the same
      float expression, so "not covered in S" is exactly F1 >= t_r + 1.

  RAW, exact eps (stronger than Math 10's unrounded claim of eps + 2 delta):
      unrounded D = F2/1e6 +- delta2 (11 terms x 0.5 unit), P = F3 p_ref/Q +- delta3 (12 terms x 0.5 unit).
      y can fail raw coverage by r in fidelity only if F2(y) < F2(r) - 1e6 eps2 + 11, and in power
      only if F3(y) < F3(r) - eps3 Q/p_ref + 12 (exact rationals). CP-SAT searches this SUPERSET of
      raw-uncovered vectors; INFEASIBLE proves raw coverage at the stated eps for every unrounded
      value consistent with the rounding bounds. A FEASIBLE answer only means "not certified".
      Math 10's own unrounded claim (eps2 + 2 delta2, eps3 + 2 delta3) follows from ENCODED by arithmetic.
"""

from __future__ import annotations

import hashlib
import json
import math
import platform
import resource
import time
from fractions import Fraction
from pathlib import Path

import ortools

from math13.cpsat_model import CERTIFIED, INFEASIBLE, UNCERTIFIED, Model, verify_assignment
from verification import enumeration_oracle as oracle

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "math13b" / "results"
BUDGET_S = 300.0
CALL_LIMIT_S = 30.0

# (instance, tolerance, state file, accepted status)
COMPLETE_COVERS = [
    # priority 1: darkly-8, all tolerances
    ("darkly-8", "coarse", "math10/state/darkly-8-coarse.json"),
    ("darkly-8", "medium", "math10/state/darkly-8-medium.json"),
    ("darkly-8", "fine", "math10/state/darkly-8-fine.json"),
    # priority 2: remaining completed coarse covers (incl. Math 10B recovery)
    ("flatly-8", "coarse", "math10/state/flatly-8-coarse.json"),
    ("lux-8", "coarse", "math10/state/lux-8-coarse.json"),
    ("darkly-16", "coarse", "math10/state/darkly-16-coarse.json"),
    ("flatly-16", "coarse", "math10b/state/flatly-16-coarse.recovery.json"),
    ("lux-16", "coarse", "math10b/state/lux-16-coarse.recovery.json"),
    # priority 3: remaining completed covers
    ("darkly-16", "medium", "math10/state/darkly-16-medium.json"),
    ("flatly-8", "medium", "math10/state/flatly-8-medium.json"),
    ("lux-8", "medium", "math10/state/lux-8-medium.json"),
    ("flatly-8", "fine", "math10/state/flatly-8-fine.json"),
    ("lux-8", "fine", "math10/state/lux-8-fine.json"),
]
# Partial covers (pending boxes): used only as natural negative controls, never certified.
PARTIAL_COVERS = [
    ("flatly-16", "medium", "math10b/state/flatly-16-medium.recovery.json"),
    ("lux-16", "medium", "math10b/state/lux-16-medium.recovery.json"),
]

LOG: list = []
_T0 = time.perf_counter()


def log(msg):
    line = f"[{time.perf_counter() - _T0:6.1f}s] {msg}"
    LOG.append(line)
    print(line, flush=True)


def sha(p):
    return hashlib.sha256((ROOT / p).read_bytes()).hexdigest()


def load_inputs():
    return json.loads((OUT / "inputs.json").read_text())


def dec(x):
    """Exact rational of the declared value (shortest float repr)."""
    return Fraction(repr(x))


# ---------------------------------------------------------------------------
# Coverage predicates (pure Python, used for thresholds and independent checks)
# ---------------------------------------------------------------------------


def sep_threshold(levels, r1, eps1):
    """Largest rank k with levels[r1] >= levels[k] - eps1 (Math 10 covers expression)."""
    k = r1
    while k + 1 < len(levels) and levels[r1] >= levels[k + 1] - eps1:
        k += 1
    return k


def covers_encoded(r, y, levels, tol):
    """Verbatim semantics of math10.eps_pareto.covers."""
    return levels[r[0]] >= levels[y[0]] - tol["eps1"] and r[1] <= y[1] + tol["E2"] and r[2] <= y[2] + tol["E3"]


def raw_cut(r, tol, inp):
    """Integer bounds (c2, c3): y may be raw-uncovered by r in fidelity only if F2(y) <= c2,
    in power only if F3(y) <= c3 (conservative, exact rational arithmetic)."""
    slack2 = 2 * Fraction(inp["fidelity_rounding_terms"], 2)          # 11 units
    slack3 = 2 * Fraction(inp["power_rounding_terms"], 2)             # 12 units
    a2 = dec(tol["eps2"]) * inp["FID_SCALE"]
    a3 = dec(tol["eps3"]) * inp["Q"] / dec(inp["P_REF"])
    c2 = math.ceil(r[1] - a2 + slack2) - 1
    c3 = math.ceil(r[2] - a3 + slack3) - 1
    return c2, c3


def cuts(reps, levels, tol, inp, mode):
    out = []
    for r in reps:
        t = sep_threshold(levels, r[0], tol["eps1"])
        if mode == "encoded":
            out.append((t, r[1] - tol["E2"] - 1, r[2] - tol["E3"] - 1))
        else:
            c2, c3 = raw_cut(r, tol, inp)
            out.append((t, c2, c3))
    return out


# ---------------------------------------------------------------------------
# CP-SAT query
# ---------------------------------------------------------------------------


def find_uncovered(model, cut_list, time_limit, deadline):
    """Feasible y with, for every cut (t, c2, c3): F1 >= t+1 or F2 <= c2 or F3 <= c3."""
    def extra(m, x, o):
        for k, (t, c2, c3) in enumerate(cut_list):
            b = [m.NewBoolVar(f"n{k}_{j}") for j in range(3)]
            m.Add(o[0] >= t + 1).OnlyEnforceIf(b[0])
            m.Add(o[1] <= c2).OnlyEnforceIf(b[1])
            m.Add(o[2] <= c3).OnlyEnforceIf(b[2])
            m.AddBoolOr(b)
    return model._feasibility(extra, time_limit=time_limit, deadline=deadline)


def check_counterexample(model, rec, reps, cut_list, levels, tol):
    """Independent re-check of a returned uncovered vector: two evaluators, then every cut."""
    vec = verify_assignment(model.raw, model.inst, rec.assignment, claimed=rec.vector)
    ok = all(vec[0] >= t + 1 or vec[1] <= c2 or vec[2] <= c3 for t, c2, c3 in cut_list)
    return {"assignment": list(rec.assignment), "vector": list(vec), "violates_every_cut": ok,
            "encoded_uncovered_by_set": not any(covers_encoded(r, vec, levels, tol) for r in reps)}


def load_cover(path):
    st = json.loads((ROOT / path).read_text())
    reps = [tuple(p[0]) for p in st["points"]]
    witnesses = [p[1] for p in st["points"]]
    unresolved = sum(1 for _, v in st["done"] if v.get("status") == "UNRESOLVED")
    return reps, witnesses, st["pending"], unresolved


def verify_cover(cid, tname, path, inp, deadline, partial=False):
    raw = json.loads((ROOT / "triobjective" / "instances" / f"{cid}.json").read_text())
    model = Model(raw)
    levels = inp["levels_raw"][cid]
    tol = inp["tolerances"][tname]
    reps, witnesses, pending, unresolved = load_cover(path)
    for vec, names in zip(reps, witnesses):
        verify_assignment(raw, model.inst, names, claimed=vec)
    row = {"instance": cid, "tolerance": tname, "source": path, "representatives": len(reps),
           "pending_boxes": len(pending), "unresolved_boxes": unresolved,
           "accepted_claim": "partial" if partial else "complete",
           "witnesses_verified": len(reps), "E2": tol["E2"], "E3": tol["E3"]}
    for mode in ("encoded", "raw_exact_eps"):
        cl = cuts(reps, levels, tol, inp, "encoded" if mode == "encoded" else "raw")
        rec = find_uncovered(model, cl, CALL_LIMIT_S, deadline)
        res = {"cpsat": rec.raw_statuses, "runtime_s": rec.runtime_s, "note": rec.note}
        if rec.status == INFEASIBLE:
            res["verdict"] = "CERTIFIED_COVERED" if not partial else "NO_COUNTEREXAMPLE"
        elif rec.status == CERTIFIED:
            res["verdict"] = "COUNTEREXAMPLE"
            ce = check_counterexample(model, rec, reps, cl, levels, tol)
            if partial:
                ce["inside_pending_box"] = any((b[0] is None or ce["vector"][1] <= b[0]) and
                                               (b[1] is None or ce["vector"][2] <= b[1]) for b in pending)
            res["counterexample"] = ce
        else:
            res["verdict"] = "NOT_CERTIFIED"
        row[mode] = res
    return row


def negative_controls(inp, deadline):
    """darkly-8 coarse cover with each representative removed in turn."""
    cid, tname, path = COMPLETE_COVERS[0]
    raw = json.loads((ROOT / "triobjective" / "instances" / f"{cid}.json").read_text())
    model = Model(raw)
    levels = inp["levels_raw"][cid]
    tol = inp["tolerances"][tname]
    reps, _, _, _ = load_cover(path)
    rows = []
    for k in range(len(reps)):
        sub = reps[:k] + reps[k + 1:]
        cl = cuts(sub, levels, tol, inp, "encoded")
        rec = find_uncovered(model, cl, CALL_LIMIT_S, deadline)
        row = {"instance": cid, "tolerance": tname, "removed": list(reps[k]), "cpsat": rec.raw_statuses,
               "runtime_s": rec.runtime_s}
        if rec.status == CERTIFIED:
            ce = check_counterexample(model, rec, sub, cl, levels, tol)
            ce["covered_by_removed_rep"] = covers_encoded(reps[k], tuple(ce["vector"]), levels, tol)
            ce["covered_by_full_set"] = any(covers_encoded(r, tuple(ce["vector"]), levels, tol) for r in reps)
            row["verdict"] = "COUNTEREXAMPLE"
            row["counterexample"] = ce
        else:
            row["verdict"] = "INFEASIBLE (removed representative redundant)" if rec.status == INFEASIBLE \
                else "NOT_CERTIFIED"
        rows.append(row)
    return rows


def main():
    t0 = time.perf_counter()
    deadline = t0 + BUDGET_S
    inp = load_inputs()
    doc = {"meta": {"solver": f"OR-Tools CP-SAT {ortools.__version__}", "python": platform.python_version(),
                    "budget_s": BUDGET_S, "call_limit_s": CALL_LIMIT_S, "workers": 8,
                    "inputs_sha256": {p: sha(p) for p in ["math13b/results/inputs.json"]
                                      + [c[2] for c in COMPLETE_COVERS + PARTIAL_COVERS]
                                      + [f"triobjective/instances/{c}.json" for c in inp["levels_raw"]]}},
           "covers": [], "negative_controls": [], "partial_covers": []}
    for i, (cid, tname, path) in enumerate(COMPLETE_COVERS):
        row = verify_cover(cid, tname, path, inp, deadline)
        doc["covers"].append(row)
        log(f"{cid} {tname}: |R|={row['representatives']} encoded {row['encoded']['verdict']} "
            f"({row['encoded']['runtime_s']:.2f}s), raw {row['raw_exact_eps']['verdict']} "
            f"({row['raw_exact_eps']['runtime_s']:.2f}s)")
        if i == 2:
            doc["negative_controls"] = negative_controls(inp, deadline)
            for r in doc["negative_controls"]:
                log(f"control drop {r['removed']}: {r['verdict']} "
                    f"{r.get('counterexample', {}).get('vector', '')}")
    for cid, tname, path in PARTIAL_COVERS:
        row = verify_cover(cid, tname, path, inp, deadline, partial=True)
        doc["partial_covers"].append(row)
        log(f"partial {cid} {tname}: encoded {row['encoded']['verdict']} "
            f"{row['encoded'].get('counterexample', {}).get('inside_pending_box', '')}")
    doc["meta"]["total_wall_s"] = time.perf_counter() - t0
    doc["meta"]["within_budget"] = doc["meta"]["total_wall_s"] <= BUDGET_S
    doc["meta"]["peak_rss_mb"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2**20
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "coverage_results.json").write_text(json.dumps(doc, indent=1) + "\n")
    (OUT / "run_log.txt").write_text("\n".join(LOG) + f"\ntotal {doc['meta']['total_wall_s']:.1f}s, "
                                     f"peak RSS {doc['meta']['peak_rss_mb']:.0f} MB\n")
    log(f"total {doc['meta']['total_wall_s']:.1f}s, peak RSS {doc['meta']['peak_rss_mb']:.0f} MB")
    return doc


if __name__ == "__main__":
    main()
