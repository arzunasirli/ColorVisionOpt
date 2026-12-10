"""Focused tests for Math 11.

    PYTHONPATH=src .venv/bin/python -B -m unittest math11.math11_tests -v
"""

from __future__ import annotations

import csv
import itertools
import json
import random
import tempfile
import time
import unittest
from pathlib import Path

from math10 import eps_pareto as ep
from math11 import hybrid as hy
from math11 import run_math11 as r11
from math7 import pareto_boxes as pb
from math7.math7_tests import tiny
from solver_prototype import milp_prototype as solver

eo = solver.oracle
LV = [float(i) for i in range(10)]


def verifier(inst):
    def verify(ids, vec, b2=None, b3=None):
        ev = eo.evaluate(inst, dict(zip(inst.roles, ids)), b2, b3)
        if not ev.admissible or tuple(ev.objectives) != tuple(vec):
            raise ValueError("witness fails verification")
    return verify


def feasible(inst):
    out = []
    for x in itertools.product(*(range(len(c)) for c in inst.candidates)):
        ids = tuple(inst.candidates[i][a] for i, a in enumerate(x))
        ev = eo.evaluate(inst, dict(zip(inst.roles, ids)))
        if ev.feasible:
            out.append((ev.objectives, ids))
    return out


def records(e):
    return {b: (r["status"], tuple(r["vector"]) if r.get("vector") else None) for b, r in e.done.items()}


class Synthetic(unittest.TestCase):
    def test_hybrid_reproduces_certified_enumeration_with_adversarial_witnesses(self):
        for seed in range(20):
            inst = tiny(seed)
            rng = random.Random(seed)
            feas = feasible(inst)
            entries = rng.sample(feas, min(len(feas), 6)) * 2                      # duplicates (and dominated ones)
            if feas:
                v, ids = feas[0]
                entries += [((v[0] + 3, v[1], v[2]), ids), ((v[0], v[1] - 1, v[2]), ids)]   # false claims
            for e1, E2, E3 in ((0.0, 0, 0), (1.0, 2, 2), (2.0, 5, 5)):
                base = ep.EpsEnumerator(ep.milp_eps_solver(solver, inst, LV, e1, lambda *a: None, 20), E2, E3)
                base.run()
                pool = hy.WitnessPool(inst, entries, verifier(inst))
                self.assertEqual(pool.rejected, 2 if feas else 0)
                hyb = ep.EpsEnumerator(hy.hybrid_eps_solver(inst, LV, e1, verifier(inst), time.perf_counter() + 60, 20,
                                                            pool=pool, internal=True), E2, E3)
                hyb.run()
                self.assertEqual(records(hyb), records(base), (seed, e1))
                self.assertTrue(set(hyb.points) <= {p.objectives for p in eo.pareto_front(inst).points})

    def test_witness_bounded_search_is_exact(self):
        for seed in range(20):
            inst = tiny(seed)
            feas = feasible(inst)
            rng = random.Random(seed)
            for _ in range(5):
                e2 = rng.choice([None] + [v[1] for v, _ in feas]) if feas else None
                e3 = rng.choice([None] + [v[2] for v, _ in feas]) if feas else None
                ref = solver.maximize_separation_threshold(inst, e2, e3, 20)
                pool = hy.WitnessPool(inst, feas, verifier(inst))
                w = pool.best_within(e2, e3)
                lower = None if w is None else (w[0], w[1], "witness")
                got = hy.threshold_max(inst, e2, e3, lower, time.perf_counter() + 60, 20)
                if ref.status == solver.INFEASIBLE:
                    self.assertIsNone(w)
                    self.assertEqual(got.status, solver.INFEASIBLE)
                else:
                    self.assertEqual((got.status, got.incumbent), (solver.OPTIMAL, ref.incumbent))

    def test_bounds_are_respected_inclusively(self):
        inst = tiny(3)
        feas = feasible(inst)
        pool = hy.WitnessPool(inst, feas, verifier(inst))
        v, _ = feas[0]
        self.assertIsNotNone(pool.best_within(v[1], v[2]))                  # boundary witness is admissible
        self.assertIsNone(pool.best_within(min(x[1] for x, _ in feas) - 1, None))   # outside the box: ignored

    def test_interrupted_hybrid_resumes_to_the_same_result(self):
        inst = tiny(5)
        pool = hy.WitnessPool(inst, feasible(inst), verifier(inst))
        mk = lambda: hy.hybrid_eps_solver(inst, LV, 1.0, verifier(inst), time.perf_counter() + 60, 20, pool=pool, internal=True)
        full = ep.EpsEnumerator(mk(), 2, 2)
        full.run()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "s.json"
            part = ep.EpsEnumerator(mk(), 2, 2)
            part.run(max_box_solves=2, checkpoint=path)
            resumed = ep.EpsEnumerator(mk(), 2, 2, json.loads(path.read_text()))
            resumed.run()
        self.assertEqual(set(resumed.points), set(full.points))

    def test_expired_deadline_gives_unresolved_never_infeasible(self):
        inst = tiny(5)
        pool = hy.WitnessPool(inst, feasible(inst), verifier(inst))
        out = hy.hybrid_eps_solver(inst, LV, 1.0, verifier(inst), time.perf_counter() - 1, 20, pool=pool)(None, None)
        self.assertEqual(out.status, pb.UNRESOLVED)


class StoredResults(unittest.TestCase):
    def test_complete_runs_identical_and_equal_to_accepted_math10(self):
        with (r11.RES / "runs.csv").open(newline="") as handle:
            rows = list(csv.DictReader(handle))
        with (r11.ROOT / "math10" / "results" / "runs.csv").open(newline="") as handle:
            accepted = {(r["instance"], r["tolerance"]): r for r in csv.DictReader(handle) if r.get("representative_vectors")}
        complete = [r for r in rows if r.get("certified_complete") == "True"]
        self.assertEqual(len(complete), 21)
        for r in complete:
            base = next(x for x in rows if (x["instance"], x["tolerance"], x["method"]) == (r["instance"], r["tolerance"], "math10"))
            self.assertEqual(r["representative_vectors"], base["representative_vectors"])
            self.assertEqual(r["box_records"], base["box_records"])
            self.assertEqual(json.loads(r["representative_vectors"]),
                             json.loads(accepted[(r["instance"], r["tolerance"])]["representative_vectors"]))
            self.assertEqual(r["known_uncovered"], "0")
        meta = json.loads((r11.RES / "meta.json").read_text())
        self.assertLessEqual(meta["wall_s"], r11.BUDGET)


if __name__ == "__main__":
    unittest.main()
