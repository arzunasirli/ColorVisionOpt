"""Tests for the OLED color-power model (standard library unittest).

Run from the repository root:
    .venv/bin/python -B -m unittest discover -s oled_model -p "oled_tests.py" -v

The re-fit test needs numpy and scipy and is skipped without them.
"""

from __future__ import annotations

import importlib.util
import json
import os
import random
import unittest

import oled_power as op

HAVE_SCIPY = all(importlib.util.find_spec(m) for m in ("numpy", "scipy"))

# Second, independent transcription of Table 2 (Lee and Song 2020), kept
# separately from the CSV so the two copies cross-check each other.
TABLE2 = [
    (1, (255, 0, 0), 0.110147), (2, (191, 0, 0), 0.094307), (3, (127, 0, 0), 0.08665),
    (4, (63, 0, 0), 0.084093), (5, (0, 255, 0), 0.104766), (6, (0, 191, 0), 0.082643),
    (7, (0, 127, 0), 0.075531), (8, (0, 63, 0), 0.076228), (9, (0, 0, 255), 0.170088),
    (10, (0, 0, 191), 0.126463), (11, (0, 0, 127), 0.101761), (12, (0, 0, 63), 0.087981),
    (13, (0, 255, 255), 0.255708), (14, (0, 191, 191), 0.190862), (15, (0, 127, 127), 0.142609),
    (16, (0, 63, 63), 0.11849), (17, (255, 0, 255), 0.219727), (18, (191, 0, 191), 0.166353),
    (19, (127, 0, 127), 0.132916), (20, (63, 0, 63), 0.111348), (21, (255, 255, 0), 0.179144),
    (22, (191, 191, 0), 0.151062), (23, (127, 127, 0), 0.12312), (24, (63, 63, 0), 0.101873),
    (25, (255, 255, 255), 0.26389), (26, (191, 191, 191), 0.12521), (27, (127, 127, 127), 0.073536),
    (28, (63, 63, 63), 0.072374), (29, (0, 0, 0), 0.067256),
]


def load_selection():
    with open(op.SELECTION_JSON, encoding="utf-8") as handle:
        return json.load(handle)


class PublishedData(unittest.TestCase):
    def test_csv_matches_independent_transcription(self):
        ms = op.load_measurements()
        self.assertEqual([(m.index, m.rgb, m.power) for m in ms], TABLE2)
        self.assertEqual(ms[27].label, "While (25%)")  # typo kept as printed

    def test_provenance_record(self):
        path = os.path.join(op.HERE, "data", "lee_song_2020_table2.provenance.json")
        with open(path, encoding="utf-8") as handle:
            prov = json.load(handle)
        self.assertEqual(prov["source"]["doi"], "10.3390/en13102425")
        self.assertIn("entire smartphone", prov["measurement_conditions_stated"]["measured_quantity"])
        self.assertIn("brightness setting", prov["measurement_conditions_not_stated"])

    def test_lookup_table_exact_colors_only(self):
        self.assertEqual(op.lut_delta_power((0, 0, 0)), 0.0)
        self.assertAlmostEqual(op.lut_delta_power((255, 255, 255)), 0.26389 - 0.067256, places=12)
        for unlisted in ((254, 255, 255), (128, 128, 128), (10, 20, 30), (255, 128, 0)):
            self.assertIsNone(op.lut_delta_power(unlisted))  # no interpolation or extrapolation
        with self.assertRaises(ValueError):
            op.lut_delta_power((256, 0, 0))


class ColorTransforms(unittest.TestCase):
    def test_srgb_eotf(self):
        self.assertEqual(op.srgb_to_linear(0), 0.0)
        self.assertAlmostEqual(op.srgb_to_linear(255), 1.0, places=12)
        self.assertAlmostEqual(op.srgb_to_linear(127), ((127 / 255 + 0.055) / 1.055) ** 2.4, places=12)
        self.assertAlmostEqual(op.srgb_to_linear(10), 10 / 255 / 12.92, places=12)
        values = [op.srgb_to_linear(v) for v in range(256)]
        self.assertTrue(all(a < b for a, b in zip(values, values[1:])))

    def test_input_validation(self):
        for bad in ((0, 0), (0, 0, -1), (0, 0, 1.0), (0, 0, True)):
            with self.assertRaises(ValueError):
                op.features(bad, "raw")
        with self.assertRaises(ValueError):
            op.features((0, 0, 0), "power")


