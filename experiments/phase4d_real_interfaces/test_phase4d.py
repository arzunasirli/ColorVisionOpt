"""Focused Phase 4D checks. No optimization reruns."""

import json
from pathlib import Path

import numpy as np
import pytest

from verification import enumeration_oracle as oracle
from experiments.phase4d_real_interfaces import benchmark, model, render
from experiments.phase4d_real_interfaces.design import INTERFACES


HERE = Path(__file__).resolve().parent


def test_css_extraction_rejects_mixed_and_translucent_role_paints():
    class Page:
        def evaluate(self, _script, _roles):
            return self.values

    p = Page()
    p.values = {"tone": [["rgb(2, 3, 4)"], ["rgb(2, 3, 4)"]]}
    assert render.extract(p, {"tone": {}}) == {"tone": (2, 3, 4)}
    p.values["tone"].append(["rgba(2,3,4,0.4)"])
    with pytest.raises(ValueError, match="uniform opaque"):
        render.extract(p, {"tone": {}})


def test_composited_dom_context_checks_actual_foreground_and_backdrop():
    c = {"id": "x", "foreground": "#ffffff", "background": "bg", "foreground_alpha": .5,
         "black_overlay_alpha": 0, "minimum_ratio": 4.5}
    sample = {"foreground": "rgba(255,255,255,0.5)", "layers": ["rgb(0, 0, 0)"]}
    assert model.evaluate_dom([c], {"x": [sample]}, {"bg": "#000000"})["x"]["passes"]
    with pytest.raises(ValueError, match="Rendered context"):
        model.evaluate_dom([c], {"x": [sample]}, {"bg": "#101010"})


def test_pixel_accounting_closes_for_duplicate_original_colors_and_blends():
    original = np.array([[[0, 0, 0], [0, 0, 0], [20, 20, 20], [50, 50, 50]]], dtype=np.uint8)
    r = {"a": (0, 0, 0), "b": (0, 0, 0)}
    first, second = {"a": (10, 0, 0), "b": (0, 20, 0)}, {"a": (0, 0, 32), "b": (30, 30, 0)}
    a = np.array([[first["a"], first["b"], (12, 3, 4), (50, 50, 50)]], dtype=np.uint8)
    b = np.array([[second["a"], second["b"], (5, 6, 9), (50, 50, 50)]], dtype=np.uint8)
    assert render.count(original, [a, b], r, [first, second]) == {
        "a": 1, "b": 1, "blended": 1, "unmapped": 1}


def test_balanced_filters_duplicates_and_dominated_points():
    rows = [{"objectives": p} for p in ((0, 1, 1), (10, 10, 10), (5, 5, 5), (0, 10, 10), (5, 5, 5))]
    p, count = benchmark.balance(rows)
    assert count == 3 and p["objectives"] == (5, 5, 5)


@pytest.mark.parametrize("name", ("shop", "admin"))
def test_saved_variable_graphs_and_exact_palette_reconstruction(name):
    paths = [HERE / "results/instances" / f"{name}-{k}.json" for k in (8, 16)]
    small, large = [json.loads(p.read_text()) for p in paths]
    cfg = INTERFACES[name]
    assert len(small["milp"]["roles"]) == {"shop": 10, "admin": 13}[name]
    assert len(small["milp"]["edges"]) == {"shop": 5, "admin": 11}[name]
    for r in cfg["roles"]:
        assert small["tables"]["domains"][r] == large["tables"]["domains"][r][:8]
    for k, case in ((8, small), (16, large)):
        inst = oracle.parse_instance(case["milp"])
        selected = json.loads((HERE / "results/solves" / f"{name}-{k}.json").read_text())["representatives"]
        for row in selected.values():
            expected = tuple(row["assignment"][r] for r in inst.roles)
            actual = model.evaluate(cfg, inst, case["tables"], expected, objectives=row["objectives"])
            assert actual["feasible"] and actual["hex"] == row["hex"]
        assert sum(case["original_role_pixels"].values()) == 1280 * 960


def test_run_receipt_records_preserved_structure_and_timely_optimization():
    data = json.loads((HERE / "results/receipt.json").read_text())
    assert data["optimization_wall_s"] < data["optimization_wall_limit_s"]
    rows = json.loads((HERE / "results/render_results.json").read_text())
    assert all(r["structure_preserved"] for r in rows)
    assert all(all(v["passes"] for v in r["observed_wcag"].values())
               for r in rows if r["palette"] != "original")
