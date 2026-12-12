"""Focused tests for the R1 verification driver.

    PYTHONPATH=. math13/.venv/bin/python -B -m unittest research_finalization.finalization_tests -v
"""

from __future__ import annotations

import json
import unittest
from pathlib import Path
from unittest import mock

from math13.cpsat_model import CERTIFIED, INFEASIBLE, UNCERTIFIED, Model, SolveRecord
from research_finalization import verify_recovered as vr
from verification import enumeration_oracle as oracle

ROOT = Path(__file__).resolve().parents[1]
TIE = json.loads((ROOT / "verification/fixtures/tie_instance.json").read_text())
RESULTS = ROOT / "research_finalization/results/results.json"


def all_vectors(raw):
    inst = oracle.parse_instance(raw)
    out = {}
    import itertools
    for idx in itertools.product(*[range(len(inst.candidates[r])) for r in range(len(inst.roles))]):
        names = tuple(inst.candidates[r][a] for r, a in enumerate(idx))
        ev = oracle.evaluate(inst, dict(zip(inst.roles, names)))
        if ev.feasible:
            out.setdefault(ev.objectives, names)
    return out


class VectorDiff(unittest.TestCase):
    def test_added_removed_and_witness_change(self):
        o = [((1, 2, 3), ("a",)), ((4, 5, 6), ("b",)), ((7, 8, 9), ("c",))]
        r = [((1, 2, 3), ("a",)), ((7, 8, 9), ("z",)), ((9, 9, 9), ("d",)), ((8, 8, 8), ("e",))]
        d = vr.vector_diff(o, r)
        self.assertEqual(d["added"], [(8, 8, 8), (9, 9, 9)])
        self.assertEqual(d["removed"], [(4, 5, 6)])        # a "strict superset" is not assumed
        self.assertEqual(d["witness_changed"], [(7, 8, 9)])
        self.assertEqual(d["common"], 2)

    def test_duplicate_vectors_are_detected(self):
        d = vr.vector_diff([((1, 1, 1), ("a",))], [((1, 1, 1), ("a",)), ((1, 1, 1), ("b",))])
        self.assertEqual((d["recovered_points"], d["recovered_distinct"]), (2, 1))


class Classification(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.M = Model(TIE, workers=2)
        cls.vecs = all_vectors(TIE)
        cls.front = {v for v in cls.vecs if not any(oracle.dominates(u, v) for u in cls.vecs)}

    def test_agrees_with_oracle_on_every_feasible_vector(self):
        for v, names in self.vecs.items():
            r = vr.classify(TIE, self.M, v, names, per_call=5)
            self.assertTrue(r["witness_verified"] and r["attained"], v)
            if v in self.front:
                self.assertTrue(r["nondominated_proven"] and r["verified"] and not r["dominated"], v)
            else:
                self.assertTrue(r["dominated"] and not r["verified"] and not r["nondominated_proven"], v)
                self.assertTrue(oracle.dominates(tuple(r["dominator_vector"]), v))

    def test_wrong_witness_is_not_verified(self):
        v = sorted(self.front)[0]
        wrong = next(n for u, n in self.vecs.items() if u != v)
        r = vr.classify(TIE, self.M, v, wrong, per_call=5)
        self.assertFalse(r["witness_verified"])
        self.assertFalse(r["verified"])

    def test_unattainable_vector_is_reported_separately(self):
        v = sorted(self.front)[0]
        bad = (v[0] + 1000, v[1], v[2])
        r = vr.classify(TIE, self.M, bad, self.vecs[v], per_call=5)
        self.assertFalse(r["attained"])
        self.assertEqual(r["attainer_status"], INFEASIBLE)
        self.assertFalse(r["verified"])

    def test_unknown_results_are_never_counted_as_verified(self):
        v = sorted(self.front)[0]
        unk = SolveRecord(UNCERTIFIED, raw_statuses=["UNKNOWN"])
        with mock.patch.object(Model, "_feasibility", return_value=unk):
            r = vr.classify(TIE, self.M, v, self.vecs[v], per_call=0.1)
        self.assertTrue(r["unresolved"])
        self.assertFalse(r["attained"] or r["nondominated_proven"] or r["verified"])
        s = vr.summarize([r])
        self.assertEqual((s["unresolved"], s["fully_verified"]), (1, 0))

    def test_exhausted_budget_is_unresolved(self):
        import time
        v = sorted(self.front)[0]
        r = vr.classify(TIE, self.M, v, self.vecs[v], per_call=5, deadline=time.perf_counter() - 1)
        self.assertTrue(r["unresolved"])
        self.assertFalse(r["verified"])


class OutputGuard(unittest.TestCase):
    def test_refuses_to_write_inside_accepted_directories(self):
        for d in ("math10b/state", "math13/results", "paper/evidence"):
            with self.assertRaises(SystemExit):
                vr.main(["--out", str(ROOT / d / "x")])


class StoredResults(unittest.TestCase):
    @unittest.skipUnless(RESULTS.exists(), "results not generated")
    def test_counts_and_status_accounting(self):
        d = json.loads(RESULTS.read_text())
        t = d["totals"]
        self.assertEqual((t["added_expected"], t["added_actual"], t["removed_actual"]), (296, 296, 0))
        self.assertEqual(t["checked"], t["added_actual"])
        for e in d["added_representatives"].values():
            self.assertTrue(e["matches_expected"])
            s = e["summary"]
            self.assertLessEqual(s["fully_verified"], min(s["attained"], s["nondominated_proven"], s["witness_verified"]))
        c = d["controls"]["reduced_oracle"]
        self.assertEqual(c["mismatches"], 0)
        self.assertGreater(c["dominated_checked"], 0)
        g = d["controls"]["degraded_real"]
        self.assertEqual(g["detected_dominated"], g["cases"])


if __name__ == "__main__":
    unittest.main()
