"""Focused tests for Phase 5A4."""
import json
import os
from pathlib import Path

import numpy as np
import pytest

from colorvisionopt.color_metrics import delta_e_2000
from experiments.phase5a3_adaptive_repair import edges as e53, model3
from experiments.phase5a4_semantic_preservation import repair4, semantics
from math9b.core import scenario_labs

HERE = Path(__file__).resolve().parent


def item(path, key, state, structured, bg, color="rgb(255, 255, 255)", text=True):
    return {"path": path, "key": key, "state": state, "structured": structured, "evidence": ["test"], "bg": bg, "color": color,
            "opaque_bg": bg.startswith("rgb("), "text": text, "area": 100, "top": 0, "tag": "div"}


def test_structured_states_with_distinct_paints_are_high_confidence():
    items = [item("a", "k", "success", True, "rgb(0, 188, 140)"), item("b", "k", "danger", True, "rgb(231, 76, 60)")]
    high, unc, _ = semantics.relations(items)
    assert len(high) == 1 and not unc and high[0]["original_robust_de00"] >= 5


def test_text_only_states_and_unlabelled_repeats_are_uncertain():
    weak = [item("a", "k", "paid", False, "rgb(0, 70, 200)"), item("b", "k", "failed", False, "rgb(255, 160, 0)")]
    plain = [item("c", "j", None, False, "rgb(0, 0, 255)"), item("d", "j", None, False, "rgb(255, 200, 0)")]
    high, unc, _ = semantics.relations(weak + plain)
    assert not high and {u["reason"] for u in unc} == {"different states from text/title only",
                                                       "repeated component with different paints, no state evidence"}


def test_states_below_the_floor_are_reported_not_promoted():
    items = [item("a", "k", "success", True, "rgb(100, 100, 100)"), item("b", "k", "danger", True, "rgb(101, 100, 100)")]
    high, unc, _ = semantics.relations(items)
    assert not high and unc[0]["reason"] == "different states but originally below the floor"


def test_audit_detects_regression_and_policy_p_requires_original():
    rel = {"a": "a", "b": "b", "property": "background-color", "states": ["ok", "failed"], "evidence": [], "original_robust_de00": 30.0,
           "reason": "", "family": "k"}
    same = [item("a", "k", "ok", True, "rgb(10, 10, 10)"), item("b", "k", "failed", True, "rgb(10, 10, 10)")]
    apart = [item("a", "k", "ok", True, "rgb(0, 0, 0)"), item("b", "k", "failed", True, "rgb(90, 90, 90)")]
    assert semantics.audit([rel], same)[0]["status"] == "regressed"
    d = semantics.audit([rel], apart)[0]["rendered_robust_de00"]
    assert 5 <= d < 30 and semantics.audit([rel], apart, "F5")[0]["status"] == "preserved"
    assert semantics.audit([rel], apart, "P")[0]["status"] == "regressed"
    assert semantics.floors([rel], "F5") == [5.0] and semantics.floors([rel], "P") == [30.0]


def test_hooks_are_restored_even_on_error():
    with pytest.raises(RuntimeError):
        with repair4.hooks({"high": [], "uncertain": [], "compiled": [], "not_compiled": [], "suggested": [], "policy": "F5"}):
            assert e53.generic_edges is not repair4.ORIGINAL_GENERIC
            raise RuntimeError
    assert e53.generic_edges is repair4.ORIGINAL_GENERIC and model3.build is repair4.ORIGINAL_BUILD


