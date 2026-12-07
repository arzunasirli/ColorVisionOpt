"""Tests for the enumeration oracle (standard library unittest).

Run from the repository root:
    python3 -B -m unittest discover -s verification -p "oracle_tests.py" -v
"""

from __future__ import annotations

import copy
import itertools
import json
import os
import random
import subprocess
import sys
import unittest

import enumeration_oracle as eo

HERE = os.path.dirname(os.path.abspath(__file__))
TIE_FIXTURE = os.path.join(HERE, "fixtures", "tie_instance.json")
ORACLE_SCRIPT = os.path.join(HERE, "enumeration_oracle.py")

# Hand-computed values for fixtures/tie_instance.json:
#   (a1, b1): F1 = 5, F2 = 0, F3 = 10 + 4 + 2 = 16
#   (a1, b2): F1 = 5, F2 = 1, F3 = 16   dominated by (a1, b1)
#   (a2, b1): F1 = 3, F2 = 2, F3 = 10 + 1 + 2 = 13
#   (a2, b2): F1 = 5, F2 = 3, F3 = 13
TIE_VECTORS = {
    ("a1", "b1"): (5, 0, 16),
    ("a1", "b2"): (5, 1, 16),
    ("a2", "b1"): (3, 2, 13),
    ("a2", "b2"): (5, 3, 13),
}
TIE_FRONT = [(5, 0, 16), (5, 3, 13), (3, 2, 13)]


def load_tie_raw() -> dict:
    with open(TIE_FIXTURE, encoding="utf-8") as handle:
        return json.load(handle)


def vectors(points) -> list:
    return [p.objectives for p in points]


def minimal_raw(roles: dict, sep_value: int = 0) -> dict:
    """Instance with zero tables and one edge between the first two roles."""
    names = list(roles)
    zero = {r: {c: 0 for c in roles[r]} for r in names}
    return {
        "roles": roles,
        "fidelity": zero,
        "power": copy.deepcopy(zero),
        "edges": [{
            "roles": names[:2],
            "separation": {a: {b: sep_value for b in roles[names[1]]} for a in roles[names[0]]},
        }],
    }


# ---------------------------------------------------------------------------
# Independent naive reference, computed directly from the raw dictionaries
# ---------------------------------------------------------------------------


def naive_vectors(raw: dict, eps2=None, eps3=None) -> dict:
    roles = list(raw["roles"])
    found: dict = {}
    for combo in itertools.product(*(raw["roles"][r] for r in roles)):
        x = dict(zip(roles, combo))
        if any(all(x[r] == c for r, c in conf) for conf in raw.get("conflicts", [])):
            continue
        f1 = min(e["separation"][x[e["roles"][0]]][x[e["roles"][1]]] for e in raw["edges"])
        f2 = sum(raw["fidelity"][r][x[r]] for r in roles)
        f3 = raw.get("power_constant", 0) + sum(raw["power"][r][x[r]] for r in roles)
        f3 += sum(t["table"][x[t["roles"][0]]][x[t["roles"][1]]] for t in raw.get("pair_power", []))
        if (eps2 is not None and f2 > eps2) or (eps3 is not None and f3 > eps3):
            continue
        found.setdefault((f1, f2, f3), set()).add(combo)
    return found


def naive_front(vecs) -> set:
    def better(u, v):
        return u != v and u[0] >= v[0] and u[1] <= v[1] and u[2] <= v[2]
    return {v for v in vecs if not any(better(u, v) for u in vecs)}


def random_raw(rng: random.Random) -> dict:
    n = rng.randint(2, 4)
    roles = {f"r{k}": [f"r{k}c{a}" for a in range(rng.randint(1, 3))] for k in range(n)}
    names = list(roles)

    def table(i, j, high):
        return {a: {b: rng.randint(0, high) for b in roles[j]} for a in roles[i]}

    chain = [(names[k], names[k + 1]) for k in range(n - 1)]
    extra = [(names[i], names[j]) for i in range(n) for j in range(i + 2, n) if rng.random() < 0.4]
    edges = []
    for i, j in chain + extra:
        if rng.random() < 0.5:  # exercise both orientations
            i, j = j, i
        edges.append({"roles": [i, j], "separation": table(i, j, 4)})
    pair_power = [{"roles": [j, i], "table": table(j, i, 2)} for i, j in chain if rng.random() < 0.3]
    conflicts = []
    for _ in range(rng.randint(0, 2)):
        members = rng.sample(names, rng.randint(2, n))
        conflicts.append([[r, rng.choice(roles[r])] for r in members])
    return {
        "roles": roles,
        "fidelity": {r: {c: rng.randint(0, 3) for c in roles[r]} for r in names},
        "power": {r: {c: rng.randint(0, 3) for c in roles[r]} for r in names},
        "power_constant": rng.randint(0, 5),
        "edges": edges,
        "pair_power": pair_power,
        "conflicts": conflicts,
    }


