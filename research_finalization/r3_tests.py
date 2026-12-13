"""Focused tests for the R3 driver (run in the math13 environment; no solver call, reads stored R3 results)."""
import json
import unittest
from pathlib import Path

from research_finalization import r3_min_power_tiebreak as r3

ROOT = Path(__file__).resolve().parents[1]
RES = json.loads((ROOT / "research_finalization" / "r3" / "results.json").read_text())


class R3Tests(unittest.TestCase):
    def test_constants(self):
        c = r3.constants()
        self.assertAlmostEqual(c["six_units_mW_per_pixel"], 1.8652077e-7, places=14)
        # six units equals the per-witness worst-case rounding bound (12 terms x 0.5 unit)
        self.assertEqual(c["per_witness_rounding_bound_units"], r3.SIX)

    def test_lexicographic_order_is_3_1_2(self):
        d = json.loads((ROOT / "triobjective/results/math5_results.json").read_text())
        for rec in d["instances"]:
            reps = rec["representatives"]["minimum_power"]
            row = next(p for p in rec["payoff_table"] if p["order"] == [3, 1, 2])
            self.assertEqual(list(reps["objectives"] if "objectives" in reps else row["objectives"]), row["objectives"])
        src = (ROOT / "triobjective/run_math5.py").read_text()
        self.assertIn('"minimum_power": pay[(3, 1, 2)]', src)

    def test_stored_minimum_matches(self):
        for r in RES["rows"]:
            self.assertEqual(r["F3_min"], r3.stored_min_power(r["instance"])[0][2])

    def test_all_certified_and_budgets(self):
        self.assertEqual(len(RES["rows"]), 6)
        for r in RES["rows"]:
            self.assertTrue(r["all_certified"], r["instance"])
            self.assertEqual(r["lower_bound_check"], "INFEASIBLE")
            for k, extra in (("B0_max", 0), ("B0_min", 0), ("B6_max", 6), ("B6_min", 6)):
                w = r[k]
                self.assertEqual(w["raw_statuses"] and set(w["raw_statuses"]), {"OPTIMAL"})
                self.assertLessEqual(w["F3"], r["F3_min"] + extra)
                self.assertGreaterEqual(w["F3"], r["F3_min"])
            self.assertEqual(r["B0_max"]["F3"], r["F3_min"])
            self.assertEqual(r["B0_min"]["F3"], r["F3_min"])

    def test_ordering_and_accepted(self):
        for r in RES["rows"]:
            self.assertLessEqual(r["B0_min"]["F1"], r["B0_max"]["F1"])
            self.assertLessEqual(r["B0_max"]["F1"], r["B6_max"]["F1"])
            self.assertLessEqual(r["B6_min"]["F1"], r["B6_max"]["F1"])
            self.assertTrue(r["accepted_equals_B0_max"])

    def test_unrounded_within_rounding_bound(self):
        for r in RES["rows"]:
            for k in ("B0_max", "B0_min", "B6_max", "B6_min"):
                self.assertLessEqual(abs(r[k]["unrounded_minus_encoded_units"]), 6.0 + 1e-9)

    def test_build_report_classification(self):
        w = {"constants": r3.constants(), "instances": {"x": {
            "stored_min_power_vector": [5, 10, 100], "lower_bound_check": {"F3_le_Fmin_minus_1": "INFEASIBLE"},
            "witnesses": {k: {"certified": True, "status": "CERTIFIED", "raw_statuses": ["OPTIMAL"], "vector": v}
                          for k, v in (("B0_max", [5, 10, 100]), ("B0_min", [5, 10, 100]), ("B6_max", [9, 8, 106]), ("B6_min", [5, 9, 106]))}}}}
        raw = {"x": {k: {"separation_delta_e2000": f1, "fidelity_delta_e2000": 1.0, "power_mW_per_pixel": f3 * w["constants"]["unit_mW_per_pixel"]}
                     for k, f1, f3 in (("accepted", 5.0, 100), ("B0_max", 5.0, 100), ("B0_min", 5.0, 100), ("B6_max", 9.0, 106), ("B6_min", 5.0, 106))}
               | {"accepted": {"separation_delta_e2000": 5.0, "fidelity_delta_e2000": 1.0, "power_mW_per_pixel": 0.0, "encoded": [5, 10, 100]}}}
        row = r3.build_report(w, raw)[0]
        self.assertTrue(row["all_certified"])
        self.assertTrue(row["accepted_equals_B0_max"])
        self.assertEqual(row["classification"], "separation_gain_with_6_units")
        self.assertEqual(row["gain_B6_over_B0_max_units"], 4)
        self.assertAlmostEqual(row["B6_max"]["unrounded_minus_encoded_units"], 0.0, places=9)


if __name__ == "__main__":
    unittest.main()
