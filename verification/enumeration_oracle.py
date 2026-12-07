"""Exhaustive enumeration oracle for tiny discrete color-assignment instances.

This is an independent verification aid (Math 2). It uses only the Python
standard library and exact integer arithmetic. It is not the production solver.
It contains no color science, no OLED model and no screenshot processing:
every table is an input.

Objectives, for an assignment x that gives role i the candidate x[i]:

    F1 = min over edges (i, j) of separation[i][j][x[i]][x[j]]   (maximize)
    F2 = sum over roles i of fidelity[i][x[i]]                   (minimize)
    F3 = power_constant + sum over roles i of power[i][x[i]]
         + sum over pair terms (i, j) of pair_power[i][j][x[i]][x[j]]
                                                                 (minimize)

Hard constraints: one candidate per role, taken from its domain, and no
conflict tuple fully selected. Optional budgets require F2 <= eps2 and
F3 <= eps3; equality is allowed.
"""

from __future__ import annotations

import argparse
import itertools
import json
import math
import sys
from dataclasses import dataclass
from typing import Any, Iterator, Mapping, Optional, Sequence

MAX_ASSIGNMENTS = 1_000_000

OPTIMAL = "OPTIMAL"
INFEASIBLE = "INFEASIBLE"

# Lexicographic orders of the payoff table, one per objective placed first.
PAYOFF_ORDERS = ((1, 2, 3), (2, 1, 3), (3, 1, 2))

_TOP_LEVEL_KEYS = {
    "description",
    "roles",
    "fidelity",
    "power",
    "power_constant",
    "edges",
    "pair_power",
    "conflicts",
}


class InstanceError(ValueError):
    """The instance violates the input contract."""


class EnumerationLimitError(RuntimeError):
    """The instance has more assignments than the enumeration cap allows."""


# --------------------------------------------------------------------------
# Data model
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class PairTable:
    """Table indexed as table[a][b] with a in C_i and b in C_j."""

    i: int
    j: int
    table: tuple


@dataclass(frozen=True)
class Instance:
    roles: tuple            # role names, in input order
    candidates: tuple       # candidates[r] = tuple of candidate names
    fidelity: tuple         # fidelity[r][a]
    power: tuple            # power[r][a]
    power_constant: int
    edges: tuple            # PairTable values holding separation
    pair_power: tuple       # PairTable values holding pairwise power
    conflicts: tuple        # each a tuple of (role index, candidate index)


@dataclass(frozen=True)
class Point:
    """An objective vector and every assignment attaining it.

    Each assignment is a tuple of candidate names in Instance.roles order.
    """

    objectives: tuple       # (F1, F2, F3)
    assignments: tuple


@dataclass(frozen=True)
class FrontResult:
    points: tuple           # nondominated points, sorted by (-F1, F2, F3)
    total_assignments: int
    hard_feasible: int      # assignments meeting the hard constraints
    admissible: int         # hard-feasible assignments within the budgets


@dataclass(frozen=True)
class SeparationResult:
    status: str
    z_star: Optional[int]
    points: tuple           # every admissible vector with F1 == z_star


@dataclass(frozen=True)
class EpsilonResult:
    status: str
    z_star: Optional[int]
    g_star: Optional[int]   # min of w2*F2 + w3*F3 subject to F1 >= z_star
    points: tuple           # every vector attaining (z_star, g_star)


@dataclass(frozen=True)
class Evaluation:
    objectives: Optional[tuple]   # None unless every role has an in-domain candidate
    violations: tuple             # hard-constraint violations
    budget_violations: tuple

    @property
    def feasible(self) -> bool:
        return not self.violations

    @property
    def admissible(self) -> bool:
        return not self.violations and not self.budget_violations


# --------------------------------------------------------------------------
# Input parsing and validation
# --------------------------------------------------------------------------


def _require_int(value: Any, where: str) -> int:
    if type(value) is not int:  # rejects bool, float and numeric strings
        raise InstanceError(f"{where}: expected an integer, got {type(value).__name__}")
    return value


def _require_mapping(value: Any, where: str) -> Mapping:
    if not isinstance(value, Mapping):
        raise InstanceError(f"{where}: expected an object")
    return value


def _require_list(value: Any, where: str) -> list:
    if not isinstance(value, (list, tuple)):
        raise InstanceError(f"{where}: expected a list")
    return list(value)


def _exact_keys(mapping: Mapping, expected: Sequence[str], where: str) -> None:
    keys = set(mapping)
    missing = [k for k in expected if k not in keys]
    unexpected = sorted(str(k) for k in keys - set(expected))
    if missing or unexpected:
        raise InstanceError(f"{where}: missing keys {missing}, unexpected keys {unexpected}")


