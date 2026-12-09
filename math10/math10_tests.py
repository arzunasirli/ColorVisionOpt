"""Focused tests for Math 10.

    PYTHONPATH=src .venv/bin/python -B -m unittest math10.math10_tests -v
"""

from __future__ import annotations

import csv
import itertools
import json
import math
import tempfile
import unittest
from pathlib import Path

from math10 import eps_pareto as ep
from math10 import run_math10 as r10
from math7 import pareto_boxes as pb
from math7.math7_tests import tiny
from solver_prototype import milp_prototype as solver

eo = solver.oracle
LV = [float(i) for i in range(10)]          # synthetic: separation value equals rank
GRID = ((0.0, 0, 0), (1.0, 2, 2), (2.0, 5, 5), (3.0, 9, 9))


def tol_of(e1, E2, E3):
    return ep.Tolerance("t", e1, E2 / ep.FID_SCALE, E3 * ep.POWER_UNIT)


def exact_sets(inst):
    N = {p.objectives for p in eo.pareto_front(inst).points}
    Y = set()
    for x in itertools.product(*(range(len(c)) for c in inst.candidates)):
        ev = eo.evaluate(inst, {r: inst.candidates[i][a] for i, (r, a) in enumerate(zip(inst.roles, x))})
        if ev.feasible:
            Y.add(ev.objectives)
    return N, Y


class Synthetic(unittest.TestCase):
    def test_soundness_coverage_termination(self):
        for seed in range(25):
            inst = tiny(seed)
            N, Y = exact_sets(inst)
            for e1, E2, E3 in GRID:
                tol = tol_of(e1, E2, E3)
                self.assertEqual((tol.E2, tol.E3), (E2, E3))
                for solve in (ep.oracle_eps_solver(eo, inst, LV, e1), ep.milp_eps_solver(solver, inst, LV, e1, lambda *a: None, 20)):
                    e = ep.EpsEnumerator(solve, E2, E3)
                    self.assertEqual(e.run(), "complete")
                    R = set(e.points)
                    self.assertTrue(R <= N, seed)                                    # Theorem 1
                    self.assertEqual(ep.coverage_report(R, Y, LV, tol)["uncovered"], 0)  # Theorem 2
                    self.assertLessEqual(len(e.done), (len(R) + 1) ** 2)            # Theorem 3
                    if (e1, E2, E3) == (0.0, 0, 0):
                        self.assertEqual(R, N)                                       # zero tolerance = exact front

    def test_ties_duplicates_and_dominated_vectors(self):
        for seed in range(15):
            inst = tiny(seed, k=4, dup=True)
            N, Y = exact_sets(inst)
            e = ep.EpsEnumerator(ep.milp_eps_solver(solver, inst, LV, 1.0, lambda *a: None, 20), 2, 2)
            e.run()
            R = list(e.points)
            self.assertEqual(len(R), len(set(R)))
            self.assertFalse(any(eo.dominates(a, b) for a in R for b in R))
            self.assertEqual(ep.coverage_report(R, Y, LV, tol_of(1.0, 2, 2))["uncovered"], 0)

    def test_infeasible_instance(self):
        inst = eo.parse_instance({"roles": {"A": ["a"], "B": ["b1", "b2"]}, "fidelity": {"A": {"a": 0}, "B": {"b1": 0, "b2": 0}},
                                  "power": {"A": {"a": 0}, "B": {"b1": 0, "b2": 0}},
                                  "edges": [{"roles": ["A", "B"], "separation": {"a": {"b1": 1, "b2": 1}}}],
                                  "conflicts": [[["A", "a"], ["B", "b1"]], [["A", "a"], ["B", "b2"]]]})
        e = ep.EpsEnumerator(ep.milp_eps_solver(solver, inst, LV, 1.0, lambda *a: None, 20), 2, 2)
        e.run()
        self.assertTrue(e.complete())
        self.assertEqual(e.points, {})
        self.assertEqual(e.done[(None, None)]["status"], pb.INFEASIBLE)

    def test_interrupted_and_unresolved_runs_satisfy_theorem4(self):
        for seed in range(10):
            inst = tiny(seed)
            N, _ = exact_sets(inst)
            tol = tol_of(1.0, 2, 2)
            full = ep.EpsEnumerator(ep.milp_eps_solver(solver, inst, LV, 1.0, lambda *a: None, 20), 2, 2)
            full.run()
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "s.json"
                part = ep.EpsEnumerator(ep.milp_eps_solver(solver, inst, LV, 1.0, lambda *a: None, 20), 2, 2)
                part.run(max_box_solves=2, checkpoint=path)
                self.check_theorem4(part, N, tol)
                resumed = ep.EpsEnumerator(ep.milp_eps_solver(solver, inst, LV, 1.0, lambda *a: None, 20), 2, 2,
                                           json.loads(path.read_text()))
                resumed.run()
            self.assertEqual(set(resumed.points), set(full.points))
            inner = ep.oracle_eps_solver(eo, inst, LV, 1.0)
            flag = {}

            def flaky(b2, b3):
                if (b2, b3) != (None, None) and not flag:
                    flag["box"] = (b2, b3)
                    return pb.BoxOutcome(pb.UNRESOLVED, notes=["injected"])
                return inner(b2, b3)

            e = ep.EpsEnumerator(flaky, 2, 2)
            e.run()
            if flag:
                self.assertFalse(e.complete())
                self.assertEqual(e.done[flag["box"]]["status"], pb.UNRESOLVED)
                self.check_theorem4(e, N, tol)

    def check_theorem4(self, e, N, tol):
        open_boxes = [b for _, b in e.pending] + e.unresolved()
        for n in N:
            if not any(ep.covers(r, n, LV, tol) for r in e.points):
                self.assertTrue(any(pb.contains(b, n) for b in open_boxes))

    def test_false_coverage_claims_are_detected(self):
        detected = 0
        for seed in range(25):
            inst = tiny(seed)
            N, Y = exact_sets(inst)
            e = ep.EpsEnumerator(ep.oracle_eps_solver(eo, inst, LV, 1.0), 2, 2)
            e.run()
            R = list(e.points)
            for drop in R:
                rest = [r for r in R if r != drop]
                if ep.coverage_report(rest, Y, LV, tol_of(1.0, 2, 2))["uncovered"]:
                    detected += 1
                    break
        self.assertGreater(detected, 0)


