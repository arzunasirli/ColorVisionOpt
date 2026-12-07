"""Tests for the MILP prototype (standard library unittest).

Run from the repository root:
    python -B -m unittest discover -s solver_prototype -p "prototype_tests.py" -v

Tests marked "SciPy" are skipped when SciPy is not installed. All other tests
use only the standard library and the enumeration oracle (read-only).
"""

from __future__ import annotations

import itertools
import json
import os
import random
import time
import unittest

import milp_prototype as mp

eo = mp.oracle
HERE = os.path.dirname(os.path.abspath(__file__))
TIE_FIXTURE = os.path.join(os.path.dirname(HERE), "verification", "fixtures", "tie_instance.json")
HAVE_SCIPY = mp.scipy_available()

# Tie fixture (hand-computed in verification/oracle_tests.py):
#   idx (0,0) a1,b1 -> (5, 0, 16)    idx (0,1) a1,b2 -> (5, 1, 16)
#   idx (1,0) a2,b1 -> (3, 2, 13)    idx (1,1) a2,b2 -> (5, 3, 13)
# Separation levels [3, 5]; static upper bound 5; static cost bound (1, 1) = 15.


def all_indices(inst):
    return itertools.product(*(range(len(d)) for d in inst.candidates))


def mapping(inst, idx):
    return {role: inst.candidates[r][a] for r, (role, a) in enumerate(zip(inst.roles, idx))}


def random_raw(rng: random.Random, roles_range=(2, 4), cands_range=(1, 3)) -> dict:
    n = rng.randint(*roles_range)
    roles = {f"r{k}": [f"r{k}c{a}" for a in range(rng.randint(*cands_range))] for k in range(n)}
    names = list(roles)

    def table(i, j, high):
        return {a: {b: rng.randint(0, high) for b in roles[j]} for a in roles[i]}

    chain = [(names[k], names[k + 1]) for k in range(n - 1)]
    extra = [(names[i], names[j]) for i in range(n) for j in range(i + 2, n) if rng.random() < 0.4]
    edges = []
    for i, j in chain + extra:
        if rng.random() < 0.5:
            i, j = j, i
        edges.append({"roles": [i, j], "separation": table(i, j, 6)})
    pair_power = [{"roles": [j, i], "table": table(j, i, 3)} for i, j in chain if rng.random() < 0.4]
    conflicts = []
    for _ in range(rng.randint(0, 2)):
        members = rng.sample(names, rng.randint(2, n))
        conflicts.append([[r, rng.choice(roles[r])] for r in members])
    return {
        "roles": roles,
        "fidelity": {r: {c: rng.randint(0, 5) for c in roles[r]} for r in names},
        "power": {r: {c: rng.randint(0, 5) for c in roles[r]} for r in names},
        "power_constant": rng.randint(0, 5),
        "edges": edges,
        "pair_power": pair_power,
        "conflicts": conflicts,
    }


def random_budgets(rng, inst):
    vecs = [eo.evaluate(inst, mapping(inst, idx)).objectives for idx in all_indices(inst)]
    eps2 = rng.choice([None, rng.randint(min(v[1] for v in vecs), max(v[1] for v in vecs))])
    eps3 = rng.choice([None, rng.randint(min(v[2] for v in vecs), max(v[2] for v in vecs))])
    return eps2, eps3


class EnumerationBackend:
    """Solves a built model exactly by enumerating its integer points.

    For binary x the marginal rows force y = x*x, and the best z for x is F1,
    so enumerating integer_point over all assignments solves the MILP. Threshold
    models return the satisfying point with the lowest F1, which makes the
    binary search take extra steps. `script` maps (kind, level) to a callable
    that replaces the result.
    """

    def __init__(self, inst, script=None):
        self.inst = inst
        self.script = script or {}
        self.calls = []

    def __call__(self, m, time_limit):
        self.calls.append((m.kind, m.meta.get("level")))
        key = (m.kind, m.meta.get("level"))
        if key in self.script:
            return self.script[key](m)
        best = None
        for idx in all_indices(self.inst):
            vec = mp.integer_point(m, self.inst, idx)
            if not mp.point_satisfies(m, vec):
                continue
            if m.kind == "threshold":
                k = mp.objectives(self.inst, idx)[0]
            else:
                k = mp.model_value(m, vec)
            if best is None or k < best[0]:
                best = (k, vec)
        if best is None:
            return mp.RawSolve(mp.RAW_INFEASIBLE, "infeasible")
        fun = mp.model_value(m, best[1]) - m.c0
        return mp.RawSolve(mp.RAW_OPTIMAL, "optimal", best[1], fun, fun)