def _role_table(data: Mapping, name: str, roles: tuple, candidates: tuple) -> tuple:
    raw = _require_mapping(data.get(name), name)
    _exact_keys(raw, roles, name)
    rows = []
    for r, role in enumerate(roles):
        where = f"{name}.{role}"
        row = _require_mapping(raw[role], where)
        _exact_keys(row, candidates[r], where)
        rows.append(tuple(_require_int(row[c], f"{where}.{c}") for c in candidates[r]))
    return tuple(rows)


def _pair_tables(
    entries: Any, name: str, table_key: str, role_index: dict, candidates: tuple
) -> tuple:
    seen = set()
    tables = []
    for k, entry in enumerate(_require_list(entries, name)):
        where = f"{name}[{k}]"
        entry = _require_mapping(entry, where)
        _exact_keys(entry, ("roles", table_key), where)
        pair = _require_list(entry["roles"], f"{where}.roles")
        if len(pair) != 2 or not all(isinstance(p, str) for p in pair):
            raise InstanceError(f"{where}.roles: expected two role names")
        if pair[0] == pair[1]:
            raise InstanceError(f"{where}.roles: a pair needs two different roles")
        for p in pair:
            if p not in role_index:
                raise InstanceError(f"{where}.roles: unknown role {p!r}")
        i, j = role_index[pair[0]], role_index[pair[1]]
        if frozenset((i, j)) in seen:
            raise InstanceError(f"{where}: duplicate pair {pair}")
        seen.add(frozenset((i, j)))
        raw = _require_mapping(entry[table_key], f"{where}.{table_key}")
        _exact_keys(raw, candidates[i], f"{where}.{table_key}")
        rows = []
        for a in candidates[i]:
            row_where = f"{where}.{table_key}.{a}"
            row = _require_mapping(raw[a], row_where)
            _exact_keys(row, candidates[j], row_where)
            rows.append(tuple(_require_int(row[b], f"{row_where}.{b}") for b in candidates[j]))
        tables.append(PairTable(i, j, tuple(rows)))
    return tuple(tables)


def parse_instance(data: Any) -> Instance:
    """Validate a JSON-style mapping and return an Instance."""
    data = _require_mapping(data, "instance")
    unknown = sorted(set(data) - _TOP_LEVEL_KEYS)
    if unknown:
        raise InstanceError(f"instance: unexpected keys {unknown}")

    roles_raw = _require_mapping(data.get("roles"), "roles")
    if not roles_raw:
        raise InstanceError("roles: at least one role is required")
    roles = tuple(roles_raw)
    candidates = []
    for role in roles:
        if not isinstance(role, str) or not role:
            raise InstanceError(f"roles: invalid role name {role!r}")
        domain = _require_list(roles_raw[role], f"roles.{role}")
        if not domain:
            raise InstanceError(f"roles.{role}: the candidate list is empty")
        if not all(isinstance(c, str) and c for c in domain):
            raise InstanceError(f"roles.{role}: candidates must be nonempty strings")
        if len(set(domain)) != len(domain):
            raise InstanceError(f"roles.{role}: duplicate candidates")
        candidates.append(tuple(domain))
    candidates = tuple(candidates)
    role_index = {role: r for r, role in enumerate(roles)}
    cand_index = [{c: a for a, c in enumerate(domain)} for domain in candidates]

    fidelity = _role_table(data, "fidelity", roles, candidates)
    power = _role_table(data, "power", roles, candidates)
    power_constant = _require_int(data.get("power_constant", 0), "power_constant")

    edges = _pair_tables(data.get("edges"), "edges", "separation", role_index, candidates)
    if not edges:
        raise InstanceError("edges: at least one separation edge is required")
    pair_power = _pair_tables(
        data.get("pair_power", []), "pair_power", "table", role_index, candidates
    )

    conflicts = []
    for k, raw_conflict in enumerate(_require_list(data.get("conflicts", []), "conflicts")):
        where = f"conflicts[{k}]"
        members = _require_list(raw_conflict, where)
        if len(members) < 2:
            raise InstanceError(f"{where}: a conflict needs at least two members")
        parsed = []
        for m, raw_member in enumerate(members):
            member = _require_list(raw_member, f"{where}[{m}]")
            if len(member) != 2 or not all(isinstance(v, str) for v in member):
                raise InstanceError(f"{where}[{m}]: expected [role, candidate]")
            role, cand = member
            if role not in role_index:
                raise InstanceError(f"{where}[{m}]: unknown role {role!r}")
            r = role_index[role]
            if cand not in cand_index[r]:
                raise InstanceError(f"{where}[{m}]: {cand!r} is not a candidate of {role!r}")
            parsed.append((r, cand_index[r][cand]))
        if len({r for r, _ in parsed}) != len(parsed):
            raise InstanceError(f"{where}: a role appears more than once")
        conflicts.append(tuple(sorted(parsed)))

    return Instance(
        roles=roles,
        candidates=candidates,
        fidelity=fidelity,
        power=power,
        power_constant=power_constant,
        edges=edges,
        pair_power=pair_power,
        conflicts=tuple(conflicts),
    )