# ---------------------------------------------------------------------------
# Hand-computed cases
# ---------------------------------------------------------------------------


class TiesAndDominance(unittest.TestCase):
    def setUp(self):
        self.inst = eo.load_instance(TIE_FIXTURE)

    def test_objectives_match_hand_computation(self):
        for (a, b), vec in TIE_VECTORS.items():
            ev = eo.evaluate(self.inst, {"A": a, "B": b})
            self.assertTrue(ev.feasible)
            self.assertEqual(ev.objectives, vec)

    def test_front_excludes_dominated_assignment(self):
        front = eo.pareto_front(self.inst)
        self.assertEqual(vectors(front.points), TIE_FRONT)
        self.assertEqual((front.total_assignments, front.hard_feasible, front.admissible), (4, 4, 4))
        self.assertNotIn((5, 1, 16), vectors(front.points))
        self.assertTrue(eo.dominates((5, 0, 16), (5, 1, 16)))

    def test_stage1_alone_can_return_dominated_solution(self):
        result = eo.maximize_separation(self.inst)
        self.assertEqual((result.status, result.z_star), (eo.OPTIMAL, 5))
        self.assertEqual(vectors(result.points), [(5, 0, 16), (5, 1, 16), (5, 3, 13)])

    def test_stage2_tie_returns_every_tied_vector(self):
        # G = F2 + F3: 16, 17 and 16 for the three F1 = 5 vectors.
        result = eo.epsilon_constraint(self.inst, w2=1, w3=1)
        self.assertEqual((result.z_star, result.g_star), (5, 16))
        self.assertEqual(vectors(result.points), [(5, 0, 16), (5, 3, 13)])
        for vec in vectors(result.points):
            self.assertIn(vec, TIE_FRONT)

    def test_stage2_unique_with_unequal_weights(self):
        # G = 2*F2 + F3: 16, 18 and 19.
        result = eo.epsilon_constraint(self.inst, w2=2, w3=1)
        self.assertEqual(result.g_star, 16)
        self.assertEqual(vectors(result.points), [(5, 0, 16)])
        self.assertEqual(result.points[0].assignments, (("a1", "b1"),))

    def test_payoff_table_and_range_weights(self):
        table = eo.payoff_table(self.inst)
        self.assertEqual(vectors(table), [(5, 0, 16), (5, 0, 16), (5, 3, 13)])
        self.assertEqual(eo.range_weights(table), (3, 3))

    def test_dominance_semantics(self):
        self.assertFalse(eo.dominates((5, 0, 16), (5, 0, 16)))  # equal vectors
        self.assertFalse(eo.dominates((5, 3, 13), (3, 2, 13)))  # incomparable
        self.assertFalse(eo.dominates((3, 2, 13), (5, 3, 13)))
        self.assertTrue(eo.dominates((6, 0, 0), (5, 0, 0)))
        self.assertTrue(eo.dominates((5, 0, 0), (5, 0, 1)))

    def test_edge_orientation_does_not_change_results(self):
        raw = load_tie_raw()
        sep = raw["edges"][0]["separation"]
        raw["edges"][0] = {
            "roles": ["B", "A"],
            "separation": {b: {a: sep[a][b] for a in sep} for b in ("b1", "b2")},
        }
        self.assertEqual(vectors(eo.pareto_front(eo.parse_instance(raw)).points), TIE_FRONT)


