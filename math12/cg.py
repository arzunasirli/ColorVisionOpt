"""Certified outer-loop conflict constraint generation (Math 12). See math12/PROOFS.md."""

from __future__ import annotations

import math
import time
from dataclasses import dataclass, field

from math7 import aggregation as ag
from math8 import run_benchmark as rb
from solver_prototype import milp_prototype as solver


@dataclass
class CGResult:
    status: str                         # OPTIMAL, FEASIBLE, INFEASIBLE, UNKNOWN, NUMERICAL_FAILURE
    value: int = None                   # certified (or incumbent) F2
    idx: tuple = None
    bound: float = None                 # valid lower bound on opt(P) when known
    iterations: int = 0
    milp_calls: int = 0
    initial_rows: int = 0
    final_rows: int = 0
    peak_nonzeros: int = 0
    rows_added: int = 0
    max_violated_in_iteration: int = 0
    check_s: float = 0.0
    build_s: float = 0.0
    solve_s: float = 0.0
    notes: list = field(default_factory=list)


def split_pairwise(m):
    """Base model rows (no conflict rows) and the complete conflict set C as (i, c, j, d) with i < j."""
    inv = {col: ra for ra, col in m.x_index.items()}
    base, conflicts = [], set()
    for row, lo, hi in m.rows:
        if ag._is_pair_row(m, row, lo, hi, inv):
            (i, c), (j, d) = sorted(inv[col] for col in row)
            conflicts.add((i, c, j, d))
        else:
            base.append((row, lo, hi))
    return base, conflicts


def violated(idx, conflicts, n):
    """Direct check of an assignment against the complete conflict set (independent of model rows)."""
    return [(i, idx[i], j, idx[j]) for i in range(n) for j in range(i + 1, n) if (i, idx[i], j, idx[j]) in conflicts]


def model_with(m, rows):
    return solver.Model(kind=m.kind, meta=dict(m.meta), n=m.n, c=list(m.c), c0=m.c0, integrality=list(m.integrality),
                        lb=list(m.lb), ub=list(m.ub), rows=rows, x_index=m.x_index, y_index=m.y_index, z_col=m.z_col)


def dynamic(inst, level, eps3, variant, deadline, call_limit, accept=None):
    """Outer-loop constraint generation for min F2 s.t. F1 >= level, F3 <= eps3, all conflicts.

    `accept(idx)` is an optional independent verifier (e.g. full precision) for certification.
    """
    res = CGResult(status=solver.UNKNOWN)
    t0 = time.perf_counter()
    full = rb.pairwise_model(inst, level, eps3)
    base, conflicts = split_pairwise(full)
    n = len(inst.roles)
    neigh = {}
    for i, c, j, d in conflicts:
        neigh.setdefault((i, c, j), set()).add(d)
        neigh.setdefault((j, d, i), set()).add(c)
    added, keys = [], set()
    res.build_s += time.perf_counter() - t0
    res.initial_rows = len(base)
    best = None
    while True:
        remaining = deadline - time.perf_counter()
        if remaining <= 0.05:
            res.notes.append("deadline reached before convergence")
            break
        tb = time.perf_counter()
        m = model_with(full, base + added)
        res.build_s += time.perf_counter() - tb
        res.peak_nonzeros = max(res.peak_nonzeros, sum(len(r) for r, _, _ in m.rows))
        res.final_rows = len(m.rows)
        sol = ag.solve(m, time_limit=min(call_limit, remaining))
        res.solve_s += sol["runtime_s"]
        res.milp_calls += 1
        res.iterations += 1
        if sol["dual_bound"] is not None:
            res.bound = max(res.bound or -math.inf, sol["dual_bound"])
        if sol["raw_status"] == solver.RAW_INFEASIBLE:
            res.status = solver.INFEASIBLE                       # Theorem 2
            return res
        if sol["x"] is None:
            res.notes.append(f"no incumbent (raw status {sol['raw_status']})")
            break
        idx, problem = solver._decode(m, inst, sol["x"])
        if problem:
            res.status = solver.NUMERICAL_FAILURE
            res.notes.append(problem)
            return res
        tc = time.perf_counter()
        bad = violated(idx, conflicts, n)
        res.check_s += time.perf_counter() - tc
        if bad:
            res.max_violated_in_iteration = max(res.max_violated_in_iteration, len(bad))
            for i, c, j, d in bad:
                if variant == "A":
                    new = [((i, c, j, d), {m.x_index[(i, c)]: 1, m.x_index[(j, d)]: 1})]
                else:
                    new = [((i, c, j), {m.x_index[(i, c)]: 1, **{m.x_index[(j, e)]: 1 for e in neigh[(i, c, j)]}}),
                           ((j, d, i), {m.x_index[(j, d)]: 1, **{m.x_index[(i, e)]: 1 for e in neigh[(j, d, i)]}})]
                for key, row in new:
                    if key not in keys:
                        keys.add(key)
                        added.append((row, -math.inf, 1))
                        res.rows_added += 1
            continue
        # x_k satisfies the complete conflict set: feasible for P.
        f2 = sum(inst.fidelity[r][a] for r, a in enumerate(idx))
        ok = accept is None or accept(idx)
        if not ok:
            res.status = solver.NUMERICAL_FAILURE
            res.notes.append("independent verification rejected a P-feasible incumbent")
            return res
        best = (f2, idx)
        closes = sol["raw_status"] == solver.RAW_OPTIMAL and sol["dual_bound"] is not None and math.ceil(sol["dual_bound"] - 1e-6) >= f2
        res.status = solver.OPTIMAL if closes else "FEASIBLE"
        res.value, res.idx = f2, idx
        return res
    if best is not None:
        res.status, res.value, res.idx = "FEASIBLE", best[0], best[1]
    return res
