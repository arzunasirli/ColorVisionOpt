"""Math 7 Part A: validation and bounded exact Pareto enumeration on the real-theme instances.

    PYTHONPATH=src .venv/bin/python -B -m math7.run_part_a validate      # reduced instances vs oracle
    PYTHONPATH=src .venv/bin/python -B -m math7.run_part_a enumerate     # full instances, bounded, resumable
    PYTHONPATH=src .venv/bin/python -B -m math7.run_part_a compare --out DIR   # exact/partial fronts vs Math 5 samples

`enumerate` RESUMES from math7/state/<instance>.json and rewrites it in place: run it only in a scratch clone (see
paper/evidence/REPRODUCTION_MATRIX.md). `compare` refuses to overwrite the accepted files in math7/results/ unless the
content is identical; use --out DIR to write elsewhere.

Reuses (read-only): benchmarks.common (Math 5 instances), solver_prototype.milp_prototype,
benchmarks.backends (presolve-off fallback), triobjective.run_math5.verify, verification oracle.
Power values are MODELED historical Nexus One (PowerTutor) values; CVD separation is simulated.
"""

from __future__ import annotations

import csv
import io
import json
import sys
import time
from pathlib import Path

from benchmarks import backends, common
from math7 import pareto_boxes as pb
from solver_prototype import milp_prototype as solver
from triobjective import run_math5 as m5

eo = solver.oracle
HERE = Path(__file__).resolve().parent
RES, STATE = HERE / "results", HERE / "state"
ORDER = ["flatly-8", "darkly-8", "lux-8", "flatly-16", "darkly-16", "lux-16"]
TIME_LIMIT = 60.0                     # seconds per MILP call
LIMITS = {8: {"max_box_solves": 2000, "max_seconds": 900},
          16: {"max_box_solves": 2000, "max_seconds": 1200}}


def reduced(raw, keep):
    roles = {r: cands[:keep] for r, cands in raw["roles"].items()}
    allowed = {(r, c) for r, cs in roles.items() for c in cs}
    return {"roles": roles,
            "fidelity": {r: {c: raw["fidelity"][r][c] for c in cs} for r, cs in roles.items()},
            "power": {r: {c: raw["power"][r][c] for c in cs} for r, cs in roles.items()},
            "power_constant": raw["power_constant"],
            "edges": [{"roles": e["roles"], "separation": {a: {b: e["separation"][a][b] for b in roles[e["roles"][1]]}
                                                           for a in roles[e["roles"][0]]}} for e in raw["edges"]],
            "conflicts": [c for c in raw["conflicts"] if all(tuple(m) in allowed for m in c)]}


def verifier(case, inst, alpha, held):
    def verify(assignment, vector, b2, b3):
        point = m5.verify(case, inst, alpha, held, assignment, vector, b2, b3)
        if m5.vec(point) != tuple(vector):
            raise ValueError("independent evaluation disagrees with the box solver")
    return verify


def milp_solver(case, inst, alpha, held):
    return pb.milp_box_solver(solver, inst, verifier(case, inst, alpha, held), TIME_LIMIT,
                              fallback_backends=FALLBACKS)


# Exact variants tried, in order, when a stage is not certified (Math 6 backends).
FALLBACKS = (("presolve_off", backends.make_backend(presolve=False)),
             ("presolve_off+exact_reduction", backends.make_backend(presolve=False, reduce_coefficients=True)))


def raw_instance(cid):
    return json.loads((common.ROOT / "triobjective" / "instances" / f"{cid}.json").read_text())


# ---------------------------------------------------------------------------


def validate():
    rows = []
    for cid in ORDER:
        case, _, alpha, held = common.instance(cid)
        for keep in (2, 3):
            inst = eo.parse_instance(reduced(raw_instance(cid), keep))
            t0 = time.perf_counter()
            ref = {p.objectives for p in eo.pareto_front(inst).points}
            t_oracle = time.perf_counter() - t0
            e = pb.Enumerator(milp_solver(case, inst, alpha, held))
            t0 = time.perf_counter()
            stop = e.run()
            rows.append({"instance": cid, "keep": keep, "assignments": eo.count_assignments(inst),
                         "oracle_front": len(ref), "box_front": len(e.points), "equal": set(e.points) == ref,
                         "complete": e.complete(), "stop": stop, "oracle_s": t_oracle,
                         "enumeration_s": time.perf_counter() - t0, **e.stats})
            print(f"{cid} keep={keep}: |N|={len(ref)} equal={rows[-1]['equal']} complete={e.complete()} "
                  f"solves={e.stats['box_solves']} inherited={e.stats['inherited']}", flush=True)
    RES.mkdir(parents=True, exist_ok=True)
    (RES / "part_a_validation.json").write_text(json.dumps(rows, indent=1) + "\n")
    if not all(r["equal"] and r["complete"] for r in rows):
        raise SystemExit("VALIDATION FAILED")
    return rows


def enumerate_full(ids=None):
    STATE.mkdir(parents=True, exist_ok=True)
    out = {}
    for cid in ids or ORDER:
        case, inst, alpha, held = common.instance(cid)
        path = STATE / f"{cid}.json"
        state = json.loads(path.read_text()) if path.exists() else None
        e = pb.Enumerator(milp_solver(case, inst, alpha, held), state)
        limits = LIMITS[case.metadata["candidate_count"]]
        t0 = time.perf_counter()
        stop = e.run(limits["max_box_solves"], limits["max_seconds"], checkpoint=path)
        e.save(path)
        out[cid] = {"stop": stop, "wall_s_this_run": time.perf_counter() - t0, "limits": limits, **e.summary()}
        print(f"{cid}: {stop} {e.summary()}", flush=True)
    RES.mkdir(parents=True, exist_ok=True)
    prev = json.loads((RES / "part_a_runs.json").read_text()) if (RES / "part_a_runs.json").exists() else {}
    prev.update(out)
    (RES / "part_a_runs.json").write_text(json.dumps(prev, indent=1) + "\n")
    return out


