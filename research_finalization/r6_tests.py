"""Focused tests for the R6 completeness driver (CP-SAT environment). Small solver calls on a reduced instance."""
import json
import unittest
from pathlib import Path

from math13.cpsat_model import CERTIFIED, INFEASIBLE, Model
from math13.run_math13 import load_raw, reduce_instance
from research_finalization import r6_completeness as r6
from verification import enumeration_oracle as oracle

ROOT = Path(__file__).resolve().parents[1]
RES = json.loads((ROOT / "research_finalization" / "r6" / "completeness.json").read_text())


class QuerySemantics(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        raw = reduce_instance(load_raw("darkly-8"), 3)
        cls.M = Model(raw)
        cls.front = sorted({tuple(p.objectives) for p in oracle.pareto_front(cls.M.inst).points})

    def test_full_front_is_complete_over_full_domain(self):
        self.assertGreater(len(self.front), 2)
        self.assertEqual(self.M.find_uncovered(self.front, time_limit=20).status, INFEASIBLE)

    def test_dropping_a_member_gives_verified_counterexample_equal_or_dominated_by_it(self):
        for drop in (self.front[0], self.front[len(self.front) // 2]):
            rest = [v for v in self.front if v != drop]
            rec = self.M.find_uncovered(rest, time_limit=20)
            self.assertEqual(rec.status, CERTIFIED)
            self.assertTrue(r6.weakly_dominates(drop, rec.vector))
            self.assertFalse(any(r6.weakly_dominates(p, rec.vector) for p in rest))

    def test_equality_with_a_member_is_covered(self):
        # the only vector missed after dropping p is p itself or something p dominates; the full set never returns a member
        rec = self.M.find_uncovered(self.front, time_limit=20)
        self.assertNotEqual(rec.status, CERTIFIED)

    def test_weak_dominance_helper(self):
        self.assertTrue(r6.weakly_dominates((5, 1, 1), (5, 1, 1)))
        self.assertTrue(r6.weakly_dominates((5, 1, 1), (4, 2, 2)))
        self.assertFalse(r6.weakly_dominates((5, 2, 1), (4, 1, 2)))


class StoredResults(unittest.TestCase):
    def test_certificates(self):
        want = {"flatly-8": 1680, "lux-8": 1050}
        for cid, c in RES["instances"].items():
            self.assertEqual(c["vectors"], want[cid])
            self.assertEqual(c["witnesses_failing_two_evaluators"], 0)
            self.assertTrue(c["mutually_nondominated"])
            self.assertEqual(c["global_query"]["status"], INFEASIBLE)
            self.assertEqual(c["global_query"]["raw_statuses"], ["INFEASIBLE"])
            self.assertTrue(c["negative_control"]["pass"])
            self.assertTrue(c["independent_encoded_pareto_completeness"])


if __name__ == "__main__":
    unittest.main()
