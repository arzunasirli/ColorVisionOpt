"""Regression and integration tests for Math 5.

Run from the repository root after triobjective.run_math5 has produced its results:

    PYTHONPATH=src .venv/bin/python -B -m unittest triobjective.math5_tests -v
"""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from experiments import run_phase2a as p2a
from experiments.build_phase1b import ROLES
from oled_model import powertutor_model as pt
from solver_prototype import milp_prototype as solver
from triobjective import run_math5 as m5

eo = solver.oracle
RESULTS = m5.OUT / "math5_results.json"
CASES = {c.metadata["id"]: c for c in p2a.load_cases()}


def reduced(raw, keep):
    """Sub-instance keeping the first `keep` candidates of every role (c00 is the original)."""
    roles = {r: cands[:keep] for r, cands in raw["roles"].items()}
    allowed = {(r, c) for r, cs in roles.items() for c in cs}
    out = {
        "roles": roles,
        "fidelity": {r: {c: raw["fidelity"][r][c] for c in cs} for r, cs in roles.items()},
        "power": {r: {c: raw["power"][r][c] for c in cs} for r, cs in roles.items()},
        "power_constant": raw["power_constant"],
        "edges": [{"roles": e["roles"], "separation": {a: {b: e["separation"][a][b] for b in roles[e["roles"][1]]}
                                                       for a in roles[e["roles"][0]]}} for e in raw["edges"]],
        "conflicts": [c for c in raw["conflicts"] if all(tuple(m) in allowed for m in c)],
    }
    return out


class PowerCoefficients(unittest.TestCase):
    def test_coefficients_match_independent_model(self):
        for cid, case in CASES.items():
            alpha, beta, held = m5.theme_power_inputs(case.metadata["theme"])
            raw, inst = m5.build_model(case, alpha, held)
            for role in ROLES:
                for cand, value in raw["power"][role].items():
                    rgb = m5.hex_rgb(case.domains[role][cand])
                    exact = m5.Q * alpha[role] * pt.unit_power(rgb) / pt.WHITE_UNIT_POWER
                    self.assertLessEqual(abs(value - exact), 0.5 + 1e-9, (cid, role, cand))
                    self.assertGreaterEqual(value, 0)
                    self.assertLessEqual(value, round(m5.Q * alpha[role]))
            self.assertEqual(raw["power_constant"], round(m5.Q * held / m5.P_REF))
            self.assertLessEqual(raw["power_constant"], m5.Q * beta)
            self.assertEqual(inst.roles, ROLES)

    def test_fidelity_and_separation_encodings_preserved(self):
        for cid, case in CASES.items():
            alpha, _, held = m5.theme_power_inputs(case.metadata["theme"])
            raw, inst = m5.build_model(case, alpha, held)
            original = json.loads((m5.SOURCE / case.metadata["solver_input"]).read_text())
            for key in ("roles", "fidelity", "edges", "conflicts"):
                self.assertEqual(raw[key], original[key], (cid, key))

    def test_verification_rejects_tampering(self):
        case = CASES["flatly-8"]
        alpha, _, held = m5.theme_power_inputs("flatly")
        _, inst = m5.build_model(case, alpha, held)
        rows = json.loads(RESULTS.read_text())["instances"]
        point = next(r for r in rows if r["id"] == "flatly-8")["front"][0]
        ids = tuple(point["candidate_ids"][r] for r in ROLES)
        good = m5.vec(point)
        m5.verify(case, inst, alpha, held, ids, good)
        with self.assertRaises(ValueError):
            m5.verify(case, inst, alpha, held, ids, (good[0], good[1], good[2] + 1))
        with self.assertRaises(ValueError):
            m5.verify(case, inst, alpha, held, ids, good, eps3=good[2] - 1)


class OracleIntegration(unittest.TestCase):
    """The reused solver on real Math 5 coefficients, against exhaustive enumeration."""

    def test_payoff_and_epsilon_match_oracle_on_reduced_instances(self):
        for cid, keep in (("flatly-8", 2), ("darkly-8", 2), ("lux-8", 2), ("darkly-8", 3)):
            case = CASES[cid]
            alpha, _, held = m5.theme_power_inputs(case.metadata["theme"])
            raw, _ = m5.build_model(case, alpha, held)
            sub = eo.parse_instance(reduced(raw, keep))
            ref_table = eo.payoff_table(sub)
            if ref_table is None:
                self.assertTrue(all(r.status == solver.INFEASIBLE for r in solver.payoff_table(sub)))
                continue
            for method in ("threshold", "marginal"):
                rows = solver.payoff_table(sub, method, 20.0)
                self.assertEqual([r.objectives for r in rows], [p.objectives for p in ref_table], (cid, method))
            front = eo.pareto_front(sub)
            w = eo.range_weights(ref_table)
            self.assertGreater(len(front.points), 1, cid)  # guards against a vacuous test
            for point in front.points:
                _, a, b = point.objectives
                res = solver.epsilon_constraint(sub, a, b, *w, method="threshold", time_limit=20.0)
                self.assertTrue(res.certified)
                self.assertEqual(res.objectives, point.objectives, cid)


