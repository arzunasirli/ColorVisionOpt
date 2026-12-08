"""Focused tests for Math 9.

    PYTHONPATH=src .venv/bin/python -B -m unittest math9.math9_tests -v
"""

from __future__ import annotations

import csv
import ctypes
import json
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from benchmarks import common
from colorvisionopt.brettel import brettel_tritan_srgb
from experiments.build_phase1b import ROLES
from math9 import cvd_models as cvd
from math9 import run_math9 as r9
from oled_model import powertutor_model as pt

ROOT = common.ROOT


def vendor_bytes(rgb8, deficiency):
    """Upstream DaltonLens byte function at severity 1, compiled from the unmodified vendor source."""
    with TemporaryDirectory() as tmp:
        src = Path(tmp) / "w.c"
        src.write_text('#include "libDaltonLens.c"\n')
        binary = Path(tmp) / "v.so"
        subprocess.run(["clang", "-shared", "-fPIC", "-O2", "-I", str(cvd.VENDOR), str(src), "-o", str(binary), "-lm"], check=True)
        lib = ctypes.CDLL(str(binary))
    buf = np.ascontiguousarray(np.concatenate([rgb8, np.full((len(rgb8), 1), 255)], axis=1), dtype=np.uint8)
    lib.dl_simulate_cvd_brettel1997.argtypes = [ctypes.c_int, ctypes.c_float, np.ctypeslib.ndpointer(np.uint8),
                                               ctypes.c_size_t, ctypes.c_size_t, ctypes.c_size_t]
    lib.dl_simulate_cvd_brettel1997(cvd.KIND[deficiency], 1.0, buf, len(buf), 1, 0)
    return buf[:, :3].astype(int)


class CVDModels(unittest.TestCase):
    def setUp(self):
        self.rgb8 = np.random.default_rng(0).integers(0, 256, size=(400, 3))
        self.rgb = self.rgb8 / 255

    def test_adapter_matches_accepted_tritan_and_upstream_protan_deutan(self):
        ours = cvd.brettel_srgb(self.rgb, "tritan")
        np.testing.assert_allclose(ours, np.clip(brettel_tritan_srgb(self.rgb, clip=False), 0, 1), atol=2e-6)
        for kind in ("protan", "deutan", "tritan"):
            ours8 = np.rint(cvd.brettel_srgb(self.rgb, kind) * 255).astype(int)
            self.assertLessEqual(np.abs(ours8 - vendor_bytes(self.rgb8, kind)).max(), 1, kind)

    def test_machado_severity_zero_is_identity_and_grey_is_stable(self):
        for kind in ("protan", "deutan"):
            np.testing.assert_allclose(cvd.machado_srgb(self.rgb, kind, 0), self.rgb, atol=1e-6)
            grey = np.repeat(np.linspace(0, 1, 11)[:, None], 3, axis=1)
            np.testing.assert_allclose(cvd.brettel_srgb(grey, kind), grey, atol=2e-3)

    def test_m100_variant_reproduces_accepted_instances(self):
        for cid in r9.IDS:
            inst, levels = r9.variant_instance(cid, "M100")
            raw = json.loads((ROOT / "triobjective" / "instances" / f"{cid}.json").read_text())
            accepted = r9.solver.parse_instance(raw)
            case = common.cases()[cid]
            self.assertEqual(set(inst.conflicts), set(accepted.conflicts), cid)
            self.assertEqual((inst.fidelity, inst.power, inst.power_constant),
                             (accepted.fidelity, accepted.power, accepted.power_constant))
            for new, old in zip(inst.edges, accepted.edges):
                for a, row in enumerate(old.table):
                    for b, rank in enumerate(row):
                        self.assertAlmostEqual(levels[new.table[a][b]], case.levels[rank], places=12)

    def test_tritan_scenario_identical_across_variants(self):
        base = cvd.labs(self.rgb, "M100")["tritan"]
        for v in cvd.VARIANTS:
            np.testing.assert_array_equal(cvd.labs(self.rgb, v)["tritan"], base)


class OLEDSensitivity(unittest.TestCase):
    def test_admissibility_condition(self):
        rng = np.random.default_rng(1)
        pts = rng.random((4000, 3))
        for name, f in r9.scenarios():
            info = r9.admissibility(f)
            self.assertTrue(info["all_positive"] and info["nonnegative_and_convex"], name)
            coeffs = tuple(c * k for c, k in zip(r9.NOMINAL, f))
            self.assertGreaterEqual(min(r9.u_value(p, coeffs) for p in pts), 0.0)
        # Above the limit the model goes negative at x proportional to 1/C.
        cr, cg, cb = pt.C_R, pt.C_G, pt.C_B
        bad = (cr, cg, cb, 1.01 * 9 / (1 / cr + 1 / cg + 1 / cb))
        x = np.array([1 / cr, 1 / cg, 1 / cb])
        self.assertLess(r9.u_value(x / x.max(), bad), 0.0)

    def test_scenarios_predeclared(self):
        names = [n for n, _ in r9.scenarios()]
        self.assertEqual(len(names), 49)
        self.assertEqual(len(set(names)), 49)

    def test_moments_reproduce_model_and_accepted_coefficients(self):
        rng = np.random.default_rng(2)
        for rgb8 in rng.integers(0, 256, size=(100, 3)):
            expected = 255 * pt.unit_power(tuple(int(v) for v in rgb8))
            self.assertAlmostEqual(r9.power(r9.moments_rgb(rgb8 / 255), (1, 1, 1, 1)), expected, delta=1e-17)
        for cid in r9.IDS:
            inst, _, _ = r9.perturbed_power_tables(cid, (1, 1, 1, 1))
            raw = json.loads((ROOT / "triobjective" / "instances" / f"{cid}.json").read_text())
            accepted = r9.solver.parse_instance(raw)
            self.assertEqual((inst.power, inst.power_constant), (accepted.power, accepted.power_constant), cid)


class StoredResults(unittest.TestCase):
    def read(self, name):
        with (r9.RES / name).open(newline="") as handle:
            return list(csv.DictReader(handle))

    def test_complete_and_consistent(self):
        self.assertEqual(len(self.read("cvd_evaluation.csv")), 6 * 5 * 4)
        regret = self.read("cvd_regret.csv")
        self.assertEqual(len(regret), 6 * 3 * 4)
        for r in regret:
            if r["status"] == "OPTIMAL" and r["palette_feasible_under_variant"] == "True":
                self.assertGreaterEqual(float(r["regret"]), -1e-12)
        self.assertEqual(len(self.read("oled_rankings.csv")), 6 * 49)
        self.assertEqual(len(self.read("oled_min_power_reoptimization.csv")), 6 * 16)
        meta = json.loads((r9.RES / "meta.json").read_text())
        self.assertLessEqual(meta["wall_s"], r9.BUDGET)
        for path, digest in meta["inputs_sha256"].items():
            self.assertEqual(r9.m5.sha256(ROOT / path), digest, path)


if __name__ == "__main__":
    unittest.main()
