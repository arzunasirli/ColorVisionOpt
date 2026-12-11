"""Focused tests for Math 13B.

    PYTHONPATH=. math13/.venv/bin/python -B -m unittest math13b.math13b_tests -v
"""

from __future__ import annotations

import itertools
import json
import random
import time
import unittest
from fractions import Fraction
from pathlib import Path

from math13.cpsat_model import CERTIFIED, INFEASIBLE, Model
from math13.run_math13 import reduce_instance
from math13b import coverage as cv
from verification import enumeration_oracle as oracle

ROOT = Path(__file__).resolve().parents[1]
INPUTS = ROOT / "math13b/results/inputs.json"
RESULTS = ROOT / "math13b/results/coverage_results.json"


def all_vectors(raw):
    inst = oracle.parse_instance(raw)
    return {v for _, v in oracle._hard_feasible(inst)}


@unittest.skipUnless(INPUTS.exists(), "run math13b.extract_inputs first")
class AgainstEnumeration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inp = cv.load_inputs()

    def test_threshold_matches_covers(self):
        lv = self.inp["levels_raw"]["darkly-8"]
        for name, tol in self.inp["tolerances"].items():
            for r1 in range(0, len(lv), 37):
                t = cv.sep_threshold(lv, r1, tol["eps1"])
                for k in range(len(lv)):
                    self.assertEqual(k <= t, lv[r1] >= lv[k] - tol["eps1"], (name, r1, k))

    def test_raw_cut_is_conservative_superset(self):
        """Any y raw-uncovered (for some unrounded values within the bounds) passes the integer cut."""
        tol = self.inp["tolerances"]["fine"]
        r = (10, 5_000_000, 4_000)
        c2, c3 = cv.raw_cut(r, tol, self.inp)
        a2 = Fraction(repr(tol["eps2"])) * 10**6
        a3 = Fraction(repr(tol["eps3"])) * self.inp["Q"] / Fraction(repr(self.inp["P_REF"]))
        for y2 in range(r[1] - 100_020, r[1] - 99_970):
            worst = Fraction(y2) - Fraction(11, 2) < Fraction(r[1]) + Fraction(11, 2) - a2   # extreme rounding
            self.assertEqual(worst, y2 <= c2, y2)
        for y3 in range(r[2] - 1_810, r[2] - 1_770):
            worst = Fraction(y3) - 6 < Fraction(r[2]) + 6 - a3
            self.assertEqual(worst, y3 <= c3, y3)
        # the raw cut is never tighter than the encoded cut
        self.assertGreaterEqual(c2, r[1] - tol["E2"] - 1)
        self.assertGreaterEqual(c3, r[2] - tol["E3"] - 1)

    def test_find_uncovered_matches_exhaustive(self):
        rng = random.Random(13)
        for theme in ("darkly", "flatly", "lux"):
            raw = reduce_instance(json.loads((ROOT / f"triobjective/instances/{theme}-8.json").read_text()), 2)
            lv = self.inp["levels_raw"][f"{theme}-8"]
            Y = sorted(all_vectors(raw))
            front = [p.objectives for p in oracle.pareto_front(oracle.parse_instance(raw)).points]
            model = Model(raw, workers=4)
            for tname, tol in self.inp["tolerances"].items():
                for trial in range(4):
                    reps = front if trial == 0 else rng.sample(front, rng.randint(1, max(1, len(front) // 3)))
                    for mode in ("encoded", "raw"):
                        cl = cv.cuts(reps, lv, tol, self.inp, mode)
                        truth = [y for y in Y if all(y[0] >= t + 1 or y[1] <= c2 or y[2] <= c3 for t, c2, c3 in cl)]
                        if mode == "encoded":   # cut semantics == Math 10 covers()
                            self.assertEqual(truth, [y for y in Y if not any(cv.covers_encoded(r, y, lv, tol)
                                                                             for r in reps)])
                            if trial == 0:      # the full Pareto set covers everything
                                self.assertEqual(truth, [])
                        rec = cv.find_uncovered(model, cl, 10.0, time.perf_counter() + 60)
                        with self.subTest(theme=theme, tol=tname, trial=trial, mode=mode):
                            self.assertEqual(rec.status, CERTIFIED if truth else INFEASIBLE)
                            if truth:
                                self.assertIn(rec.vector, truth)


@unittest.skipUnless(RESULTS.exists(), "run math13b.coverage first")
class StoredResults(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = json.loads(RESULTS.read_text())

    def test_budget(self):
        self.assertTrue(self.doc["meta"]["within_budget"])
        self.assertLess(self.doc["meta"]["peak_rss_mb"], 8 * 1024)

    def test_certified_only_when_infeasible(self):
        for row in self.doc["covers"]:
            for mode in ("encoded", "raw_exact_eps"):
                r = row[mode]
                if r["verdict"] == "CERTIFIED_COVERED":
                    self.assertEqual(r["cpsat"], ["INFEASIBLE"])
                if r["verdict"] == "COUNTEREXAMPLE":
                    self.assertTrue(r["counterexample"]["violates_every_cut"])

    def test_negative_controls_detected_and_verified(self):
        found = [r for r in self.doc["negative_controls"] if r["verdict"] == "COUNTEREXAMPLE"]
        self.assertTrue(found)
        for r in found:
            ce = r["counterexample"]
            self.assertTrue(ce["violates_every_cut"] and ce["encoded_uncovered_by_set"])
            self.assertTrue(ce["covered_by_full_set"])

    def test_partial_covers_never_certified(self):
        for row in self.doc["partial_covers"]:
            self.assertNotEqual(row["encoded"]["verdict"], "CERTIFIED_COVERED")
            ce = row["encoded"].get("counterexample")
            if ce:
                self.assertTrue(ce["inside_pending_box"])


if __name__ == "__main__":
    unittest.main()
