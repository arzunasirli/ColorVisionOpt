"""Focused correctness tests for Math 7.

    PYTHONPATH=src .venv/bin/python -B -m unittest math7.math7_tests -v
"""

from __future__ import annotations

import itertools
import json
import random
import tempfile
import unittest
from pathlib import Path

from math7 import aggregation as ag
from math7 import pareto_boxes as pb
from solver_prototype import milp_prototype as solver

eo = solver.oracle
RES = Path(__file__).resolve().parent / "results"
STATE = Path(__file__).resolve().parent / "state"


def tiny(seed, n=4, k=3, dup=False):
    """Random small instance (oracle contract). `dup` duplicates candidate tables to force ties."""
    rng = random.Random(seed)
    roles = {f"r{i}": [f"c{a}" for a in range(k)] for i in range(n)}
    names = list(roles)
    base = lambda cand: f"c{int(cand[1:]) // 2}" if dup else cand
    fid = {r: {} for r in names}
    pw = {r: {} for r in names}
    for r in names:
        vals = {c: (rng.randint(0, 9), rng.randint(0, 9)) for c in roles[r]}
        for c in roles[r]:
            fid[r][c], pw[r][c] = vals[base(c)]
    edges = []
    for i in range(n - 1):
        a, b = names[i], names[i + 1]
        t = {x: {y: rng.randint(0, 5) for y in roles[b]} for x in roles[a]}
        edges.append({"roles": [a, b], "separation": {x: {y: t[base(x)][base(y)] for y in roles[b]} for x in roles[a]}})
    conflicts = []
    for _ in range(rng.randint(0, 3)):
        r1, r2 = rng.sample(names, 2)
        conflicts.append([[r1, rng.choice(roles[r1])], [r2, rng.choice(roles[r2])]])
    return eo.parse_instance({"roles": roles, "fidelity": fid, "power": pw, "power_constant": 3,
                              "edges": edges, "conflicts": conflicts})


def no_verify(*_):
    return None


def relaxed(m):
    """LP relaxation of a model: same rows and bounds, no integrality."""
    return solver.Model(kind=m.kind, meta=m.meta, n=m.n, c=m.c, c0=m.c0, integrality=[0] * m.n, lb=m.lb, ub=m.ub,
                        rows=m.rows, x_index=m.x_index, y_index=m.y_index, z_col=m.z_col)


def exact(inst):
    return {p.objectives for p in eo.pareto_front(inst).points}


