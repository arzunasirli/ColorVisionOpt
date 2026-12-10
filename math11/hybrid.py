"""Witness-bounded certified epsilon-Pareto enumeration (Math 11). See math11/PROOFS.md.

The Math 10 representative (four certified stages) is kept; only the separation searches in
stages 1 and 4 may start from a verified feasible lower bound (an evolutionary witness and/or the
internal stage-3 incumbent). Optimality is certified exclusively by MILP infeasibility proofs.
"""

from __future__ import annotations

import bisect
import time
from dataclasses import dataclass, field

from math10 import eps_pareto as ep
from math7 import pareto_boxes as pb
from solver_prototype import milp_prototype as solver


@dataclass
class SearchResult:
    status: str                  # OPTIMAL or an uncertified status
    incumbent: int = None        # rank
    assignment: tuple = None     # candidate ids
    objectives: tuple = None
    calls: int = 0
    lower_from: str = None       # "witness", "internal", "milp" or None
    notes: list = field(default_factory=list)


class WitnessPool:
    """Verified witnesses (vector, candidate ids). Invalid or mismatched entries are rejected."""

    def __init__(self, inst, entries, verify):
        self.items, self.rejected = [], 0
        seen = set()
        for vector, ids in entries:
            try:
                verify(tuple(ids), tuple(vector), None, None)
            except Exception:
                self.rejected += 1
                continue
            if tuple(vector) not in seen:
                seen.add(tuple(vector))
                self.items.append((tuple(vector), tuple(ids)))

    def best_within(self, e2, e3):
        best = None
        for v, ids in self.items:
            if (e2 is None or v[1] <= e2) and (e3 is None or v[2] <= e3):
                if best is None or v[0] > best[0][0]:
                    best = (v, ids)
        return best


def threshold_max(inst, e2, e3, lower, deadline, call_limit, backend=None):
    """Certified max F1 subject to F2 <= e2, F3 <= e3, optionally starting from a verified lower point."""
    upper = solver.static_separation_bound(inst)
    levels = [v for v in solver.separation_levels(inst) if v <= upper]
    res = SearchResult(status=solver.UNKNOWN)

    def solve(k):
        remaining = deadline - time.perf_counter()
        rec = solver._run(solver.build_threshold_model(inst, levels[k], e2, e3), inst,
                          backend or solver.scipy_backend, min(call_limit, remaining))
        res.calls += rec.raw_status is not None
        return rec

    if lower is None:
        rec = solve(0)
        if rec.assignment is None:
            res.status, res.notes = rec.status, list(rec.notes)
            return res
        best = (rec.objectives, tuple(inst.candidates[i][a] for i, a in enumerate(rec.assignment)), "milp")
    else:
        best = (tuple(lower[0]), tuple(lower[1]), lower[2])
    lo, hi = bisect.bisect_left(levels, best[0][0]), len(levels) - 1
    while lo < hi:
        mid = (lo + hi + 1) // 2
        rec = solve(mid)
        if rec.assignment is not None:
            if rec.objectives[0] > best[0][0]:
                best = (rec.objectives, tuple(inst.candidates[i][a] for i, a in enumerate(rec.assignment)), "milp")
            lo = max(lo, bisect.bisect_left(levels, rec.objectives[0]))
            if lo > hi:
                res.notes.append("verified solution contradicts an infeasibility proof")
                return res
        elif rec.status == solver.INFEASIBLE:
            hi = mid - 1
        else:
            res.status, res.notes = rec.status, [f"stopped at level {levels[mid]}"] + list(rec.notes)
            return res
    res.status, res.incumbent, res.objectives, res.assignment, res.lower_from = (
        solver.OPTIMAL, best[0][0], tuple(best[0]), best[1], best[2])
    return res


