"""Random, greedy and local search on the Math 5 epsilon-constraint subproblems (Math 6).

Every method solves the SAME lexicographic subproblem as the exact two-stage method:

    maximize F1 (separation rank), then minimize G = w2*F2 + w3*F3,
    subject to: one candidate per role (domains unchanged), all pairwise hard
    conflicts (WCAG contrast and critical separation), F2 <= eps2, F3 <= eps3.

Common rules
------------
* Evaluation budget: E full-assignment evaluations per run (counted by `Evaluator.calls`).
  Greedy stops on its own and reports how many evaluations it used.
* A solution counts only if it satisfies every constraint exactly (integer arithmetic);
  infeasible assignments are never returned. Search guidance uses the penalty key
      (V, -F1, G),  V = conflicts violated + max(0, F2-eps2)/S2 + max(0, F3-eps3)/S3,
  compared lexicographically, with S2, S3 the payoff-table ranges of F2 and F3.
* Stochastic methods use random.Random(seed) only; results are reproducible.

Methods
-------
random_search : E independent uniform samples (one uniform candidate per role); keep the best feasible.
greedy        : deterministic construction in fixed role order; each role takes the candidate with
                the best partial key (V_partial, -F1_partial, G_partial), where V_partial counts conflicts
                with already-assigned roles plus budget excess of the partial cost plus the minimum
                remaining cost; F1_partial is the minimum over fully assigned edges (+inf if none).
                Ties: lower candidate index. No backtracking; may end infeasible.
local_search  : first-improvement 1-swap hill climbing (change one role's candidate), neighbours in
                random order, on the penalty key; random restart at a local optimum; stop at E
                evaluations; return the best feasible assignment seen.
"""

from __future__ import annotations

import math
import random
import time
from dataclasses import dataclass
from typing import Optional


class Evaluator:
    """Fast exact evaluation of an oracle Instance with pairwise conflicts only."""

    def __init__(self, inst, eps2, eps3, w2, w3, scale2, scale3):
        self.inst = inst
        self.n = len(inst.roles)
        self.sizes = [len(c) for c in inst.candidates]
        self.eps2, self.eps3, self.w2, self.w3 = eps2, eps3, w2, w3
        self.scale2, self.scale3 = max(scale2, 1), max(scale3, 1)
        self.edges = [(e.i, e.j, e.table) for e in inst.edges]
        self.forbid = {}
        for conflict in inst.conflicts:
            if len(conflict) != 2:
                raise ValueError("this evaluator supports pairwise conflicts only")
            (r1, a1), (r2, a2) = conflict
            self.forbid.setdefault((r1, a1), set()).add((r2, a2))
            self.forbid.setdefault((r2, a2), set()).add((r1, a1))
        self.min_fid = [min(row) for row in inst.fidelity]
        self.min_pow = [min(row) for row in inst.power]
        self.calls = 0

    def objectives(self, x):
        f1 = min(t[x[i]][x[j]] for i, j, t in self.edges)
        f2 = sum(self.inst.fidelity[r][a] for r, a in enumerate(x))
        f3 = self.inst.power_constant + sum(self.inst.power[r][a] for r, a in enumerate(x))
        return f1, f2, f3

    def conflicts(self, x):
        count = 0
        for r, a in enumerate(x):
            for r2, a2 in self.forbid.get((r, a), ()):
                if r2 > r and x[r2] == a2:
                    count += 1
        return count

    def key(self, x):
        """(V, -F1, G, feasible, objectives) for a complete assignment; counts one evaluation."""
        self.calls += 1
        f1, f2, f3 = self.objectives(x)
        c = self.conflicts(x)
        ex2, ex3 = max(0, f2 - self.eps2), max(0, f3 - self.eps3)
        v = c + ex2 / self.scale2 + ex3 / self.scale3
        g = self.w2 * f2 + self.w3 * f3
        return (v, -f1, g), (c == 0 and ex2 == 0 and ex3 == 0), (f1, f2, f3)


@dataclass
class RunResult:
    feasible: bool
    assignment: Optional[tuple]
    objectives: Optional[tuple]
    G: Optional[int]
    evaluations: int
    runtime_s: float


def _better(a, b):
    return b is None or a < b


def random_search(ev: Evaluator, budget: int, seed: int) -> RunResult:
    rng = random.Random(seed)
    t0 = time.perf_counter()
    best = None
    while ev.calls < budget:
        x = tuple(rng.randrange(s) for s in ev.sizes)
        k, feasible, obj = ev.key(x)
        if feasible and _better((k[1], k[2]), best and best[0]):
            best = ((k[1], k[2]), x, obj)
    return _result(ev, best, t0)


def local_search(ev: Evaluator, budget: int, seed: int) -> RunResult:
    rng = random.Random(seed)
    t0 = time.perf_counter()
    best = None
    while ev.calls < budget:
        x = [rng.randrange(s) for s in ev.sizes]
        k, feasible, obj = ev.key(tuple(x))
        if feasible and _better((k[1], k[2]), best and best[0]):
            best = ((k[1], k[2]), tuple(x), obj)
        improved = True
        while improved and ev.calls < budget:
            improved = False
            moves = [(r, a) for r in range(ev.n) for a in range(ev.sizes[r]) if a != x[r]]
            rng.shuffle(moves)
            for r, a in moves:
                if ev.calls >= budget:
                    break
                y = list(x)
                y[r] = a
                ky, feasible, obj = ev.key(tuple(y))
                if feasible and _better((ky[1], ky[2]), best and best[0]):
                    best = ((ky[1], ky[2]), tuple(y), obj)
                if ky < k:
                    x, k, improved = y, ky, True
                    break
    return _result(ev, best, t0)


def greedy(ev: Evaluator) -> RunResult:
    t0 = time.perf_counter()
    inst = ev.inst
    x = [None] * ev.n
    for r in range(ev.n):
        best = None
        for a in range(ev.sizes[r]):
            x[r] = a
            ev.calls += 1
            assigned = [i for i in range(ev.n) if x[i] is not None]
            conflicts = sum(1 for i in assigned for (r2, a2) in ev.forbid.get((i, x[i]), ())
                            if r2 in assigned and r2 > i and x[r2] == a2)
            rest = [i for i in range(ev.n) if x[i] is None]
            f2 = sum(inst.fidelity[i][x[i]] for i in assigned) + sum(ev.min_fid[i] for i in rest)
            f3 = inst.power_constant + sum(inst.power[i][x[i]] for i in assigned) + sum(ev.min_pow[i] for i in rest)
            v = conflicts + max(0, f2 - ev.eps2) / ev.scale2 + max(0, f3 - ev.eps3) / ev.scale3
            done = [t[x[i]][x[j]] for i, j, t in ev.edges if x[i] is not None and x[j] is not None]
            f1 = min(done) if done else math.inf
            key = (v, -f1, ev.w2 * f2 + ev.w3 * f3, a)
            if best is None or key < best[0]:
                best = (key, a)
        x[r] = best[1]
    k, feasible, obj = ev.key(tuple(x))
    best = ((k[1], k[2]), tuple(x), obj) if feasible else None
    return _result(ev, best, t0)


def _result(ev, best, t0):
    runtime = time.perf_counter() - t0
    if best is None:
        return RunResult(False, None, None, None, ev.calls, runtime)
    (_, g), x, obj = best
    return RunResult(True, x, obj, g, ev.calls, runtime)
