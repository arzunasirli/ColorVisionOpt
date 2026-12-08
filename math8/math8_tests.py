"""Focused tests for Math 8.

    PYTHONPATH=src .venv/bin/python -B -m unittest math8.math8_tests -v
"""

from __future__ import annotations

import itertools
import json
import random
import unittest

import numpy as np

from colorvisionopt.color_metrics import hex_to_srgb
from experiments.build_phase1b import ROLES
from experiments.run_phase1c import FIDELITY_SCALE, corrected_labs, palette_metrics
from math7.math7_tests import tiny
from math8 import instances as gen
from math8 import run_benchmark as rb
from solver_prototype import milp_prototype as solver

eo = solver.oracle


class Extension(unittest.TestCase):
    def test_nested_unique_deterministic_and_consistent(self):
        for theme in rb.THEMES:
            stored = json.loads((gen.OUT / f"{theme}-32.json").read_text())
            raw, levels, domains = gen.build(theme, 32)
            self.assertEqual(domains, stored["domains_hex"])                 # deterministic
            self.assertEqual(raw["conflicts"], stored["conflicts"])
            self.assertTrue(gen.check_against_accepted(theme, raw, levels, domains))
            for r in ROLES:
                self.assertEqual(len(set(domains[r])), len(domains[r]))       # never duplicated
                self.assertLessEqual(len(domains[r]), 32)
                self.assertGreaterEqual(len(domains[r]), 31)

    def test_new_coefficients_match_full_precision(self):
        rng = random.Random(0)
        for theme in rb.THEMES:
            raw, inst, levels, domains, graph = rb.load(theme, 32)
            for _ in range(40):
                idx = tuple(rng.randrange(16, len(c)) if rng.random() < 0.7 else rng.randrange(len(c))
                            for c in inst.candidates)
                names = {r: inst.candidates[i][a] for i, (r, a) in enumerate(zip(inst.roles, idx))}
                ev = eo.evaluate(inst, names)
                palette = {r: (domains[r][0], domains[r][a]) for r, a in zip(ROLES, idx)}
                rgb = np.array([[hex_to_srgb(c) for c in palette[r]] for r in ROLES])
                lab, _ = corrected_labs(rgb)
                m = palette_metrics(graph, palette, rgb, lab, ["c01"] * len(ROLES))
                self.assertAlmostEqual(m["worst_separation"]["normalized_delta_e"], levels[ev.objectives[0]], places=12)
                self.assertLessEqual(abs(m["normal_vision_weighted_fidelity_delta_e2000"] - ev.objectives[1] / FIDELITY_SCALE),
                                     len(ROLES) / (2 * FIDELITY_SCALE) + 1e-12)
                raw_infeasible = bool(m["failed_contrast_contexts"] or m["status_pairs_below_floor"])
                self.assertEqual(raw_infeasible, bool(ev.violations))


class Formulations(unittest.TestCase):
    def test_epsilon_constrained_formulations_match_oracle(self):
        for seed in range(15):
            inst = tiny(seed)
            for level, eps3 in itertools.product((1, 3), (None, 20, 12)):
                best = None
                for x in itertools.product(*(range(len(c)) for c in inst.candidates)):
                    ev = eo.evaluate(inst, dict(zip(inst.roles, (inst.candidates[i][a] for i, a in enumerate(x)))), None, eps3)
                    if ev.admissible and ev.objectives[0] >= level:
                        best = ev.objectives[1] if best is None else min(best, ev.objectives[1])
                for form in rb.FORMS:
                    sol = rb.ag.solve(rb.BUILD[form](inst, level, eps3), time_limit=20)
                    if best is None:
                        self.assertEqual(sol["raw_status"], solver.RAW_INFEASIBLE, (seed, level, eps3, form))
                    else:
                        self.assertAlmostEqual(sol["fun"], best, places=6)


class StoredResults(unittest.TestCase):
    def test_benchmark_outputs_consistent(self):
        rows = [json.loads(line) for line in (rb.RES / "benchmark_runs.jsonl").read_text().splitlines()]
        meta = json.loads((rb.RES / "benchmark_meta.json").read_text())
        self.assertLessEqual(meta["wall_s"], rb.BUDGET + 2 * rb.CALL_LIMIT)    # documented overshoot allowance
        groups = {}
        for r in rows:
            if r["status"] == "OPTIMAL":
                self.assertTrue(r["verified"])
            if r["status"] in ("TIMEOUT", "NUMERICAL_FAILURE", "ERROR", "NOT_RUN"):
                self.assertFalse(r.get("verified", False))
            if r["status"] != "NOT_RUN":
                self.assertLessEqual(r["milp_time_limit_s"], rb.CALL_LIMIT)
            groups.setdefault((r["instance"], r["subproblem"]), []).append(r)
        for key, group in groups.items():
            certified = {r["milp_value"] for r in group if r["status"] == "OPTIMAL"}
            self.assertLessEqual(len(certified), 1, key)
            if certified:
                self.assertFalse(any(r["status"] == "INFEASIBLE" for r in group), key)
                best = certified.pop()
                for r in group:
                    if r["verified"]:
                        self.assertGreaterEqual(r["milp_value"], best)        # no verified value beats the optimum


if __name__ == "__main__":
    unittest.main()
