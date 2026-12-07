"""Generic MILP prototype for discrete color assignment (Math 3).

Implements the two exact formulations of references/MATHEMATICAL_FORMULATION.md
on the integer-table input contract of verification/enumeration_oracle.py:

* marginal-variable MILP for stage 1 (maximize F1);
* threshold feasibility with binary search over separation levels;
* stage 2 of the epsilon-constraint method (minimize G = w2*F2 + w3*F3
  subject to F1 >= z*, using threshold conflicts);
* lexicographic payoff table with the oracle's orders and weights.

Models are built as plain Python data. SciPy (scipy.optimize.milp with HiGHS)
is imported only inside scipy_backend, so everything else runs without it.
Every returned assignment is decoded, checked and re-evaluated here; solver
objective values are never reported as results.

No color science, WCAG, rendering or OLED formula is implemented: all tables
are inputs.
"""

from __future__ import annotations

import argparse
import bisect
import importlib.util
import json
import math
import os
import sys
import time
import re
import warnings
from dataclasses import dataclass, field, replace
from typing import Callable, Optional, Sequence

# --------------------------------------------------------------------------
# Input contract: reuse the oracle's parser (read-only import)
# --------------------------------------------------------------------------

_ORACLE_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "verification",
    "enumeration_oracle.py",
)


def _load_oracle():
    name = "enumeration_oracle"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, _ORACLE_PATH)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module  # dataclasses need the module to be registered
    spec.loader.exec_module(module)
    return module


oracle = _load_oracle()
load_instance = oracle.load_instance
parse_instance = oracle.parse_instance
InstanceError = oracle.InstanceError

# --------------------------------------------------------------------------
# Constants
# --------------------------------------------------------------------------

INT_TOL = 1e-6      # accepted distance of a binary value from 0 or 1
BOUND_GUARD = 1e-6  # guard when rounding solver bounds to integers

OPTIMAL = "OPTIMAL"
FEASIBLE = "FEASIBLE"
INFEASIBLE = "INFEASIBLE"
UNKNOWN = "UNKNOWN"
ERROR = "ERROR"
NUMERICAL_FAILURE = "NUMERICAL_FAILURE"

# Same orders as the oracle (checked by a test).
PAYOFF_ORDERS = ((1, 2, 3), (2, 1, 3), (3, 1, 2))

# scipy.optimize.milp status codes
RAW_OPTIMAL, RAW_LIMIT, RAW_INFEASIBLE, RAW_UNBOUNDED, RAW_OTHER = 0, 1, 2, 3, 4


# --------------------------------------------------------------------------
# Independent evaluation
# --------------------------------------------------------------------------


def objectives(inst, idx: tuple) -> tuple:
    """(F1, F2, F3) of an index assignment, computed from the tables."""
    f1 = min(e.table[idx[e.i]][idx[e.j]] for e in inst.edges)
    f2 = sum(inst.fidelity[r][a] for r, a in enumerate(idx))
    f3 = inst.power_constant + sum(inst.power[r][a] for r, a in enumerate(idx))
    f3 += sum(t.table[idx[t.i]][idx[t.j]] for t in inst.pair_power)
    return (f1, f2, f3)


def violations(inst, idx: tuple, meta: dict) -> list:
    """Hard-constraint, budget and model-specific violations of idx."""
    found = []
    for k, conflict in enumerate(inst.conflicts):
        if all(idx[r] == a for r, a in conflict):
            found.append(f"conflict {k}")
    f1, f2, f3 = objectives(inst, idx)
    if meta.get("eps2") is not None and f2 > meta["eps2"]:
        found.append(f"F2={f2} > eps2={meta['eps2']}")
    if meta.get("eps3") is not None and f3 > meta["eps3"]:
        found.append(f"F3={f3} > eps3={meta['eps3']}")
    for key in ("level", "min_f1"):
        if meta.get(key) is not None and f1 < meta[key]:
            found.append(f"F1={f1} < {key}={meta[key]}")
    return found


def _names(inst, idx: Optional[tuple]) -> Optional[tuple]:
    if idx is None:
        return None
    return tuple(inst.candidates[r][a] for r, a in enumerate(idx))


# --------------------------------------------------------------------------
# Model construction (pure Python)
# --------------------------------------------------------------------------


