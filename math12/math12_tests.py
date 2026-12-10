"""Focused tests for Math 12.

    PYTHONPATH=src .venv/bin/python -B -m unittest math12.math12_tests -v
"""

from __future__ import annotations

import itertools
import json
import time
import unittest
from pathlib import Path

from math12 import cg
from math7 import run_part_a as A7
from math7.math7_tests import tiny
from math8 import run_benchmark as rb
from solver_prototype import milp_prototype as solver

eo = solver.oracle
RES = Path(__file__).resolve().parent / "results"


def brute(inst, level, eps3):
    best, argmins = None, []
    for x in itertools.product(*(range(len(c)) for c in inst.candidates)):
        ev = eo.evaluate(inst, dict(zip(inst.roles, (inst.candidates[i][a] for i, a in enumerate(x)))), None, eps3)
        if ev.admissible and ev.objectives[0] >= level:
            if best is None or ev.objectives[1] < best:
                best, argmins = ev.objectives[1], [x]
            elif ev.objectives[1] == best:
                argmins.append(x)
    return best, argmins


class Synthetic(unittest.TestCase):
    def test_both_variants_match_oracle_including_adversarial_cases(self):
        seen = {"first_restricted_optimum_infeasible": 0, "several_violated": 0, "infeasible": 0, "ties": 0}
        for seed in range(30):
            inst = tiny(seed)
            for level, eps3 in itertools.product((1, 3, 5), (None, 20)):
                best, argmins = brute(inst, level, eps3)
                seen["infeasible"] += best is None
                seen["ties"] += len(argmins) > 1
                for variant in ("A", "B"):
                    r = cg.dynamic(inst, level, eps3, variant, time.perf_counter() + 30, 10)
                    if best is None:
                        self.assertEqual(r.status, solver.INFEASIBLE)
                    else:
                        self.assertEqual((r.status, r.value), (solver.OPTIMAL, best))
                        self.assertIn(r.idx, argmins)
                    seen["first_restricted_optimum_infeasible"] += r.iterations > 1
                    seen["several_violated"] += r.max_violated_in_iteration > 1
        self.assertTrue(all(v > 0 for v in seen.values()), seen)

    def test_added_aggregated_rows_are_valid_for_every_original_feasible_point(self):
        for seed in range(15):
            inst = tiny(seed)
            full = rb.pairwise_model(inst, 3, None)
            base, conflicts = cg.split_pairwise(full)
            neigh = {}
            for i, c, j, d in conflicts:
                neigh.setdefault((i, c, j), set()).add(d)
            feas = [x for x in itertools.product(*(range(len(c)) for c in inst.candidates))
                    if not cg.violated(x, conflicts, len(inst.roles))]
            for (i, c, j), ds in neigh.items():
                for x in feas:
                    self.assertLessEqual(int(x[i] == c) + sum(int(x[j] == d) for d in ds), 1)

    def test_deadline_never_certifies(self):
        inst = tiny(7)
        for variant in ("A", "B"):
            r = cg.dynamic(inst, 3, None, variant, time.perf_counter() - 1, 10)
            self.assertEqual(r.status, solver.UNKNOWN)
            self.assertIsNone(r.idx)

    def test_violation_check_uses_the_complete_conflict_set(self):
        inst = tiny(4)
        full = rb.pairwise_model(inst, 3, None)
        _, conflicts = cg.split_pairwise(full)
        for x in itertools.product(*(range(len(c)) for c in inst.candidates)):
            ev = eo.evaluate(inst, dict(zip(inst.roles, (inst.candidates[i][a] for i, a in enumerate(x)))))
            threshold_ok = ev.objectives[0] >= 3
            self.assertEqual(not cg.violated(x, conflicts, len(inst.roles)), ev.feasible and threshold_ok)


class ReducedReal(unittest.TestCase):
    def test_reduced_real_instances_match_oracle(self):
        for cid in ("flatly-8", "darkly-8", "lux-8"):
            inst = eo.parse_instance(A7.reduced(A7.raw_instance(cid), 3))
            f3_orig = inst.power_constant + sum(inst.power[r][0] for r in range(len(inst.roles)))
            for level, eps3 in ((0, None), (60, None), (60, f3_orig)):
                best, _ = brute(inst, level, eps3)
                for variant in ("A", "B"):
                    r = cg.dynamic(inst, level, eps3, variant, time.perf_counter() + 30, 10)
                    if best is None:
                        self.assertEqual(r.status, solver.INFEASIBLE)
                    else:
                        self.assertEqual((r.status, r.value), (solver.OPTIMAL, best), (cid, level, eps3, variant))


class StoredResults(unittest.TestCase):
    def test_certified_values_agree_and_budget(self):
        rows = [json.loads(line) for line in (RES / "runs.jsonl").read_text().splitlines()]
        self.assertEqual(len(rows), 3 * 3 * 3 * 4)
        groups = {}
        for r in rows:
            groups.setdefault((r["instance"], r["subproblem"]), []).append(r)
            if r["status"] in ("UNKNOWN", "NOT_RUN"):
                self.assertIsNone(r.get("value"))
        for key, g in groups.items():
            vals = {r["value"] for r in g if r["status"] == solver.OPTIMAL}
            self.assertEqual(len(vals), 1, key)
            if g[0].get("math8_optimum") is not None:
                self.assertEqual(vals, {g[0]["math8_optimum"]})
        meta = json.loads((RES / "meta.json").read_text())
        self.assertLessEqual(meta["wall_s"], meta["budget_s"])


if __name__ == "__main__":
    unittest.main()
