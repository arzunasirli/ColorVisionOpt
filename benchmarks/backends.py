"""Configured HiGHS backends for the existing MILP prototype (Math 6).

These plug into solver_prototype.milp_prototype through its `backend=` hook, so
model construction, status normalization, verification and bound handling are
unchanged. Options:

* presolve on or off;
* exact integer coefficient reduction:
  - objective: c / g with g = gcd of the (integer) objective coefficients; the
    minimizer set is unchanged and fun / dual bound are scaled back by g;
  - rows whose variables are all binary and whose coefficients are integers:
    divide by the row gcd g and round the limits inward (hi -> floor(hi/g),
    lo -> ceil(lo/g)). For integer x the feasible set is unchanged.

Rows containing continuous variables and non-integer data are left untouched.
"""

from __future__ import annotations

import math
import time
import warnings
from dataclasses import replace
from functools import reduce

from solver_prototype import milp_prototype as solver


def _is_int(v):
    return float(v).is_integer()


def reduce_model(m):
    """Return (reduced model, objective scale g)."""
    coeffs = [int(c) for c in m.c if c]
    g_obj = 1
    if coeffs and all(_is_int(c) for c in m.c) and _is_int(m.c0):
        g_obj = reduce(math.gcd, (abs(c) for c in coeffs))
    rows = []
    for row, lo, hi in m.rows:
        if row and all(m.integrality[col] for col in row) and all(_is_int(v) for v in row.values()):
            g = reduce(math.gcd, (abs(int(v)) for v in row.values()))
            if g > 1:
                row = {col: int(v) // g for col, v in row.items()}
                lo = lo if math.isinf(lo) else math.ceil(lo / g - 1e-12)
                hi = hi if math.isinf(hi) else math.floor(hi / g + 1e-12)
        rows.append((row, lo, hi))
    reduced = solver.Model(kind=m.kind, meta=m.meta, n=m.n, c=[c / g_obj for c in m.c], c0=m.c0 / g_obj,
                           integrality=m.integrality, lb=m.lb, ub=m.ub, rows=rows,
                           x_index=m.x_index, y_index=m.y_index, z_col=m.z_col)
    return reduced, g_obj


def make_backend(presolve=True, reduce_coefficients=False):
    def backend(m, time_limit):
        import numpy as np
        from scipy.optimize import Bounds, LinearConstraint, milp
        from scipy.sparse import coo_matrix

        work, g = reduce_model(m) if reduce_coefficients else (m, 1)
        r_idx, c_idx, vals = [], [], []
        for k, (row, _, _) in enumerate(work.rows):
            for col, coef in row.items():
                r_idx.append(k)
                c_idx.append(col)
                vals.append(float(coef))
        a = coo_matrix((vals, (r_idx, c_idx)), shape=(len(work.rows), work.n)).tocsr()
        options = {"disp": False, "presolve": presolve, "mip_rel_gap": 0.0, **solver.HIGHS_VERBATIM_OPTIONS}
        if time_limit is not None:
            options["time_limit"] = float(time_limit)
        start = time.perf_counter()
        with warnings.catch_warnings():
            warnings.filterwarnings("ignore", category=RuntimeWarning,
                                    message=r"Unrecognized options detected: .*These will be passed to HiGHS verbatim")
            res = milp(c=np.asarray(work.c, dtype=float), integrality=np.asarray(work.integrality),
                       bounds=Bounds(np.asarray(work.lb, dtype=float), np.asarray(work.ub, dtype=float)),
                       constraints=LinearConstraint(a, np.asarray([r[1] for r in work.rows], dtype=float),
                                                    np.asarray([r[2] for r in work.rows], dtype=float)),
                       options=options)
        dual = getattr(res, "mip_dual_bound", None)
        dual = float(dual) * g if dual is not None and math.isfinite(float(dual)) else None
        return solver.RawSolve(status=solver._scipy_status(int(res.status), str(res.message)),
                               message=str(res.message),
                               x=None if res.x is None else [float(v) for v in res.x],
                               fun=None if res.fun is None else float(res.fun) * g,
                               dual_bound=dual, runtime=time.perf_counter() - start)
    backend.config = {"presolve": presolve, "reduce_coefficients": reduce_coefficients}
    return backend
