"""Focused tests for the R6E indexed inheritance lookup.

    PYTHONPATH=src:. .venv/bin/python -B -m unittest research_finalization.r6e_tests -v

Part 1-4 run the indexed and the original enumerator on synthetic states and on reduced instances (exhaustive oracle, tiny MILPs).
Part 5 reads the stored results of r6e_validate / r6e_benchmark (replay of the R6C checkpoints, benchmark).
"""
import json
import random
import tempfile
import unittest
from pathlib import Path

from math7 import pareto_boxes as pb
from math7.math7_tests import exact, no_verify, tiny
from research_finalization.r6e_indexed import INF, IndexedEnumerator, InheritanceIndex, Staircase, linear_lookup
from solver_prototype import milp_prototype as solver

eo = solver.oracle
ROOT = Path(__file__).resolve().parents[1]
R6E = ROOT / "research_finalization" / "r6e"
C, I, U = pb.CERTIFIED, pb.INFEASIBLE, pb.UNRESOLVED
COORD = [None, 0, 1, 2, 3, 4, 5, 6]


def rec(status, v=None):
    r = {"status": status, "source": "t"}
    if v is not None:
        r["vector"] = list(v)
    return r


def valid(done, q, got):
    """`got` = (status, vector, source) must be a source the linear rule could use for q."""
    status, vec, src = got
    r = done[src]
    assert pb.superset(src, q) and src != q
    assert r["status"] == status
    if status == C:
        assert tuple(r["vector"]) == tuple(vec) and pb.contains(q, vec)
    return True


class Staircases(unittest.TestCase):
    def test_against_brute_force(self):
        rng = random.Random(1)
        for _ in range(300):
            s, pts = Staircase(), []
            for _ in range(rng.randint(0, 25)):
                x, y = rng.choice(COORD[1:] + [INF]), rng.choice(COORD[1:] + [INF])
                s.add(x, y, (x, y))
                pts.append((x, y))
                self.assertTrue(all(a < b for a, b in zip(s.xs, s.xs[1:])) and all(a > b for a, b in zip(s.ys, s.ys[1:])))
            for x in COORD[1:] + [INF]:
                for y in COORD[1:] + [INF]:
                    self.assertEqual(s.find(x, y) is not None, any(a >= x and b >= y for a, b in pts))