def scripted(inst, raw_factory):
    """Backend returning raw_factory(model) built from integer points."""
    def backend(m, time_limit):
        return raw_factory(m)
    return backend


# ---------------------------------------------------------------------------
# Formulation exactness at integer points (no SciPy)
# ---------------------------------------------------------------------------


class FormulationExactness(unittest.TestCase):
    SEEDS = range(150)

    def test_model_rows_match_oracle_at_every_assignment(self):
        for seed in self.SEEDS:
            rng = random.Random(seed)
            inst = eo.parse_instance(random_raw(rng))
            eps2, eps3 = random_budgets(rng, inst)
            levels = mp.separation_levels(inst)
            w2, w3 = rng.choice([(1, 0), (0, 1), (rng.randint(1, 4), rng.randint(1, 4))])
            min_f1 = rng.choice([None] + levels)
            sep = mp.build_separation_model(inst, eps2, eps3)
            cost = mp.build_cost_model(inst, w2, w3, eps2, eps3, min_f1)
            thresholds = {lv: mp.build_threshold_model(inst, lv, eps2, eps3) for lv in levels}
            for idx in all_indices(inst):
                ev = eo.evaluate(inst, mapping(inst, idx), eps2, eps3)
                f1, f2, f3 = ev.objectives
                ok = ev.admissible
                with self.subTest(seed=seed, idx=idx):
                    self.assertEqual(mp.objectives(inst, idx), ev.objectives)
                    vec = mp.integer_point(sep, inst, idx)
                    self.assertEqual(mp.point_satisfies(sep, vec), ok)
                    self.assertEqual(mp.model_value(sep, vec), -f1)
                    for lv, model in thresholds.items():
                        self.assertEqual(
                            mp.point_satisfies(model, mp.integer_point(model, inst, idx)),
                            ok and f1 >= lv)
                    vec = mp.integer_point(cost, inst, idx)
                    self.assertEqual(mp.point_satisfies(cost, vec),
                                     ok and (min_f1 is None or f1 >= min_f1))
                    self.assertEqual(mp.model_value(cost, vec), w2 * f2 + w3 * f3)

    def test_marginals_force_y_for_every_binary_x(self):
        # With x fixed and y >= 0, propagate the marginal rows: a row whose y
        # coefficients are positive with remaining upper limit 0 forces those y
        # to 0; an equality row with one unforced y fixes it. Every y must end
        # up forced to x_ia * x_jb.
        for seed in range(60):
            inst = eo.parse_instance(random_raw(random.Random(seed)))
            m = mp.build_separation_model(inst, eps3=10 ** 6)  # includes power pairs
            y_cols = set(m.y_index.values())
            for idx in all_indices(inst):
                x = mp.integer_point(m, inst, idx)
                forced = {}
                changed = True
                while changed:
                    changed = False
                    for row, lo, hi in m.rows:
                        ys = [c for c in row if c in y_cols]
                        if not ys or any(c not in y_cols and c not in m.x_index.values() for c in row):
                            continue
                        rest = sum(coef * x[c] for c, coef in row.items() if c not in y_cols)
                        free = [c for c in ys if c not in forced]
                        if not free:
                            continue
                        fixed = sum(row[c] * forced[c] for c in ys if c in forced)
                        if all(row[c] > 0 for c in free) and hi - rest - fixed <= 0:
                            for c in free:
                                forced[c] = 0.0
                            changed = True
                        elif len(free) == 1 and lo == hi:
                            forced[free[0]] = (hi - rest - fixed) / row[free[0]]
                            changed = True
                with self.subTest(seed=seed, idx=idx):
                    self.assertEqual(set(forced), y_cols)
                    for col in y_cols:
                        self.assertEqual(forced[col], x[col])

    def test_z_cannot_exceed_f1(self):
        inst = eo.load_instance(TIE_FIXTURE)
        m = mp.build_separation_model(inst)
        vec = mp.integer_point(m, inst, (1, 0))  # F1 = 3
        vec[m.z_col] = 3.5
        self.assertFalse(mp.point_satisfies(m, vec))

    def test_static_bounds_are_valid(self):
        for seed in self.SEEDS:
            inst = eo.parse_instance(random_raw(random.Random(seed)))
            upper = mp.static_separation_bound(inst)
            low = mp.static_cost_bound(inst, 2, 3)
            for idx in all_indices(inst):
                f1, f2, f3 = mp.objectives(inst, idx)
                self.assertLessEqual(f1, upper)
                self.assertGreaterEqual(2 * f2 + 3 * f3, low)

    def test_shared_conventions_with_oracle(self):
        self.assertEqual(mp.PAYOFF_ORDERS, eo.PAYOFF_ORDERS)


