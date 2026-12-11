"""Focused tests for Math 13 (CP-SAT cross-validation).

    PYTHONPATH=. math13/.venv/bin/python -B -m unittest math13.math13_tests -v
"""

from __future__ import annotations

import itertools
import json
import time
import unittest
from pathlib import Path
from unittest import mock

from ortools.sat.python import cp_model

from math13 import cpsat_model as cm
from math13.run_math13 import reduce_instance, synthetic
from verification import enumeration_oracle as oracle

ROOT = Path(__file__).resolve().parents[1]
TIE = json.loads((ROOT / "verification/fixtures/tie_instance.json").read_text())
RESULTS = ROOT / "math13/results/math13_results.json"


def front_vectors(raw):
    return [p.objectives for p in oracle.pareto_front(oracle.parse_instance(raw)).points]


class AgreementWithOracle(unittest.TestCase):
    def check(self, raw):
        M = cm.Model(raw, workers=4)
        inst = M.inst
        for order in itertools.permutations((1, 2, 3)):
            ref = oracle.lexicographic_optimum(inst, order)
            rec = M.lex_order(order)
            if ref is None:
                self.assertEqual(rec.status, cm.INFEASIBLE)
            else:
                self.assertEqual(rec.status, cm.CERTIFIED)
                self.assertEqual(rec.vector, ref.objectives)
        status, front, _ = M.pareto_front()
        self.assertEqual(status, cm.CERTIFIED)
        self.assertEqual(front, front_vectors(raw))
        table = oracle.payoff_table(inst)
        w = oracle.range_weights(table) if table else (1, 1)
        for eps2 in (None, 0, 5, 40):
            ref = oracle.epsilon_constraint(inst, eps2, None, *w)
            rec = M.epsilon_constraint(eps2, None, *w)
            if ref.status == oracle.INFEASIBLE:
                self.assertEqual(rec.status, cm.INFEASIBLE)
            else:
                self.assertEqual(rec.objective_values, [ref.z_star, ref.g_star])
                self.assertIn(rec.vector, {p.objectives for p in ref.points})

    def test_tie_fixture(self):
        self.check(TIE)

    def test_synthetic_feasible_infeasible_pair_power(self):
        # seed 1: pair power; seed 3: forced ties; seed 5: infeasible
        for seed in (1, 3, 5, 12):
            with self.subTest(seed=seed):
                self.check(synthetic(seed))
        self.assertEqual(front_vectors(synthetic(5)), [])

    def test_reduction_identity(self):
        raw = synthetic(7)
        k = max(len(v) for v in raw["roles"].values())
        self.assertEqual(front_vectors(reduce_instance(raw, k)), front_vectors(raw))


class CertificationRules(unittest.TestCase):
    def patched(self, forced_status):
        real = cm.Model._solve

        def fake(self, m, time_limit):
            solver, _ = real(self, m, time_limit)
            return solver, forced_status
        return mock.patch.object(cm.Model, "_solve", fake)

    def test_feasible_only_is_uncertified(self):
        with self.patched(cp_model.FEASIBLE):
            rec = cm.Model(TIE).lex_order((1, 2, 3))
        self.assertEqual(rec.status, cm.UNCERTIFIED)
        self.assertIsNotNone(rec.vector)      # incumbent still verified, but not certified

    def test_unknown_is_uncertified_not_infeasible(self):
        with self.patched(cp_model.UNKNOWN):
            rec = cm.Model(TIE).epsilon_constraint(None, None, 1, 1)
            dom = cm.Model(TIE).find_dominator((5, 0, 16))
        self.assertEqual(rec.status, cm.UNCERTIFIED)
        self.assertEqual(dom.status, cm.UNCERTIFIED)

    def test_expired_deadline_is_uncertified(self):
        rec = cm.Model(TIE).lex_order((1, 2, 3), deadline=time.perf_counter() - 1)
        self.assertEqual(rec.status, cm.UNCERTIFIED)


class Verification(unittest.TestCase):
    def setUp(self):
        self.inst = oracle.parse_instance(TIE)
        self.roles = list(TIE["roles"])

    def test_rejects_conflict_and_wrong_claims(self):
        conflict = dict(TIE["conflicts"][0]) if TIE.get("conflicts") else None
        if conflict:
            names = [conflict.get(r, TIE["roles"][r][0]) for r in self.roles]
            with self.assertRaises(cm.VerificationError):
                cm.verify_assignment(TIE, self.inst, names)
        good = oracle.pareto_front(self.inst).points[0]
        names = good.assignments[0]
        vec = cm.verify_assignment(TIE, self.inst, names, claimed=good.objectives)
        with self.assertRaises(cm.VerificationError):
            cm.verify_assignment(TIE, self.inst, names, claimed=(vec[0] + 1, vec[1], vec[2]))
        with self.assertRaises(cm.VerificationError):
            cm.verify_assignment(TIE, self.inst, names, eps2=vec[1] - 1)
        with self.assertRaises(cm.VerificationError):
            cm.verify_assignment(TIE, self.inst, ["nope"] * len(self.roles))

    def test_dominance_and_completeness_queries(self):
        M = cm.Model(TIE)
        front = front_vectors(TIE)
        for p in front:
            self.assertEqual(M.find_dominator(p).status, cm.INFEASIBLE)
            self.assertEqual(M.find_attainer(p).status, cm.CERTIFIED)
        worse = (front[0][0] - 1, front[0][1] + 1, front[0][2] + 1)
        self.assertEqual(M.find_dominator(worse).status, cm.CERTIFIED)
        self.assertEqual(M.find_uncovered(front).status, cm.INFEASIBLE)
        for k in range(len(front)):
            missing = front[:k] + front[k + 1:]
            rec = M.find_uncovered(missing)
            self.assertEqual(rec.status, cm.CERTIFIED)
            p, v = front[k], rec.vector   # any vector covered only by the dropped point
            self.assertTrue(p[0] >= v[0] and p[1] <= v[1] and p[2] <= v[2])


@unittest.skipUnless(RESULTS.exists(), "run math13.run_math13 first")
class StoredResults(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = json.loads(RESULTS.read_text())

    def test_budget_and_memory(self):
        meta = self.doc["meta"]
        self.assertTrue(meta["within_budget"])
        self.assertLess(meta["peak_rss_mb"], 8 * 1024)

    def test_small_instances_agree(self):
        for row in self.doc["small"]:
            self.assertEqual(row["mismatches"], [], row["instance"])
            self.assertEqual(row["uncertified"], 0, row["instance"])

    def test_main_instances_agree(self):
        for r in self.doc["main"]:
            self.assertTrue(all(p["agree"] for p in r["payoff"]), r["instance"])
            self.assertTrue(all(c["agree"] for c in r["cells"] if c["agree"] is not None), r["instance"])
            self.assertTrue(all(f["nondominated_proven"] for f in r["front"]), r["instance"])

    def test_darkly8_complete(self):
        d = self.doc["darkly8"]
        self.assertTrue(d["complete_certified"])
        self.assertEqual(d["attained"], 666)
        self.assertEqual(d["completeness_check"]["status"], "INFEASIBLE")
        self.assertTrue(d["self_enumeration"].get("all_in_math7_front", True))

    def test_stored_sets_sound(self):
        for r in self.doc["stored_sets"]:
            self.assertEqual(r["proven_nondominated"], r["points"], r["source"])
            self.assertTrue(r["mutually_nondominated"], r["source"])


if __name__ == "__main__":
    unittest.main()