@dataclass
class Model:
    """min c.v + c0 subject to lo <= row.v <= hi, lb <= v <= ub, integrality."""

    kind: str                   # "separation", "threshold" or "cost"
    meta: dict
    n: int = 0
    c: list = field(default_factory=list)
    c0: int = 0
    integrality: list = field(default_factory=list)
    lb: list = field(default_factory=list)
    ub: list = field(default_factory=list)
    rows: list = field(default_factory=list)       # (dict col -> coef, lo, hi)
    x_index: dict = field(default_factory=dict)    # (role, cand) -> col
    y_index: dict = field(default_factory=dict)    # (i, j, a, b) -> col, i < j
    z_col: Optional[int] = None

    def add_var(self, lb, ub, integer: bool) -> int:
        self.lb.append(lb)
        self.ub.append(ub)
        self.integrality.append(1 if integer else 0)
        self.c.append(0)
        self.n += 1
        return self.n - 1


def _coef(table, i: int, a: int, b: int) -> int:
    """Entry of a PairTable for candidate a of role i and b of the other role."""
    return table.table[a][b] if table.i == i else table.table[b][a]


def _canonical(table) -> tuple:
    return (min(table.i, table.j), max(table.i, table.j))


def _base_model(inst, kind: str, meta: dict, pairs: Sequence[tuple]) -> Model:
    m = Model(kind=kind, meta=dict(meta))
    for r, domain in enumerate(inst.candidates):
        for a in range(len(domain)):
            m.x_index[(r, a)] = m.add_var(0, 1, True)
    for i, j in sorted(set(pairs)):
        for a in range(len(inst.candidates[i])):
            for b in range(len(inst.candidates[j])):
                m.y_index[(i, j, a, b)] = m.add_var(0, 1, False)
    # Exactly one candidate per role.
    for r, domain in enumerate(inst.candidates):
        m.rows.append(({m.x_index[(r, a)]: 1 for a in range(len(domain))}, 1, 1))
    # Marginals: for binary x they force y_ij^ab = x_ia * x_jb.
    for i, j in sorted(set(pairs)):
        ni, nj = len(inst.candidates[i]), len(inst.candidates[j])
        for a in range(ni):
            row = {m.y_index[(i, j, a, b)]: 1 for b in range(nj)}
            row[m.x_index[(i, a)]] = -1
            m.rows.append((row, 0, 0))
        for b in range(nj):
            row = {m.y_index[(i, j, a, b)]: 1 for a in range(ni)}
            row[m.x_index[(j, b)]] = -1
            m.rows.append((row, 0, 0))
    # Incompatibilities (contrast and critical separation are given this way).
    for conflict in inst.conflicts:
        m.rows.append(({m.x_index[ra]: 1 for ra in conflict}, -math.inf, len(conflict) - 1))
    # Budgets.
    if meta.get("eps2") is not None:
        row = {m.x_index[(r, a)]: inst.fidelity[r][a] for (r, a) in m.x_index}
        m.rows.append((row, -math.inf, meta["eps2"]))
    if meta.get("eps3") is not None:
        m.rows.append((_power_row(inst, m), -math.inf, meta["eps3"] - inst.power_constant))
    # Threshold conflicts: F1 >= level.
    level = meta.get("level", meta.get("min_f1"))
    if level is not None:
        for e in inst.edges:
            for a in range(len(inst.candidates[e.i])):
                for b in range(len(inst.candidates[e.j])):
                    if e.table[a][b] < level:
                        m.rows.append(({m.x_index[(e.i, a)]: 1, m.x_index[(e.j, b)]: 1}, -math.inf, 1))
    return m


def _power_row(inst, m: Model) -> dict:
    """Coefficients of F3 - power_constant."""
    row = {m.x_index[(r, a)]: inst.power[r][a] for (r, a) in m.x_index}
    for t in inst.pair_power:
        i, j = _canonical(t)
        for a in range(len(inst.candidates[i])):
            for b in range(len(inst.candidates[j])):
                col = m.y_index[(i, j, a, b)]
                row[col] = row.get(col, 0) + _coef(t, i, a, b)
    return row


def _power_pairs(inst) -> list:
    return [_canonical(t) for t in inst.pair_power]


