"""Focused correctness tests for Math 6.

    PYTHONPATH=src .venv/bin/python -B -m unittest benchmarks.benchmark_tests -v
"""

from __future__ import annotations

import csv
import itertools
import json
import random
import unittest

from benchmarks import backends, baselines, common
from solver_prototype import milp_prototype as solver
from triobjective import run_math5 as m5

eo = solver.oracle


def tiny(seed, n=4, k=3):
    """Random small instance with pairwise conflicts and integer tables (oracle contract)."""
    rng = random.Random(seed)
    roles = {f"r{i}": [f"c{a}" for a in range(k)] for i in range(n)}
    names = list(roles)
    tab = lambda i, j, hi: {a: {b: rng.randint(0, hi) for b in roles[j]} for a in roles[i]}
    conflicts = []
    for _ in range(rng.randint(0, 4)):
        r1, r2 = rng.sample(names, 2)
        conflicts.append([[r1, rng.choice(roles[r1])], [r2, rng.choice(roles[r2])]])
    return eo.parse_instance({
        "roles": roles,
        "fidelity": {r: {c: 6 * rng.randint(0, 9) for c in roles[r]} for r in names},
        "power": {r: {c: 4 * rng.randint(0, 9) for c in roles[r]} for r in names},
        "power_constant": rng.randint(0, 9),
        "edges": [{"roles": [names[i], names[i + 1]], "separation": tab(names[i], names[i + 1], 6)} for i in range(n - 1)],
        "conflicts": conflicts,
    })


class CoefficientReduction(unittest.TestCase):
    def test_reduction_preserves_integer_feasibility_and_order(self):
        for seed in range(40):
            inst = tiny(seed)
            for model in (solver.build_cost_model(inst, 3, 6, eps2=60, eps3=50, min_f1=2),
                          solver.build_threshold_model(inst, 3, eps2=70, eps3=45),
                          solver.build_separation_model(inst, eps2=60, eps3=40)):
                red, g = backends.reduce_model(model)
                for idx in itertools.product(*(range(len(c)) for c in inst.candidates)):
                    v = solver.integer_point(model, inst, idx)
                    self.assertEqual(solver.point_satisfies(model, v), solver.point_satisfies(red, v), seed)
                    self.assertAlmostEqual(solver.model_value(model, v), g * solver.model_value(red, v), places=9)

    def test_configured_backends_agree_with_oracle(self):
        for seed in range(25):
            inst = tiny(seed)
            ref = eo.epsilon_constraint(inst, 60, 45, 2, 3)
            for presolve, reduce_ in itertools.product((True, False), repeat=2):
                b = backends.make_backend(presolve, reduce_)
                for method in ("threshold", "marginal"):
                    res = solver.epsilon_constraint(inst, 60, 45, 2, 3, method=method, time_limit=20, backend=b)
                    if ref.status == eo.INFEASIBLE:
                        self.assertEqual(res.status, solver.INFEASIBLE)
                    else:
                        self.assertTrue(res.certified, (seed, presolve, reduce_, method))
                        self.assertEqual((res.stage1.incumbent, res.stage2.incumbent), (ref.z_star, ref.g_star))