class SelectedModel(unittest.TestCase):
    def setUp(self):
        self.sel = load_selection()
        self.model = op.load_selected_model()

    def test_selection_follows_the_fixed_rule(self):
        cands = {n: m for n, m in self.sel["models"].items() if m["kind"] == "candidate"}
        best = min(m["loco"]["RMSE"] for m in cands.values())
        within = [n for n, m in cands.items() if m["loco"]["RMSE"] <= best * 1.05]
        expected = min(within, key=lambda n: (cands[n]["n_params"], cands[n]["loco"]["RMSE"]))
        self.assertEqual(self.sel["selected_model"], expected)
        lo = cands[expected]["loco"]
        adequate = lo["R2"] >= 0.90 and lo["max_abs_error"] <= 0.02
        self.assertEqual(self.sel["regression_adequate"], adequate)
        self.assertEqual(self.sel["primary_cost_source"] == "regression", adequate)

    def test_physical_constraints(self):
        self.assertTrue(all(c >= 0 for c in self.model.coefficients))
        self.assertEqual(self.model.delta_power((0, 0, 0)), 0.0)
        rng = random.Random(0)
        for _ in range(500):
            rgb = tuple(rng.randint(0, 255) for _ in range(3))
            d = self.model.delta_power(rgb)
            self.assertGreaterEqual(d, 0.0)
            self.assertLessEqual(d, self.model.max_delta_power() + 1e-15)
            for k in range(3):  # monotone in each channel
                if rgb[k] < 255:
                    up = list(rgb)
                    up[k] += 1
                    self.assertGreaterEqual(self.model.delta_power(tuple(up)), d)

    def test_all_regressions_reported_with_metrics(self):
        for name, m in self.sel["models"].items():
            for key in ("MAE", "RMSE", "R2", "max_abs_error", "pairwise_order_agreement"):
                self.assertIn(key, m["loco"], name)
            self.assertEqual(len(m["loco_residuals"]), 28, name)

    @unittest.skipUnless(HAVE_SCIPY, "numpy/scipy not installed")
    def test_results_reproduce_from_published_data(self):
        import fit_models
        models = fit_models.evaluate(op.load_measurements())
        chosen, adequate = fit_models.select(models)
        self.assertEqual((chosen, adequate), (self.sel["selected_model"], self.sel["regression_adequate"]))
        for name, m in models.items():
            for a, b in zip(m["coefficients"], self.sel["models"][name]["coefficients"]):
                self.assertAlmostEqual(a, b, places=12)
            for key, value in m["loco"].items():
                self.assertAlmostEqual(value, self.sel["models"][name]["loco"][key], places=12)

    def test_metric_definitions(self):
        import math
        # Hand example: errors +1, -1, +2 around measured mean 2.
        measured, predicted = [1.0, 2.0, 3.0], [2.0, 1.0, 5.0]
        if HAVE_SCIPY:
            import fit_models
            m = fit_models.metrics(measured, predicted)
            self.assertAlmostEqual(m["MAE"], 4 / 3)
            self.assertAlmostEqual(m["RMSE"], math.sqrt(2))
            self.assertAlmostEqual(m["R2"], 1 - 6 / 2)
            self.assertAlmostEqual(m["max_abs_error"], 2.0)
            self.assertAlmostEqual(fit_models.pairwise_order_agreement(measured, predicted), 2 / 3)