class Budgets(unittest.TestCase):
    def setUp(self):
        self.inst = eo.load_instance(TIE_FIXTURE)

    def test_budget_equality_is_admissible(self):
        result = eo.epsilon_constraint(self.inst, eps3=13)
        self.assertEqual((result.status, result.z_star), (eo.OPTIMAL, 5))
        self.assertEqual(vectors(result.points), [(5, 3, 13)])

    def test_both_budgets_at_equality(self):
        result = eo.epsilon_constraint(self.inst, eps2=2, eps3=13)
        self.assertEqual(result.z_star, 3)
        self.assertEqual(vectors(result.points), [(3, 2, 13)])

    def test_budget_one_below_is_infeasible(self):
        for eps2, eps3 in ((None, 12), (1, 13)):
            result = eo.epsilon_constraint(self.inst, eps2=eps2, eps3=eps3)
            self.assertEqual(result.status, eo.INFEASIBLE)
            self.assertIsNone(result.z_star)
            front = eo.pareto_front(self.inst, eps2, eps3)
            self.assertEqual((front.points, front.hard_feasible, front.admissible), ((), 4, 0))

    def test_budgeted_front(self):
        front = eo.pareto_front(self.inst, eps2=2)
        self.assertEqual(vectors(front.points), [(5, 0, 16), (3, 2, 13)])
        self.assertEqual(front.admissible, 3)

    def test_invalid_budget_and_weight_types(self):
        for bad in (1.0, True, "3"):
            with self.assertRaises(ValueError):
                eo.pareto_front(self.inst, eps2=bad)
        for w2, w3 in ((0, 1), (1, -1), (1.5, 1), (True, 1)):
            with self.assertRaises(ValueError):
                eo.epsilon_constraint(self.inst, w2=w2, w3=w3)


class Infeasibility(unittest.TestCase):
    def test_all_assignments_conflicted(self):
        raw = minimal_raw({"A": ["a1"], "B": ["b1", "b2"]})
        raw["conflicts"] = [[["A", "a1"], ["B", "b1"]], [["B", "b2"], ["A", "a1"]]]
        inst = eo.parse_instance(raw)
        front = eo.pareto_front(inst)
        self.assertEqual((front.points, front.total_assignments, front.hard_feasible), ((), 2, 0))
        self.assertEqual(eo.maximize_separation(inst).status, eo.INFEASIBLE)
        self.assertEqual(eo.epsilon_constraint(inst).status, eo.INFEASIBLE)
        self.assertIsNone(eo.payoff_table(inst))
        self.assertIsNone(eo.lexicographic_optimum(inst, (2, 1, 3)))

    def test_ternary_conflict_removes_only_that_tuple(self):
        raw = minimal_raw({"X": ["x1", "x2"], "Y": ["y1", "y2"], "Z": ["z1", "z2"]})
        raw["conflicts"] = [[["X", "x1"], ["Y", "y1"], ["Z", "z1"]]]
        inst = eo.parse_instance(raw)
        self.assertEqual(eo.pareto_front(inst).hard_feasible, 7)
        self.assertFalse(eo.evaluate(inst, {"X": "x1", "Y": "y1", "Z": "z1"}).feasible)
        self.assertTrue(eo.evaluate(inst, {"X": "x1", "Y": "y1", "Z": "z2"}).feasible)


class Evaluation(unittest.TestCase):
    def setUp(self):
        self.inst = eo.load_instance(TIE_FIXTURE)

    def test_original_palette_outside_domain(self):
        ev = eo.evaluate(self.inst, {"A": "a1", "B": "original"})
        self.assertFalse(ev.feasible)
        self.assertIsNone(ev.objectives)
        self.assertTrue(any("outside the domain" in v for v in ev.violations))

    def test_missing_and_unknown_roles(self):
        ev = eo.evaluate(self.inst, {"A": "a1", "C": "c1"})
        self.assertIsNone(ev.objectives)
        self.assertTrue(any("missing role 'B'" in v for v in ev.violations))
        self.assertTrue(any("unknown role 'C'" in v for v in ev.violations))

    def test_conflict_reported_with_objectives(self):
        raw = load_tie_raw()
        raw["conflicts"] = [[["A", "a2"], ["B", "b2"]]]
        ev = eo.evaluate(eo.parse_instance(raw), {"A": "a2", "B": "b2"})
        self.assertFalse(ev.feasible)
        self.assertEqual(ev.objectives, (5, 3, 13))
        self.assertEqual(len(ev.violations), 1)

    def test_budget_violation_is_separate(self):
        ev = eo.evaluate(self.inst, {"A": "a1", "B": "b1"}, eps3=15)
        self.assertTrue(ev.feasible)
        self.assertFalse(ev.admissible)
        self.assertEqual(ev.budget_violations, ("F3=16 > eps3=15",))
        self.assertTrue(eo.evaluate(self.inst, {"A": "a1", "B": "b1"}, eps3=16).admissible)

    def test_pair_power_term(self):
        raw = minimal_raw({"P": ["p1", "p2"], "Q": ["q1"]}, sep_value=1)
        raw["power"]["P"] = {"p1": 1, "p2": 2}
        raw["pair_power"] = [{"roles": ["Q", "P"], "table": {"q1": {"p1": 10, "p2": 0}}}]
        inst = eo.parse_instance(raw)
        self.assertEqual(eo.evaluate(inst, {"P": "p1", "Q": "q1"}).objectives, (1, 0, 11))
        self.assertEqual(eo.evaluate(inst, {"P": "p2", "Q": "q1"}).objectives, (1, 0, 2))


