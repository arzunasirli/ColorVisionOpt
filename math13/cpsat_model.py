"""Math 13: an independent CP-SAT model of the accepted finite optimization problem.

Solver: Google OR-Tools CP-SAT (lazy clause generation / SAT-based), which shares no
code with the HiGHS MILP backends in solver_prototype/ or the oracle.

The model is built directly from the instance JSON (the Math 2 oracle input contract
used by triobjective/instances/*.json):

    x[r][a] in {0,1}, exactly one per role;
    every conflict tuple: not all members selected (clause);
    s_e = separation_e[a][b] when x[i][a] and x[j][b] (enforced equalities);
    F1 = min_e s_e                                  (AddMinEquality, exact);
    F2 = sum fidelity[r][a] x[r][a];
    F3 = power_constant + sum power[r][a] x[r][a] + sum pair-power terms (same as s_e).

All coefficients are the stored integers; nothing is scaled or rounded.

Certification rule: a value is certified only when CP-SAT returns OPTIMAL (or
INFEASIBLE for a feasibility verdict). FEASIBLE, UNKNOWN or MODEL_INVALID are
reported as UNCERTIFIED and never counted as agreement.

Every assignment the solver returns is re-evaluated by `independent_evaluate`
(raw JSON, no shared code with the model) and by the Math 2 oracle `evaluate`.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Optional, Sequence

from ortools.sat.python import cp_model

from verification import enumeration_oracle as oracle

CERTIFIED = "CERTIFIED"
INFEASIBLE = "INFEASIBLE"
UNCERTIFIED = "UNCERTIFIED"

DEFAULT_WORKERS = 8


class VerificationError(AssertionError):
    """A solver-returned assignment failed independent verification."""


# ---------------------------------------------------------------------------
# Independent evaluation from the raw JSON (no use of the oracle's parser)
# ---------------------------------------------------------------------------


def independent_evaluate(raw: dict, assignment: Sequence[str]) -> tuple:
    """Return (feasible, (F1, F2, F3)) for candidate names in raw['roles'] order."""
    roles = list(raw["roles"])
    if len(assignment) != len(roles):
        raise VerificationError("assignment length differs from the role count")
    pick = dict(zip(roles, assignment))
    for role in roles:
        if pick[role] not in raw["roles"][role]:
            raise VerificationError(f"{role}: {pick[role]!r} outside the domain")
    feasible = not any(all(pick[r] == c for r, c in conflict) for conflict in raw.get("conflicts", []))
    f1 = min(e["separation"][pick[e["roles"][0]]][pick[e["roles"][1]]] for e in raw["edges"])
    f2 = sum(raw["fidelity"][r][pick[r]] for r in roles)
    f3 = (raw.get("power_constant", 0) + sum(raw["power"][r][pick[r]] for r in roles)
          + sum(t["table"][pick[t["roles"][0]]][pick[t["roles"][1]]] for t in raw.get("pair_power", [])))
    return feasible, (f1, f2, f3)


def verify_assignment(raw: dict, inst: oracle.Instance, names: Sequence[str],
                      claimed: Optional[tuple] = None, eps2: Optional[int] = None,
                      eps3: Optional[int] = None) -> tuple:
    """Two independent evaluations must agree; hard constraints and budgets must hold."""
    feasible, vec = independent_evaluate(raw, names)
    ev = oracle.evaluate(inst, dict(zip(inst.roles, names)), eps2, eps3)
    if not feasible or not ev.feasible:
        raise VerificationError(f"hard constraints violated: {ev.violations}")
    if ev.objectives != vec:
        raise VerificationError(f"evaluators disagree: {ev.objectives} vs {vec}")
    if ev.budget_violations:
        raise VerificationError(f"budget violated: {ev.budget_violations}")
    if claimed is not None and tuple(claimed) != vec:
        raise VerificationError(f"claimed {claimed} but evaluates to {vec}")
    return vec


# ---------------------------------------------------------------------------
# Model
# ---------------------------------------------------------------------------


@dataclass
class SolveRecord:
    status: str                      # CERTIFIED / INFEASIBLE / UNCERTIFIED
    raw_statuses: list = field(default_factory=list)
    objective_values: list = field(default_factory=list)   # per stage (certified only)
    assignment: Optional[tuple] = None                    # candidate names
    vector: Optional[tuple] = None                        # independently verified
    runtime_s: float = 0.0
    note: str = ""


class Model:
    """CP-SAT model for one instance. Each query builds a fresh CpModel."""

    def __init__(self, raw: dict, workers: int = DEFAULT_WORKERS, seed: int = 0):
        self.raw = raw
        self.inst = oracle.parse_instance(raw)   # input validation only
        self.workers = workers
        self.seed = seed

    # -- construction ------------------------------------------------------

    def _build(self, eps2=None, eps3=None):
        inst = self.inst
        m = cp_model.CpModel()
        x = [[m.NewBoolVar(f"x_{r}_{a}") for a in range(len(dom))] for r, dom in enumerate(inst.candidates)]
        for row in x:
            m.AddExactlyOne(row)
        for conflict in inst.conflicts:
            m.AddBoolOr([x[r][a].Not() for r, a in conflict])

        def pair_var(table, name):
            values = sorted({v for row in table.table for v in row})
            v = m.NewIntVarFromDomain(cp_model.Domain.FromValues(values), name)
            for a, row in enumerate(table.table):
                for b, val in enumerate(row):
                    m.Add(v == val).OnlyEnforceIf([x[table.i][a], x[table.j][b]])
            return v

        seps = [pair_var(e, f"s_{k}") for k, e in enumerate(inst.edges)]
        lo = min(v for e in inst.edges for row in e.table for v in row)
        hi = max(v for e in inst.edges for row in e.table for v in row)
        f1 = m.NewIntVar(lo, hi, "F1")
        m.AddMinEquality(f1, seps)
        f2 = sum(inst.fidelity[r][a] * x[r][a] for r in range(len(x)) for a in range(len(x[r])))
        f3 = inst.power_constant + sum(inst.power[r][a] * x[r][a] for r in range(len(x)) for a in range(len(x[r])))
        for k, t in enumerate(inst.pair_power):
            f3 = f3 + pair_var(t, f"pp_{k}")
        if eps2 is not None:
            m.Add(f2 <= eps2)
        if eps3 is not None:
            m.Add(f3 <= eps3)
        return m, x, (f1, f2, f3)

    def _solve(self, m, time_limit):
        solver = cp_model.CpSolver()
        solver.parameters.num_workers = self.workers
        solver.parameters.random_seed = self.seed
        solver.parameters.max_time_in_seconds = max(time_limit, 0.01)
        status = solver.Solve(m)
        return solver, status

    def _decode(self, solver, x):
        idx = []
        for row in x:
            chosen = [a for a, v in enumerate(row) if solver.BooleanValue(v)]
            if len(chosen) != 1:
                raise VerificationError("decoded role without exactly one candidate")
            idx.append(chosen[0])
        return tuple(self.inst.candidates[r][a] for r, a in enumerate(idx))

    # -- lexicographic / epsilon-constraint ----------------------------------

    def lexicographic(self, stages, eps2=None, eps3=None, extra=None, time_limit=10.0,
                      deadline: Optional[float] = None) -> SolveRecord:
        """stages: list of (sense, key) with sense 'max'/'min' and key a callable
        objs -> linear expression. Each stage is solved to OPTIMAL and then fixed."""
        t0 = time.perf_counter()
        m, x, objs = self._build(eps2, eps3)
        if extra is not None:
            extra(m, x, objs)
        rec = SolveRecord(UNCERTIFIED)
        names = None
        for k, (sense, key) in enumerate(stages):
            expr = key(objs)
            if sense == "max":
                m.Maximize(expr)
            else:
                m.Minimize(expr)
            limit = time_limit if deadline is None else min(time_limit, deadline - time.perf_counter())
            if limit <= 0:
                rec.note = f"budget exhausted before stage {k + 1}"
                break
            solver, status = self._solve(m, limit)
            rec.raw_statuses.append(solver.StatusName(status))
            if status == cp_model.INFEASIBLE:
                if k != 0:
                    raise RuntimeError("later lexicographic stage infeasible after a fixed optimum")
                rec.status = INFEASIBLE
                break
            if status != cp_model.OPTIMAL:
                rec.note = f"stage {k + 1} not proven optimal ({solver.StatusName(status)})"
                if status == cp_model.FEASIBLE:
                    names = self._decode(solver, x)
                break
            value = int(round(solver.ObjectiveValue()))
            rec.objective_values.append(value)
            names = self._decode(solver, x)
            m.Add(expr == value)
            m.ClearHints()
            hint_idx = [self.inst.candidates[r].index(c) for r, c in enumerate(names)]
            for r, row in enumerate(x):
                for a, v in enumerate(row):
                    m.AddHint(v, a == hint_idx[r])
        else:
            rec.status = CERTIFIED
        if names is not None:
            rec.assignment = names
            rec.vector = verify_assignment(self.raw, self.inst, names, eps2=eps2, eps3=eps3)
        rec.runtime_s = time.perf_counter() - t0
        return rec

    def lex_order(self, order, eps2=None, eps3=None, **kw) -> SolveRecord:
        """order is a permutation of (1, 2, 3); F1 maximized, F2 and F3 minimized."""
        stages = [("max" if k == 1 else "min", (lambda o, k=k: o[k - 1])) for k in order]
        return self.lex_order_checked(stages, order, eps2, eps3, **kw)

    def lex_order_checked(self, stages, order, eps2, eps3, **kw):
        rec = self.lexicographic(stages, eps2, eps3, **kw)
        if rec.status == CERTIFIED:
            for k, value in zip(order, rec.objective_values):
                if rec.vector[k - 1] != value:
                    raise VerificationError(f"stage value {value} differs from verified F{k}={rec.vector[k - 1]}")
        return rec

    def epsilon_constraint(self, eps2, eps3, w2, w3, **kw) -> SolveRecord:
        """Stage 1 max F1; stage 2 min w2*F2 + w3*F3 subject to F1 >= z*."""
        stages = [("max", lambda o: o[0]), ("min", lambda o: w2 * o[1] + w3 * o[2])]
        rec = self.lexicographic(stages, eps2, eps3, **kw)
        if rec.status == CERTIFIED:
            z, g = rec.objective_values
            v = rec.vector
            if v[0] != z or w2 * v[1] + w3 * v[2] != g:
                raise VerificationError("epsilon-constraint stage values differ from the verified vector")
        return rec

    # -- dominance queries ----------------------------------------------------

    def _feasibility(self, extra, time_limit=10.0, deadline=None) -> SolveRecord:
        t0 = time.perf_counter()
        m, x, objs = self._build()
        extra(m, x, objs)
        limit = time_limit if deadline is None else min(time_limit, deadline - time.perf_counter())
        rec = SolveRecord(UNCERTIFIED)
        if limit <= 0:
            rec.note = "budget exhausted"
            return rec
        solver, status = self._solve(m, limit)
        rec.raw_statuses.append(solver.StatusName(status))
        if status == cp_model.INFEASIBLE:
            rec.status = INFEASIBLE
        elif status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            rec.status = CERTIFIED     # a verified witness exists
            rec.assignment = self._decode(solver, x)
            rec.vector = verify_assignment(self.raw, self.inst, rec.assignment)
        else:
            rec.note = solver.StatusName(status)
        rec.runtime_s = time.perf_counter() - t0
        return rec

    def find_dominator(self, p, **kw) -> SolveRecord:
        """Search for a feasible vector that Pareto-dominates p. INFEASIBLE proves p nondominated."""
        p1, p2, p3 = p

        def extra(m, x, o):
            m.Add(o[0] >= p1)
            m.Add(o[1] <= p2)
            m.Add(o[2] <= p3)
            b = [m.NewBoolVar(f"strict{k}") for k in range(3)]
            m.Add(o[0] >= p1 + 1).OnlyEnforceIf(b[0])
            m.Add(o[1] <= p2 - 1).OnlyEnforceIf(b[1])
            m.Add(o[2] <= p3 - 1).OnlyEnforceIf(b[2])
            m.AddBoolOr(b)
        rec = self._feasibility(extra, **kw)
        if rec.status == CERTIFIED and not oracle.dominates(rec.vector, p):
            raise VerificationError("returned dominator does not dominate")
        return rec

    def find_attainer(self, p, **kw) -> SolveRecord:
        """Search for a feasible assignment with objective vector exactly p."""
        def extra(m, x, o):
            for k in range(3):
                m.Add(o[k] == p[k])
        rec = self._feasibility(extra, **kw)
        if rec.status == CERTIFIED and rec.vector != tuple(p):
            raise VerificationError("attainer vector differs")
        return rec

    def find_uncovered(self, points, **kw) -> SolveRecord:
        """Search for a feasible vector weakly dominated by none of `points`.
        INFEASIBLE proves every feasible vector is weakly dominated by the set
        (so a mutually nondominated, attainable set equals the Pareto set)."""
        def extra(m, x, o):
            for k, (p1, p2, p3) in enumerate(points):
                b = [m.NewBoolVar(f"u{k}_{j}") for j in range(3)]
                m.Add(o[0] >= p1 + 1).OnlyEnforceIf(b[0])
                m.Add(o[1] <= p2 - 1).OnlyEnforceIf(b[1])
                m.Add(o[2] <= p3 - 1).OnlyEnforceIf(b[2])
                m.AddBoolOr(b)
        rec = self._feasibility(extra, **kw)
        if rec.status == CERTIFIED:
            v = rec.vector
            if any(p[0] >= v[0] and p[1] <= v[1] and p[2] <= v[2] for p in points):
                raise VerificationError("returned 'uncovered' vector is covered")
        return rec

    def pareto_front(self, time_limit=10.0, deadline=None, max_points=100_000) -> tuple:
        """Independent complete enumeration (not the Math 7 box method): repeatedly take
        the (F1 max, F2 min, F3 min) lexicographic optimum over feasible vectors that no
        found point weakly dominates. Each such optimum is nondominated, and an INFEASIBLE
        region proves completeness. Returns (status, sorted vectors, solve count)."""
        found: list = []
        solves = 0
        while len(found) < max_points:
            pts = list(found)

            def extra(m, x, o, pts=pts):
                for k, (p1, p2, p3) in enumerate(pts):
                    b = [m.NewBoolVar(f"u{k}_{j}") for j in range(3)]
                    m.Add(o[0] >= p1 + 1).OnlyEnforceIf(b[0])
                    m.Add(o[1] <= p2 - 1).OnlyEnforceIf(b[1])
                    m.Add(o[2] <= p3 - 1).OnlyEnforceIf(b[2])
                    m.AddBoolOr(b)
            stages = [("max", lambda o: o[0]), ("min", lambda o: o[1]), ("min", lambda o: o[2])]
            rec = self.lex_order_checked(stages, (1, 2, 3), None, None, extra=extra,
                                         time_limit=time_limit, deadline=deadline)
            solves += 1
            if rec.status == INFEASIBLE:
                return CERTIFIED, sorted(found, key=lambda v: (-v[0], v[1], v[2])), solves
            if rec.status != CERTIFIED:
                return UNCERTIFIED, sorted(found, key=lambda v: (-v[0], v[1], v[2])), solves
            found.append(rec.vector)
        return UNCERTIFIED, sorted(found, key=lambda v: (-v[0], v[1], v[2])), solves