def hybrid_eps_solver(inst, levels_raw, eps1, verify, deadline, call_limit, fallbacks=(), pool=None, internal=False):
    """Math 10 four-stage representative with witness-bounded separation searches."""
    stats = {"witness_lower_bounds_used": 0, "internal_lower_bounds_used": 0}

    def sep(e2, e3, lower, notes, calls):
        variants = [("default", None)] + list(fallbacks)
        for name, be in variants:
            r = threshold_max(inst, e2, e3, lower, deadline, call_limit, be)
            calls[0] += r.calls
            if r.status == solver.OPTIMAL or (r.status == solver.INFEASIBLE and lower is None):
                return r
            notes.append(f"{r.status} with {name}")
        # Last resort: the accepted marginal formulation (no witness), as in Math 10.
        m = solver.maximize_separation_marginal(inst, e2, e3, max(0.0, min(call_limit, deadline - time.perf_counter())))
        calls[0] += len(m.solves)
        out = SearchResult(status=m.status, incumbent=m.incumbent, calls=len(m.solves), lower_from="milp")
        if m.status == solver.OPTIMAL:
            out.assignment, out.objectives = tuple(m.assignment), tuple(m.objectives)
        return out

    def cost(w2, w3, e2, e3, f1, notes, calls):
        for name, be in [("default", None)] + list(fallbacks):
            r = solver.minimize_cost(inst, w2, w3, e2, e3, f1, max(0.0, min(call_limit, deadline - time.perf_counter())), be)
            calls[0] += len(r.solves)
            if r.status == solver.OPTIMAL:
                return r
            notes.append(f"{r.status} with {name}")
        return r

    def solve(b2, b3):
        t0 = time.perf_counter()
        notes, calls = [], [0]

        def fail(why):
            return pb.BoxOutcome(pb.UNRESOLVED, calls=calls[0], runtime_s=time.perf_counter() - t0, notes=notes + [why])

        w = pool.best_within(b2, b3) if pool is not None else None
        lower = None if w is None else (w[0], w[1], "witness")
        stats["witness_lower_bounds_used"] += lower is not None
        s1 = sep(b2, b3, lower, notes, calls)
        if s1.status == solver.INFEASIBLE:
            return pb.BoxOutcome(pb.INFEASIBLE, calls=calls[0], runtime_s=time.perf_counter() - t0, notes=notes)
        if s1.status != solver.OPTIMAL:
            return fail(f"stage 1 {s1.status}")
        tau = ep.threshold_rank(levels_raw, s1.incumbent, eps1)
        s2 = cost(1, 0, b2, b3, tau, notes, calls)
        if s2.status != solver.OPTIMAL:
            return fail(f"stage 2 {s2.status}")
        s3 = cost(0, 1, s2.incumbent, b3, tau, notes, calls)
        if s3.status != solver.OPTIMAL:
            return fail(f"stage 3 {s3.status}")
        r2, r3 = s2.incumbent, s3.incumbent
        candidates = []
        if pool is not None:
            w4 = pool.best_within(r2, r3)
            if w4 is not None:
                candidates.append((w4[0], w4[1], "witness"))
        if internal:
            verify(tuple(s3.assignment), tuple(s3.objectives), r2, r3)
            candidates.append((tuple(s3.objectives), tuple(s3.assignment), "internal"))
        lower4 = max(candidates, key=lambda c: c[0][0]) if candidates else None
        if lower4 is not None:
            stats["witness_lower_bounds_used" if lower4[2] == "witness" else "internal_lower_bounds_used"] += 1
        s4 = sep(r2, r3, lower4, notes, calls)
        if s4.status != solver.OPTIMAL:
            return fail(f"stage 4 {s4.status}")
        vector = tuple(s4.objectives)
        if vector[1:] != (r2, r3) or vector[0] < tau:
            return fail(f"stage 4 vector {vector} contradicts Lemma A")
        verify(tuple(s4.assignment), vector, b2, b3)
        return pb.BoxOutcome(pb.CERTIFIED, vector, tuple(s4.assignment), calls[0], time.perf_counter() - t0, notes)

    solve.stats = stats
    return solve
