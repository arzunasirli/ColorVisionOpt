"""Math 7 Part B: conflict-aggregated threshold rows and comparable formulations.

Three formulations of the SAME threshold subproblem
    minimize F2  subject to  F1 >= level, hard conflicts, one candidate per role
(an explicitly shared objective, so LP values are comparable):

  pairwise   : solver.build_cost_model(inst, 1, 0, min_f1=level)  (existing threshold MILP)
  aggregated : the same model with every role pair's pairwise conflict rows
               x_ic + x_jd <= 1 replaced by  x_ic + sum_{d in N_ij(c)} x_jd <= 1  (both directions)
  marginal   : existing marginal-variable model (x, y, z) with z fixed >= level and objective F2
"""

from __future__ import annotations

import math
import time
import warnings
from collections import defaultdict

from solver_prototype import milp_prototype as solver


def _is_pair_row(m, row, lo, hi, inv):
    return (len(row) == 2 and hi == 1 and math.isinf(lo) and lo < 0 and all(v == 1 for v in row.values())
            and all(col in inv for col in row) and inv[next(iter(row))][0] != inv[list(row)[1]][0])


def aggregate(m):
    """Return a new Model whose pairwise conflict rows are replaced by aggregated rows."""
    inv = {col: ra for ra, col in m.x_index.items()}
    neigh = defaultdict(set)            # (i, c, j) -> {d}
    kept = []
    for row, lo, hi in m.rows:
        if _is_pair_row(m, row, lo, hi, inv):
            (i, c), (j, d) = (inv[col] for col in row)
            neigh[(i, c, j)].add(d)
            neigh[(j, d, i)].add(c)
        else:
            kept.append((row, lo, hi))
    rows = kept + [({m.x_index[(i, c)]: 1, **{m.x_index[(j, d)]: 1 for d in ds}}, -math.inf, 1)
                   for (i, c, j), ds in sorted(neigh.items())]
    return solver.Model(kind=m.kind, meta=dict(m.meta, formulation="aggregated"), n=m.n, c=list(m.c), c0=m.c0,
                        integrality=list(m.integrality), lb=list(m.lb), ub=list(m.ub), rows=rows,
                        x_index=m.x_index, y_index=m.y_index, z_col=m.z_col)


def pairwise_model(inst, level):
    return solver.build_cost_model(inst, 1, 0, min_f1=level)


def aggregated_model(inst, level):
    return aggregate(pairwise_model(inst, level))


def marginal_model(inst, level):
    m = solver.build_separation_model(inst)
    m.ub[m.z_col] = max(m.ub[m.z_col], level)
    m.lb[m.z_col] = level
    m.c = [0.0] * m.n
    for (r, a), col in m.x_index.items():
        m.c[col] = inst.fidelity[r][a]
    m.kind = "cost"
    m.meta = {"min_f1": level, "w2": 1, "w3": 0, "eps2": None, "eps3": None, "formulation": "marginal"}
    return m


BUILDERS = {"marginal": marginal_model, "pairwise": pairwise_model, "aggregated": aggregated_model}


def size(m):
    return {"variables": m.n, "binary_variables": sum(m.integrality), "constraints": len(m.rows),
            "nonzeros": sum(len(r) for r, _, _ in m.rows)}


def solve(m, relax=False, time_limit=60.0, presolve=True):
    """Solve with the same HiGHS settings as the existing backend; also return node counts."""
    import numpy as np
    from scipy.optimize import Bounds, LinearConstraint, milp
    from scipy.sparse import coo_matrix

    r_idx, c_idx, vals = [], [], []
    for k, (row, _, _) in enumerate(m.rows):
        for col, coef in row.items():
            r_idx.append(k)
            c_idx.append(col)
            vals.append(float(coef))
    a = coo_matrix((vals, (r_idx, c_idx)), shape=(len(m.rows), m.n)).tocsr()
    options = {"disp": False, "presolve": presolve, "mip_rel_gap": 0.0, "time_limit": float(time_limit),
               **solver.HIGHS_VERBATIM_OPTIONS}
    integrality = np.zeros(m.n) if relax else np.asarray(m.integrality)
    t0 = time.perf_counter()
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", category=RuntimeWarning,
                                message=r"Unrecognized options detected: .*These will be passed to HiGHS verbatim")
        res = milp(c=np.asarray(m.c, dtype=float), integrality=integrality,
                   bounds=Bounds(np.asarray(m.lb, dtype=float), np.asarray(m.ub, dtype=float)),
                   constraints=LinearConstraint(a, np.asarray([r[1] for r in m.rows], dtype=float),
                                                np.asarray([r[2] for r in m.rows], dtype=float)),
                   options=options)
    runtime = time.perf_counter() - t0
    dual = getattr(res, "mip_dual_bound", None)
    return {"raw_status": solver._scipy_status(int(res.status), str(res.message)), "message": str(res.message),
            "fun": None if res.fun is None else float(res.fun) + m.c0,
            "dual_bound": None if dual is None or not math.isfinite(float(dual)) else float(dual) + m.c0,
            "nodes": getattr(res, "mip_node_count", None),
            "x": None if res.x is None else [float(v) for v in res.x], "runtime_s": runtime}
