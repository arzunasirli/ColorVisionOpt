"""Studio entry point (schema phase5a7-1; every phase5a6-1 key kept). Defaults: minimum deviation, F5, role budget 64,
grouping off, non-collapse guard on. `readiness.ready_to_apply` is the only signal that CSS may be applied."""
import json
import os
from pathlib import Path
from time import perf_counter

from playwright.sync_api import sync_playwright

from experiments import render_themes as themes
from experiments.phase4d_real_interfaces import benchmark as prior
from experiments.phase5a_graph_extraction import benchmark as b5
from experiments.phase5a6_release_gate import api as api56
from . import repair7

SCHEMA_VERSION = "phase5a7-1"


def public(result):
    out = api56.public(result)
    out.update(schema=SCHEMA_VERSION, compatible_with=["phase5a6-1", "phase5a5-1", "phase5a4-1", "phase5a3-1", "phase5a2-1"],
               readiness=result["readiness"])
    if "non_collapse_guard" in result:
        out["non_collapse_guard"] = result["non_collapse_guard"]
    return out


def refine_html(entry, output, corrections=None, mode="eager", time_limit_s=120.0, max_iter=5, *, generic_edges=True,
                adaptive=True, order=(2, 1, 3), policy="F5", role_budget=64, group_roles=False, guard=True):
    if mode != "eager":
        raise ValueError("Phase 5A7 implements eager refinement only")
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
                      "blocked_hosts": sorted(blocked), "script_errors": errors,
                      "readiness": {"solver_status": "ABSTAINED", "ready_to_apply": False, "blocking_reasons": ["incomplete resource load"]}}
        else:
            result = public(repair7.repair_page(page, output, patch, start + time_limit_s, max_iter, generic_edges, adaptive,
                                                tuple(order), policy, role_budget, group_roles, guard))
        context.close()
        browser.close()
    result["browser"] = info
    prior.save(output / "refinement_result.json", result)
    return result