class PartA(unittest.TestCase):
    def test_box_enumeration_equals_oracle(self):
        for seed in range(30):
            inst = tiny(seed)
            ref = exact(inst)
            for solve in (pb.oracle_box_solver(eo, inst), pb.milp_box_solver(solver, inst, no_verify, 20)):
                e = pb.Enumerator(solve)
                self.assertEqual(e.run(), "complete")
                self.assertTrue(e.complete())
                self.assertEqual(set(e.points), ref, seed)
                self.assertLessEqual(len(e.done), (len(ref) + 1) ** 2)       # Theorem 3 bound

    def test_ties_duplicates_and_overlapping_boxes(self):
        dup_seen = overlap_seen = 0
        for seed in range(30):
            inst = tiny(seed, k=4, dup=True)       # candidate pairs share identical tables -> ties
            e = pb.Enumerator(pb.oracle_box_solver(eo, inst))
            e.run()
            self.assertEqual(set(e.points), exact(inst))
            results = [tuple(r["vector"]) for r in e.done.values() if r["status"] == pb.CERTIFIED]
            dup_seen += len(results) > len(set(results))              # same vector from several boxes
            boxes = [b for b, r in e.done.items()]
            overlap_seen += any(pb.superset(a, b) for a in boxes for b in boxes if a != b)
        self.assertGreater(dup_seen, 0)
        self.assertGreater(overlap_seen, 0)

    def test_infeasible_instance_and_infeasible_boxes(self):
        inst = eo.parse_instance({"roles": {"A": ["a"], "B": ["b1", "b2"]}, "fidelity": {"A": {"a": 0}, "B": {"b1": 0, "b2": 0}},
                                  "power": {"A": {"a": 0}, "B": {"b1": 0, "b2": 0}},
                                  "edges": [{"roles": ["A", "B"], "separation": {"a": {"b1": 1, "b2": 1}}}],
                                  "conflicts": [[["A", "a"], ["B", "b1"]], [["A", "a"], ["B", "b2"]]]})
        for solve in (pb.oracle_box_solver(eo, inst), pb.milp_box_solver(solver, inst, no_verify, 20)):
            e = pb.Enumerator(solve)
            e.run()
            self.assertTrue(e.complete())
            self.assertEqual(e.points, {})
            self.assertEqual(e.done[(None, None)]["status"], pb.INFEASIBLE)
        e = pb.Enumerator(pb.oracle_box_solver(eo, tiny(4)))
        e.run()
        self.assertTrue(any(r["status"] == pb.INFEASIBLE for r in e.done.values()))

    def test_interrupted_enumeration_resumes_exactly(self):
        for seed in range(10):
            inst = tiny(seed)
            full = pb.Enumerator(pb.milp_box_solver(solver, inst, no_verify, 20))
            full.run()
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "state.json"
                part = pb.Enumerator(pb.milp_box_solver(solver, inst, no_verify, 20))
                stop = part.run(max_box_solves=3, checkpoint=path)
                if part.pending:
                    self.assertEqual(stop, "solve_limit")
                    self.assertFalse(part.complete())
                    self.assertTrue(set(part.points) <= exact(inst))       # partial certified set is sound
                resumed = pb.Enumerator(pb.milp_box_solver(solver, inst, no_verify, 20), json.loads(path.read_text()))
                resumed.run()
            self.assertEqual(set(resumed.points), set(full.points))
            self.assertEqual(resumed.stats["box_solves"], full.stats["box_solves"])

    def test_unresolved_box_is_never_infeasible(self):
        inst = tiny(2)
        inner = pb.oracle_box_solver(eo, inst)
        target = {}

        def flaky(b2, b3):
            if (b2, b3) != (None, None) and not target:
                target["box"] = (b2, b3)
                return pb.BoxOutcome(pb.UNRESOLVED, notes=["injected failure"])
            return inner(b2, b3)

        e = pb.Enumerator(flaky)
        stop = e.run()
        self.assertEqual(stop, "unresolved_boxes")
        self.assertFalse(e.complete())
        self.assertEqual(e.done[target["box"]]["status"], pb.UNRESOLVED)
        self.assertTrue(set(e.points) <= exact(inst))

    def test_uncertified_stage_yields_unresolved(self):
        class Fake:
            OPTIMAL, INFEASIBLE = solver.OPTIMAL, solver.INFEASIBLE

            class R:
                status, solves = "UNKNOWN", [None]
            METHODS = {"threshold": lambda *a: Fake.R(), "marginal": lambda *a: Fake.R()}

        out = pb.milp_box_solver(Fake, None, no_verify, 1, fallback_backends=(("x", None),))(None, None)
        self.assertEqual(out.status, pb.UNRESOLVED)
        self.assertNotEqual(out.status, pb.INFEASIBLE)

    def test_hypervolume_known_values(self):
        self.assertAlmostEqual(pb.hypervolume([(0, 0, 0)], (1, 1, 1)), 1.0)
        self.assertAlmostEqual(pb.hypervolume([(0.5, 0.5, 0.5)], (1, 1, 1)), 0.125)
        # Union of [0.5,1]x[0,1]x[0,1] (0.5) and [0,1]x[0.5,1]x[0,1] (0.5) minus overlap 0.25 = 0.75.
        self.assertAlmostEqual(pb.hypervolume([(0.5, 0, 0), (0, 0.5, 0)], (1, 1, 1)), 0.75)
        self.assertAlmostEqual(pb.hypervolume([(0.5, 0, 0), (0.6, 0.1, 0.1)], (1, 1, 1)), 0.5)  # dominated point adds 0


class PartAStoredResults(unittest.TestCase):
    def test_reduced_real_instances_match_oracle(self):
        rows = json.loads((RES / "part_a_validation.json").read_text())
        self.assertEqual(len(rows), 12)
        self.assertTrue(all(r["equal"] and r["complete"] for r in rows))

    def test_full_run_points_are_mutually_nondominated_and_reverified(self):
        from benchmarks import common
        from triobjective import run_math5 as m5
        for path in sorted(STATE.glob("*.json")):
            state = json.loads(path.read_text())
            cid = path.stem.split(".")[0]      # "darkly-8.followup" is a checkpoint of instance "darkly-8"
            case, inst, alpha, held = common.instance(cid)
            vecs = [tuple(v) for v, _ in state["points"]]
            for v in vecs:
                self.assertFalse(any(m5.dominates(u, v) for u in vecs), path.stem)
            for v, ids in state["points"]:
                self.assertEqual(m5.vec(m5.verify(case, inst, alpha, held, tuple(ids), tuple(v))), tuple(v))
            if not state["pending"] and not any(r["status"] == pb.UNRESOLVED for _, r in state["done"]):
                sampled = {m5.vec(p) for p in common.math5_record(cid)["front"]}
                self.assertTrue(sampled <= set(vecs), path.stem)