def test_floor_conflicts_cover_every_pair_below_the_floor_including_a_fixed_end():
    from oled_model import powertutor_model as power
    from triobjective.run_math5 import S
    roles = {r: {"selector": r, "property": "background-color", "policy_proxy": "background", "extra_properties": ()} for r in ("r0", "r1")}
    cfg = {"roles": roles, "edges": [("r0", "r1", False)], "contexts": []}
    original = {"r0": (40, 160, 70), "r1": (220, 60, 50)}
    areas = {"r0": 50, "r1": 50, "blended": 0, "unmapped": 0}
    full = S * sum(0.5 * power.unit_power(v) for v in original.values())
    doms = {"r0": model3.base_domain("background", "#28a046"), "r1": model3.base_domain("background", "#dc3c32")}
    for pair, fixed in ((["r0", "r1"], {}), (["r0", "g9"], {"g9": ("#dc3c32", 1.0)})):
        state = {"high": [], "uncertain": [], "compiled": [{"roles": pair, "floor": 12.0}], "not_compiled": [], "suggested": [],
                 "policy": "P", "nodes": fixed}
        with repair4.hooks(state):
            raw, info, shown, labs = model3.build(cfg, original, areas, full, doms, {}, set())
        assert info["semantic_floor_conflicts"] > 0
        conflicts = {tuple(map(tuple, c)) for c in raw["conflicts"]}
        lb = labs["r1"] if pair[1] == "r1" else scenario_labs(np.array([[220, 60, 50]]) / 255)
        table = np.min([delta_e_2000(labs["r0"][s][:, None], lb[s][None, :]) for s in semantics.PRIMARY], axis=0)
        for i, j in np.argwhere(table < 12.0):
            if pair[1] == "r1":
                assert tuple(sorted([("r0", f"c{i:02}"), ("r1", f"c{j:02}")])) in conflicts
            else:
                assert all(tuple(sorted([("r0", f"c{i:02}"), ("r1", c)])) in conflicts for c in raw["roles"]["r1"])


def test_api_defaults_to_minimum_deviation():
    import inspect
    from experiments.phase5a4_semantic_preservation import api
    p = inspect.signature(api.refine_html).parameters
    assert p["order"].default == (2, 1, 3) and p["policy"].default == "F5"


def test_no_reference_input_in_the_algorithm():
    for f in ("semantics.py", "repair4.py"):
        t = (HERE / f).read_text()
        assert "annotation.json" not in t and "INTERFACES" not in t and "reference_config" not in t


@pytest.fixture(scope="module")
def browser():
    from playwright.sync_api import sync_playwright
    from experiments import render_themes as themes
    from experiments.phase4d_real_interfaces import benchmark as prior
    os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", str(themes.BROWSER_CACHE))
    with sync_playwright() as pw:
        b, _ = prior.browser_session(pw)
        yield b
        b.close()


def test_framework_free_states_end_to_end(browser, tmp_path):
    from experiments.phase5a_graph_extraction import benchmark as b5
    ctx, page, blocked, errors = b5.local_page(browser, HERE / "fixtures/states")
    assert not blocked and not errors
    high, unc, _ = semantics.relations(semantics.scan(page))
    assert {frozenset(r["states"]) for r in high} >= {frozenset({"ok", "failed"}), frozenset({"ok", "pending"}), frozenset({"failed", "pending"})}
    res = repair4.repair_page(page, tmp_path, None, None)
    ctx.close()
    assert res["semantic"]["critical_regressions"] == 0 and res["semantic"]["compiled_critical"]
    assert res["status"] in ("CONVERGED_NO_DETECTED_VIOLATIONS", "REVIEW_REQUIRED") and res["render_verification"]["structure_preserved"]
    if res["semantic"]["uncertain_regressions"]:
        assert res["status"] == "REVIEW_REQUIRED"


def test_stored_results():
    rows = json.loads((HERE / "results/comparison.json").read_text())
    receipt = json.loads((HERE / "results/receipt.json").read_text())
    freeze = json.loads((HERE / "FREEZE.json").read_text())
    # The recorded run stopped at the budget on the last (very large) external page; that is reported, not hidden.
    assert receipt["error"] in (None, "TimeoutError('Phase 5A4 reached its 300-second budget')")
    assert receipt["elapsed_s"] <= receipt["budget_s"] + 1.0
    assert receipt["implementation_sha256"] == freeze["implementation_sha256"]
    for r in rows:
        if r["condition"].startswith("5A4") and r.get("status") == "CONVERGED_NO_DETECTED_VIOLATIONS":
            assert r["critical_regressions"] == 0 and r["uncertain_regressions"] == 0 and r["new_render_violations"] == 0
        if "structure_preserved" in r:
            assert r["structure_preserved"]