# ---------------------------------------------------------------------------
# Status, bound and gap handling with scripted solver results (no SciPy)
# ---------------------------------------------------------------------------


class StatusHandling(unittest.TestCase):
    def setUp(self):
        self.inst = eo.load_instance(TIE_FIXTURE)

    def sep(self, raw_factory, inst=None, **kw):
        inst = inst or self.inst
        return mp.maximize_separation_marginal(inst, backend=scripted(inst, raw_factory), **kw)

    def point(self, m, idx):
        return mp.integer_point(m, self.inst, idx)

    def test_optimal(self):
        r = self.sep(lambda m: mp.RawSolve(0, "", self.point(m, (0, 0)), -5.0, -5.0))
        self.assertEqual((r.status, r.incumbent, r.bound, r.gap_abs, r.gap_rel), (mp.OPTIMAL, 5, 5, 0, 0.0))
        self.assertEqual(r.assignment, ("a1", "b1"))

    def test_time_limit_with_incumbent_reports_gap(self):
        r = self.sep(lambda m: mp.RawSolve(1, "", self.point(m, (1, 0)), -3.0, -5.0))
        self.assertEqual((r.status, r.incumbent, r.bound, r.gap_abs), (mp.FEASIBLE, 3, 5, 2))
        self.assertAlmostEqual(r.gap_rel, 0.4)
        self.assertEqual((r.solves[0].raw_status, r.solves[0].status), (1, mp.FEASIBLE))
        self.assertFalse(any("reported optimal" in n for n in r.notes))
        # A time-limited incumbent whose bound closes the gap is certified.
        r = self.sep(lambda m: mp.RawSolve(1, "", self.point(m, (0, 0)), -5.0, -5.0))
        self.assertEqual((r.status, r.solves[0].status), (mp.OPTIMAL, mp.FEASIBLE))

    def test_time_limit_without_incumbent_is_unknown_not_infeasible(self):
        r = self.sep(lambda m: mp.RawSolve(1, "", None, None, -4.5))
        self.assertEqual((r.status, r.incumbent, r.bound, r.gap_abs), (mp.UNKNOWN, None, 3, None))

    def test_bound_rounding_guard(self):
        r = self.sep(lambda m: mp.RawSolve(0, "", self.point(m, (1, 0)), -3.0, -4.9999996))
        self.assertEqual((r.status, r.bound), (mp.FEASIBLE, 5))
        self.assertTrue(any("does not close" in n for n in r.notes))
        r = self.sep(lambda m: mp.RawSolve(1, "", self.point(m, (1, 0)), -3.0, -4.5))
        self.assertEqual((r.status, r.bound), (mp.OPTIMAL, 3))  # bound snaps to a level

    def test_inconsistent_bound_is_ignored(self):
        r = self.sep(lambda m: mp.RawSolve(0, "", self.point(m, (0, 0)), -5.0, -3.0))
        self.assertEqual((r.status, r.bound), (mp.OPTIMAL, 5))
        self.assertTrue(any("ignored" in n for n in r.notes))

    def test_infeasible_error_and_exception(self):
        self.assertEqual(self.sep(lambda m: mp.RawSolve(2)).status, mp.INFEASIBLE)
        for code in (3, 4, 99):
            self.assertEqual(self.sep(lambda m, c=code: mp.RawSolve(c)).status, mp.ERROR)
        self.assertEqual(self.sep(lambda m: mp.RawSolve(0, "", None)).status, mp.ERROR)

        def crash(m):
            raise RuntimeError("solver crashed")
        r = self.sep(crash)
        self.assertEqual(r.status, mp.ERROR)
        self.assertIn("solver crashed", r.solves[0].notes[0])

    def test_rejected_solutions(self):
        def fractional(m):
            vec = self.point(m, (0, 0))
            for (r, a), col in m.x_index.items():
                if r == 0:
                    vec[col] = 0.5
            return mp.RawSolve(0, "", vec, -5.0, -5.0)

        def two_selected(m):
            vec = self.point(m, (0, 0))
            vec[m.x_index[(0, 1)]] = 1.0
            return mp.RawSolve(0, "", vec, -5.0, -5.0)

        for factory in (fractional, two_selected, lambda m: mp.RawSolve(0, "", [0.0], 0.0, 0.0)):
            self.assertEqual(self.sep(factory).status, mp.NUMERICAL_FAILURE)
        # Rounded solution violating a budget the model was given.
        r = self.sep(lambda m: mp.RawSolve(0, "", self.point(m, (0, 0)), -5.0, -5.0), eps3=13)
        self.assertEqual(r.status, mp.NUMERICAL_FAILURE)
        # ... or a conflict.
        with open(TIE_FIXTURE, encoding="utf-8") as fh:
            data = json.load(fh)
        data["conflicts"] = [[["A", "a1"], ["B", "b1"]]]
        inst = eo.parse_instance(data)
        r = self.sep(lambda m: mp.RawSolve(0, "", mp.integer_point(m, inst, (0, 0)), -5.0, -5.0), inst=inst)
        self.assertEqual(r.status, mp.NUMERICAL_FAILURE)

    def test_near_binary_values_are_accepted(self):
        def near(m):
            vec = self.point(m, (0, 0))
            vec[m.x_index[(0, 0)]] = 1 - 5e-7
            vec[m.x_index[(0, 1)]] = 5e-7
            return mp.RawSolve(0, "", vec, -5.0, -5.0)
        self.assertEqual(self.sep(near).status, mp.OPTIMAL)

    def test_objective_mismatch_is_noted(self):
        r = self.sep(lambda m: mp.RawSolve(0, "", self.point(m, (0, 0)), -4.0, -5.0))
        self.assertEqual(r.incumbent, 5)  # evaluated value, not the solver's
        self.assertTrue(any("differs" in n for n in r.notes))

    def test_cost_bounds_and_gaps(self):
        def cost(raw_factory):
            return mp.minimize_cost(self.inst, 1, 1, backend=scripted(self.inst, raw_factory))
        r = cost(lambda m: mp.RawSolve(0, "", self.point(m, (0, 0)), 6.0, 6.0))
        self.assertEqual((r.status, r.incumbent, r.bound, r.gap_abs), (mp.OPTIMAL, 16, 16, 0))
        r = cost(lambda m: mp.RawSolve(1, "", self.point(m, (0, 1)), 7.0, 5.5))
        self.assertEqual((r.status, r.incumbent, r.bound, r.gap_abs), (mp.FEASIBLE, 17, 16, 1))
        self.assertAlmostEqual(r.gap_rel, 1 / 17)
        r = cost(lambda m: mp.RawSolve(1, "", None, None, None))
        self.assertEqual((r.status, r.bound), (mp.UNKNOWN, 15))  # static bound
        r = cost(lambda m: mp.RawSolve(0, "", self.point(m, (0, 0)), 6.0, 6.5))
        self.assertEqual((r.status, r.bound), (mp.FEASIBLE, 15))
        self.assertTrue(any("ignored" in n for n in r.notes))

    def test_time_limit_exhausted_skips_solver(self):
        backend = EnumerationBackend(self.inst)
        for fn in (mp.maximize_separation_marginal, mp.maximize_separation_threshold):
            r = fn(self.inst, time_limit=0, backend=backend)
            self.assertEqual((r.status, r.incumbent), (mp.UNKNOWN, None))
        self.assertEqual(backend.calls, [])

    def test_invalid_arguments(self):
        with self.assertRaises(ValueError):
            mp.epsilon_constraint(self.inst, w2=0, w3=1, backend=EnumerationBackend(self.inst))
        with self.assertRaises(ValueError):
            mp.minimize_cost(self.inst, 0, 0, backend=EnumerationBackend(self.inst))
        with self.assertRaises(ValueError):
            mp.maximize_separation_threshold(self.inst, eps2=1.5, backend=EnumerationBackend(self.inst))


