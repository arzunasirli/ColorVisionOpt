"""Focused tests for Phase 5A2. Pure tests run anywhere; browser tests need the project's Chromium."""
import json
import os
from pathlib import Path

import pytest

from experiments.phase5a2_graph_refinement import refine, verify

HERE = Path(__file__).resolve().parent


def node(path, prop, hexcolor, editable=True, kind="surface"):
    return {"kind": kind, "property": prop, "hex": hexcolor, "opacity": 1.0, "editable": editable,
            "occurrences": [{"path": path, "box": [0, 0, 1, 1], "declaration_hints": []}], "selector": path, "flags": []}


def obs(path, fg, layers, **kw):
    base = {"path": path, "tag": "p", "classes": [], "kind": "text", "text": "x", "fg": fg, "font": 16, "bold": False,
            "box": [0, 0, 1, 1], "effect": False, "issues": [], "layers": layers, "points": 1}
    return {**base, **kw}


def layer(path, color, image="none", effect=False):
    return {"path": path, "color": color, "image": image, "effect": effect, "replaced": False}


GRAPH = {"nodes": {"r0": node("a", "background-color", "#ffffff"), "r1": node("b", "color", "#777777", kind="text")},
         "edges": [], "contexts": []}


def test_pair_below_threshold_is_representable_and_missing():
    rec = verify.analyze([obs("b", "rgb(119, 119, 119)", [layer("a", "rgb(255, 255, 255)"), layer("b", "rgba(0, 0, 0, 0)")])], GRAPH)[0]
    assert rec["representable"] and rec["key"] == ("r1", "r0", 4.5, 0.0) and rec["ratio"] < 4.5
    assert verify.failing([rec]) == [rec]


def test_translucent_non_black_layer_is_unsupported_not_valid():
    rec = verify.analyze([obs("b", "rgb(0, 0, 0)", [layer("a", "rgb(255, 255, 255)"), layer("b", "rgba(255, 0, 0, 0.5)")])], GRAPH)[0]
    assert not rec["representable"] and rec["issues"] and verify.failing([rec]) == []


def test_background_image_effect_and_inspector_issues_are_reported():
    for kwargs in ({"layers": [layer("a", "rgb(255, 255, 255)", image="linear-gradient(red, blue)")]},
                   {"layers": [layer("a", "rgb(255, 255, 255)")], "effect": True},
                   {"layers": [layer("a", "rgb(255, 255, 255)")], "issues": ["painting element above the text: x"]},
                   {"layers": None, "issues": ["no visible sample point"]}):
        rec = verify.analyze([obs("b", "rgb(0, 0, 0)", **kwargs)], GRAPH)[0]
        assert rec["issues"] and not rec["representable"]


def test_black_overlay_is_encoded_like_phase_5a():
    rec = verify.analyze([obs("b", "rgb(119, 119, 119)", [layer("a", "rgb(255, 255, 255)"), layer("x", "rgba(0, 0, 0, 0.03)")])], GRAPH)[0]
    assert rec["representable"] and rec["key"][3] == 0.03


def test_both_fixed_is_reported_not_added():
    graph = json.loads(json.dumps(GRAPH))
    graph["nodes"]["r0"]["editable"] = graph["nodes"]["r1"]["editable"] = False
    rec = verify.analyze([obs("b", "rgb(119, 119, 119)", [layer("a", "rgb(255, 255, 255)")])], graph)[0]
    assert not rec["representable"] and rec["reason_unrepresentable"] == "both paints are fixed"


def test_adding_constraints_is_monotone_and_traceable():
    first = obs("b", "rgb(119, 119, 119)", [layer("a", "rgb(255, 255, 255)"), layer("b", "rgba(0, 0, 0, 0)")])
    recs = verify.analyze([first], GRAPH)
    graph, added = refine.add_contexts(GRAPH, recs, [first], 1, "test", None)
    assert verify.compiled_keys(GRAPH) <= verify.compiled_keys(graph) and len(graph["contexts"]) == 1
    assert GRAPH["contexts"] == []                                     # input is not mutated
    p = added[0]
    assert p["required_ratio"] == 4.5 and p["dom_paths"] == ["b"] and p["background_evidence"]["layers_bottom_to_top"] == ["a", "b"]
    again, none = refine.add_contexts(graph, verify.analyze([first], graph), [first], 2, "test", None)
    assert none == [] and again["contexts"] == graph["contexts"]       # idempotent, finite termination argument


def test_loop_api_has_no_reference_input():
    import inspect
    assert not {"ref", "reference"} & set(inspect.signature(refine.refine_page).parameters)
    assert "design.INTERFACES" not in (HERE / "refine.py").read_text() and "reference_config" not in (HERE / "refine.py").read_text()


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


def test_occlusion_controls_and_stretched_link(browser):
    from experiments.phase5a_graph_extraction import benchmark as b5
    ctx, page, blocked, errors = b5.local_page(browser, HERE / "fixtures/stretched")
    assert not blocked and not errors
    out = {o["path"]: o for o in refine.inspect(page)["observations"]}
    titles = {k: v for k, v in out.items() if v["tag"] == "h4"}
    by_text = {v["text"]: v for v in titles.values()}
    assert by_text["Positive stretched link"]["issues"] == []
    assert by_text["Positive nested"]["issues"] == []
    assert any("painting element above" in i for i in by_text["Opaque scrim over title"]["issues"])
    assert any("pointer-events:none" in i for i in by_text["Unhittable shade"]["issues"])
    ctx.close()


def test_unseen_fixture_end_to_end_adds_omitted_contexts_and_improves_heldout(browser):
    from experiments.phase5a2_graph_refinement import run
    ctx, page = run.open_page(browser, "fixture")
    before = run.expected_audit(page)
    res = refine.refine_page(page, HERE / "results_test_tmp" / "fixture", None, "eager", deadline=None)
    after = run.expected_audit(page)
    ctx.close()
    assert res["status"] == "CONVERGED_NO_DETECTED_VIOLATIONS" and res["added_constraint_count"] > 0
    assert res["preserved_constraints_still_present"] and res["render_verification"]["structure_preserved"]
    assert len(after["failed"]) < len(before["failed"])


def test_stored_results_are_consistent():
    rows = json.loads((HERE / "results/comparison.json").read_text())
    receipt = json.loads((HERE / "results/receipt.json").read_text())
    assert receipt["elapsed_s"] < 300 and receipt["error"] is None
    for r in rows:
        assert r["status"] in set(refine.STATUSES) | {"OPTIMAL", "accepted"}
        if r["condition"].startswith(("B_", "C_")) and r.get("status") == "CONVERGED_NO_DETECTED_VIOLATIONS":
            assert r["constraints_preserved"] and r["final_detected_violations"] == 0