class Validation(unittest.TestCase):
    def assertRejected(self, raw):
        with self.assertRaises(eo.InstanceError):
            eo.parse_instance(raw)

    def test_non_integer_values(self):
        for bad in (1.0, True, "1", None):
            raw = load_tie_raw()
            raw["fidelity"]["A"]["a1"] = bad
            self.assertRejected(raw)
        raw = load_tie_raw()
        raw["edges"][0]["separation"]["a1"]["b1"] = 0.5
        self.assertRejected(raw)

    def test_missing_or_extra_table_entries(self):
        raw = load_tie_raw()
        del raw["edges"][0]["separation"]["a2"]["b2"]
        self.assertRejected(raw)
        raw = load_tie_raw()
        raw["power"]["B"]["b3"] = 1
        self.assertRejected(raw)

    def test_structural_errors(self):
        cases = []
        raw = load_tie_raw()
        raw["edges"].append({"roles": ["B", "A"], "separation": {"b1": {"a1": 0, "a2": 0}, "b2": {"a1": 0, "a2": 0}}})
        cases.append(raw)  # duplicate edge in reverse orientation
        raw = load_tie_raw()
        raw["edges"] = []
        cases.append(raw)
        raw = load_tie_raw()
        raw["conflict"] = []
        cases.append(raw)  # misspelled key
        raw = load_tie_raw()
        raw["conflicts"] = [[["A", "a9"], ["B", "b1"]]]
        cases.append(raw)
        raw = load_tie_raw()
        raw["conflicts"] = [[["A", "a1"]]]
        cases.append(raw)
        raw = load_tie_raw()
        raw["conflicts"] = [[["A", "a1"], ["A", "a2"]]]
        cases.append(raw)
        raw = load_tie_raw()
        raw["roles"]["A"] = ["a1", "a1"]
        cases.append(raw)
        for raw in cases:
            self.assertRejected(raw)

    def test_duplicate_json_keys(self):
        text = json.dumps(load_tie_raw()).replace('"power_constant": 10', '"power_constant": 10, "power_constant": 11')
        with self.assertRaises(eo.InstanceError):
            eo.loads_instance(text)


class EnumerationCap(unittest.TestCase):
    def test_over_cap_raises_before_enumeration(self):
        inst = eo.parse_instance(minimal_raw({f"r{k}": ["c0", "c1"] for k in range(20)}))
        self.assertEqual(eo.count_assignments(inst), 2 ** 20)
        for call in (
            lambda: eo.pareto_front(inst),
            lambda: eo.maximize_separation(inst),
            lambda: eo.epsilon_constraint(inst),
            lambda: eo.payoff_table(inst),
        ):
            with self.assertRaises(eo.EnumerationLimitError):
                call()

    def test_exactly_at_cap_is_allowed(self):
        inst = eo.parse_instance(minimal_raw({f"r{k}": [f"c{a}" for a in range(10)] for k in range(6)}))
        self.assertEqual(eo.check_enumeration_size(inst), 1_000_000)

    def test_cap_cannot_be_raised(self):
        inst = eo.load_instance(TIE_FIXTURE)
        with self.assertRaises(ValueError):
            eo.check_enumeration_size(inst, limit=eo.MAX_ASSIGNMENTS + 1)


# ---------------------------------------------------------------------------
# Randomized cross-checks against the naive reference
# ---------------------------------------------------------------------------


