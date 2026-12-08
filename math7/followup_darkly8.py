"""Math 7 follow-up: retry the single unresolved darkly-8 box with the aggregated threshold formulation.

    PYTHONPATH=src .venv/bin/python -B -m math7.followup_darkly8

* Reads the accepted checkpoint state/darkly-8.json (never modified) and writes
  state/darkly-8.followup.json and results/followup_darkly8.json.
* Re-opens only the UNRESOLVED box and processes it, plus any boxes it generates, with the
  same lexicographic order (max F1, min F2, min F3) and encoded objectives.
* Backends, in order: aggregated threshold rows (presolve on), aggregated (presolve off).
  Aggregation only replaces pairwise conflict rows by aggregated rows, so the integer
  feasible set is unchanged (PROOFS.md, Proposition 1). Returned assignments are verified
  independently by triobjective.run_math5.verify inside the box solver.
* Strict wall budget: 120 s for the whole run, including model construction and retries.
  Every solver call gets min(stage limit, remaining) seconds; once the budget is gone,
  remaining stages report UNKNOWN, so boxes become UNRESOLVED, never infeasible.
"""

from __future__ import annotations

import json
import time

from benchmarks import backends, common
from math7 import aggregation as ag
from math7 import pareto_boxes as pb
from math7 import run_part_a as A
from solver_prototype import milp_prototype as solver
from triobjective import run_math5 as m5

CID = "darkly-8"
BUDGET = 120.0
STAGE_LIMIT = 20.0
SRC = A.STATE / f"{CID}.json"
DST = A.STATE / f"{CID}.followup.json"
OUT = A.RES / "followup_darkly8.json"


def aggregated_backend(presolve):
    base = backends.make_backend(presolve=presolve)

    def backend(m, time_limit):
        return base(ag.aggregate(m), time_limit)   # model construction counts toward the budget
    return backend


class DeadlineSolver:
    """Proxy for the solver module that caps every call's time limit by the remaining budget."""

    def __init__(self, deadline):
        self.deadline = deadline
        self.METHODS = {k: self._wrap(v, 3) for k, v in solver.METHODS.items()}
        self.minimize_cost = self._wrap(solver.minimize_cost, 6)

    def _wrap(self, fn, pos):
        def call(*args):
            args = list(args)
            args[pos] = min(args[pos], self.deadline - time.perf_counter())
            return fn(*args)
        return call

    def __getattr__(self, name):
        return getattr(solver, name)


def run():
    start = time.perf_counter()
    deadline = start + BUDGET
    original_sha = m5.sha256(SRC)
    state = json.loads(SRC.read_text())
    case, inst, alpha, held = common.instance(CID)
    box_solver = pb.milp_box_solver(
        DeadlineSolver(deadline), inst, A.verifier(case, inst, alpha, held), STAGE_LIMIT,
        fallback_backends=(("aggregated", aggregated_backend(True)),
                           ("aggregated+presolve_off", aggregated_backend(False))))
    e = pb.Enumerator(box_solver, state)
    target = [b for b in e.unresolved()]
    before = {"points": len(e.points), "pending": len(e.pending), "unresolved": len(target),
              "box_solves": e.stats["box_solves"]}
    for b in target:                       # re-open: remove the UNRESOLVED record and queue the box again
        del e.done[b]
        e._push(b)
    stop = e.run(max_seconds=max(0.0, deadline - time.perf_counter()))
    e.save(DST)
    wall = time.perf_counter() - start
    new_records = {str(list(b)): e.done[b] for b in e.done if b in target or e.done[b].get("source") and b not in
                   {tuple(x) for x, _ in state["done"]}}
    result = {"instance": CID, "budget_s": BUDGET, "wall_s": wall, "within_budget": wall <= BUDGET,
              "stop": stop, "target_boxes": [list(b) for b in target], "before": before,
              "after": {"points": len(e.points), "pending": len(e.pending), "unresolved": len(e.unresolved()),
                        "box_solves": e.stats["box_solves"]},
              "complete": e.complete(), "new_box_records": new_records,
              "accepted_checkpoint_sha256_unchanged": m5.sha256(SRC) == original_sha}
    if e.complete():
        exact = set(e.points)
        sampled = {m5.vec(p) for p in common.math5_record(CID)["front"]}
        if sampled - exact:
            raise ValueError("a certified Math 5 point is missing from the complete front")
        pts = list(exact)
        ideal = (max(v[0] for v in pts), min(v[1] for v in pts), min(v[2] for v in pts))
        nadir = (min(v[0] for v in pts), max(v[1] for v in pts), max(v[2] for v in pts))
        hv_exact = pb.hypervolume(pb.normalize(pts, (ideal, nadir)))
        hv_sampled = pb.hypervolume(pb.normalize(list(sampled), (ideal, nadir)))
        result["exact_front"] = {"front_type": "complete_encoded_front", "points": len(exact),
                                 "sampled_points": len(sampled), "coverage_exact_vectors": len(sampled) / len(exact),
                                 "hv_exact": hv_exact, "hv_sampled": hv_sampled, "hv_ratio": hv_sampled / hv_exact,
                                 "ideal": list(ideal), "nadir": list(nadir)}
    OUT.write_text(json.dumps(result, indent=1) + "\n")
    print(json.dumps({k: v for k, v in result.items() if k != "new_box_records"}, indent=1))
    return result


if __name__ == "__main__":
    run()