def build_separation_model(inst, eps2=None, eps3=None) -> Model:
    """Stage-1 marginal-variable MILP: maximize z (as minimize -z)."""
    pairs = [(min(e.i, e.j), max(e.i, e.j)) for e in inst.edges]
    if eps3 is not None:
        pairs += _power_pairs(inst)
    m = _base_model(inst, "separation", {"eps2": eps2, "eps3": eps3}, pairs)
    values = separation_levels(inst)
    m.z_col = m.add_var(values[0], values[-1], False)
    m.c[m.z_col] = -1
    for e in inst.edges:
        i, j = min(e.i, e.j), max(e.i, e.j)
        row = {m.z_col: 1}
        for a in range(len(inst.candidates[i])):
            for b in range(len(inst.candidates[j])):
                d = _coef(e, i, a, b)
                if d:
                    row[m.y_index[(i, j, a, b)]] = -d
        m.rows.append((row, -math.inf, 0))
    return m


def build_threshold_model(inst, level: int, eps2=None, eps3=None) -> Model:
    """Feasibility model: some assignment with F1 >= level within the budgets."""
    pairs = _power_pairs(inst) if eps3 is not None else []
    return _base_model(inst, "threshold", {"level": level, "eps2": eps2, "eps3": eps3}, pairs)


def build_cost_model(inst, w2: int, w3: int, eps2=None, eps3=None, min_f1=None) -> Model:
    """Minimize w2*F2 + w3*F3 subject to budgets and F1 >= min_f1."""
    pairs = _power_pairs(inst) if (eps3 is not None or w3 > 0) else []
    meta = {"eps2": eps2, "eps3": eps3, "min_f1": min_f1, "w2": w2, "w3": w3}
    m = _base_model(inst, "cost", meta, pairs)
    for (r, a), col in m.x_index.items():
        m.c[col] += w2 * inst.fidelity[r][a]
    if w3:
        for col, coef in _power_row(inst, m).items():
            m.c[col] += w3 * coef
    m.c0 = w3 * inst.power_constant
    return m


def integer_point(m: Model, inst, idx: tuple) -> list:
    """Model vector for an assignment: x from idx, y = x*x, z = F1."""
    vec = [0.0] * m.n
    for r, a in enumerate(idx):
        vec[m.x_index[(r, a)]] = 1.0
    for (i, j, a, b), col in m.y_index.items():
        if idx[i] == a and idx[j] == b:
            vec[col] = 1.0
    if m.z_col is not None:
        vec[m.z_col] = float(objectives(inst, idx)[0])
    return vec


def point_satisfies(m: Model, vec: Sequence[float], tol: float = 1e-9) -> bool:
    for k in range(m.n):
        if not m.lb[k] - tol <= vec[k] <= m.ub[k] + tol:
            return False
        if m.integrality[k] and abs(vec[k] - round(vec[k])) > tol:
            return False
    for row, lo, hi in m.rows:
        s = sum(coef * vec[col] for col, coef in row.items())
        if not lo - tol <= s <= hi + tol:
            return False
    return True


def model_value(m: Model, vec: Sequence[float]) -> float:
    return sum(c * v for c, v in zip(m.c, vec)) + m.c0


def separation_levels(inst) -> list:
    return sorted({v for e in inst.edges for row in e.table for v in row})


def static_separation_bound(inst) -> int:
    return min(max(v for row in e.table for v in row) for e in inst.edges)


def static_cost_bound(inst, w2: int, w3: int) -> int:
    bound = w3 * inst.power_constant
    for r in range(len(inst.roles)):
        bound += min(w2 * f + w3 * p for f, p in zip(inst.fidelity[r], inst.power[r]))
    bound += w3 * sum(min(v for row in t.table for v in row) for t in inst.pair_power)
    return bound


# --------------------------------------------------------------------------
# Solver backend
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class RawSolve:
    status: int                       # scipy.optimize.milp status code
    message: str = ""
    x: Optional[list] = None
    fun: Optional[float] = None
    dual_bound: Optional[float] = None
    runtime: float = 0.0


Backend = Callable[[Model, Optional[float]], RawSolve]


def scipy_available() -> bool:
    try:
        from scipy.optimize import milp  # noqa: F401
    except Exception:
        return False
    return True


