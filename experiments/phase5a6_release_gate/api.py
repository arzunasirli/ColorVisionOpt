"""Studio entry point (schema phase5a6-1, compatible with phase5a5-1 ... phase5a2-1).

New parameters: role_budget (default 48), group_roles (default False), guard (default False).
The corrections input may carry {"review_decisions": {review_id: "accept" | "reject"}}; re-running with it re-optimises.
"""
import json
import os
from pathlib import Path
from time import perf_counter

from playwright.sync_api import sync_playwright

from experiments import render_themes as themes
from experiments.phase4d_real_interfaces import benchmark as prior
from experiments.phase5a_graph_extraction import benchmark as b5
from experiments.phase5a5_final_validation import api as api55
from . import repair6

SCHEMA_VERSION = "phase5a6-1"


def public(result):
    out = api55.public(result)
    out.update(schema=SCHEMA_VERSION, compatible_with=["phase5a5-1", "phase5a4-1", "phase5a3-1", "phase5a2-1"])
    if "semantic" in result:
        out["semantic"]["review_decisions"] = result["semantic"]["review_decisions"]
        out.update(role_budget=result["role_budget"], non_collapse_guard=result["non_collapse_guard"])
    return out


def refine_html(entry, output, corrections=None, mode="eager", time_limit_s=120.0, max_iter=5, *, generic_edges=True,
                adaptive=True, order=(2, 1, 3), policy="F5", role_budget=48, group_roles=False, guard=False):
    if mode != "eager":
        raise ValueError("Phase 5A6 implements eager refinement only")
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
            result = public(repair6.repair_page(page, output, patch, start + time_limit_s, max_iter, generic_edges, adaptive,
                                                tuple(order), policy, role_budget, group_roles, guard))
        context.close()
        browser.close()
    result["browser"] = info
    prior.save(output / "refinement_result.json", result)
    return result
