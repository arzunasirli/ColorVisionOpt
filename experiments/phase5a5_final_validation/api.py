"""Studio entry point. Same call shape and keys as Phase 5A4 (schema phase5a4-1, itself compatible with 5A3/5A2).

New: status RESOURCE_LIMIT (with `preflight`), `semantic.review_queue` (uncertain relations with provenance and pending approval),
and `policy_fallback: "none"` (an infeasible policy is never retried with another policy).
"""
import json
import os
from pathlib import Path
from time import perf_counter

from playwright.sync_api import sync_playwright

from experiments import render_themes as themes
from experiments.phase4d_real_interfaces import benchmark as prior
from experiments.phase5a_graph_extraction import benchmark as b5
from experiments.phase5a4_semantic_preservation import api as api54
from . import repair5

SCHEMA_VERSION = "phase5a5-1"


def public(result):
    if result["status"] == "RESOURCE_LIMIT" and "semantic" not in result:
        return {"schema": SCHEMA_VERSION, "status": "RESOURCE_LIMIT", "preflight": result["preflight"],
                "abstain_reason": result["abstain_reason"], "selected_palette": None,
                "notice": "Not analysed: a declared resource limit was exceeded. No validation is claimed."}
    out = api54.public(result)
    out.update(schema=SCHEMA_VERSION, compatible_with=["phase5a4-1", "phase5a3-1", "phase5a2-1"], preflight=result["preflight"],
               policy_fallback="none")
    out["semantic"]["review_queue"] = result["semantic"]["review_queue"]
    return out


def refine_html(entry, output, corrections=None, mode="eager", time_limit_s=120.0, max_iter=5, *,
                generic_edges=True, adaptive=True, order=(2, 1, 3), policy="F5"):
    if mode != "eager":
        raise ValueError("Phase 5A5 implements eager refinement only")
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
            result = public(repair5.repair_page(page, output, patch, start + time_limit_s, max_iter, generic_edges, adaptive,
                                                tuple(order), policy))
        context.close()
        browser.close()
    result["browser"] = info
    prior.save(output / "refinement_result.json", result)
    return result
