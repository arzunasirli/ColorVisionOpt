"""Programmatic entry point for the Phase 5B studio: refine one local HTML page and return structured JSON."""
import json
import os
from pathlib import Path
from time import perf_counter

from playwright.sync_api import sync_playwright

from experiments import render_themes as themes
from experiments.phase4d_real_interfaces import benchmark as prior
from experiments.phase5a_graph_extraction import benchmark as b5
from . import refine

SCHEMA_VERSION = "phase5a2-1"


def public(result):
    """Studio-facing view of a refine_page result (JSON-serializable, no image arrays)."""
    return {"schema": SCHEMA_VERSION, "status": result["status"], "mode": result["mode"], "condition": result["condition"],
            "extracted_graph": result["initial_graph"], "final_graph": result["final_graph"],
            "refinement_history": result["history"], "added_constraints": result["added_constraints"],
            "solver": result.get("solver"), "verification": result.get("render_verification"),
            "final_detected_violations": result.get("final_detected_violations"),
            "unsupported_contexts": result.get("unsupported_contexts", []),
            "review": result.get("review"), "quarantined_contexts": result.get("quarantined_contexts"),
            "preserved_constraints_still_present": result.get("preserved_constraints_still_present"), "abstain_reason": result.get("abstain_reason"),
            "selected_palette": result.get("palette"), "objectives": result.get("objectives"),
            "worst_case_cvd_delta_e00": result.get("worst_case_cvd_delta_e00"),
            "fidelity_delta_e00": result.get("fidelity_delta_e00"),
            "full_render_modeled_power_historical_nexus_one": result.get("full_render_modeled_power"),
            "render_paths": result.get("render_paths"), "css_override_path": result.get("css_override_path"),
            "wall_s": result["wall_s"],
            "notice": "Detected-violation checks cover supported text and glyph contexts only. They are not an accessibility certification."}


def refine_html(entry, output, corrections=None, mode="eager", time_limit_s=120.0, max_iter=5):
    """Refine the page at `entry` (an .html file or a directory with index.html). Writes refinement_result.json under `output`."""
    output = Path(output).resolve()
    entry = Path(entry).resolve()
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
            result = public(refine.refine_page(page, output, patch, mode, start + time_limit_s, max_iter))
        context.close()
        browser.close()
    result["browser"] = info
    prior.save(output / "refinement_result.json", result)
    return result