# ---------------------------------------------------------------------------
# Binary search and epsilon-constraint orchestration (no SciPy)
# ---------------------------------------------------------------------------


class Orchestration(unittest.TestCase):
    def setUp(self):
        self.inst = eo.load_instance(TIE_FIXTURE)

    def test_binary_search_on_fixture(self):
        backend = EnumerationBackend(self.inst)
        r = mp.maximize_separation_threshold(self.inst, backend=backend)
        self.assertEqual((r.status, r.incumbent, r.bound, r.gap_abs), (mp.OPTIMAL, 5, 5, 0))
        self.assertEqual(backend.calls, [("threshold", 3), ("threshold", 5)])

    def test_unknown_level_stops_search_with_bounds(self):
        backend = EnumerationBackend(self.inst, {("threshold", 5): lambda m: mp.RawSolve(1)})
        r = mp.maximize_separation_threshold(self.inst, backend=backend)
        self.assertEqual((r.status, r.incumbent, r.bound, r.gap_abs), (mp.FEASIBLE, 3, 5, 2))
        e = mp.epsilon_constraint(self.inst, backend=backend)
        self.assertEqual((e.status, e.certified), (mp.FEASIBLE, False))
        self.assertGreaterEqual(e.objectives[0], 3)

    def test_infeasible_level_lowers_upper_bound(self):
        backend = EnumerationBackend(self.inst)
        r = mp.maximize_separation_threshold(self.inst, eps2=2, eps3=13, backend=backend)
        self.assertEqual((r.status, r.incumbent, r.bound), (mp.OPTIMAL, 3, 3))
        self.assertEqual(r.solves[-1].status, mp.INFEASIBLE)

    def test_infeasible_budgets(self):
        backend = EnumerationBackend(self.inst)
        for method in mp.METHODS:
            e = mp.epsilon_constraint(self.inst, eps3=12, method=method, backend=backend)
            self.assertEqual((e.status, e.stage2, e.assignment), (mp.INFEASIBLE, None, None))

    def test_randomized_against_oracle(self):
        for seed in range(200):
            rng = random.Random(1000 + seed)
            inst = eo.parse_instance(random_raw(rng))
            eps2, eps3 = random_budgets(rng, inst)
            w2, w3 = rng.randint(1, 4), rng.randint(1, 4)
            ref = eo.epsilon_constraint(inst, eps2, eps3, w2, w3)
            tied = {p.objectives for p in ref.points}
            for method in mp.METHODS:
                res = mp.epsilon_constraint(inst, eps2, eps3, w2, w3, method=method,
                                            backend=EnumerationBackend(inst))
                with self.subTest(seed=seed, method=method):
                    check_against_oracle(self, inst, res, ref, tied, w2, w3)

    def test_payoff_table_against_oracle(self):
        for seed in range(100):
            inst = eo.parse_instance(random_raw(random.Random(5000 + seed)))
            ref = eo.payoff_table(inst)
            for method in mp.METHODS:
                rows = mp.payoff_table(inst, method, backend=EnumerationBackend(inst))
                with self.subTest(seed=seed, method=method):
                    check_payoff(self, rows, ref)