def _reject_duplicate_keys(pairs: list) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise InstanceError(f"duplicate JSON key {key!r}")
        result[key] = value
    return result


def loads_instance(text: str) -> Instance:
    """Parse an instance from JSON text, rejecting duplicate keys."""
    return parse_instance(json.loads(text, object_pairs_hook=_reject_duplicate_keys))


def load_instance(path: str) -> Instance:
    with open(path, encoding="utf-8") as handle:
        return loads_instance(handle.read())


# --------------------------------------------------------------------------
# Core evaluation
# --------------------------------------------------------------------------


def _check_budget(value: Any, name: str) -> None:
    if value is not None and type(value) is not int:
        raise ValueError(f"{name}: expected an integer or None")


def _check_weights(w2: Any, w3: Any) -> None:
    for name, w in (("w2", w2), ("w3", w3)):
        if type(w) is not int or w <= 0:
            raise ValueError(f"{name}: expected a positive integer")


def _objectives(inst: Instance, idx: tuple) -> tuple:
    f1 = min(e.table[idx[e.i]][idx[e.j]] for e in inst.edges)
    f2 = sum(inst.fidelity[r][a] for r, a in enumerate(idx))
    f3 = (
        inst.power_constant
        + sum(inst.power[r][a] for r, a in enumerate(idx))
        + sum(t.table[idx[t.i]][idx[t.j]] for t in inst.pair_power)
    )
    return (f1, f2, f3)


def _violated_conflicts(inst: Instance, idx: tuple) -> list:
    return [k for k, c in enumerate(inst.conflicts) if all(idx[r] == a for r, a in c)]


def _within(vec: tuple, eps2: Optional[int], eps3: Optional[int]) -> bool:
    return (eps2 is None or vec[1] <= eps2) and (eps3 is None or vec[2] <= eps3)


def dominates(u: Sequence[int], v: Sequence[int]) -> bool:
    """True if u Pareto-dominates v (F1 maximized; F2, F3 minimized)."""
    return (
        u[0] >= v[0] and u[1] <= v[1] and u[2] <= v[2]
        and (u[0] > v[0] or u[1] < v[1] or u[2] < v[2])
    )


def _sort_key(vec: tuple) -> tuple:
    return (-vec[0], vec[1], vec[2])


def _nondominated(vectors) -> list:
    # Any dominator of v sorts before v, and dominance is transitive, so v is
    # dominated if and only if some already-kept vector dominates it.
    front = []
    for v in sorted(set(vectors), key=_sort_key):
        if not any(dominates(u, v) for u in front):
            front.append(v)
    return front


def _names(inst: Instance, idx: tuple) -> tuple:
    return tuple(inst.candidates[r][a] for r, a in enumerate(idx))


def _points(inst: Instance, groups: dict) -> tuple:
    return tuple(
        Point(vec, tuple(_names(inst, idx) for idx in sorted(groups[vec])))
        for vec in sorted(groups, key=_sort_key)
    )


def evaluate(
    inst: Instance,
    assignment: Mapping[str, str],
    eps2: Optional[int] = None,
    eps3: Optional[int] = None,
) -> Evaluation:
    """Check any palette, including an original palette outside the domains."""
    _check_budget(eps2, "eps2")
    _check_budget(eps3, "eps3")
    violations = []
    for role in assignment:
        if role not in inst.roles:
            violations.append(f"unknown role {role!r}")
    idx = []
    for r, role in enumerate(inst.roles):
        if role not in assignment:
            violations.append(f"missing role {role!r}")
            idx.append(None)
        elif assignment[role] not in inst.candidates[r]:
            violations.append(f"role {role!r}: {assignment[role]!r} is outside the domain")
            idx.append(None)
        else:
            idx.append(inst.candidates[r].index(assignment[role]))
    if any(a is None for a in idx):
        return Evaluation(None, tuple(violations), ())
    idx = tuple(idx)
    for k in _violated_conflicts(inst, idx):
        members = ", ".join(f"{inst.roles[r]}={inst.candidates[r][a]}" for r, a in inst.conflicts[k])
        violations.append(f"conflict {k}: {members}")
    vec = _objectives(inst, idx)
    budget_violations = []
    if eps2 is not None and vec[1] > eps2:
        budget_violations.append(f"F2={vec[1]} > eps2={eps2}")
    if eps3 is not None and vec[2] > eps3:
        budget_violations.append(f"F3={vec[2]} > eps3={eps3}")
    return Evaluation(vec, tuple(violations), tuple(budget_violations))


