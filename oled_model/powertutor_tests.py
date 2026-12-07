"""Tests for the PowerTutor Nexus One model (Math 4C), standard library unittest.

Run from the repository root:
    .venv/bin/python -B -m unittest discover -s oled_model -p "powertutor_tests.py" -v

Known answers are derived here independently in exact rational arithmetic from
the integer form used by the source (per-pixel coefficients C/255^2 and
M/(255^2 * 9)), not from powertutor_model's normalized form.
"""

from __future__ import annotations

import importlib.util
import json
import math
import os
import random
import unittest
from fractions import Fraction as F

import powertutor_model as pt

HERE = os.path.dirname(os.path.abspath(__file__))
HAVE_IMAGING = all(importlib.util.find_spec(m) for m in ("numpy", "PIL"))

CR, CG, CB, MOD = F("3.0647e-6"), F("4.4799e-6"), F("6.4045e-6"), F("1.7582e-6")


def exact_unit(r, g, b):
    """Source integer form: C/255^2 * v^2 summed, minus M/(255^2 * 9) * (r+g+b)^2."""
    k = F(1, 255 * 255)
    return CR * k * r * r + CG * k * g * g + CB * k * b * b - MOD * k / 9 * (r + g + b) ** 2


def java_style(r, g, b):
    """Floating-point evaluation in the source's order of operations."""
    rc, gc, bc = 3.0647e-6 / 255 / 255, 4.4799e-6 / 255 / 255, 6.4045e-6 / 255 / 255
    mc = 1.7582e-6 / 255 / 255 / 3 / 3
    m = r + g + b
    return rc * (r * r) + gc * (g * g) + bc * (b * b) - mc * (m * m)


class Provenance(unittest.TestCase):
    def test_constants_match_pinned_source_record(self):
        with open(os.path.join(HERE, "data", "powertutor_source.json"), encoding="utf-8") as handle:
            src = json.load(handle)
        self.assertEqual(src["commit"], pt.SOURCE_COMMIT)
        c = src["constants"]
        self.assertEqual((c["channel_power_R"]["value"], c["channel_power_G"]["value"],
                          c["channel_power_B"]["value"]), (pt.C_R, pt.C_G, pt.C_B))
        self.assertEqual(c["modulation"]["value"], pt.MODULATION)
        self.assertEqual(c["base_power_mW"]["value"], pt.BASE_POWER_MW)
        self.assertEqual(len(src["files_sha256"]), 6)
        for digest in src["files_sha256"].values():
            self.assertRegex(digest, r"^[0-9a-f]{64}$")


class KnownAnswers(unittest.TestCase):
    FIXTURES = [(0, 0, 0), (255, 0, 0), (0, 255, 0), (0, 0, 255), (0, 255, 255), (255, 0, 255),
                (255, 255, 0), (255, 255, 255), (128, 128, 128), (12, 34, 56), (1, 255, 255), (37, 0, 200)]

    def test_against_exact_rational_values(self):
        for rgb in self.FIXTURES:
            expected = float(exact_unit(*rgb))
            self.assertAlmostEqual(pt.unit_power(rgb), expected, delta=1e-18, msg=rgb)

    def test_hand_values(self):
        self.assertEqual(pt.unit_power((0, 0, 0)), 0.0)
        self.assertEqual(exact_unit(255, 255, 255), F("12.1909e-6"))           # C_R + C_G + C_B - M
        self.assertEqual(exact_unit(255, 0, 0), F("3.0647e-6") - F("1.7582e-6") / 9)
        self.assertAlmostEqual(pt.pixel_power((255, 255, 255)), 255 * 12.1909e-6, delta=1e-15)
        # Full white Nexus One screen at brightness 255: 365 + 255 * 384000 * 12.1909e-6 mW.
        expected = 365 + float(255 * 384000 * F("12.1909e-6"))
        self.assertAlmostEqual(pt.screen_power({(255, 255, 255): 1}), expected, delta=1e-9)
        self.assertAlmostEqual(expected, 1558.7329, places=3)

    def test_java_and_native_expression_equivalence(self):
        rng = random.Random(7)
        for _ in range(5000):
            rgb = tuple(rng.randint(0, 255) for _ in range(3))
            self.assertAlmostEqual(pt.unit_power(rgb), java_style(*rgb), delta=1e-18)

    def test_framebuffer_byte_order(self):
        # Java reads a big-endian int: r = bits 24-31, g = 16-23, b = 8-15.
        # Native reads bytes 0, 1, 2 of the same word. Both decode [R, G, B, X].
        word = bytes([10, 20, 30, 255])
        px = int.from_bytes(word, "big", signed=True)
        java = (px >> 24 & 0xFF, px >> 16 & 0xFF, px >> 8 & 0xFF)
        native = (word[0], word[1], word[2])
        self.assertEqual(java, (10, 20, 30))
        self.assertEqual(native, java)

    def test_max_power_formula_consistency(self):
        # Source getMaxPower: base + 255 * W * H * (C_R + C_G + C_B - M).
        expected = 365 + 255 * 480 * 800 * (3.0647e-6 + 4.4799e-6 + 6.4045e-6 - 1.7582e-6)
        self.assertAlmostEqual(pt.screen_power({(255, 255, 255): 7}), expected, delta=1e-9)

    def test_dissertation_sampling_figures_are_reproduced(self):
        # Dissertation: worst-case sigma "approximately 298mW" (half white, half black),
        # 13.4 mW with 500 samples from N = 800 x 480.
        span = pt.screen_power({(255, 255, 255): 1}) - pt.screen_power({(0, 0, 0): 1})
        self.assertAlmostEqual(span / 4, 298, delta=1.0)
        n, N = 500, 480 * 800
        sigma = span / 4 * math.sqrt(1 / n * (1 - (n - 1) / (N - 1)))
        self.assertAlmostEqual(sigma, 13.4, delta=0.1)