class Results(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = json.loads(RESULTS.read_text())

    def test_all_six_instances_and_meta(self):
        self.assertEqual(sorted(r["id"] for r in self.doc["instances"]), sorted(CASES))
        self.assertEqual(self.doc["meta"]["Q"], 100_000)
        self.assertFalse(self.doc["meta"]["complete_front_claimed"])
        self.assertIn("historical", self.doc["meta"]["label"])

    def test_fronts_are_nondominated_and_reverified(self):
        for r in self.doc["instances"]:
            case = CASES[r["id"]]
            alpha, _, held = m5.theme_power_inputs(case.metadata["theme"])
            _, inst = m5.build_model(case, alpha, held)
            vecs = [m5.vec(p) for p in r["front"]]
            self.assertEqual(len(vecs), len(set(vecs)))
            for v in vecs:
                self.assertFalse(any(m5.dominates(u, v) for u in vecs), r["id"])
            for p in r["front"]:
                again = m5.verify(case, inst, alpha, held, tuple(p["candidate_ids"][x] for x in ROLES), m5.vec(p))
                self.assertEqual(m5.vec(again), m5.vec(p))

    def test_payoff_rows_certified_and_cross_checked(self):
        for r in self.doc["instances"]:
            for a, b in zip(r["payoff_table"], r["payoff_cross_check_marginal"]):
                self.assertTrue(a["certified"], r["id"])
                if b["certified"]:
                    self.assertEqual(a["objectives"], b["objectives"])

    def test_cells_respect_budgets_and_statuses(self):
        for r in self.doc["instances"]:
            self.assertEqual(len(r["cells"]), len(r["eps2_grid"]) * len(r["eps3_grid"]))
            for c in r["cells"]:
                self.assertIn(c["status"], (solver.OPTIMAL, solver.FEASIBLE, solver.INFEASIBLE,
                                            solver.UNKNOWN, solver.ERROR, solver.NUMERICAL_FAILURE))
                if c["point"] is not None:
                    self.assertLessEqual(c["point"]["F2_encoded"], c["eps2"])
                    self.assertLessEqual(c["point"]["F3_encoded"], c["eps3"])

    def test_representatives_follow_rules(self):
        selected = json.loads((m5.OUT / "math5_selected_palettes.json").read_text())["palettes"]
        for r in self.doc["instances"]:
            pay = {tuple(p["order"]): tuple(p["objectives"]) for p in r["payoff_table"]}
            reps = {k: tuple(v) for k, v in r["representatives"].items()}
            self.assertEqual(reps["minimum_power"], pay[(3, 1, 2)])
            self.assertEqual(reps["maximum_separation"], pay[(1, 2, 3)])
            self.assertEqual(reps["minimum_deviation"], pay[(2, 1, 3)])
            self.assertIn(reps["balanced"], [m5.vec(p) for p in r["front"] if p["certified"]])
            for name, pal in selected[r["id"]].items():
                for role, cid in pal["candidate_ids"].items():
                    self.assertEqual(pal["assignment_hex"][role], CASES[r["id"]].domains[role][cid])

    def test_secondary_lut_reported_not_relaxed(self):
        for key, entry in self.doc["secondary_lut"].items():
            self.assertTrue(entry["roles_without_lut_candidates"], key)
            self.assertIn("STRUCTURALLY_INFEASIBLE", entry["status"])


class Helpers(unittest.TestCase):
    def test_dominance_and_dedup(self):
        p = lambda v, cert=True: {"F1_rank": v[0], "F2_encoded": v[1], "F3_encoded": v[2],
                                  "certified": cert, "sources": [str(v)]}
        pts = [p((5, 1, 1)), p((5, 1, 1), False), p((4, 1, 1)), p((5, 0, 2)), p((6, 3, 3))]
        front = m5.nondominated(pts)
        self.assertEqual([m5.vec(x) for x in front], [(6, 3, 3), (5, 0, 2), (5, 1, 1)])
        self.assertTrue(front[-1]["certified"])
        self.assertEqual(m5.budgets(0, 10), [0, 2, 5, 8, 10])
        self.assertEqual(m5.budgets(3, 3), [3])


if __name__ == "__main__":
    unittest.main()
