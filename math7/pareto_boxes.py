"""Certified objective-space box enumeration of the encoded Pareto set (Math 7, Part A).

Problem (unchanged from Math 5): over the finite feasible set X (one candidate per role,
all hard conflicts), objectives F1 (separation rank, maximize), F2 (fidelity, minimize),
F3 (modeled power, minimize), all integers.

Box b = (b2, b3) with b_k an integer or None (= +inf):  X(b) = {x in X : F2 <= b2, F3 <= b3}.
lex(b) = lexicographic optimum over X(b) in the order (max F1, min F2, min F3).

Algorithm (see math7/PROOFS.md for soundness, completeness and termination):
  start with the root box (None, None); process boxes in DEcreasing lexicographic order of
  (b2, b3) with None largest;
  for a box b:
    - if a processed superset box b' (b'2 >= b2, b'3 >= b3) is certified infeasible -> b infeasible;
    - if a processed superset box b' has certified lex(b') = z inside b -> lex(b) = z (inherited);
    - otherwise solve lex(b) (certified or UNRESOLVED; UNRESOLVED is never treated as infeasible);
    - if lex(b) = z: record z; queue children (z2 - 1, b3) and (b2, z3 - 1) unless already known.
Complete iff no box is pending or unresolved.
"""

from __future__ import annotations

import heapq
import json
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional

CERTIFIED, INFEASIBLE, UNRESOLVED = "CERTIFIED", "INFEASIBLE", "UNRESOLVED"
BIG = float("inf")


def key(b2, b3):
    return (b2, b3)


def order(box):
    b2, b3 = box
    return (-(BIG if b2 is None else b2), -(BIG if b3 is None else b3))


def contains(box, v):
    b2, b3 = box
    return (b2 is None or v[1] <= b2) and (b3 is None or v[2] <= b3)


def superset(outer, inner):
    return all(o is None or (i is not None and i <= o) for o, i in zip(outer, inner))


@dataclass
class BoxOutcome:
    status: str                       # CERTIFIED, INFEASIBLE or UNRESOLVED
    vector: Optional[tuple] = None    # (F1, F2, F3) when CERTIFIED
    assignment: Optional[tuple] = None
    calls: int = 0                    # underlying solver calls (MILP or oracle)
    runtime_s: float = 0.0
    notes: list = field(default_factory=list)