# HiGHS options passed verbatim (scipy.optimize.milp forwards unrecognized
# options to HiGHS with a RuntimeWarning). Names were checked against the
# HiGHS 1.8.0 bundled with SciPy 1.15.3; values pin the spec's targets.
HIGHS_VERBATIM_OPTIONS = {
    "mip_abs_gap": 0.0,                     # HiGHS default 1e-6; spec target 0
    "mip_feasibility_tolerance": 1e-6,      # integrality tolerance, at most 1e-6
    "primal_feasibility_tolerance": 1e-7,   # at most 1e-6
}
HIGHS_INFEASIBLE = 8  # HighsModelStatus.kInfeasible
_HIGHS_STATUS = re.compile(r"HiGHS Status (\d+)")


def _scipy_status(status: int, message: str) -> int:
    """Correct SciPy's status: it maps HiGHS kModelError to 2 like kInfeasible.

    Status 2 counts as an infeasibility proof only if the message shows the
    HiGHS kInfeasible code; otherwise it is treated as 'other' (an error).
    """
    if status != RAW_INFEASIBLE:
        return status
    match = _HIGHS_STATUS.search(message or "")
    if match and int(match.group(1)) == HIGHS_INFEASIBLE:
        return RAW_INFEASIBLE
    return RAW_OTHER


def scipy_backend(m: Model, time_limit: Optional[float]) -> RawSolve:
    """Solve with scipy.optimize.milp (HiGHS); absolute and relative gap targets 0."""
    import numpy as np
    from scipy.optimize import Bounds, LinearConstraint, milp
    from scipy.sparse import coo_matrix

    rows, cols, vals = [], [], []
    for k, (row, _, _) in enumerate(m.rows):
        for col, coef in row.items():
            rows.append(k)
            cols.append(col)
            vals.append(float(coef))
    a_matrix = coo_matrix((vals, (rows, cols)), shape=(len(m.rows), m.n)).tocsr()
    options = {"disp": False, "presolve": True, "mip_rel_gap": 0.0, **HIGHS_VERBATIM_OPTIONS}
    if time_limit is not None:
        options["time_limit"] = float(time_limit)
    start = time.perf_counter()
    with warnings.catch_warnings():
        # Hide only SciPy's notice that options go to HiGHS verbatim; HiGHS's
        # own warning about an unknown option name stays visible.
        warnings.filterwarnings(
            "ignore", category=RuntimeWarning,
            message=r"Unrecognized options detected: .*These will be passed to HiGHS verbatim")
        res = milp(
            c=np.asarray(m.c, dtype=float),
            integrality=np.asarray(m.integrality),
            bounds=Bounds(np.asarray(m.lb, dtype=float), np.asarray(m.ub, dtype=float)),
            constraints=LinearConstraint(
                a_matrix,
                np.asarray([r[1] for r in m.rows], dtype=float),
                np.asarray([r[2] for r in m.rows], dtype=float),
            ),
            options=options,
        )
    runtime = time.perf_counter() - start
    dual = getattr(res, "mip_dual_bound", None)
    dual = float(dual) if dual is not None and math.isfinite(float(dual)) else None
    return RawSolve(
        status=_scipy_status(int(res.status), str(res.message)),
        message=str(res.message),
        x=None if res.x is None else [float(v) for v in res.x],
        fun=None if res.fun is None else float(res.fun),
        dual_bound=dual,
        runtime=runtime,
    )


# --------------------------------------------------------------------------
# Single solve: normalize status and verify the incumbent
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class SolveRecord:
    kind: str
    meta: dict
    status: str               # per-solve normalized status
    raw_status: Optional[int]
    raw_message: str
    assignment: Optional[tuple]   # verified index assignment, else None
    objectives: Optional[tuple]
    dual_bound: Optional[float]   # raw bound on c.v (without c0)
    runtime: float
    notes: tuple = ()


