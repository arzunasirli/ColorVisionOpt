"""Focused tests for Phase 5A5."""
import inspect
import json
import os
from pathlib import Path

import pytest

from experiments.phase5a4_semantic_preservation import semantics as s4
from experiments.phase5a5_final_validation import repair5, semantics5, units

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def item(path, key, bg, selection=None, rating=None, state=None):
    return {"path": path, "key": key, "state": state, "structured": bool(state), "evidence": [], "bg": bg, "color": "rgb(0, 0, 0)",
            "opaque_bg": True, "text": True, "area": 1, "top": 0, "tag": "a", "selection": selection, "rating": rating}


def test_selected_member_versus_unmarked_siblings_is_high_confidence():
    sel = {"state": "selected", "evidence": "class:datatable-active", "via": "ancestor+1"}
    items = [item("p1", "k", "rgb(13, 110, 253)", sel), item("p2", "k", "rgb(255, 255, 255)"), item("p3", "k", "rgb(255, 255, 255)")]
    high, unc, _ = semantics5.relations(items)
    assert [set(r["states"]) for r in high] == [{"selected", "default"}] and not unc
    assert any("ancestor+1" in e for e in high[0]["evidence"][0] + high[0]["evidence"][1])


def test_no_selection_marker_means_no_selection_relation():
    items = [item("p1", "k", "rgb(13, 110, 253)"), item("p2", "k", "rgb(255, 255, 255)")]
    high, unc, _ = semantics5.relations(items)
    assert not high and unc and unc[0]["reason"].startswith("repeated component")


def test_rating_words_are_weak_and_need_review():
    r1, r2 = {"word": "filled", "evidence": "class:star-filled"}, {"word": "empty", "evidence": "class:star-empty"}
    items = [item("s1", "k", "rgb(251, 192, 45)", rating=r1), item("s2", "k", "rgb(60, 60, 60)", rating=r2)]
    high, unc, _ = semantics5.relations(items)
    assert not high and unc[0]["reason"] == "different states from text/title only"
    q = semantics5.review_queue(unc)
    assert q[0]["approval"] == "pending" and q[0]["review_id"] == semantics5.review_queue(unc)[0]["review_id"] and q[0]["evidence"]


def test_phase5a4_state_words_still_take_precedence():
    items = [item("a", "k", "rgb(0, 188, 140)", state="success"), item("b", "k", "rgb(231, 76, 60)", state="danger")]
    high, _, _ = semantics5.relations(items)
    assert {frozenset(r["states"]) for r in high} == {frozenset({"success", "danger"})}


def test_detector_hook_is_restored():
    with pytest.raises(RuntimeError):
        with repair5.detector():
            assert s4.relations is semantics5.relations
            raise RuntimeError
    assert s4.relations is semantics5.RELATIONS4 and s4.scan is semantics5.SCAN4


def test_mw_to_uw_conversion_regression():
    assert units.mw_to_uw(0.0028776293533290575) == pytest.approx(2.8776293533290575)
    assert units.legacy_label_to_uw(2878.0) == pytest.approx(2.878)
    a2 = json.loads((ROOT / "experiments/phase5a2_graph_refinement/results/comparison.json").read_text())
    a4 = json.loads((ROOT / "experiments/phase5a4_semantic_preservation/results/comparison.json").read_text())
    mw = next(r["original_modeled_power"] for r in a2 if r["interface"] == "dashboard" and r.get("original_modeled_power"))
    uw = next(r["full_render_modeled_power_uW_px_corrected"] for r in a4 if r["interface"] == "dashboard" and r["condition"] == "original")
    assert uw == pytest.approx(units.mw_to_uw(mw), rel=1e-9)


def test_p_policy_is_never_retried_with_another_policy():
    src = inspect.getsource(repair5.repair_page)
    assert src.count("repair4.repair_page(") == 1 and '"F5"' not in src.split("repair4.repair_page(")[1]
    from experiments.phase5a5_final_validation import api
    assert 'policy_fallback="none"' in inspect.getsource(api.public)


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


def test_oversized_dom_returns_resource_limit_quickly(browser, tmp_path):
    page = browser.new_page()
    page.set_content("<body>" + "<div>x</div>" * (repair5.MAX_ELEMENTS + 10) + "</body>")
    res = repair5.repair_page(page, tmp_path)
    page.close()
    assert res["status"] == "RESOURCE_LIMIT" and res["palette"] is None and res["preflight"]["preflight_s"] < 5
    assert not list(tmp_path.iterdir())                       # nothing analysed, nothing written


def test_navigation_states_end_to_end(browser, tmp_path):
    from experiments.phase5a_graph_extraction import benchmark as b5
    ctx, page, blocked, errors = b5.local_page(browser, HERE / "fixtures/nav")
    assert not blocked and not errors
    high, unc, _ = semantics5.relations(semantics5.scan(page))
    assert sum("selected" in r["states"] for r in high) >= 2      # tab (aria-selected) and pager (class on parent + aria-current)
    res = repair5.repair_page(page, tmp_path)
    ctx.close()
    assert res["semantic"]["critical_regressions"] == 0 and res["render_verification"]["structure_preserved"]
    assert res["status"] in ("CONVERGED_NO_DETECTED_VIOLATIONS", "REVIEW_REQUIRED")


def test_stored_results():
    rows = json.loads((HERE / "results/comparison.json").read_text())
    receipt = json.loads((HERE / "results/receipt.json").read_text())
    freeze = json.loads((HERE / "FREEZE.json").read_text())
    assert receipt["elapsed_s"] <= receipt["budget_s"] + 1.0 and receipt["implementation_sha256"] == freeze["implementation_sha256"]
    for r in rows:
        if r["condition"].startswith("5A5") and r.get("status") == "CONVERGED_NO_DETECTED_VIOLATIONS":
            assert r["critical_regressions"] == 0 and r["uncertain_regressions"] == 0 and r["new_render_violations"] == 0
        if "structure_preserved" in r:
            assert r["structure_preserved"]
        if r.get("status") == "RESOURCE_LIMIT":
            assert "corrected_failed" not in r