class Enumerator:
    """Resumable box enumeration. `solve_box(b2, b3) -> BoxOutcome`."""

    def __init__(self, solve_box: Callable, state: Optional[dict] = None):
        self.solve_box = solve_box
        self.done = {}         # box -> record dict
        self.points = {}       # vector -> assignment
        self.pending = []      # heap of (order, box)
        self.queued = set()
        self.stats = {"box_solves": 0, "solver_calls": 0, "inherited": 0, "inherited_infeasible": 0,
                      "duplicate_vectors": 0, "solve_time_s": 0.0}
        if state is None:
            self._push((None, None))
        else:
            self._load(state)

    # -- queue ---------------------------------------------------------------
    def _push(self, box):
        if box in self.done or box in self.queued:
            return
        self.queued.add(box)
        heapq.heappush(self.pending, (order(box), box))

    def _children(self, box, z):
        b2, b3 = box
        self._push((z[1] - 1, b3))
        self._push((b2, z[2] - 1))

    # -- main loop -----------------------------------------------------------
    def step(self):
        _, box = heapq.heappop(self.pending)
        self.queued.discard(box)
        for other, rec in self.done.items():
            if not superset(other, box) or other == box:
                continue
            if rec["status"] == INFEASIBLE:
                self.done[box] = {"status": INFEASIBLE, "source": f"inherited_infeasible:{other}"}
                self.stats["inherited_infeasible"] += 1
                return
            if rec["status"] == CERTIFIED and contains(box, rec["vector"]):
                z = tuple(rec["vector"])
                self.done[box] = {"status": CERTIFIED, "vector": list(z), "source": f"inherited:{other}"}
                self.stats["inherited"] += 1
                self._children(box, z)
                return
        out = self.solve_box(*box)
        self.stats["box_solves"] += 1
        self.stats["solver_calls"] += out.calls
        self.stats["solve_time_s"] += out.runtime_s
        rec = {"status": out.status, "source": "solved", "calls": out.calls, "runtime_s": out.runtime_s,
               "notes": out.notes}
        if out.status == CERTIFIED:
            z = tuple(out.vector)
            rec["vector"] = list(z)
            if z in self.points:
                self.stats["duplicate_vectors"] += 1
            else:
                self.points[z] = list(out.assignment)
            self._children(box, z)
        self.done[box] = rec

    def run(self, max_box_solves=None, max_seconds=None, checkpoint: Optional[Path] = None):
        start = time.perf_counter()
        solves0 = self.stats["box_solves"]
        stop = "complete"
        while self.pending:
            if max_box_solves is not None and self.stats["box_solves"] - solves0 >= max_box_solves:
                stop = "solve_limit"
                break
            if max_seconds is not None and time.perf_counter() - start >= max_seconds:
                stop = "time_limit"
                break
            self.step()
            if checkpoint is not None:
                self.save(checkpoint)
        if stop == "complete" and self.unresolved():
            stop = "unresolved_boxes"
        return stop

    # -- results -------------------------------------------------------------
    def unresolved(self):
        return [b for b, r in self.done.items() if r["status"] == UNRESOLVED]

    def complete(self):
        return not self.pending and not self.unresolved()

    def front(self):
        return sorted(self.points, key=lambda v: (-v[0], v[1], v[2]))

    def summary(self):
        return {"complete": self.complete(), "points": len(self.points), "pending_boxes": len(self.pending),
                "unresolved_boxes": len(self.unresolved()), "distinct_boxes_processed": len(self.done), **self.stats}

    # -- persistence ---------------------------------------------------------
    def to_state(self):
        enc = lambda b: [b[0], b[1]]
        return {"done": [[enc(b), r] for b, r in self.done.items()],
                "pending": [enc(b) for _, b in sorted(self.pending)],
                "points": [[list(v), a] for v, a in self.points.items()],
                "stats": self.stats}

    def save(self, path: Path):
        from math7.pin_guard import check_write   # refuse to overwrite accepted, hash-pinned checkpoints
        check_write(path)
        tmp = Path(str(path) + ".tmp")
        tmp.write_text(json.dumps(self.to_state()))
        tmp.replace(path)

    def _load(self, state):
        self.done = {tuple(b): r for b, r in state["done"]}
        self.points = {tuple(v): a for v, a in state["points"]}
        self.stats.update(state["stats"])
        for b in state["pending"]:
            self._push(tuple(b))


# ---------------------------------------------------------------------------
# Box solvers
# ---------------------------------------------------------------------------


def oracle_box_solver(eo, inst):
    """Exact lexicographic box optimum by exhaustive enumeration (validation only)."""
    def solve(b2, b3):
        t0 = time.perf_counter()
        p = eo.lexicographic_optimum(inst, (1, 2, 3), b2, b3)
        if p is None:
            return BoxOutcome(INFEASIBLE, calls=1, runtime_s=time.perf_counter() - t0)
        return BoxOutcome(CERTIFIED, tuple(p.objectives), tuple(p.assignments[0]), 1, time.perf_counter() - t0)
    return solve