class ObjectiveAndScaling(unittest.TestCase):
    def test_interface_power_hand_example(self):
        lut = op.lut_delta_power
        fractions = {"background": 0.70, "text": 0.10, "accent": 0.05}
        palette = {"background": (0, 0, 0), "text": (255, 255, 255), "accent": (0, 0, 255)}
        expected = 0.70 * 0.0 + 0.10 * (0.26389 - 0.067256) + 0.05 * (0.170088 - 0.067256) + 0.003
        self.assertAlmostEqual(op.interface_power(fractions, palette, lut, fixed_term=0.001, held_term=0.002),
                               expected, places=12)
        with self.assertRaises(ValueError):  # unlisted color under the lookup table
            op.interface_power({"text": 0.1}, {"text": (128, 128, 128)}, lut)

    def test_held_pixel_bound(self):
        # Published range: black (dP = 0) to white (largest published dP).
        top = max(m.power for m in op.load_measurements()) - 0.067256
        self.assertAlmostEqual(top, 0.26389 - 0.067256)
        self.assertAlmostEqual(op.held_pixel_error_bound(0.0179, top), 0.0179 * top)
        with self.assertRaises(ValueError):
            op.held_pixel_error_bound(1.5, top)

    def test_rounding_bound_holds(self):
        rng = random.Random(1)
        q, p_ref = 10_000, 0.26389 - 0.067256
        for _ in range(2000):
            n = rng.randint(1, 20)
            values = [rng.random() * p_ref / n for _ in range(n)]
            approx = p_ref / q * sum(op.integer_cost(v, q, p_ref) for v in values)
            self.assertLessEqual(abs(approx - sum(values)), op.rounding_error_bound(n, q, p_ref) + 1e-15)
        for bad in ((float("nan"), q, p_ref), (0.1, 0, p_ref), (0.1, q, 0.0)):
            with self.assertRaises(ValueError):
                op.integer_cost(*bad)


class Math4B(unittest.TestCase):
    def test_regression_held_bound_valid_for_all_srgb(self):
        model = op.load_selected_model()
        bound_range = model.max_delta_power()
        levels = list(range(0, 256, 15)) + [255]
        for rgb in ((r, g, b) for r in levels for g in levels for b in levels):
            self.assertLessEqual(model.delta_power(rgb), bound_range + 1e-15)
            self.assertGreaterEqual(model.delta_power(rgb), 0.0)
        self.assertAlmostEqual(op.held_pixel_bound("regression", 0.0179), 0.0179 * bound_range)

    def test_lut_held_bound_requires_explicit_assumption(self):
        self.assertIsNone(op.held_pixel_bound("lut", 0.0179))
        conditional = op.held_pixel_bound("lut", 0.0179, assume_lut_bounded_by_white=True)
        self.assertAlmostEqual(conditional, 0.0179 * (0.26389 - 0.067256))
        with self.assertRaises(ValueError):
            op.held_pixel_bound("other", 0.0179)

    def test_restricted_lut_domain(self):
        colors = op.lut_colors()
        self.assertEqual(len(colors), 29)
        self.assertEqual(len(set(colors)), 29)
        for rgb in colors:
            self.assertIsNotNone(op.lut_delta_power(rgb))

    def test_emission_proxy(self):
        for w in ((1 / 3, 1 / 3, 1 / 3), (0.2, 0.3, 0.5), (1.0, 0.0, 0.0)):
            self.assertEqual(op.emission_proxy((0, 0, 0), w), 0.0)
            self.assertAlmostEqual(op.emission_proxy((255, 255, 255), w), 1.0)
            vals = [op.emission_proxy((v, v, v), w) for v in range(256)]
            self.assertTrue(all(a <= b for a, b in zip(vals, vals[1:])))
        for bad in ((0.5, 0.5, 0.5), (-0.1, 0.6, 0.5), (float("nan"), 0.5, 0.5), (0.5, 0.5)):
            with self.assertRaises(ValueError):
                op.emission_proxy((10, 20, 30), bad)

    def test_proxy_check_reproduces(self):
        import evidence_4b
        with open(os.path.join(op.HERE, "results", "math4b_proxy_check.json"), encoding="utf-8") as handle:
            stored = json.load(handle)
        fresh = evidence_4b.run()
        for name, v in fresh["proxies"].items():
            self.assertAlmostEqual(v["pairwise_order_agreement"],
                                   stored["proxies"][name]["pairwise_order_agreement"], places=12)

    def test_math4_results_preserved(self):
        sel = load_selection()
        self.assertEqual(sel["selected_model"], "linear_rgb_free")
        self.assertFalse(sel["regression_adequate"])
        self.assertEqual(sel["selection_rule"],
                         {"rmse_tolerance": 0.05, "adequate_R2": 0.90, "adequate_max_abs_error": 0.02})
        expected = [0.03344, 0.047449, 0.102569]
        for a, b in zip(sel["models"]["linear_rgb_free"]["coefficients"], expected):
            self.assertAlmostEqual(a, b, places=6)


if __name__ == "__main__":
    unittest.main()