class Baselines(unittest.TestCase):
    def test_evaluator_matches_oracle(self):
        for seed in range(30):
            inst = tiny(seed)
            ev = baselines.Evaluator(inst, 60, 45, 2, 3, 10, 10)
            for idx in itertools.product(*(range(len(c)) for c in inst.candidates)):
                key, feasible, obj = ev.key(idx)
                ref = eo.evaluate(inst, dict(zip(inst.roles, (inst.candidates[i][a] for i, a in enumerate(idx)))), 60, 45)
                self.assertEqual(obj, ref.objectives)
                self.assertEqual(feasible, ref.admissible)
                # The evaluator counts distinct violated pairs; the oracle lists duplicate entries
                # separately. Feasibility (zero violations) is identical either way.
                violated = {frozenset(c) for c in inst.conflicts if all(idx[r] == a for r, a in c)}
                self.assertEqual(ev.conflicts(idx), len(violated))
                self.assertEqual(ev.conflicts(idx) == 0, not ref.violations)
                self.assertEqual(key[2], 2 * obj[1] + 3 * obj[2])

    def test_methods_return_only_feasible_and_never_beat_optimum(self):
        for seed in range(30):
            inst = tiny(seed)
            ref = eo.epsilon_constraint(inst, 60, 45, 2, 3)
            for run in (lambda ev: baselines.random_search(ev, 300, 1), lambda ev: baselines.local_search(ev, 300, 1),
                        baselines.greedy):
                ev = baselines.Evaluator(inst, 60, 45, 2, 3, 10, 10)
                res = run(ev)
                if not res.feasible:
                    continue
                check = eo.evaluate(inst, dict(zip(inst.roles, (inst.candidates[i][a] for i, a in enumerate(res.assignment)))), 60, 45)
                self.assertTrue(check.admissible)
                self.assertNotEqual(ref.status, eo.INFEASIBLE)
                self.assertLessEqual((-res.objectives[0], -res.G), (-ref.z_star, -ref.g_star))

    def test_local_search_finds_optimum_on_tiny_instances_and_is_seeded(self):
        hits = trials = 0
        for seed in range(30):
            inst = tiny(seed)
            ref = eo.epsilon_constraint(inst, 60, 45, 2, 3)
            if ref.status == eo.INFEASIBLE:
                continue
            ev = baselines.Evaluator(inst, 60, 45, 2, 3, 10, 10)
            res = baselines.local_search(ev, 3000, 7)
            trials += 1
            hits += res.feasible and (res.objectives[0], res.G) == (ref.z_star, ref.g_star)
            again = baselines.local_search(baselines.Evaluator(inst, 60, 45, 2, 3, 10, 10), 3000, 7)
            self.assertEqual(res.assignment, again.assignment)
            self.assertLessEqual(res.evaluations, 3000)
        self.assertEqual(hits, trials)

    def test_greedy_is_deterministic(self):
        inst = tiny(3)
        a = baselines.greedy(baselines.Evaluator(inst, 60, 45, 2, 3, 10, 10))
        b = baselines.greedy(baselines.Evaluator(inst, 60, 45, 2, 3, 10, 10))
        self.assertEqual((a.assignment, a.evaluations), (b.assignment, b.evaluations))


class StoredResults(unittest.TestCase):
    def test_resolution_points_reverified(self):
        data = json.loads((common.RESULTS / "uncertified_resolution.json").read_text())
        self.assertEqual(len(data), 3)
        for cell in data:
            case, inst, alpha, held = common.instance(cell["instance"])
            values = set()
            for a in cell["attempts"]:
                if a["verified_point"] is None:
                    continue
                ids = tuple(a["verified_point"]["candidate_ids"][r] for r in m5.ROLES)
                m5.verify(case, inst, alpha, held, ids, tuple(a["objectives"]), cell["eps2"], cell["eps3"])
                if a["certified"]:
                    values.add((a["stage1"]["incumbent"], a["stage2"]["incumbent"]))
            self.assertLessEqual(len(values), 1)
            self.assertEqual(cell["resolved"], bool(values))

    def test_benchmark_outputs_consistent(self):
        with (common.RESULTS / "baseline_runs.csv").open(newline="") as handle:
            rows = list(csv.DictReader(handle))
        self.assertEqual(len(rows), 150 * 21)
        check = json.loads((common.RESULTS / "infeasible_cell_check.json").read_text())
        self.assertEqual(check["feasible_claims"], 0)
        for r in rows:
            if r["feasible"] == "True" and r["z_star"]:
                self.assertGreaterEqual(int(r["rank_gap"]), 0)
                self.assertLessEqual(int(r["F2_encoded"]), int(r["eps2"]))
                self.assertLessEqual(int(r["F3_encoded"]), int(r["eps3"]))
            if r["method"] != "greedy":
                self.assertLessEqual(int(r["evaluations"]), 10_000)

    def test_math5_overlay_consistent(self):
        overlay = json.loads((common.RESULTS / "math5_correction_overlay.json").read_text())
        self.assertEqual(len(overlay["corrections"]), 3)
        self.assertEqual(overlay["summary"]["selections_checked"], 24)
        self.assertEqual(overlay["inputs_sha256"]["triobjective/results/math5_results.json"],
                         m5.sha256(common.ROOT / "triobjective/results/math5_results.json"))
        selected = json.loads((common.ROOT / "triobjective/results/math5_selected_palettes.json").read_text())["palettes"]
        for inst in overlay["instances"]:
            vecs = [tuple(p["vector"]) for p in inst["corrected_front"]]
            for v in vecs:
                self.assertFalse(any(m5.dominates(u, v) for u in vecs))
            for name, vec in inst["representatives"].items():
                changed = name in inst["selection_changes"]
                self.assertEqual(changed, tuple(vec) != tuple(selected[inst["id"]][name]["encoded"]))
        for c in overlay["corrections"]:
            front = next(i for i in overlay["instances"] if i["id"] == c["instance"])["corrected_front"]
            self.assertIn(c["certified_vector"], [p["vector"] for p in front])

    def test_math5_artifacts_untouched_by_rebuild(self):
        for cid in common.cases():
            common.instance(cid)  # raises if the rebuilt instance differs from the committed one


if __name__ == "__main__":
    unittest.main()