class Adversarial(unittest.TestCase):
    def lk(self, items, q):
        ix = InheritanceIndex()
        done = {}
        for b, r in items:
            done[b] = r
            ix.add(b, r)
        got, ref = ix.lookup(q), linear_lookup(done.items(), q)
        self.assertEqual(got is None, ref is None)
        if got:
            valid(done, q, got)
            self.assertEqual((got[0], got[1]), (ref[0], ref[1]))
        return got

    def test_infeasible_superset_inclusive_and_unbounded(self):
        it = [((None, 5), rec(I)), ((4, None), rec(I))]
        self.assertIsNotNone(self.lk(it, (3, 5)))          # boundary equality in y, strict in x
        self.assertIsNotNone(self.lk(it, (9, 5)))
        self.assertIsNotNone(self.lk(it, (4, 7)))          # boundary equality in x
        self.assertIsNone(self.lk(it, (5, 7)))             # exceeds both
        self.assertIsNone(self.lk(it, (None, 6)))
        self.assertIsNone(self.lk(it, (None, None)))
        self.assertIsNotNone(self.lk([((None, None), rec(I))], (7, 7)))
        self.assertIsNone(self.lk([((7, 7), rec(I))], (None, 7)))   # unbounded box is not inside a bounded one

    def test_certified_requires_vector_inside_target(self):
        it = [((10, 10), rec(C, (5, 9, 9)))]
        self.assertIsNone(self.lk(it, (6, 6)))             # superset, but the vector is outside -> nothing
        self.assertIsNone(self.lk(it, (9, 8)))
        self.assertIsNone(self.lk(it, (8, 8)))
        self.assertEqual(self.lk(it, (9, 9))[:2], (C, (5, 9, 9)))       # boundary equality in both
        self.assertEqual(self.lk(it, (9, 10))[:2], (C, (5, 9, 9)))
        self.assertIsNone(self.lk(it, (None, 9)))          # not a superset

    def test_unresolved_never_used(self):
        self.assertIsNone(self.lk([((9, 9), rec(U))], (3, 3)))
        self.assertIsNone(self.lk([((None, None), rec(U))], (3, 3)))
        it = [((9, 9), rec(U)), ((8, 8), rec(C, (1, 1, 1)))]
        self.assertEqual(self.lk(it, (5, 5))[:2], (pb.CERTIFIED, (1, 1, 1)))

    def test_overlapping_duplicates_and_ties(self):
        it = [((8, 3), rec(C, (4, 2, 2))), ((3, 8), rec(C, (4, 2, 2))), ((8, 3), rec(C, (4, 2, 2))),   # same box twice
              ((6, 6), rec(C, (9, 1, 5))), ((None, None), rec(C, (7, 5, 5)))]
        self.assertEqual(self.lk(it, (3, 3))[:2], (C, (4, 2, 2)))
        # contradictory on purpose: both the root (7,5,5) and (6,6) with (9,1,5) are valid sources; either is acceptable
        self.assertIn(self.lk(it, (5, 5))[:2], [(C, (7, 5, 5)), (C, (9, 1, 5))])
        self.assertIsNone(self.lk([((6, 6), rec(C, (9, 1, 7)))], (5, 5)))

    def test_inconsistent_state_returns_a_valid_source(self):
        rng = random.Random(7)
        seen_conflict = 0
        for _ in range(3000):
            n = rng.randint(1, 12)
            done, ix = {}, InheritanceIndex()
            for _ in range(n):
                b = (rng.choice(COORD), rng.choice(COORD))
                if b in done:
                    continue
                st = rng.choice([I, C, C, U])
                r = rec(st, (rng.randint(0, 3), rng.randint(0, 6), rng.randint(0, 6)) if st == C else None)
                done[b] = r
                ix.add(b, r)
            for _ in range(10):
                q = (rng.choice(COORD), rng.choice(COORD))
                if q in done:
                    continue
                all_m = linear_lookup(done.items(), q, all_matches=True)
                got = ix.lookup(q)
                self.assertEqual(got is None, not all_m)
                if got:
                    valid(done, q, got)
                    self.assertIn((got[0], got[1]), {(s, v) for s, v, _ in all_m})
                    seen_conflict += len({(s, v) for s, v, _ in all_m}) > 1
        self.assertGreater(seen_conflict, 0)               # the generator did produce contradictory states

    def test_consistent_states_match_exactly_incrementally_and_after_reload(self):
        rng = random.Random(11)
        for _ in range(400):
            P = [(rng.randint(0, 9), rng.randint(0, 6), rng.randint(0, 6)) for _ in range(rng.randint(0, 9))]

            def truth(b):
                ok = [p for p in P if pb.contains(b, p)]
                return rec(I) if not ok else rec(C, min(ok, key=lambda p: (-p[0], p[1], p[2])))
            boxes = list({(rng.choice(COORD), rng.choice(COORD)) for _ in range(20)})
            rng.shuffle(boxes)
            done, ix = {}, InheritanceIndex()
            for b in boxes:
                got, ref = ix.lookup(b), linear_lookup(done.items(), b)
                self.assertEqual(got is None, ref is None)
                if got:
                    self.assertEqual((got[0], got[1]), (ref[0], ref[1]))
                    self.assertEqual(truth(b)["status"], got[0])
                    if got[0] == C:
                        self.assertEqual(tuple(truth(b)["vector"]), tuple(got[1]))
                r = truth(b)
                done[b] = r
                ix.add(b, r)
            fresh = InheritanceIndex()                     # reconstruction from the stored records
            for b, r in done.items():
                fresh.add(b, r)
            for q in [(rng.choice(COORD), rng.choice(COORD)) for _ in range(30)]:
                if q in done:
                    continue
                a, c = ix.lookup(q), fresh.lookup(q)
                self.assertEqual(None if a is None else a[:2], None if c is None else c[:2])
                ref = linear_lookup(done.items(), q)
                self.assertEqual(None if a is None else a[:2], None if ref is None else ref[:2])