class CheckpointSelection(unittest.TestCase):
    """compare() must use the accepted complete darkly-8 follow-up checkpoint and must not touch accepted outputs."""

    def test_followup_checkpoint_supersedes_original(self):
        from math7 import run_part_a as A
        self.assertEqual(A.checkpoint_path("darkly-8").name, "darkly-8.followup.json")
        self.assertEqual(A.checkpoint_path("flatly-8").name, "flatly-8.json")
        self.assertEqual(A.checkpoint_path("lux-8").name, "lux-8.json")

    def test_compare_labels_darkly8_complete_and_refuses_to_overwrite_accepted(self):
        import csv
        import tempfile
        from math7 import run_part_a as A
        before = {n: (A.RES / n).read_bytes() for n in ("part_a_fronts_summary.csv", "part_a_fronts.json")}
        with tempfile.TemporaryDirectory() as tmp:
            rows = {r["instance"]: r for r in A.compare(tmp)}
            self.assertEqual(rows["darkly-8"]["front_type"], "complete_encoded_front")
            self.assertEqual((rows["darkly-8"]["certified_points"], rows["darkly-8"]["pending_boxes"],
                              rows["darkly-8"]["unresolved_boxes"]), (666, 0, 0))
            self.assertEqual(rows["flatly-8"]["front_type"], "partial_certified_set")
            self.assertEqual(rows["lux-8"]["front_type"], "partial_certified_set")
            self.assertEqual(len(list(csv.DictReader(open(Path(tmp) / "part_a_fronts_summary.csv")))), 3)
        with self.assertRaises(SystemExit):
            A.compare()                                   # default target is the accepted, hash-pinned directory
        self.assertEqual(before, {n: (A.RES / n).read_bytes() for n in before})


class PartB(unittest.TestCase):
    def test_integer_equivalence_and_lp_containment(self):
        for seed in range(25):
            inst = tiny(seed)
            for level in (1, 3):
                pair = ag.pairwise_model(inst, level)
                agg = ag.aggregate(pair)
                self.assertLessEqual(len(agg.rows), len(pair.rows) + sum(len(c) for c in inst.candidates) ** 2)
                for idx in itertools.product(*(range(len(c)) for c in inst.candidates)):
                    v = solver.integer_point(pair, inst, idx)
                    self.assertEqual(solver.point_satisfies(pair, v), solver.point_satisfies(agg, v))
                rng = random.Random(seed)
                lp_pair, lp_agg = relaxed(pair), relaxed(agg)
                for _ in range(300):          # fractional points: agg-LP-feasible implies pair-LP-feasible
                    v = [0.0] * pair.n
                    for r, cands in enumerate(inst.candidates):       # random point on each assignment simplex
                        w = [rng.random() for _ in cands]
                        for a in range(len(cands)):
                            v[pair.x_index[(r, a)]] = w[a] / sum(w)
                    if solver.point_satisfies(lp_agg, v):
                        self.assertTrue(solver.point_satisfies(lp_pair, v))

    def test_strict_counterexample(self):
        inst = eo.parse_instance({"roles": {"I": ["c", "c2"], "J": ["d1", "d2"]},
                                  "fidelity": {"I": {"c": 0, "c2": 0}, "J": {"d1": 0, "d2": 0}},
                                  "power": {"I": {"c": 0, "c2": 0}, "J": {"d1": 0, "d2": 0}},
                                  "edges": [{"roles": ["I", "J"], "separation": {"c": {"d1": 1, "d2": 1}, "c2": {"d1": 1, "d2": 1}}}],
                                  "conflicts": [[["I", "c"], ["J", "d1"]], [["I", "c"], ["J", "d2"]]]})
        pair = ag.pairwise_model(inst, 0)
        agg = ag.aggregate(pair)
        half = [0.5] * pair.n
        self.assertTrue(solver.point_satisfies(relaxed(pair), half))
        self.assertFalse(solver.point_satisfies(relaxed(agg), half))
        self.assertFalse(solver.point_satisfies(pair, half))        # not an integer point, as expected

    def test_three_formulations_agree_with_oracle(self):
        for seed in range(20):
            inst = tiny(seed)
            for level in (1, 3, 6):
                best = None
                for x in itertools.product(*(range(len(c)) for c in inst.candidates)):
                    ev = eo.evaluate(inst, dict(zip(inst.roles, (inst.candidates[i][a] for i, a in enumerate(x)))))
                    if ev.feasible and ev.objectives[0] >= level:
                        best = ev.objectives[1] if best is None else min(best, ev.objectives[1])
                for form, build in ag.BUILDERS.items():
                    sol = ag.solve(build(inst, level), time_limit=20)
                    if best is None:
                        self.assertEqual(sol["raw_status"], solver.RAW_INFEASIBLE, (seed, level, form))
                    else:
                        self.assertEqual(sol["raw_status"], solver.RAW_OPTIMAL, (seed, level, form))
                        self.assertAlmostEqual(sol["fun"], best, places=6)


if __name__ == "__main__":
    unittest.main()
