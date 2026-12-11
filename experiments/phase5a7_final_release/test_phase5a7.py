"""Focused tests for Phase 5A7."""
import inspect
import json
import os
from pathlib import Path

import pytest

from experiments.phase5a4_semantic_preservation import repair4
from experiments.phase5a6_release_gate import semantics6
from experiments.phase5a7_final_release import repair7

HERE = Path(__file__).resolve().parent


def test_defaults():
    from experiments.phase5a7_final_release import api
    p = inspect.signature(api.refine_html).parameters
    assert (p["order"].default, p["policy"].default, p["role_budget"].default, p["group_roles"].default, p["guard"].default) == \
        ((2, 1, 3), "F5", 64, False, True)


def test_n2_floor_never_exceeds_original_and_adds_no_objective_edges():
    graph = {"nodes": {"s": {"property": "background-color", "hex": "#303030", "editable": True, "kind": "surface",
                             "occurrences": [{"path": "card"}]},
                       "b": {"property": "background-color", "hex": "#222222", "editable": True, "kind": "surface",
                             "occurrences": [{"path": "body"}]}}, "edges": [], "contexts": []}
    rows = [{"path": "card", "chain": [{"path": "card", "color": "rgb(48, 48, 48)", "image": "none", "effect": False},
                                       {"path": "body", "color": "rgb(34, 34, 34)", "image": "none", "effect": False}]}]
    records = [{"issues": [], "background": "s"}]
    out = repair7.n2_candidates(graph, records, rows)
    assert len(out) == 1 and out[0]["floor"] == min(3.0, out[0]["original_robust_de00"]) <= out[0]["original_robust_de00"] < 5
    src = inspect.getsource(repair7.hooks)
    assert "return found, skipped" in src                     # N2 never returns objective edges


def test_n2_ignores_imperceptible_and_unrelated_pairs():
    graph = {"nodes": {"s": {"property": "background-color", "hex": "#222223", "editable": True, "kind": "surface", "occurrences": [{"path": "card"}]},
                       "b": {"property": "background-color", "hex": "#222222", "editable": True, "kind": "surface", "occurrences": [{"path": "body"}]}},
             "edges": [], "contexts": []}
    rows = [{"path": "card", "chain": [{"path": "card", "color": "rgb(34, 34, 35)", "image": "none", "effect": False},
                                       {"path": "body", "color": "rgb(34, 34, 34)", "image": "none", "effect": False}]}]
    assert repair7.n2_candidates(graph, [{"issues": [], "background": "s"}], rows) == []          # imperceptible
    assert repair7.n2_candidates(graph, [], rows) == []                                           # surface carries no content


def test_cross_parent_base_key_and_hooks_restore():
    assert "parentElement.localName" not in repair7.BASE7_JS
    saved = (repair4.ORIGINAL_GENERIC, repair4.ORIGINAL_BUILD, semantics6.BASE_JS)
    with pytest.raises(RuntimeError):
        with repair7.hooks({"guard": True, "n2": [], "nodes": {}}):
            assert semantics6.BASE_JS == repair7.BASE7_JS
            raise RuntimeError
    assert (repair4.ORIGINAL_GENERIC, repair4.ORIGINAL_BUILD, semantics6.BASE_JS) == saved


def test_readiness_separates_convergence_from_ready_to_apply():
    base = {"status": "CONVERGED_NO_DETECTED_VIOLATIONS", "palette": {"r": {"hex": "#000000", "alpha": 1}}, "solver": {"certified": True},
            "final_detected_violations": [], "unsupported_contexts": [], "semantic": {"review_queue": [], "critical_regressions": 0,
            "uncertain_regressions": 0}, "design_property_changes": [], "non_collapse_guard": {"audit": []}}
    assert repair7.readiness(base, None)["ready_to_apply"]
    pending = dict(base, semantic={**base["semantic"], "review_queue": [{"review_id": "x"}]})
    r = repair7.readiness(pending, None)
    assert not r["ready_to_apply"] and r["pending_review_items"] == ["x"]
    opacity = dict(base, design_property_changes=[{"role": "g1"}])
    assert not repair7.readiness(opacity, None)["ready_to_apply"]
    assert repair7.readiness(opacity, {"approved_design_changes": ["g1"]})["ready_to_apply"]
    unsup = dict(base, unsupported_contexts=[{"count": 2}])
    assert not repair7.readiness(unsup, None)["ready_to_apply"] and repair7.readiness(unsup, {"acknowledge_unsupported": True})["ready_to_apply"]
    assert not repair7.readiness(dict(base, status="REVIEW_REQUIRED"), None)["ready_to_apply"]


def test_strict_policy_no_fallback():
    src = inspect.getsource(repair7.repair_page)
    assert src.count("repair6.repair_page(") == 1 and '"F5"' not in src.split("repair6.repair_page(")[1]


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


def test_resource_limit_has_blocking_readiness(browser, tmp_path):
    page = browser.new_page()
    page.set_content("<body>" + "<i>x</i>" * 15_010 + "</body>")
    res = repair7.repair_page(page, tmp_path)
    page.close()
    assert res["status"] == "RESOURCE_LIMIT" and not res["readiness"]["ready_to_apply"]


def test_stored_results():
    rows = json.loads((HERE / "results/comparison.json").read_text())
    receipt = json.loads((HERE / "results/receipt.json").read_text())
    freeze = json.loads((HERE / "FREEZE.json").read_text())
    assert receipt["elapsed_s"] <= receipt["budget_s"] + 1.0 and receipt["implementation_sha256"] == freeze["implementation_sha256"]
    for r in rows:
        if r["condition"].startswith("5A7") and r.get("status") == "CONVERGED_NO_DETECTED_VIOLATIONS":
            assert r["critical_regressions"] == 0 and r["uncertain_regressions"] == 0 and r["new_render_violations"] == 0
        if "structure_preserved" in r:
            assert r["structure_preserved"]
