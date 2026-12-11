"""Focused tests for Phase 5A6."""
import inspect
import json
import os
from pathlib import Path

import pytest

from experiments.phase4d_real_interfaces.design import CRITICAL_FLOOR
from experiments.phase5a4_semantic_preservation import repair4, semantics as s4
from experiments.phase5a3_adaptive_repair import repair as r53
from experiments.phase5a6_release_gate import repair6, semantics6

HERE = Path(__file__).resolve().parent


def node(prop="color", hexc="#333333", kind="text", family=(), editable=True, opacity=1.0, path="p"):
    return {"property": prop, "hex": hexc, "opacity": opacity, "kind": kind, "subtype": "a", "family": list(family), "editable": editable,
            "occurrences": [{"path": path}], "selector": path}


def test_safe_grouping_never_merges_protected_status_or_different_family():
    g = {"nodes": {"r1": node(path="a"), "r2": node(path="b"), "r3": node(path="c"), "r4": node(family=("x",), path="d"),
                   "r5": node(kind="status", path="e"), "r6": node(kind="status", path="f"), "r7": node(path="g")},
         "edges": [], "contexts": [{"foreground": "r2", "background": "#ffffff"}]}
    groups = repair6.safe_groups(g, protected={"r7"})
    assert groups == [["r1", "r2", "r3"]]                            # r4 other family, r5/r6 status, r7 protected
    merged = repair6.apply_groups(g, groups)
    assert set(merged["nodes"]) == {"r1", "r4", "r5", "r6", "r7"} and merged["contexts"][0]["foreground"] == "r1"
    assert len(merged["nodes"]["r1"]["occurrences"]) == 3 and g["nodes"]["r2"]                  # input untouched


def test_review_decisions_accept_and_reject():
    items = [{"path": "a", "key": "k", "state": "current", "structured": True, "evidence": [], "bg": "rgb(242, 242, 242)", "color": "rgb(0,0,0)",
              "opaque_bg": True, "text": True, "area": 1, "top": 0, "tag": "a", "selection": {"state": "selected", "evidence": "class:current", "via": "self"},
              "rating": None, "base": "a|x|div"},
             {"path": "b", "key": "k", "state": None, "structured": False, "evidence": [], "bg": "rgb(244, 244, 244)", "color": "rgb(0,0,0)",
              "opaque_bg": True, "text": True, "area": 1, "top": 0, "tag": "a", "selection": None, "rating": None, "base": "a|x|div"}]
    rel, applied = semantics6.make_relations({})
    high, unc, _ = rel([dict(i) for i in items])
    assert not high and unc and unc[0]["reason"] == "different states but originally below the floor"   # explicit review item
    rid = semantics6.review_id(unc[0]["a"], unc[0]["b"], unc[0]["property"])
    rel, applied = semantics6.make_relations({rid: "accept"})
    high, unc, _ = rel([dict(i) for i in items])
    assert len(high) == 1 and not unc and applied["accepted"] == [rid] and high[0]["review_id"] == rid
    rel, applied = semantics6.make_relations({rid: "reject"})
    high, unc, _ = rel([dict(i) for i in items])
    assert not high and not unc and applied["rejected"] == [rid]


def test_invalid_review_decision_is_rejected():
    with pytest.raises(ValueError):
        repair6.repair_page(None, HERE, {"review_decisions": {"x": "maybe"}})


def test_hooks_restore_every_patched_symbol():
    before = (s4.scan, s4.relations, r53.ROLE_CAP, r53.compile_graph, repair4.ORIGINAL_GENERIC, repair4.ORIGINAL_BUILD)
    with pytest.raises(RuntimeError):
        with repair6.hooks({"decisions": {}, "role_budget": 64, "group_roles": True, "guard": True}):
            assert r53.ROLE_CAP == 64
            raise RuntimeError
    assert (s4.scan, s4.relations, r53.ROLE_CAP, r53.compile_graph, repair4.ORIGINAL_GENERIC, repair4.ORIGINAL_BUILD) == before


def test_guard_floor_is_conservative_and_never_above_original():
    assert repair6.GUARD_FLOOR < CRITICAL_FLOOR and "R5_co_located_paints" not in repair6.GUARD_RULES
    assert "min(GUARD_FLOOR, d)" in inspect.getsource(repair6.hooks)


def test_defaults_and_api_compatibility():
    from experiments.phase5a6_release_gate import api
    p = inspect.signature(api.refine_html).parameters
    assert p["order"].default == (2, 1, 3) and p["policy"].default == "F5" and p["role_budget"].default == 48
    assert p["group_roles"].default is False and p["guard"].default is False
    src = inspect.getsource(repair6.repair_page)
    assert src.count("repair4.repair_page(") == 1                     # one policy per call; P never falls back to F5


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


def test_own_class_parent_class_and_aria_markers(browser):
    from experiments.phase5a_graph_extraction import benchmark as b5
    ctx, page, blocked, errors = b5.local_page(browser, HERE / "fixtures/markers")
    assert not blocked and not errors
    rel, _ = semantics6.make_relations({})
    high, unc, _ = rel(semantics6.scan(page))
    ctx.close()
    pairs = [frozenset(r["states"]) for r in high]
    assert frozenset({"current", "default"}) in pairs                # own class (.opt.is-current)
    contextual = [r for r in high if frozenset(r["states"]) == frozenset({"selected", "default"})]
    families = {r["family"] for r in contextual}
    assert len(families) >= 2                                        # parent class (li.active > a) and ARIA (aria-current="step")
    assert any("ancestor+1" in str(r["evidence"]) for r in contextual) and any("aria-current" in str(r["evidence"]) for r in contextual)
    reasons = {r["reason"] for r in unc}
    assert "different states but originally below the floor" in reasons           # faint chips: explicit review item
    assert any(r.startswith("variant within a base component") for r in reasons)  # warning vs tip box


def test_resource_limit_preserved(browser, tmp_path):
    from experiments.phase5a5_final_validation import repair5
    page = browser.new_page()
    page.set_content("<body>" + "<i>x</i>" * (repair5.MAX_ELEMENTS + 5) + "</body>")
    res = repair6.repair_page(page, tmp_path)
    page.close()
    assert res["status"] == "RESOURCE_LIMIT" and res["palette"] is None


def test_stored_results():
    rows = json.loads((HERE / "results/comparison.json").read_text())
    receipt = json.loads((HERE / "results/receipt.json").read_text())
    freeze = json.loads((HERE / "FREEZE.json").read_text())
    assert receipt["elapsed_s"] <= receipt["budget_s"] + 1.0 and receipt["implementation_sha256"] == freeze["implementation_sha256"]
    for r in rows:
        if r["condition"].startswith("5A6") and r.get("status") == "CONVERGED_NO_DETECTED_VIOLATIONS":
            assert r["critical_regressions"] == 0 and r["uncertain_regressions"] == 0 and r["new_render_violations"] == 0
        if "structure_preserved" in r:
            assert r["structure_preserved"]
