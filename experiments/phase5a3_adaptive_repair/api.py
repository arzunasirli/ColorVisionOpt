"""Studio entry point. Backward compatible with the Phase 5A2 `refinement_result.json` (schema phase5a2-1 keys kept)."""
import json
import os
from pathlib import Path
from time import perf_counter

from playwright.sync_api import sync_playwright

from experiments import render_themes as themes
from experiments.phase4d_real_interfaces import benchmark as prior
from experiments.phase5a_graph_extraction import benchmark as b5
from experiments.phase5a2_graph_refinement import api as api52
from . import repair

SCHEMA_VERSION = "phase5a3-1"


def public(result):
    palette = result.get("palette")
    legacy = dict(result, palette={r: v["hex"] for r, v in palette.items()} if palette else None)
    out = api52.public(legacy)                      # every Phase 5A2 key, same meaning
    out.update(schema=SCHEMA_VERSION, compatible_with="phase5a2-1",
               selected_palette_rgba=palette, design_property_changes=result.get("design_property_changes", []),
               domain_expansions=result.get("domain_log", []), generic_edges_added=result.get("generic_edges_added", []),
               generic_edges_skipped=result.get("generic_edges_skipped", []), inspected_scope=result.get("scope"),
               objective_order=result.get("objective_order"),
               notice=out["notice"] + " Opacity changes are listed in design_property_changes and are never applied silently.")
    return out


def refine_html(entry, output, corrections=None, mode="eager", time_limit_s=120.0, max_iter=5, *,
                generic_edges=True, adaptive=True, order=(1, 2, 3)):
    """Same call shape as Phase 5A2 `refine_html`; `mode` is accepted for compatibility (Phase 5A3 is eager)."""
    if mode != "eager":
        raise ValueError("Phase 5A3 implements eager refinement only")
    output, entry = Path(output).resolve(), Path(entry).resolve()
    source = entry if entry.is_dir() else entry.parent
    if output.is_relative_to(source) or source.is_relative_to(output):
        raise ValueError("Keep output outside the source project")
    patch = json.loads(Path(corrections).read_text()) if corrections else None
    os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", str(themes.BROWSER_CACHE))
    start = perf_counter()
    with sync_playwright() as pw:
        browser, info = prior.browser_session(pw)
        context, page, blocked, errors = b5.local_page(browser, entry)
        if blocked or errors:
            result = {"schema": SCHEMA_VERSION, "status": "ABSTAINED", "abstain_reason": "Incomplete local resource load",
                      "blocked_hosts": sorted(blocked), "script_errors": errors}
        else:
            result = public(repair.repair_page(page, output, patch, start + time_limit_s, max_iter,
                                               generic_edges=generic_edges, adaptive=adaptive, order=tuple(order)))
        context.close()
        browser.close()
    result["browser"] = info
    prior.save(output / "refinement_result.json", result)
    return result