class RandomizedCrossCheck(unittest.TestCase):
    SEEDS = range(300)

    def test_front_matches_naive_reference(self):
        for seed in self.SEEDS:
            raw = random_raw(random.Random(seed))
            inst = eo.parse_instance(raw)
            expected = naive_vectors(raw)
            front = eo.pareto_front(inst)
            got = {p.objectives: set(p.assignments) for p in front.points}
            with self.subTest(seed=seed):
                self.assertEqual(set(got), naive_front(expected))
                for vec, witnesses in got.items():
                    self.assertEqual(witnesses, expected[vec])
                self.assertEqual(front.hard_feasible, sum(len(w) for w in expected.values()))

    def test_full_epsilon_grid_recovers_exact_front(self):
        # For each front point (z, a, b), the cell (a, b) returns exactly that
        # vector, so this grid must reproduce the whole front.
        for seed in self.SEEDS:
            rng = random.Random(seed)
            raw = random_raw(rng)
            inst = eo.parse_instance(raw)
            front = naive_front(naive_vectors(raw))
            eps2_values = sorted({v[1] for v in front}) + [None]
            eps3_values = sorted({v[2] for v in front}) + [None]
            w2, w3 = rng.randint(1, 3), rng.randint(1, 3)
            swept = eo.epsilon_sweep(inst, eps2_values, eps3_values, w2, w3)
            with self.subTest(seed=seed):
                self.assertEqual(set(vectors(swept)), front)

    def test_budgeted_solutions_are_pareto_optimal(self):
        for seed in self.SEEDS:
            rng = random.Random(10_000 + seed)
            raw = random_raw(rng)
            inst = eo.parse_instance(raw)
            all_vecs = naive_vectors(raw)
            unbudgeted_front = naive_front(all_vecs)
            if all_vecs:
                eps2 = rng.randint(min(v[1] for v in all_vecs), max(v[1] for v in all_vecs))
                eps3 = rng.randint(min(v[2] for v in all_vecs), max(v[2] for v in all_vecs))
            else:
                eps2 = eps3 = 0
            admissible = naive_vectors(raw, eps2, eps3)
            w2, w3 = rng.randint(1, 3), rng.randint(1, 3)
            result = eo.epsilon_constraint(inst, eps2, eps3, w2, w3)
            budget_front = eo.pareto_front(inst, eps2, eps3)
            with self.subTest(seed=seed):
                self.assertEqual(set(vectors(budget_front.points)), naive_front(admissible))
                if not admissible:
                    self.assertEqual(result.status, eo.INFEASIBLE)
                    continue
                z = max(v[0] for v in admissible)
                g = min(w2 * v[1] + w3 * v[2] for v in admissible if v[0] == z)
                tied = {v for v in admissible if v[0] == z and w2 * v[1] + w3 * v[2] == g}
                self.assertEqual((result.status, result.z_star, result.g_star), (eo.OPTIMAL, z, g))
                self.assertEqual(set(vectors(result.points)), tied)
                for vec in tied:
                    self.assertIn(vec, unbudgeted_front)


class CommandLine(unittest.TestCase):
    def test_cli_on_fixture(self):
        completed = subprocess.run(
            [sys.executable, "-B", ORACLE_SCRIPT, TIE_FIXTURE, "--eps3", "13"],
            capture_output=True, text=True, check=True,
        )
        out = json.loads(completed.stdout)
        self.assertEqual(out["assignment_count"], 4)
        self.assertEqual(out["admissible_count"], 2)
        self.assertEqual(out["weights"], {"w2": 3, "w3": 3})
        self.assertEqual(out["epsilon_constraint"]["z_star"], 5)
        self.assertEqual(out["epsilon_constraint"]["points"][0]["assignments"], [{"A": "a2", "B": "b2"}])
        self.assertEqual(
            [p["objectives"] for p in out["pareto_front"]],
            [{"F1": 5, "F2": 3, "F3": 13}, {"F1": 3, "F2": 2, "F3": 13}],
        )

    def test_cli_rejects_invalid_instance(self):
        completed = subprocess.run(
            [sys.executable, "-B", ORACLE_SCRIPT, os.path.join(HERE, "missing.json")],
            capture_output=True, text=True,
        )
        self.assertEqual(completed.returncode, 2)
        self.assertIn("error:", completed.stderr)


if __name__ == "__main__":
    unittest.main()
