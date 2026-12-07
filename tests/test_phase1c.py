import csv
import ctypes
from hashlib import sha256
import json

import numpy as np
import pytest

from colorvisionopt.brettel import brettel_tritan_srgb, native_library
from colorvisionopt.color_metrics import rgb8_to_srgb
from experiments.run_phase1c import ROOT, PRIMARY, SENSITIVITY, build, conflict, solve_instance, solver_contract


def test_pinned_daltonlens_sources():
    hashes = {
        "libDaltonLens.c": "6503e903876280e66e3fbaae983c0f647da502d1c555ac200e32cb04e2905999",
        "libDaltonLens.h": "9e6668897e9cbabbc339cef0de7158dcf4676a006a48a554b45fd7625360c59d",
        "LICENSE": "6b0382b16279f26ff69014300541967a356a666eb0b91b422f6862f6b7dad17e",
    }
    for filename, expected in hashes.items():
        assert sha256((ROOT / "vendor/libDaltonLens" / filename).read_bytes()).hexdigest() == expected


def test_float_tritan_matches_upstream_8bit_api_to_one_byte():
    levels = np.array([0, 16, 64, 128, 192, 255], dtype=np.uint8)
    rgb = np.stack(np.meshgrid(levels, levels, levels), axis=-1).reshape(-1, 3)
    rgba = np.full((len(rgb), 4), 255, dtype=np.uint8)
    rgba[:, :3] = rgb
    reference = native_library().dl_simulate_cvd_brettel1997
    reference.argtypes = [ctypes.c_int, ctypes.c_float, np.ctypeslib.ndpointer(dtype=np.uint8, flags="C_CONTIGUOUS"),
                          ctypes.c_size_t, ctypes.c_size_t, ctypes.c_size_t]
    reference.restype = None
    reference(2, 1.0, rgba, len(rgb), 1, 0)  # DLDeficiency_Tritan from the pinned header.
    estimate = brettel_tritan_srgb(rgb8_to_srgb(rgb))
    assert np.max(np.abs(estimate * 255 - rgba[:, :3])) <= 1.01
    np.testing.assert_array_equal(rgba[:, 3], 255)


def test_brettel_gamut_excursions_are_visible_before_clipping():
    swatches = [[1, 0, 0], [0, 0, 1], [0.5, 0.5, 0.5], [0, 0, 0]]
    raw = brettel_tritan_srgb(swatches, clip=False)
    assert raw[0, 0] > 1 and raw[0, 1] < 0
    assert raw[1, 0] < 0
    assert raw[2] == pytest.approx([0.5] * 3, abs=1e-5)
    np.testing.assert_allclose(brettel_tritan_srgb(swatches), np.clip(raw, 0, 1), atol=1e-12, rtol=0)


def test_proxy_values_cannot_change_primary_thresholds_or_solver_contract():
    graph = {"separation_edges": [{"id": "edge", "left": "success", "right": "danger",
                                   "normalization_delta_e": 10, "critical_floor_delta_e": 5}],
             "contrast_contexts": []}
    distances = [("test", 1, "edge", scenario, "c00", "c00", 6.0) for scenario in PRIMARY]
    first = solver_contract(1, graph, ([], [], distances, []))
    second = solver_contract(1, graph, ([], [], distances + [("test", 1, "edge", SENSITIVITY, "c00", "c00", 0.0)], []))
    assert first[0] == second[0] and first[2] == second[2]
    np.testing.assert_array_equal(first[1], second[1])
    assert not second[2]["critical_separation"]


def test_infeasibility_diagnostics_keep_joint_conflict_visible():
    contract = {
        "roles": {"left": ["a"], "right": ["b", "c"]},
        "fidelity": {"left": {"a": 0}, "right": {"b": 0, "c": 0}},
        "power": {"left": {"a": 0}, "right": {"b": 0, "c": 0}},
        "edges": [{"roles": ["left", "right"], "separation": {"a": {"b": 0, "c": 1}}}],
    }
    families = {"wcag": {conflict("left", "right", "a", "b")},
                "critical_separation": {conflict("left", "right", "a", "c")}}
    proof, points, _ = solve_instance(contract, np.array([0, 1]), families, 5)
    assert proof["combined_feasibility"] == "INFEASIBLE"
    assert set(proof["diagnostic_subsets"].values()) == {"OPTIMAL"}
    assert points == {}


def test_six_real_instance_outputs(tmp_path):
    build(tmp_path, 20)
    report = json.loads((tmp_path / "instances.json").read_text())
    assert report["power"] == "disabled_zero_placeholder"
    assert len(report["instances"]) == 6
    for row in report["instances"]:
        assert row["feasibility"]["combined_feasibility"] == "FEASIBLE"
        assert row["original"]["failed_contrast_contexts"] > 0
        for point in row["optimized"].values():
            assert point["failed_contrast_contexts"] == 0
            assert not point["status_pairs_below_floor"]
    for name, expected in (("pairwise_distances.csv", set(PRIMARY)), ("sensitivity_distances.csv", {SENSITIVITY})):
        with (tmp_path / name).open(newline="") as stream:
            assert {row["scenario"] for row in csv.DictReader(stream)} == expected