def check_against_oracle(tc, inst, res, ref, tied, w2, w3):
    if ref.status == eo.INFEASIBLE:
        tc.assertEqual(res.status, mp.INFEASIBLE)
        tc.assertIsNone(res.assignment)
        return
    tc.assertEqual((res.status, res.certified), (mp.OPTIMAL, True))
    tc.assertEqual((res.stage1.incumbent, res.stage1.bound, res.stage1.gap_abs), (ref.z_star, ref.z_star, 0))
    tc.assertEqual((res.stage2.incumbent, res.stage2.bound, res.stage2.gap_abs), (ref.g_star, ref.g_star, 0))
    tc.assertIn(res.objectives, tied)
    ev = eo.evaluate(inst, dict(zip(inst.roles, res.assignment)))
    tc.assertTrue(ev.feasible)
    tc.assertEqual(ev.objectives, res.objectives)


def check_scalar_invariants(tc, inst, r):
    """Properties every ScalarResult must satisfy, whatever the solver did."""
    if r.incumbent is None:
        tc.assertIsNone(r.assignment)
        tc.assertNotEqual(r.status, mp.OPTIMAL)
        return
    ev = eo.evaluate(inst, dict(zip(inst.roles, r.assignment)))
    tc.assertTrue(ev.feasible)
    tc.assertEqual(ev.objectives, r.objectives)
    tc.assertIsNotNone(r.bound)
    tc.assertGreaterEqual(r.gap_abs, 0)
    tc.assertEqual(r.status == mp.OPTIMAL, r.gap_abs == 0)


