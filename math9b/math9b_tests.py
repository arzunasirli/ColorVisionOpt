"""Focused tests for Math 9B.

    PYTHONPATH=src .venv/bin/python -B -m unittest math9b.math9b_tests -v
"""

from __future__ import annotations

import csv
import json
import unittest

import numpy as np

from benchmarks import common
from experiments.build_phase1b import ROLES
from math7 import pareto_boxes as pb
from math9 import cvd_models as cvd
from math9b import core
from math9b import run_math9b as r9b
from solver_prototype import milp_prototype as solver

eo = solver.oracle


def read(name):
    with (r9b.RES / name).open(newline="") as handle:
        return list(csv.DictReader(handle))


def reduced(inst_raw, keep):
    roles = {r: c[:keep] for r, c in inst_raw["roles"].items()}
    allowed = {(r, c) for r, cs in roles.items() for c in cs}
    return eo.parse_instance({
        "roles": roles,
        "fidelity": {r: {c: inst_raw["fidelity"][r][c] for c in cs} for r, cs in roles.items()},
        "power": {r: {c: inst_raw["power"][r][c] for c in cs} for r, cs in roles.items()},
        "power_constant": inst_raw["power_constant"],
        "edges": [{"roles": e["roles"], "separation": {a: {b: e["separation"][a][b] for b in roles[e["roles"][1]]}
                                                       for a in roles[e["roles"][0]]}} for e in inst_raw["edges"]],
        "conflicts": [c for c in inst_raw["conflicts"] if all(tuple(m) in allowed for m in c)]})


def raw_of(inst):
    return {"roles": {r: list(c) for r, c in zip(inst.roles, inst.candidates)},
            "fidelity": {r: dict(zip(c, f)) for r, c, f in zip(inst.roles, inst.candidates, inst.fidelity)},
            "power": {r: dict(zip(c, p)) for r, c, p in zip(inst.roles, inst.candidates, inst.power)},
            "power_constant": inst.power_constant,
            "edges": [{"roles": [inst.roles[e.i], inst.roles[e.j]],
                       "separation": {a: {b: e.table[x][y] for y, b in enumerate(inst.candidates[e.j])}
                                      for x, a in enumerate(inst.candidates[e.i])}} for e in inst.edges],
            "conflicts": [[[inst.roles[r], inst.candidates[r][a]] for r, a in c] for c in inst.conflicts]}


class Core(unittest.TestCase):
    def test_accepted_configuration_reproduces_accepted_instances(self):
        for cid in ("flatly-8", "darkly-8", "lux-8", "flatly-16", "darkly-16", "lux-16"):
            inst, levels = core.build(cid, core.CONFIGS["C3_accepted"], core.CONFIGS["C3_accepted"])
            acc = solver.parse_instance(core.accepted_raw(cid))
            self.assertEqual(set(inst.conflicts), set(acc.conflicts), cid)
            case = common.cases()[cid]
            for n, o in zip(inst.edges, acc.edges):
                for a, row in enumerate(o.table):
                    for b, rank in enumerate(row):
                        self.assertAlmostEqual(levels[n.table[a][b]], case.levels[rank], places=12)

    def test_scenarios_and_configurations(self):
        rgb = np.random.default_rng(0).random((50, 3))
        labs = core.scenario_labs(rgb)
        self.assertEqual(set(labs), set(core.SCENARIOS))
        m100 = cvd.labs(rgb, "M100")
        np.testing.assert_array_equal(labs["tritan_BRETTEL"], m100["tritan"])
        np.testing.assert_array_equal(labs["protan_M100"], m100["protan"])
        self.assertEqual(core.CONFIGS["C4_extended"], core.SCENARIOS)
        self.assertEqual(len(core.SCENARIOS), 10)

    def test_normal_only_critical_conflicts_are_a_subset(self):
        for cid in ("flatly-8", "darkly-8", "lux-8"):
            realistic, _ = core.build(cid, ("normal",), ("normal",))
            accepted, _ = core.build(cid, ("normal",), core.CONFIGS["C3_accepted"])
            self.assertTrue(set(realistic.conflicts) <= set(accepted.conflicts))

    def test_configured_objectives_match_oracle_on_reduced_instances(self):
        for cid in ("flatly-8", "darkly-8", "lux-8"):
            for config in ("C1_normal", "C4_extended"):
                inst, _ = core.build(cid, core.CONFIGS[config], core.CONFIGS["C3_accepted"])
                sub = reduced(raw_of(inst), 2)
                ref = eo.lexicographic_optimum(sub, (1, 2, 3))
                out = pb.milp_box_solver(solver, sub, lambda *a: None, 20)(None, None)
                if ref is None:
                    self.assertEqual(out.status, pb.INFEASIBLE)
                else:
                    self.assertEqual(out.status, pb.CERTIFIED)
                    self.assertEqual(tuple(out.vector), tuple(ref.objectives), (cid, config))


class StoredResults(unittest.TestCase):
    def test_part_a_certified_and_cross_checked(self):
        a = read("a_price_of_ignoring_cvd.csv")
        self.assertEqual(len(a), 6 * 3 * 5)
        self.assertTrue(all(r["status"] == pb.CERTIFIED for r in a))
        checks = read("a_optimality_crosschecks.csv")
        self.assertEqual(len(checks), 6 * 3 * 16)
        self.assertTrue(all(r["ok"] == "True" for r in checks))
        for r in a:   # robustness ordering of optima on their own objectives
            if r["config"] in r9b.PRIMARY:
                self.assertAlmostEqual(float(r["own_objective_value"]), float(r[f"score_{r['config']}"]), places=12)

    def test_part_b_binding_terms_attain_the_minimum(self):
        for r in read("b_scenario_binding.csv")[:120]:
            ids = tuple(json.loads(r["candidate_ids"])[x] for x in ROLES)
            m = core.edge_matrix(r["instance"], ids)
            norm = {e["id"]: e["normalization_delta_e"] for e in core.graph(r["instance"])["separation_edges"]}
            for term in r["binding_terms"].split(";"):
                e, s = term.split("@")
                self.assertLessEqual(m[(e, s)] / norm[e], float(r["score_C3"]) + r9b.TIE)
            self.assertGreaterEqual(float(r["tritan_lowers_score_by"]), 0.0)

    def test_part_d_monotone_and_budget(self):
        self.assertTrue(all(r["monotone_nonincreasing"] == "True" for r in read("d_discretization.csv")))
        meta = json.loads((r9b.RES / "meta.json").read_text())
        self.assertLessEqual(meta["wall_s"], r9b.BUDGET)
        for path, digest in meta["inputs_sha256"].items():
            self.assertEqual(r9b.m5.sha256(core.ROOT / path), digest, path)


if __name__ == "__main__":
    unittest.main()
