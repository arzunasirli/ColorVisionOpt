"""Studio entry point. Same call shape and keys as Phase 5A3 (`phase5a3-1`, itself a superset of `phase5a2-1`), plus `semantic`.

Default objective order is minimum deviation first, (2, 1, 3). Separation first, (1, 2, 3), stays available.
"""
import json
import os
from pathlib import Path
from time import perf_counter

from playwright.sync_api import sync_playwright

from experiments import render_themes as themes
from experiments.phase4d_real_interfaces import benchmark as prior
from experiments.phase5a_graph_extraction import benchmark as b5
from experiments.phase5a3_adaptive_repair import api as api53
from . import repair4

SCHEMA_VERSION = "phase5a4-1"


def public(result):
    out = api53.public(result)
    s = result["semantic"]
    out.update(schema=SCHEMA_VERSION, compatible_with=["phase5a3-1", "phase5a2-1"], critical_floor_policy=s["policy"],
               semantic={"high_confidence_relations": s["compiled_critical"] + s["not_compiled_critical"],
                         "not_compiled_critical": s["not_compiled_critical"], "suggestions_for_review": s["suggestions_for_review"],
                         "individually_infeasible_relations": s["individually_infeasible_relations"],
                         "audit_high": s["audit_high"], "audit_uncertain": s["audit_uncertain"],
                         "critical_regressions": s["critical_regressions"], "uncertain_regressions": s["uncertain_regressions"]},
               notice=out["notice"] + " Semantic relations are inferred; suggestions need human review.")
    return out


def refine_html(entry, output, corrections=None, mode="eager", time_limit_s=120.0, max_iter=5, *,
                generic_edges=True, adaptive=True, order=(2, 1, 3), policy="F5"):
    if mode != "eager":
        raise ValueError("Phase 5A4 implements eager refinement only")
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
            result = public(repair4.repair_page(page, output, patch, start + time_limit_s, max_iter, generic_edges, adaptive,
                                                tuple(order), policy))
        context.close()
        browser.close()
    result["browser"] = info
    prior.save(output / "refinement_result.json", result)
    return result