def milp_box_solver(solver, inst, verify, time_limit=60.0, fallback_backends=()):
    """Certified lexicographic optimum of a box with the existing MILP primitives.

    Stage 1: maximize F1 within the box (threshold search; marginal MILP as a fallback).
    Stage 2: minimize F2 subject to F1 >= z1 within the box.
    Stage 3: minimize F3 subject to F1 >= z1, F2 <= z2, F3 <= b3.
    Each stage must be OPTIMAL (stage 1 may be a certified INFEASIBLE). A stage that is not
    certified is retried with each `fallback_backends` entry (name, backend) in order, and
    stage 1 additionally with the marginal formulation. All variants solve the same exact
    problem. If none certifies, the box is UNRESOLVED; an uncertified stage is never read
    as infeasibility. `verify(assignment, vector, b2, b3)` independently checks the result.
    """
    def staged(variants, notes, calls):
        r = None
        for name, fn in variants:
            r = fn()
            calls[0] += len(r.solves)
            if r.status in (solver.OPTIMAL, solver.INFEASIBLE):
                if name != "default":
                    notes.append(f"certified by fallback {name}")
                return r
            notes.append(f"{r.status} with {name}")
        return r

    def variants(fn, stage1=False):
        out = [("default", lambda: fn(None, "threshold"))]
        out += [(name, lambda be=be: fn(be, "threshold")) for name, be in fallback_backends]
        if stage1:
            out += [("marginal", lambda: fn(None, "marginal"))]
            out += [(f"marginal/{name}", lambda be=be: fn(be, "marginal")) for name, be in fallback_backends]
        return out

    def stage1(be, method):
        return solver.METHODS[method](inst, b2_b3[0], b2_b3[1], time_limit, be)

    b2_b3 = [None, None]

    def solve(b2, b3):
        b2_b3[0], b2_b3[1] = b2, b3
        t0 = time.perf_counter()
        notes, calls = [], [0]
        s1 = staged(variants(stage1, stage1=True), notes, calls)
        if s1.status == solver.INFEASIBLE:
            return BoxOutcome(INFEASIBLE, calls=calls[0], runtime_s=time.perf_counter() - t0, notes=notes)
        if s1.status != solver.OPTIMAL:
            return BoxOutcome(UNRESOLVED, calls=calls[0], runtime_s=time.perf_counter() - t0,
                              notes=notes + [f"stage 1 {s1.status}"])
        z1 = s1.incumbent
        s2 = staged(variants(lambda be, _m: solver.minimize_cost(inst, 1, 0, b2, b3, z1, time_limit, be)), notes, calls)
        if s2.status != solver.OPTIMAL:
            return BoxOutcome(UNRESOLVED, calls=calls[0], runtime_s=time.perf_counter() - t0,
                              notes=notes + [f"stage 2 {s2.status}"])
        z2 = s2.incumbent
        s3 = staged(variants(lambda be, _m: solver.minimize_cost(inst, 0, 1, z2, b3, z1, time_limit, be)), notes, calls)
        if s3.status != solver.OPTIMAL:
            return BoxOutcome(UNRESOLVED, calls=calls[0], runtime_s=time.perf_counter() - t0,
                              notes=notes + [f"stage 3 {s3.status}"])
        vector = tuple(s3.objectives)
        if vector != (z1, z2, s3.incumbent):
            return BoxOutcome(UNRESOLVED, calls=calls[0], runtime_s=time.perf_counter() - t0,
                              notes=notes + [f"stage values {(z1, z2, s3.incumbent)} disagree with {vector}"])
        verify(tuple(s3.assignment), vector, b2, b3)
        return BoxOutcome(CERTIFIED, vector, tuple(s3.assignment), calls[0], time.perf_counter() - t0, notes)
    return solve


# ---------------------------------------------------------------------------
# Hypervolume (3-D, minimization after transformation)
# ---------------------------------------------------------------------------


def normalize(vectors, ideal_nadir):
    """Map (F1 max, F2 min, F3 min) to [0, 1]^3 minimization using the given ideal and nadir."""
    (i1, i2, i3), (n1, n2, n3) = ideal_nadir
    s = lambda a, b: (a - b) or 1
    return [((i1 - v[0]) / s(i1, n1), (v[1] - i2) / s(n2, i2), (v[2] - i3) / s(n3, i3)) for v in vectors]


def hv2(points, r1, r2):
    """Area dominated by 2-D minimization points inside the reference box (vertical strip sweep)."""
    pts = [p for p in points if p[0] < r1 and p[1] < r2]
    xs = sorted({p[0] for p in pts}) + [r1]
    area, best = 0.0, r2
    for i in range(len(xs) - 1):
        best = min([best] + [p[1] for p in pts if p[0] == xs[i]])
        area += (xs[i + 1] - xs[i]) * (r2 - best)
    return area


def hypervolume(points, ref=(1.1, 1.1, 1.1)):
    pts = [p for p in points if all(p[k] < ref[k] for k in range(3))]
    zs = sorted({p[2] for p in pts}) + [ref[2]]
    total = 0.0
    for i in range(len(zs) - 1):
        slab = [(p[0], p[1]) for p in pts if p[2] <= zs[i]]
        total += (zs[i + 1] - zs[i]) * hv2(slab, ref[0], ref[1])
    return total