class ModelProperties(unittest.TestCase):
    def test_nonnegative_and_bounded_by_white(self):
        top = pt.WHITE_UNIT_POWER
        for rgb in pt.iter_rgb_cube(step=5):
            u = pt.unit_power(rgb)
            self.assertGreaterEqual(u, 0.0)
            self.assertLessEqual(u, top + 1e-20)

    def test_white_is_the_largest_cube_vertex(self):
        vertices = [(r, g, b) for r in (0, 255) for g in (0, 255) for b in (0, 255)]
        self.assertEqual(max(vertices, key=pt.unit_power), (255, 255, 255))

    def test_documented_non_monotonicity(self):
        # The modulation term makes u decrease slightly when red rises from 0 on cyan.
        self.assertLess(pt.unit_power((1, 255, 255)), pt.unit_power((0, 255, 255)))

    def test_brightness_scaling_and_validation(self):
        self.assertEqual(pt.pixel_power((200, 100, 50), 0), 0.0)
        self.assertAlmostEqual(pt.pixel_power((200, 100, 50), 102),
                               102 * pt.unit_power((200, 100, 50)), delta=1e-18)
        for bad in (-1, 256, 1.0, True):
            with self.assertRaises(ValueError):
                pt.pixel_power((0, 0, 0), bad)
        for bad in ((0, 0), (0, 0, 256), (0, 0, 1.5)):
            with self.assertRaises(ValueError):
                pt.unit_power(bad)

    def test_held_pixel_bound_covers_any_color(self):
        beta = 0.01795
        bound = pt.held_pixel_bound(beta)
        rng = random.Random(3)
        for _ in range(2000):
            observed = tuple(rng.randint(0, 255) for _ in range(3))
            recolored = tuple(rng.randint(0, 255) for _ in range(3))
            self.assertLessEqual(beta * abs(pt.pixel_power(observed) - pt.pixel_power(recolored)), bound + 1e-18)

    def test_interface_power_hand_example(self):
        value = pt.interface_power({"bg": 0.5, "text": 0.1}, {"bg": (255, 255, 255), "text": (0, 0, 0)},
                                   held_term=1e-5, brightness=255)
        self.assertAlmostEqual(value, 0.5 * 255 * 12.1909e-6 + 1e-5, delta=1e-15)


@unittest.skipUnless(HAVE_IMAGING, "numpy/Pillow not installed")
class RenderEvaluation(unittest.TestCase):
    def test_results_reproduce_and_bounds_hold(self):
        import evaluate_powertutor
        with open(os.path.join(HERE, "results", "powertutor_evaluation.json"), encoding="utf-8") as handle:
            stored = json.load(handle)
        fresh = evaluate_powertutor.run()
        self.assertEqual(fresh["input_sha256"], stored["input_sha256"])
        for theme, t in fresh["themes"].items():
            self.assertTrue(t["held_term_within_model_range"], theme)
            self.assertAlmostEqual(t["original_full_render"], stored["themes"][theme]["original_full_render"], delta=1e-15)
            for row in t["phase2a_renders"]:
                self.assertTrue(row["within_bound"], (theme, row["palette"]))
                if row["palette"] == "original":
                    self.assertAlmostEqual(row["error"], 0.0, delta=1e-15)
            sc = t["integer_scaling"]
            self.assertLessEqual(sc["rounding_bound_mW_per_pixel"], 0.01 * t["held_term_bound"])


if __name__ == "__main__":
    unittest.main()