def check_payoff(tc, rows, ref):
    if ref is None:
        tc.assertTrue(all(r.status == mp.INFEASIBLE for r in rows))
        tc.assertIsNone(mp.range_weights(rows))
        return
    tc.assertEqual([r.objectives for r in rows], [p.objectives for p in ref])
    tc.assertTrue(all(r.certified for r in rows))
    tc.assertEqual(mp.range_weights(rows), eo.range_weights(ref))


# ---------------------------------------------------------------------------
# Math 3B regression tests (no SciPy)
# ---------------------------------------------------------------------------


class Regressions(unittest.TestCase):
    def setUp(self):
        self.inst = eo.load_instance(TIE_FIXTURE)

    def sep(self, raw_factory):
        return mp.maximize_separation_marginal(self.inst, backend=scripted(self.inst, raw_factory))

    def test_non_finite_solution_values_are_rejected(self):
        # NaN compares false with every tolerance test, so it must be caught explicitly.
        for bad in (float("nan"), float("inf"), float("-inf")):
            for target in ("x_other", "y", "z"):
                def factory(m, bad=bad, target=target):
                    vec = mp.integer_point(m, self.inst, (0, 0))
                    col = {"x_other": m.x_index[(0, 1)], "y": next(iter(m.y_index.values())),
                           "z": m.z_col}[target]
                    vec[col] = bad
                    return mp.RawSolve(0, "", vec, -5.0, -5.0)
                with self.subTest(bad=bad, target=target):
                    r = self.sep(factory)
                    self.assertEqual((r.status, r.incumbent), (mp.NUMERICAL_FAILURE, None))

    def test_non_finite_bounds_and_objectives_are_ignored(self):
        for bad in (float("nan"), float("inf"), float("-inf")):
            with self.subTest(bad=bad):
                r = self.sep(lambda m, b=bad: mp.RawSolve(0, "", mp.integer_point(m, self.inst, (0, 0)), b, b))
                self.assertEqual((r.status, r.incumbent, r.bound), (mp.OPTIMAL, 5, 5))  # static bound
                self.assertTrue(any("non-finite" in n for n in r.notes))
                c = mp.minimize_cost(self.inst, 1, 1, backend=scripted(
                    self.inst, lambda m, b=bad: mp.RawSolve(0, "", mp.integer_point(m, self.inst, (0, 0)), b, b)))
                self.assertEqual((c.status, c.incumbent, c.bound), (mp.FEASIBLE, 16, 15))
                u = self.sep(lambda m, b=bad: mp.RawSolve(1, "", None, None, b))
                self.assertEqual((u.status, u.bound), (mp.UNKNOWN, 5))

    def test_highs_model_error_is_not_an_infeasibility_proof(self):
        # SciPy 1.15.3 maps HiGHS kModelError (2) and kInfeasible (8) both to status 2.
        infeasible = "The problem is infeasible. (HiGHS Status 8: model_status is Infeasible; primal_status is None)"
        self.assertEqual(mp._scipy_status(2, infeasible), 2)
        self.assertEqual(mp._scipy_status(2, "(HiGHS Status 2: model error)"), mp.RAW_OTHER)
        self.assertEqual(mp._scipy_status(2, "no HiGHS code"), mp.RAW_OTHER)
        self.assertEqual(mp._scipy_status(0, "(HiGHS Status 7: Optimal)"), 0)
        self.assertEqual(mp._scipy_status(1, "(HiGHS Status 13: Time limit reached)"), 1)

    def contradiction_instance(self):
        # Levels [1, 3, 5, 7, 9]; a5 (separation 9) is excluded by a conflict, so
        # the true optimum is 7 while the static upper bound is 9.
        return eo.parse_instance({
            "roles": {"A": ["a1", "a2", "a3", "a4", "a5"], "B": ["b1"]},
            "fidelity": {"A": {f"a{k}": 0 for k in range(1, 6)}, "B": {"b1": 0}},
            "power": {"A": {f"a{k}": 0 for k in range(1, 6)}, "B": {"b1": 0}},
            "edges": [{"roles": ["A", "B"], "separation": {f"a{k}": {"b1": 2 * k - 1} for k in range(1, 6)}}],
            "conflicts": [[["A", "a5"], ["B", "b1"]]],
        })

    def test_contradictory_threshold_results_do_not_produce_negative_gaps(self):
        inst = self.contradiction_instance()
        backend = EnumerationBackend(inst, {
            ("threshold", 5): lambda m: mp.RawSolve(mp.RAW_INFEASIBLE),  # false claim
            ("threshold", 3): lambda m: mp.RawSolve(0, "", mp.integer_point(m, inst, (3, 0)), 0.0, 0.0),
        })
        r = mp.maximize_separation_threshold(inst, backend=backend)
        self.assertEqual((r.status, r.incumbent, r.bound, r.gap_abs), (mp.FEASIBLE, 7, 9, 2))
        self.assertTrue(any("contradict" in n for n in r.notes))

    def test_honest_search_on_contradiction_instance(self):
        inst = self.contradiction_instance()
        r = mp.maximize_separation_threshold(inst, backend=EnumerationBackend(inst))
        self.assertEqual((r.status, r.incumbent, r.bound, r.gap_abs), (mp.OPTIMAL, 7, 7, 0))

    def test_later_infeasible_step_is_not_reported_as_infeasible(self):
        # The stage-1 incumbent satisfies every later constraint, so a later
        # INFEASIBLE result contradicts a verified solution.
        backend = EnumerationBackend(self.inst, {("cost", None): lambda m: mp.RawSolve(mp.RAW_INFEASIBLE)})
        row = mp.lexicographic_optimum(self.inst, (1, 2, 3), backend=backend)
        self.assertEqual((row.status, row.certified, row.objectives), (mp.ERROR, False, None))
        self.assertTrue(any("contradict" in n for n in row.notes))
        e = mp.epsilon_constraint(self.inst, backend=backend)
        self.assertEqual((e.status, e.certified), (mp.FEASIBLE, False))
        self.assertEqual(e.objectives[0], 5)
        self.assertTrue(any("contradict" in n for n in e.notes))