def _decode(m: Model, inst, x: Sequence[float]):
    if len(x) != m.n:
        return None, "solution vector has the wrong length"
    # NaN fails every tolerance comparison silently, so reject it explicitly.
    bad = [k for k, v in enumerate(x) if not math.isfinite(v)]
    if bad:
        return None, f"solution vector has non-finite values at columns {bad[:5]}"
    idx = []
    for r, domain in enumerate(inst.candidates):
        chosen = []
        for a in range(len(domain)):
            v = x[m.x_index[(r, a)]]
            if abs(v - 1) <= INT_TOL:
                chosen.append(a)
            elif abs(v) > INT_TOL:
                return None, f"fractional x for role {inst.roles[r]!r}: {v!r}"
        if len(chosen) != 1:
            return None, f"role {inst.roles[r]!r} has {len(chosen)} selected candidates"
        idx.append(chosen[0])
    return tuple(idx), None


def _run(m: Model, inst, backend: Backend, time_limit: Optional[float]) -> SolveRecord:
    sanitized: list = []

    def record(status, raw=None, idx=None, notes=(), runtime=0.0):
        notes = list(sanitized) + list(notes)
        return SolveRecord(
            kind=m.kind, meta=dict(m.meta), status=status,
            raw_status=None if raw is None else raw.status,
            raw_message="" if raw is None else raw.message,
            assignment=idx,
            objectives=None if idx is None else objectives(inst, idx),
            dual_bound=None if raw is None else raw.dual_bound,
            runtime=runtime if raw is None else raw.runtime,
            notes=tuple(notes),
        )

    if time_limit is not None and time_limit <= 0:
        return record(UNKNOWN, notes=["time limit exhausted before the solve"])
    start = time.perf_counter()
    try:
        raw = backend(m, time_limit)
    except Exception as exc:  # solver crash or missing dependency
        return record(ERROR, notes=[f"{type(exc).__name__}: {exc}"],
                      runtime=time.perf_counter() - start)
    # Non-finite bounds or objective values carry no information.
    for name in ("fun", "dual_bound"):
        value = getattr(raw, name)
        if value is not None and not math.isfinite(value):
            sanitized.append(f"non-finite solver {name} {value!r} ignored")
            raw = replace(raw, **{name: None})
    if raw.status == RAW_INFEASIBLE:
        return record(INFEASIBLE, raw)
    if raw.status not in (RAW_OPTIMAL, RAW_LIMIT):
        return record(ERROR, raw, notes=[f"unexpected solver status {raw.status}"])
    if raw.x is None:
        if raw.status == RAW_OPTIMAL:
            return record(ERROR, raw, notes=["optimal status without a solution vector"])
        return record(UNKNOWN, raw)
    idx, problem = _decode(m, inst, raw.x)
    if problem is None:
        bad = violations(inst, idx, m.meta)
        if bad:
            problem = "rounded solution violates: " + "; ".join(bad)
    if problem is not None:
        return record(NUMERICAL_FAILURE, raw, notes=[problem])
    notes = []
    if raw.fun is not None:
        claimed = raw.fun + m.c0
        evaluated = _model_objective_value(m, inst, idx)
        if raw.status == RAW_OPTIMAL and abs(claimed - evaluated) > INT_TOL * max(1.0, abs(evaluated)):
            notes.append(f"solver objective {claimed!r} differs from evaluated {evaluated!r}")
    status = OPTIMAL if raw.status == RAW_OPTIMAL else FEASIBLE
    return record(status, raw, idx, notes)


def _model_objective_value(m: Model, inst, idx: tuple) -> int:
    f1, f2, f3 = objectives(inst, idx)
    if m.kind == "separation":
        return -f1
    if m.kind == "cost":
        return m.meta["w2"] * f2 + m.meta["w3"] * f3
    return 0


# --------------------------------------------------------------------------
# Scalar problems: bounds and gaps
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class ScalarResult:
    status: str
    sense: str                    # "max" (F1) or "min" (G)
    incumbent: Optional[int]      # evaluated objective of the assignment
    bound: Optional[int]          # U for max, L for min
    gap_abs: Optional[int]
    gap_rel: Optional[float]
    assignment: Optional[tuple]   # candidate names in role order
    objectives: Optional[tuple]
    solves: tuple
    runtime: float
    notes: tuple = ()


def _gap(sense: str, incumbent, bound):
    if incumbent is None or bound is None:
        return None, None
    gap = bound - incumbent if sense == "max" else incumbent - bound
    reference = bound if sense == "max" else incumbent
    return gap, gap / max(abs(reference), 1)