# --------------------------------------------------------------------------
# Enumeration
# --------------------------------------------------------------------------


def count_assignments(inst: Instance) -> int:
    return math.prod(len(domain) for domain in inst.candidates)


def check_enumeration_size(inst: Instance, limit: int = MAX_ASSIGNMENTS) -> int:
    """Return the assignment count, or raise if it exceeds the cap."""
    if type(limit) is not int or not 1 <= limit <= MAX_ASSIGNMENTS:
        raise ValueError(f"limit must be an integer in [1, {MAX_ASSIGNMENTS}]")
    total = count_assignments(inst)
    if total > limit:
        raise EnumerationLimitError(f"{total} assignments exceed the cap of {limit}")
    return total


def _hard_feasible(inst: Instance) -> Iterator[tuple]:
    """Yield (index tuple, objective vector) for every hard-feasible assignment."""
    check_enumeration_size(inst)
    ranges = [range(len(domain)) for domain in inst.candidates]
    for idx in itertools.product(*ranges):
        if not _violated_conflicts(inst, idx):
            yield idx, _objectives(inst, idx)


def pareto_front(
    inst: Instance, eps2: Optional[int] = None, eps3: Optional[int] = None
) -> FrontResult:
    """Complete nondominated set among admissible assignments, with all witnesses."""
    _check_budget(eps2, "eps2")
    _check_budget(eps3, "eps3")
    total = check_enumeration_size(inst)
    hard = admissible = 0
    vectors = set()
    for _, vec in _hard_feasible(inst):
        hard += 1
        if _within(vec, eps2, eps3):
            admissible += 1
            vectors.add(vec)
    groups = {vec: [] for vec in _nondominated(vectors)}
    for idx, vec in _hard_feasible(inst):
        if vec in groups:  # front vectors already satisfy the budgets
            groups[vec].append(idx)
    return FrontResult(_points(inst, groups), total, hard, admissible)


def maximize_separation(
    inst: Instance, eps2: Optional[int] = None, eps3: Optional[int] = None
) -> SeparationResult:
    """Stage 1: maximize F1 subject to the hard constraints and budgets."""
    _check_budget(eps2, "eps2")
    _check_budget(eps3, "eps3")
    best = None
    groups: dict = {}
    for idx, vec in _hard_feasible(inst):
        if not _within(vec, eps2, eps3):
            continue
        if best is None or vec[0] > best:
            best, groups = vec[0], {}
        if vec[0] == best:
            groups.setdefault(vec, []).append(idx)
    if best is None:
        return SeparationResult(INFEASIBLE, None, ())
    return SeparationResult(OPTIMAL, best, _points(inst, groups))


def epsilon_constraint(
    inst: Instance,
    eps2: Optional[int] = None,
    eps3: Optional[int] = None,
    w2: int = 1,
    w3: int = 1,
) -> EpsilonResult:
    """Stage 1, then stage 2: minimize G = w2*F2 + w3*F3 subject to F1 >= z*."""
    _check_weights(w2, w3)
    stage1 = maximize_separation(inst, eps2, eps3)
    if stage1.status != OPTIMAL:
        return EpsilonResult(stage1.status, None, None, ())
    z_star = stage1.z_star
    best = None
    groups: dict = {}
    for idx, vec in _hard_feasible(inst):
        if not _within(vec, eps2, eps3) or vec[0] < z_star:
            continue
        g = w2 * vec[1] + w3 * vec[2]
        if best is None or g < best:
            best, groups = g, {}
        if g == best:
            groups.setdefault(vec, []).append(idx)
    return EpsilonResult(OPTIMAL, z_star, best, _points(inst, groups))


