"""Focused tests for Phase 5A3 (pure tests first; browser tests use the project's pinned Chromium)."""
import json
import os
from pathlib import Path

import numpy as np
import pytest

from colorvisionopt.color_metrics import contrast_ratio, hex_to_srgb
from experiments.phase5a3_adaptive_repair import audit, edges, model3, verify3

HERE = Path(__file__).resolve().parent


def test_expansion_preserves_existing_candidates_and_is_deterministic():
    base = model3.base_domain("background", "#212529")
    grown = model3.expand_rgb(base)
    assert grown[:len(base)] == base and len(grown) <= model3.MAX_DOMAIN
    assert grown == model3.expand_rgb(base) and len({c for c, _ in grown}) == len(grown)
    assert {"#000000", "#ffffff"} <= {c for c, _ in grown}


def test_rgba_domain_keeps_original_first_and_only_raises_alpha():
    dom = model3.rgba_domain("#ffffff", 0.25)
    assert dom[0] == ("#ffffff", 0.25) and all(a > 0.25 for _, a in dom[1:]) and dom[-1][1] == 1.0


def test_rgba_contrast_is_the_exact_composite():
    ctx = {"black_overlay_alpha": 0.0, "foreground_alpha": 1.0}
    fg = [(hex_to_srgb("#ffffff"), 0.4)]
    bg = [(hex_to_srgb("#212529"), 1.0)]
    expected = contrast_ratio(0.4 * hex_to_srgb("#ffffff") + 0.6 * hex_to_srgb("#212529"), hex_to_srgb("#212529"))
    assert np.isclose(model3.pair_ratios(ctx, fg, bg, True)[0, 0], expected)


def test_best_ratio_is_monotone_under_expansion():
    ctx = {"foreground": "r1", "background": "r0", "minimum_ratio": 4.5, "black_overlay_alpha": 0.0, "foreground_alpha": 1.0}
    small = {"r0": model3.base_domain("background", "#777777"), "r1": model3.base_domain("background", "#888888")}
    big = {k: model3.expand_rgb(v) for k, v in small.items()}
    assert model3.best_ratio(ctx, big, set()) >= model3.best_ratio(ctx, small, set())


def tiny_build(domains):
    roles = {"r0": {"selector": "a", "property": "background-color", "policy_proxy": "background", "extra_properties": ()},
             "r1": {"selector": "b", "property": "color", "policy_proxy": "background", "extra_properties": ()}}
    cfg = {"roles": roles, "edges": [("r0", "r1", False)],
           "contexts": [{"id": "c", "foreground": "r1", "background": "r0", "minimum_ratio": 4.5, "black_overlay_alpha": 0.0, "foreground_alpha": 1.0}]}
    original = {"r0": (119, 119, 119), "r1": (136, 136, 136)}
    from oled_model import powertutor_model as power
    from triobjective.run_math5 import S
    areas = {"r0": 50, "r1": 50, "blended": 0, "unmapped": 0}
    full = S * sum(0.5 * power.unit_power(original[r]) for r in original)
    return model3.build(cfg, original, areas, full, domains, {}, set())[0]


def test_conflicts_on_original_candidates_are_preserved_after_expansion():
    small = {"r0": model3.base_domain("background", "#777777"), "r1": model3.base_domain("background", "#888888")}
    big = {k: model3.expand_rgb(v) for k, v in small.items()}
    a, b = tiny_build(small), tiny_build(big)
    keep = lambda spec: {tuple(map(tuple, c)) for c in spec["conflicts"] if all(int(x[1][1:]) < model3.BASE_K for x in c)}
    assert keep(a) == keep(b) and len(b["conflicts"]) >= len(a["conflicts"])


def test_threshold_by_kind_and_svg_classification():
    obs = {"path": "p", "tag": "text", "classes": [], "kind": "svg-text", "text": "x", "fg": "rgb(96, 125, 139)", "font": 14, "bold": False,
           "box": [0, 0, 1, 1], "effect": False, "issues": [], "points": 1, "property": "fill", "targets": ["p"],
           "layers": [{"path": "a", "color": "rgb(38, 50, 56)", "image": "none", "effect": False, "replaced": False}]}
    graph = {"nodes": {"r0": {"property": "background-color", "hex": "#263238", "opacity": 1, "editable": True,
                              "occurrences": [{"path": "a"}]}}, "edges": [], "contexts": []}
    rec = verify3.analyze([obs], graph)[0]
    assert rec["threshold"] == 4.5 and rec.get("needs_node") and rec["background"] == "r0"
    assert verify3.threshold(dict(obs, kind="svg-icon")) == 3.0


def test_generic_edges_require_an_existing_visible_distinction():
    assert edges.distinct("#000000", "#ffffff") and not edges.distinct("#ffffff", "#fefefe")


def test_audit_uses_non_text_threshold_for_graphics_only():
    src = (HERE / "audit.py").read_text()
    assert 'min(c["minimum_ratio"], 3.0) if x["kind"] in ("glyph", "svg-icon")' in src


def test_repair_has_no_reference_input():
    import inspect
    from experiments.phase5a3_adaptive_repair import repair
    params = set(inspect.signature(repair.repair_page).parameters)
    assert not {"ref", "reference", "annotation"} & params
    for f in ("repair.py", "edges.py", "model3.py", "capture.py", "verify3.py", "inspect3.js"):
        text = (HERE / f).read_text()
        assert "annotation.json" not in text and "INTERFACES" not in text and "reference_config" not in text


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


def test_svg_inspection_and_scroll_capture(browser):
    from experiments.phase5a_graph_extraction import benchmark as b5
    from experiments.phase5a3_adaptive_repair import capture
    ctx, page, blocked, errors = b5.local_page(browser, HERE / "fixtures/svg")
    assert not blocked and not errors
    dom, obs, unsupported, scope = capture.capture(page)
    kinds = {o["kind"] for o in obs if not o["issues"]}
    assert {"svg-text", "svg-icon"} <= kinds
    assert any("multi-paint" in u["reason"] for u in unsupported)          # the two-colour chart is reported, not validated
    assert len(scope["positions"]) == 2 and scope["reliable"]
    assert any(o["text"].startswith("Below the fold") and o["scroll_y"] > 0 for o in obs)
    ctx.close()


def test_svg_fixture_end_to_end(browser, tmp_path):
    from experiments.phase5a_graph_extraction import benchmark as b5
    from experiments.phase5a3_adaptive_repair import repair
    ctx, page, *_ = b5.local_page(browser, HERE / "fixtures/svg")
    res = repair.repair_page(page, tmp_path, None, None)
    ctx.close()
    assert res["status"] == "CONVERGED_NO_DETECTED_VIOLATIONS" and res["preserved_constraints_still_present"]
    assert res["render_verification"]["structure_preserved"] and not res["final_detected_violations"]
    assert any(a["kind"] in ("svg-text", "svg-icon") for a in res["added_constraints"])


def test_stored_results_are_consistent():
    rows = json.loads((HERE / "results/comparison.json").read_text())
    receipt = json.loads((HERE / "results/receipt.json").read_text())
    assert receipt["elapsed_s"] <= receipt["budget_s"] and receipt["error"] is None
    freeze = json.loads((HERE / "FREEZE.json").read_text())
    assert receipt["implementation_sha256"] == freeze["implementation_sha256"]
    for r in rows:
        if "structure_preserved" in r:
            assert r["structure_preserved"]
        if r["condition"].startswith("E_") and r.get("status") == "CONVERGED_NO_DETECTED_VIOLATIONS":
            assert r["render_detected_violations"] == 0 and r["preserved"]