def _scalar(status, sense, incumbent, bound, rec, inst, records, start, notes):
    gap_abs, gap_rel = _gap(sense, incumbent, bound)
    return ScalarResult(
        status=status, sense=sense, incumbent=incumbent, bound=bound,
        gap_abs=gap_abs, gap_rel=gap_rel,
        assignment=_names(inst, None if rec is None else rec.assignment),
        objectives=None if rec is None else rec.objectives,
        solves=tuple(records), runtime=time.perf_counter() - start, notes=tuple(notes),
    )


def _level_at_or_below(levels: list, value: float):
    k = bisect.bisect_right(levels, value) - 1
    return levels[k] if k >= 0 else None


def _check_budgets(eps2, eps3) -> None:
    for name, v in (("eps2", eps2), ("eps3", eps3)):
        if v is not None and type(v) is not int:
            raise ValueError(f"{name}: expected an integer or None")


def maximize_separation_marginal(inst, eps2=None, eps3=None, time_limit=None,
                                 backend: Optional[Backend] = None) -> ScalarResult:
    """Stage 1 with the marginal-variable MILP."""
    _check_budgets(eps2, eps3)
    backend = backend or scipy_backend
    start = time.perf_counter()
    levels = separation_levels(inst)
    upper = static_separation_bound(inst)
    m = build_separation_model(inst, eps2, eps3)
    rec = _run(m, inst, backend, time_limit)
    notes = list(rec.notes)
    solver_upper = None
    if rec.dual_bound is not None:
        solver_upper = _level_at_or_below(levels, math.floor(-rec.dual_bound + BOUND_GUARD))
    if rec.assignment is None:
        bound = None
        if rec.status == UNKNOWN:
            bound = upper if solver_upper is None else min(upper, solver_upper)
        return _scalar(rec.status, "max", None, bound, None, inst, [rec], start, notes)
    lower = rec.objectives[0]
    if solver_upper is not None:
        if solver_upper < lower:
            notes.append("solver bound is below the verified incumbent and was ignored")
        else:
            upper = min(upper, solver_upper)
    status = OPTIMAL if lower == upper else FEASIBLE
    if rec.status == OPTIMAL and status != OPTIMAL:
        notes.append("solver reported optimal, but the rounded bound does not close the gap")
    return _scalar(status, "max", lower, upper, rec, inst, [rec], start, notes)


def maximize_separation_threshold(inst, eps2=None, eps3=None, time_limit=None,
                                  backend: Optional[Backend] = None) -> ScalarResult:
    """Stage 1 by binary search over threshold-feasibility problems."""
    _check_budgets(eps2, eps3)
    backend = backend or scipy_backend
    start = time.perf_counter()
    upper = static_separation_bound(inst)
    levels = [v for v in separation_levels(inst) if v <= upper]
    records = []

    def solve(k: int) -> SolveRecord:
        remaining = None if time_limit is None else time_limit - (time.perf_counter() - start)
        rec = _run(build_threshold_model(inst, levels[k], eps2, eps3), inst, backend, remaining)
        records.append(rec)
        return rec

    rec = solve(0)  # the lowest level imposes no separation condition
    if rec.assignment is None:
        bound = None if rec.status == INFEASIBLE else upper
        return _scalar(rec.status, "max", None, bound, None, inst, records, start, rec.notes)
    best = rec
    lo = bisect.bisect_left(levels, rec.objectives[0])
    hi = len(levels) - 1
    notes = []
    while lo < hi:
        mid = (lo + hi + 1) // 2
        rec = solve(mid)
        if rec.assignment is not None:
            if rec.objectives[0] > best.objectives[0]:
                best = rec
            lo = max(lo, bisect.bisect_left(levels, rec.objectives[0]))
            if lo > hi:
                # A verified solution refutes an earlier infeasibility result.
                notes.append(f"verified F1={best.objectives[0]} contradicts an earlier INFEASIBLE "
                             f"level; solver infeasibility results discarded, search stopped")
                hi = len(levels) - 1
                break
        elif rec.status == INFEASIBLE:
            hi = mid - 1
        else:
            notes.append(f"search stopped at level {levels[mid]} after a {rec.status} solve")
            notes.extend(rec.notes)
            break
    lower, upper = best.objectives[0], levels[hi]
    status = OPTIMAL if lower == upper else FEASIBLE
    return _scalar(status, "max", lower, upper, best, inst, records, start, notes)