def lexicographic_optimum(
    inst: Instance,
    order: Sequence[int],
    eps2: Optional[int] = None,
    eps3: Optional[int] = None,
) -> Optional[Point]:
    """Lexicographic optimum for an order such as (3, 1, 2); None if infeasible."""
    if sorted(order) != [1, 2, 3]:
        raise ValueError("order must be a permutation of (1, 2, 3)")
    _check_budget(eps2, "eps2")
    _check_budget(eps3, "eps3")

    def key(vec: tuple) -> tuple:
        return tuple(-vec[0] if k == 1 else vec[k - 1] for k in order)

    best_key = None
    best_vec = None
    witnesses: list = []
    for idx, vec in _hard_feasible(inst):
        if not _within(vec, eps2, eps3):
            continue
        k = key(vec)
        if best_key is None or k < best_key:
            best_key, best_vec, witnesses = k, vec, []
        if k == best_key:
            witnesses.append(idx)
    if best_vec is None:
        return None
    return _points(inst, {best_vec: witnesses})[0]


def payoff_table(inst: Instance) -> Optional[tuple]:
    """Lexicographic optima for PAYOFF_ORDERS without budgets; None if infeasible."""
    rows = tuple(lexicographic_optimum(inst, order) for order in PAYOFF_ORDERS)
    return None if rows[0] is None else rows


def range_weights(table: Sequence[Point]) -> tuple:
    """Return (w2, w3) = (R3, R2), with a zero range replaced by 1."""
    f2 = [p.objectives[1] for p in table]
    f3 = [p.objectives[2] for p in table]
    r2 = (max(f2) - min(f2)) or 1
    r3 = (max(f3) - min(f3)) or 1
    return (r3, r2)


def epsilon_sweep(
    inst: Instance,
    eps2_values: Sequence[Optional[int]],
    eps3_values: Sequence[Optional[int]],
    w2: int = 1,
    w3: int = 1,
) -> tuple:
    """Solve every grid cell; return the deduplicated nondominated points."""
    groups: dict = {}
    for eps2 in eps2_values:
        for eps3 in eps3_values:
            result = epsilon_constraint(inst, eps2, eps3, w2, w3)
            for point in result.points:
                groups.setdefault(point.objectives, set()).update(point.assignments)
    front = _nondominated(groups)
    return tuple(Point(vec, tuple(sorted(groups[vec]))) for vec in front)


# --------------------------------------------------------------------------
# Command-line interface
# --------------------------------------------------------------------------


def _point_json(inst: Instance, point: Point) -> dict:
    f1, f2, f3 = point.objectives
    return {
        "objectives": {"F1": f1, "F2": f2, "F3": f3},
        "assignments": [dict(zip(inst.roles, names)) for names in point.assignments],
    }


def solve_to_json(
    inst: Instance,
    eps2: Optional[int] = None,
    eps3: Optional[int] = None,
    weights: Optional[tuple] = None,
) -> dict:
    table = payoff_table(inst)
    if weights is None:
        weights = range_weights(table) if table is not None else (1, 1)
    front = pareto_front(inst, eps2, eps3)
    stage1 = maximize_separation(inst, eps2, eps3)
    eps = epsilon_constraint(inst, eps2, eps3, *weights)
    return {
        "budgets": {"eps2": eps2, "eps3": eps3},
        "assignment_count": front.total_assignments,
        "hard_feasible_count": front.hard_feasible,
        "admissible_count": front.admissible,
        "payoff_table": None if table is None else [
            dict(order=list(order), **_point_json(inst, p))
            for order, p in zip(PAYOFF_ORDERS, table)
        ],
        "weights": {"w2": weights[0], "w3": weights[1]},
        "pareto_front": [_point_json(inst, p) for p in front.points],
        "stage1": {
            "status": stage1.status,
            "z_star": stage1.z_star,
            "points": [_point_json(inst, p) for p in stage1.points],
        },
        "epsilon_constraint": {
            "status": eps.status,
            "z_star": eps.z_star,
            "g_star": eps.g_star,
            "points": [_point_json(inst, p) for p in eps.points],
        },
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("instance", help="path to an instance JSON file")
    parser.add_argument("--eps2", type=int, default=None, help="budget on F2 (inclusive)")
    parser.add_argument("--eps3", type=int, default=None, help="budget on F3 (inclusive)")
    parser.add_argument(
        "--weights", type=int, nargs=2, metavar=("W2", "W3"), default=None,
        help="positive stage-2 weights; default is (R3, R2) from the payoff table",
    )
    args = parser.parse_args(argv)
    try:
        inst = load_instance(args.instance)
        weights = tuple(args.weights) if args.weights is not None else None
        result = solve_to_json(inst, args.eps2, args.eps3, weights)
    except (InstanceError, EnumerationLimitError, ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    json.dump(result, sys.stdout, indent=2)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