def checkpoint_path(cid):
    """Accepted checkpoint of an instance. A `<cid>.followup.json` (darkly-8: its last unresolved box was retried by
    math7.followup_darkly8 and the front is complete) supersedes `<cid>.json`, which is kept unchanged as history."""
    follow = STATE / f"{cid}.followup.json"
    return follow if follow.exists() else STATE / f"{cid}.json"


def compare(out=None):
    """Exact (or partial certified) fronts versus the Math 5 sampled epsilon-constraint fronts."""
    rows, fronts = [], {}
    for cid in ORDER:
        path = checkpoint_path(cid)
        if not path.exists():
            continue
        e = pb.Enumerator(lambda *a: None, json.loads(path.read_text()))
        exact = set(e.points)
        sampled = {m5.vec(p) for p in common.math5_record(cid)["front"]}
        complete = e.complete()
        row = {"instance": cid, "front_type": "complete_encoded_front" if complete else "partial_certified_set",
               "certified_points": len(exact), "pending_boxes": len(e.pending), "unresolved_boxes": len(e.unresolved()),
               "box_solves": e.stats["box_solves"], "solver_calls": e.stats["solver_calls"],
               "inherited": e.stats["inherited"], "duplicate_vectors": e.stats["duplicate_vectors"],
               "solve_time_s": e.stats["solve_time_s"], "sampled_points": len(sampled),
               "sampled_in_certified_set": len(sampled & exact),
               "sampled_not_in_certified_set": len(sampled - exact)}
        if complete:
            if sampled - exact:
                raise ValueError(f"{cid}: a certified Math 5 point is missing from the complete exact front")
            pts = list(exact)
            ideal = (max(v[0] for v in pts), min(v[1] for v in pts), min(v[2] for v in pts))
            nadir = (min(v[0] for v in pts), max(v[1] for v in pts), max(v[2] for v in pts))
            hv_exact = pb.hypervolume(pb.normalize(pts, (ideal, nadir)))
            hv_sampled = pb.hypervolume(pb.normalize(list(sampled), (ideal, nadir)))
            row.update({"coverage_exact_vectors": len(sampled & exact) / len(exact),
                        "hv_exact": hv_exact, "hv_sampled": hv_sampled, "hv_ratio": hv_sampled / hv_exact,
                        "ideal": list(ideal), "nadir": list(nadir)})
        else:
            # Partial: all points are certified nondominated, so the union is a certified subset of N.
            # Ratios are relative to that subset, NOT to the exact front.
            union = list(exact | sampled)
            ideal = (max(v[0] for v in union), min(v[1] for v in union), min(v[2] for v in union))
            nadir = (min(v[0] for v in union), max(v[1] for v in union), max(v[2] for v in union))
            hv_union = pb.hypervolume(pb.normalize(union, (ideal, nadir)))
            hv_sampled = pb.hypervolume(pb.normalize(list(sampled), (ideal, nadir)))
            row.update({"coverage_of_certified_subset": len(sampled) / len(union),
                        "hv_certified_subset": hv_union, "hv_sampled": hv_sampled,
                        "hv_ratio_vs_certified_subset": hv_sampled / hv_union,
                        "ideal": list(ideal), "nadir": list(nadir)})
        rows.append(row)
        fronts[cid] = {"front_type": row["front_type"], "vectors": [list(v) for v in e.front()],
                       "sampled_math5": sorted(map(list, sampled))}
    target = Path(out) if out else RES
    buf = io.StringIO(newline="")
    keys = list(dict.fromkeys(k for r in rows for k in r))
    w = csv.DictWriter(buf, fieldnames=keys)
    w.writeheader()
    w.writerows(rows)
    texts = {"part_a_fronts_summary.csv": buf.getvalue(), "part_a_fronts.json": json.dumps(fronts, indent=1) + "\n"}
    if target.resolve() == RES.resolve():     # never silently change the accepted, hash-pinned outputs
        changed = [n for n, t in texts.items() if (RES / n).exists() and (RES / n).read_bytes() != t.encode()]
        if changed:
            raise SystemExit(f"refusing to overwrite accepted {changed} in {RES}; the recomputed content differs "
                             "(darkly-8 now uses the complete follow-up checkpoint). Re-run with --out DIR.")
    target.mkdir(parents=True, exist_ok=True)
    for name, text in texts.items():
        (target / name).write_bytes(text.encode())
    for r in rows:
        print({k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items() if k not in ("ideal", "nadir")})
    return rows


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "validate"
    if cmd in ("validate", "enumerate"):   # both rewrite accepted results/checkpoints in math7/ in place
        from math7.pin_guard import require_scratch
        require_scratch(f"math7.run_part_a {cmd}")
    if cmd == "validate":
        validate()
    elif cmd == "enumerate":
        enumerate_full(sys.argv[2:] or None)
    elif cmd == "compare":
        compare(sys.argv[sys.argv.index("--out") + 1] if "--out" in sys.argv else None)