class ReducedInstances(unittest.TestCase):
    def run_pair(self, solve_factory, inst):
        a = pb.Enumerator(solve_factory())
        b = IndexedEnumerator(solve_factory())
        self.assertEqual(a.run(), "complete")
        self.assertEqual(b.run(), "complete")
        return a, b

    def same(self, a, b):
        self.assertEqual(set(a.points), set(b.points))
        self.assertEqual(set(a.done), set(b.done))
        for k, r in a.done.items():
            self.assertEqual(r["status"], b.done[k]["status"])
            self.assertEqual(r.get("vector"), b.done[k].get("vector"))
        for k in ("box_solves", "solver_calls", "inherited", "inherited_infeasible", "duplicate_vectors"):
            self.assertEqual(a.stats[k], b.stats[k], k)
        self.assertEqual(a.complete(), b.complete())

    def test_complete_fronts_equal_the_exhaustive_oracle(self):
        inh = 0
        for seed in range(30):
            inst = tiny(seed)
            ref = exact(inst)
            for factory in (lambda: pb.oracle_box_solver(eo, inst), lambda: pb.milp_box_solver(solver, inst, no_verify, 20)):
                a, b = self.run_pair(factory, inst)
                self.same(a, b)
                self.assertEqual(set(b.points), ref, seed)
                self.assertTrue(b.complete())
                inh += b.stats["inherited"] + b.stats["inherited_infeasible"]
        self.assertGreater(inh, 0)                         # the inheritance paths were exercised

    def test_ties_duplicates_overlap_and_infeasible_instances(self):
        for seed in range(30):
            inst = tiny(seed, k=4, dup=True)
            a, b = self.run_pair(lambda: pb.oracle_box_solver(eo, inst), inst)
            self.same(a, b)
            self.assertEqual(set(b.points), exact(inst))
        inst = eo.parse_instance({"roles": {"A": ["a"], "B": ["b1", "b2"]}, "fidelity": {"A": {"a": 0}, "B": {"b1": 0, "b2": 0}},
                                  "power": {"A": {"a": 0}, "B": {"b1": 0, "b2": 0}},
                                  "edges": [{"roles": ["A", "B"], "separation": {"a": {"b1": 1, "b2": 1}}}],
                                  "conflicts": [[["A", "a"], ["B", "b1"]], [["A", "a"], ["B", "b2"]]]})
        a, b = self.run_pair(lambda: pb.oracle_box_solver(eo, inst), inst)
        self.same(a, b)
        self.assertEqual(b.points, {})

    def test_checkpoint_serialization_and_reload_both_ways(self):
        for seed in range(12):
            inst = tiny(seed)
            full = pb.Enumerator(pb.oracle_box_solver(eo, inst))
            full.run()
            for first, second in ((IndexedEnumerator, pb.Enumerator), (pb.Enumerator, IndexedEnumerator), (IndexedEnumerator, IndexedEnumerator)):
                with tempfile.TemporaryDirectory() as tmp:
                    path = Path(tmp) / "s.json"
                    part = first(pb.oracle_box_solver(eo, inst))
                    part.run(max_box_solves=3, checkpoint=path)
                    st = json.loads(path.read_text())
                    self.assertEqual(st, json.loads(json.dumps(part.to_state())))      # same format as the original
                    resumed = second(pb.oracle_box_solver(eo, inst), st)
                    if isinstance(resumed, IndexedEnumerator):
                        self.assertEqual(resumed.index.size()["distinct_vectors"],
                                         len({tuple(r["vector"]) for _, r in st["done"] if r["status"] == C}))
                    resumed.run()
                    self.same(full, resumed)

    def test_unresolved_box_is_never_inherited_from(self):
        inst = tiny(2)
        inner = pb.oracle_box_solver(eo, inst)
        target = {}

        def flaky(b2, b3):
            if (b2, b3) != (None, None) and not target:
                target["box"] = (b2, b3)
                return pb.BoxOutcome(pb.UNRESOLVED, notes=["injected failure"])
            return inner(b2, b3)

        e = IndexedEnumerator(flaky)
        self.assertEqual(e.run(), "unresolved_boxes")
        box = target["box"]
        self.assertEqual(e.done[box]["status"], U)
        self.assertEqual(e.unresolved(), [box])
        sub = (-1 if box[0] is None else box[0] - 1 if box[0] > 0 else 0, box[1])
        hit = e.index.lookup((sub[0], sub[1]))
        if hit is not None:
            self.assertNotEqual(hit[2], box)               # never sourced from the unresolved record
        reloaded = IndexedEnumerator(inner, json.loads(json.dumps(e.to_state())))
        self.assertEqual(reloaded.unresolved(), [box])
        self.assertNotIn(box, [s for st in reloaded.index.stairs for s in st.src] + reloaded.index.infeasible.src)


class StoredResults(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.val = json.loads((R6E / "validation.json").read_text())
        cls.bench = json.loads((R6E / "benchmark.json").read_text())

    def test_replay_and_differential_have_zero_mismatches(self):
        v = self.val
        self.assertEqual(v["mismatches_total"], 0)
        for c, x in v["instances"].items():
            r = x["replay_all_pops_indexed_vs_stored"]
            self.assertEqual(r["pops"], x["done_boxes"])
            self.assertEqual(r["mismatches"], 0)
            self.assertGreater(r["inherited_checked"], 10000)
            lin = x["replay_linear_sample"]
            self.assertEqual(lin["mismatches"], 0)
            self.assertGreater(lin["sampled_inherited"], 100)
            self.assertGreater(lin["sampled_solved"], 100)
            d = x["final_state_differential"]
            self.assertEqual(d["mismatches"], 0)
            self.assertGreater(d["queries"], 500)
            self.assertEqual(x["reload_roundtrip"]["mismatches"], 0)

    def test_benchmark_is_measured_and_matched(self):
        b = self.bench
        self.assertLessEqual(b["end_to_end_total_solver_wall_s"], 300)
        for c, x in b["instances"].items():
            self.assertTrue(x["end_to_end"]["identical_points"] and x["end_to_end"]["identical_done_status"])
            self.assertGreater(x["lookup"]["speedup_median"], 1.0)
            self.assertGreater(x["end_to_end"]["throughput_ratio_indexed_over_original"], 1.0)
            self.assertLess(x["lookup"]["index_extra_memory_mb"], 200)
        self.assertLess(b["peak_rss_mb"], 3000)


if __name__ == "__main__":
    unittest.main()