class Encoding(unittest.TestCase):
    def test_boundaries_are_inclusive_and_conservative(self):
        tol = tol_of(1.0, 2, 2)
        self.assertTrue(ep.covers((5, 12, 12), (6, 10, 10), LV, tol))       # exactly at every tolerance
        self.assertFalse(ep.covers((5, 13, 12), (6, 10, 10), LV, tol))
        self.assertFalse(ep.covers((5, 12, 13), (6, 10, 10), LV, tol))
        self.assertFalse(ep.covers((4, 12, 12), (6, 10, 10), LV, tol))
        # The algorithm's threshold excludes a rank exactly at S* - eps1 (guard): conservative.
        self.assertEqual(ep.threshold_rank(LV, 6, 1.0), 6)
        self.assertEqual(ep.threshold_rank(LV, 6, 1.5), 5)

    def test_integer_tolerances_never_exceed_declared_values(self):
        for name in ep.TOLERANCES:
            t = ep.tolerance(name)
            self.assertLessEqual(t.E2 / ep.FID_SCALE, t.eps2)
            self.assertLessEqual(t.E3 * ep.POWER_UNIT, t.eps3)
            self.assertGreater((t.E3 + 1) * ep.POWER_UNIT, t.eps3)
        self.assertAlmostEqual(ep.TOLERANCES["fine"][2], 5.579911795428242e-05, places=15)
        self.assertAlmostEqual(ep.DELTA3, 1.8652077e-07, places=12)


class StoredResults(unittest.TestCase):
    def read(self, name):
        with (r10.RES / name).open(newline="") as handle:
            return list(csv.DictReader(handle))

    def test_darkly8_exact_front_covered_independently(self):
        state = json.loads((r10.ROOT / "math7" / "state" / "darkly-8.followup.json").read_text())
        exact = {tuple(v) for v, _ in state["points"]}
        self.assertEqual(len(exact), 666)
        lv = r10.levels_raw("darkly-8")
        for row in self.read("runs.csv"):
            if row["instance"] != "darkly-8":
                continue
            reps = {tuple(v) for v in json.loads(row["representative_vectors"])}
            self.assertEqual(row["certified_complete_coverage"], "True")
            self.assertTrue(reps <= exact)
            rep = ep.coverage_report(reps, exact, lv, ep.tolerance(row["tolerance"]))
            self.assertEqual(rep["uncovered"], 0)
            self.assertLessEqual(rep["max_normalized_error"], 1.0)

    def test_validation_theorem4_and_budget(self):
        v = self.read("validation_reduced.csv")
        self.assertEqual(len(v), 18)
        self.assertTrue(all(r["complete"] == "True" and r["subset_of_exact_front"] == "True"
                            and r["uncovered_exact_vectors"] == "0" for r in v))
        for r in self.read("comparison.csv"):
            if r.get("uncovered_known_outside_open_boxes") not in (None, ""):
                self.assertEqual(r["uncovered_known_outside_open_boxes"], "0")
            if r["set"].startswith("eps_") and r.get("open_boxes") == "0":
                tname = r["set"][4:]
                self.assertEqual(r[f"known_uncovered_at_{tname}"], "0")
            if r.get("hypervolume"):
                self.assertLessEqual(float(r["hypervolume"]), 1.1 ** 3 + 1e-9)
        meta = json.loads((r10.RES / "meta.json").read_text())
        self.assertLessEqual(meta["experiment_wall_s"], r10.BUDGET)


if __name__ == "__main__":
    unittest.main()