def _check_weights(w2, w3, positive: bool) -> None:
    for name, w in (("w2", w2), ("w3", w3)):
        if type(w) is not int or w < 0 or (positive and w == 0):
            raise ValueError(f"{name}: expected a {'positive' if positive else 'nonnegative'} integer")
    if w2 == 0 and w3 == 0:
        raise ValueError("at least one weight must be positive")


def minimize_cost(inst, w2: int, w3: int, eps2=None, eps3=None, min_f1=None,
                  time_limit=None, backend: Optional[Backend] = None) -> ScalarResult:
    """Minimize G = w2*F2 + w3*F3 subject to budgets and F1 >= min_f1."""
    _check_weights(w2, w3, positive=False)
    _check_budgets(eps2, eps3)
    if min_f1 is not None and type(min_f1) is not int:
        raise ValueError("min_f1: expected an integer or None")
    backend = backend or scipy_backend
    start = time.perf_counter()
    m = build_cost_model(inst, w2, w3, eps2, eps3, min_f1)
    rec = _run(m, inst, backend, time_limit)
    notes = list(rec.notes)
    lower = static_cost_bound(inst, w2, w3)
    solver_lower = None
    if rec.dual_bound is not None:
        solver_lower = math.ceil(rec.dual_bound + m.c0 - BOUND_GUARD)
    if rec.assignment is None:
        bound = None
        if rec.status == UNKNOWN:
            bound = lower if solver_lower is None else max(lower, solver_lower)
        return _scalar(rec.status, "min", None, bound, None, inst, [rec], start, notes)
    f1, f2, f3 = rec.objectives
    incumbent = w2 * f2 + w3 * f3
    if solver_lower is not None:
        if solver_lower > incumbent:
            notes.append("solver bound is above the verified incumbent and was ignored")
        else:
            lower = max(lower, solver_lower)
    status = OPTIMAL if incumbent == lower else FEASIBLE
    if rec.status == OPTIMAL and status != OPTIMAL:
        notes.append("solver reported optimal, but the rounded bound does not close the gap")
    return _scalar(status, "min", incumbent, lower, rec, inst, [rec], start, notes)


# --------------------------------------------------------------------------
# Epsilon-constraint and payoff table
# --------------------------------------------------------------------------


METHODS = {"threshold": maximize_separation_threshold, "marginal": maximize_separation_marginal}


@dataclass(frozen=True)
class EpsilonResult:
    status: str
    certified: bool         # both stages certified optimal
    stage1: ScalarResult
    stage2: Optional[ScalarResult]
    assignment: Optional[tuple]
    objectives: Optional[tuple]
    runtime: float
    notes: tuple = ()


_CONTRADICTION = ("INFEASIBLE result contradicts the verified incumbent of the previous step, "
                  "which satisfies every constraint of this step")


def _remaining(time_limit, start):
    return None if time_limit is None else time_limit - (time.perf_counter() - start)


def epsilon_constraint(inst, eps2=None, eps3=None, w2: int = 1, w3: int = 1,
                       method: str = "threshold", time_limit=None,
                       backend: Optional[Backend] = None) -> EpsilonResult:
    """Stage 1 (maximize F1), then stage 2 (minimize G subject to F1 >= z)."""
    _check_weights(w2, w3, positive=True)
    start = time.perf_counter()
    stage1 = METHODS[method](inst, eps2, eps3, time_limit, backend)
    if stage1.incumbent is None:
        return EpsilonResult(stage1.status, False, stage1, None, None, None,
                             time.perf_counter() - start)
    stage2 = minimize_cost(inst, w2, w3, eps2, eps3, stage1.incumbent,
                           _remaining(time_limit, start), backend)
    chosen = stage2 if stage2.incumbent is not None else stage1
    certified = stage1.status == OPTIMAL and stage2.status == OPTIMAL
    notes = ("stage 2 " + _CONTRADICTION,) if stage2.status == INFEASIBLE else ()
    return EpsilonResult(OPTIMAL if certified else FEASIBLE, certified, stage1, stage2,
                         chosen.assignment, chosen.objectives, time.perf_counter() - start, notes)