# ---------------------------------------------------------------------------
# Real MILP solves (SciPy / HiGHS)
# ---------------------------------------------------------------------------


@unittest.skipUnless(HAVE_SCIPY, "SciPy is not installed")
class SciPyCrossCheck(unittest.TestCase):
    TIME_LIMIT = 30.0

    def test_hand_fixture(self):
        inst = eo.load_instance(TIE_FIXTURE)
        for method in mp.METHODS:
            stage1 = mp.METHODS[method](inst, time_limit=self.TIME_LIMIT)
            self.assertEqual((stage1.status, stage1.incumbent, stage1.gap_abs), (mp.OPTIMAL, 5, 0))
            e = mp.epsilon_constraint(inst, w2=2, w3=1, method=method, time_limit=self.TIME_LIMIT)
            self.assertEqual((e.status, e.objectives, e.assignment), (mp.OPTIMAL, (5, 0, 16), ("a1", "b1")))
            e = mp.epsilon_constraint(inst, w2=1, w3=1, method=method, time_limit=self.TIME_LIMIT)
            self.assertIn(e.objectives, {(5, 0, 16), (5, 3, 13)})
            self.assertEqual(e.stage2.incumbent, 16)
            self.assertEqual(mp.epsilon_constraint(inst, eps3=13, method=method).objectives, (5, 3, 13))
            self.assertEqual(mp.epsilon_constraint(inst, eps3=12, method=method).status, mp.INFEASIBLE)
            rows = mp.payoff_table(inst, method, self.TIME_LIMIT)
            check_payoff(self, rows, eo.payoff_table(inst))
            self.assertEqual(mp.range_weights(rows), (3, 3))

    def test_randomized_against_oracle(self):
        for seed in range(150):
            rng = random.Random(20_000 + seed)
            inst = eo.parse_instance(random_raw(rng))
            eps2, eps3 = random_budgets(rng, inst)
            w2, w3 = rng.randint(1, 4), rng.randint(1, 4)
            ref = eo.epsilon_constraint(inst, eps2, eps3, w2, w3)
            tied = {p.objectives for p in ref.points}
            for method in mp.METHODS:
                res = mp.epsilon_constraint(inst, eps2, eps3, w2, w3, method=method,
                                            time_limit=self.TIME_LIMIT)
                with self.subTest(seed=seed, method=method):
                    check_against_oracle(self, inst, res, ref, tied, w2, w3)

    def test_front_points_recovered_exactly(self):
        # With budgets at a front point (z, a, b), stage 2 must return exactly it.
        for seed in range(40):
            inst = eo.parse_instance(random_raw(random.Random(30_000 + seed)))
            for point in eo.pareto_front(inst).points:
                _, a, b = point.objectives
                for method in mp.METHODS:
                    res = mp.epsilon_constraint(inst, a, b, method=method, time_limit=self.TIME_LIMIT)
                    with self.subTest(seed=seed, method=method, point=point.objectives):
                        self.assertTrue(res.certified)
                        self.assertEqual(res.objectives, point.objectives)

    def test_payoff_tables(self):
        for seed in range(60):
            inst = eo.parse_instance(random_raw(random.Random(40_000 + seed)))
            ref = eo.payoff_table(inst)
            for method in mp.METHODS:
                with self.subTest(seed=seed, method=method):
                    check_payoff(self, mp.payoff_table(inst, method, self.TIME_LIMIT), ref)

    def test_highs_options_and_status_codes(self):
        import warnings
        from scipy.optimize._highspy import _core
        highs = _core._Highs()
        for name, value in mp.HIGHS_VERBATIM_OPTIONS.items():
            status, default = highs.getOptionValue(name)  # unknown names are an error
            self.assertEqual(int(status), 0, name)
            self.assertLessEqual(value, default, name)  # never looser than HiGHS defaults
        self.assertEqual(int(_core.HighsModelStatus.kInfeasible), mp.HIGHS_INFEASIBLE)
        self.assertEqual(int(_core.HighsModelStatus.kModelError), 2)
        inst = eo.load_instance(TIE_FIXTURE)
        with warnings.catch_warnings():
            warnings.simplefilter("error")  # no option warning may leak
            for method in mp.METHODS:
                self.assertEqual(mp.epsilon_constraint(inst, method=method).status, mp.OPTIMAL)
            self.assertEqual(mp.epsilon_constraint(inst, eps3=12).status, mp.INFEASIBLE)

    def test_time_limited_results_are_consistent(self):
        # Outcomes depend on timing; the invariants below must hold for any outcome.
        inst = eo.parse_instance(random_raw(random.Random(3), (12, 12), (25, 25)))
        for time_limit in (0.02, 0.2):
            for method, fn in mp.METHODS.items():
                r = fn(inst, time_limit=time_limit)
                with self.subTest(time_limit=time_limit, method=method):
                    self.assertIn(r.status, (mp.OPTIMAL, mp.FEASIBLE, mp.UNKNOWN))
                    check_scalar_invariants(self, inst, r)
            c = mp.minimize_cost(inst, 1, 1, time_limit=time_limit)
            with self.subTest(time_limit=time_limit, method="cost"):
                self.assertIn(c.status, (mp.OPTIMAL, mp.FEASIBLE, mp.UNKNOWN))
                check_scalar_invariants(self, inst, c)

    def test_larger_instance_runtime(self):
        # 6 roles x 10 candidates (10^6 assignments): oracle versus both methods.
        inst = eo.parse_instance(random_raw(random.Random(7), (6, 6), (10, 10)))
        t0 = time.perf_counter()
        ref = eo.epsilon_constraint(inst, w2=1, w3=1)
        t_oracle = time.perf_counter() - t0
        for method in mp.METHODS:
            res = mp.epsilon_constraint(inst, w2=1, w3=1, method=method, time_limit=60.0)
            check_against_oracle(self, inst, res, ref, {p.objectives for p in ref.points}, 1, 1)
            print(f"\n[runtime] {method}: {res.runtime:.3f}s "
                  f"({len(res.stage1.solves) + len(res.stage2.solves)} solves); "
                  f"oracle: {t_oracle:.3f}s; assignments: {eo.count_assignments(inst)}")


if __name__ == "__main__":
    unittest.main()