@dataclass(frozen=True)
class LexResult:
    order: tuple
    status: str
    certified: bool
    objectives: Optional[tuple]
    assignment: Optional[tuple]
    steps: tuple
    notes: tuple = ()


def lexicographic_optimum(inst, order: Sequence[int], method: str = "threshold",
                          time_limit=None, backend: Optional[Backend] = None) -> LexResult:
    if sorted(order) != [1, 2, 3]:
        raise ValueError("order must be a permutation of (1, 2, 3)")
    start = time.perf_counter()
    eps2 = eps3 = min_f1 = None
    steps = []
    certified = True
    result = None
    for k in order:
        remaining = _remaining(time_limit, start)
        if k == 1:
            result = METHODS[method](inst, eps2, eps3, remaining, backend)
        else:
            w2, w3 = (1, 0) if k == 2 else (0, 1)
            result = minimize_cost(inst, w2, w3, eps2, eps3, min_f1, remaining, backend)
        steps.append(result)
        if result.incumbent is None:
            if result.status == INFEASIBLE and len(steps) > 1:
                return LexResult(tuple(order), ERROR, False, None, None, tuple(steps),
                                 (f"step {len(steps)} " + _CONTRADICTION,))
            return LexResult(tuple(order), result.status, False, None, None, tuple(steps))
        certified = certified and result.status == OPTIMAL
        if k == 1:
            min_f1 = result.incumbent
        elif k == 2:
            eps2 = result.incumbent
        else:
            eps3 = result.incumbent
    return LexResult(tuple(order), OPTIMAL if certified else FEASIBLE, certified,
                     result.objectives, result.assignment, tuple(steps))


def payoff_table(inst, method: str = "threshold", time_limit=None,
                 backend: Optional[Backend] = None) -> tuple:
    return tuple(lexicographic_optimum(inst, order, method, time_limit, backend)
                 for order in PAYOFF_ORDERS)


def range_weights(rows: Sequence[LexResult]) -> Optional[tuple]:
    """(w2, w3) = (R3, R2) with a zero range replaced by 1; None if a row is missing."""
    if any(r.objectives is None for r in rows):
        return None
    f2 = [r.objectives[1] for r in rows]
    f3 = [r.objectives[2] for r in rows]
    return ((max(f3) - min(f3)) or 1, (max(f2) - min(f2)) or 1)


# --------------------------------------------------------------------------
# Command line
# --------------------------------------------------------------------------


def _scalar_json(r: Optional[ScalarResult]):
    if r is None:
        return None
    return {
        "status": r.status, "incumbent": r.incumbent, "bound": r.bound,
        "gap_abs": r.gap_abs, "gap_rel": r.gap_rel, "objectives": r.objectives,
        "assignment": r.assignment, "solves": len(r.solves),
        "raw_statuses": [s.raw_status for s in r.solves],
        "runtime_s": round(r.runtime, 4), "notes": list(r.notes),
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="MILP prototype (requires SciPy)")
    parser.add_argument("instance")
    parser.add_argument("--eps2", type=int)
    parser.add_argument("--eps3", type=int)
    parser.add_argument("--weights", type=int, nargs=2, metavar=("W2", "W3"))
    parser.add_argument("--method", choices=sorted(METHODS), default="threshold")
    parser.add_argument("--time-limit", type=float, default=None, help="seconds per call")
    args = parser.parse_args(argv)
    if not scipy_available():
        print("error: SciPy is not installed", file=sys.stderr)
        return 3
    try:
        inst = load_instance(args.instance)
        table = payoff_table(inst, args.method, args.time_limit)
        weights = tuple(args.weights) if args.weights else (range_weights(table) or (1, 1))
        res = epsilon_constraint(inst, args.eps2, args.eps3, *weights, method=args.method,
                                 time_limit=args.time_limit)
    except (InstanceError, ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    out = {
        "method": args.method,
        "payoff_table": [{"order": r.order, "status": r.status, "objectives": r.objectives}
                         for r in table],
        "weights": weights,
        "epsilon_constraint": {
            "status": res.status, "certified": res.certified,
            "objectives": res.objectives, "assignment": res.assignment,
            "stage1": _scalar_json(res.stage1), "stage2": _scalar_json(res.stage2),
            "runtime_s": round(res.runtime, 4),
        },
    }
    json.dump(out, sys.stdout, indent=2)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
