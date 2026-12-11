"""Release-patch evaluation (strict 180 s). All pages were viewed in earlier phases: regression evidence, not held-out.

    OPENBLAS_NUM_THREADS=1 MPLCONFIGDIR=.cache/phase1a/matplotlib PYTHONPATH=src:experiments:. \
      .venv/bin/python -B -m experiments.phase5a7_release_patch.run results

Scripted reviewer (stands in for a human, rule fixed before the run): accept P1 and P2 groups (state evidence),
accept P3 (acknowledge mixed paint), reject P4 (no state evidence) and P5 (unmeasurable); approve exactly the opacity
changes of the reviewed result; acknowledge its unsupported contexts.
"""
import argparse
import json
import os
import signal
from hashlib import sha256
from pathlib import Path
from time import perf_counter

from playwright.sync_api import sync_playwright

from experiments import render_themes as themes
from experiments.phase4d_real_interfaces import benchmark as prior
from experiments.phase5a5_final_validation import run as run55
from experiments.phase5a6_release_gate import semantics6
from experiments.phase5a7_final_release import repair7, run as run7  # noqa: F401  (registers the pinned upstream pages)
from . import repair8

HERE = Path(__file__).resolve().parent
BUDGET = 180.0
SCRIPTED = {"P1_STATE_BELOW_FLOOR": "accept", "P2_STATE_VARIANT": "accept", "P3_MIXED_PAINT_SELECTION": "accept",
            "P4_UNLABELLED_REPEAT": "reject", "P5_UNMEASURABLE": "reject"}


def old_prepass(page):
    saved = semantics6.BASE_JS
    semantics6.BASE_JS = repair7.BASE7_JS
    try:
        items = semantics6.scan(page)
        high, unc, _ = semantics6.make_relations({})[0](items)
    finally:
        semantics6.BASE_JS = saved
    return high, unc


def pairkey(r):
    return (min(r["a"], r["b"]), max(r["a"], r["b"]), r["property"])


def queue_test(browser, key):
    ctx, page = run55.open_page(browser, key)
    try:
        old_high, old_unc = old_prepass(page)
        new = repair8.prepass(page)
    finally:
        ctx.close()
    new_q = {(min(i["members"]), max(i["members"]), i["property"]) for i in new["items"]}
    new_h = {pairkey(r) for r in new["high"]}
    old_q, old_h = {pairkey(r) for r in old_unc}, {pairkey(r) for r in old_high}
    by_pair = {}
    for i in new["items"]:
        by_pair.setdefault(frozenset(i["members"]), set()).add(i["property"])
    return {"interface": key, "old_raw_items": len(old_unc), "new_raw_items": len(new["items"]), "groups": len(new["groups"]),
            "groups_by_category": {c: sum(g["category"] == c for g in new["groups"]) for c in repair8.review8.CATEGORIES},
            "items_by_category": {c: sum(g["size"] for g in new["groups"] if g["category"] == c) for c in repair8.review8.CATEGORIES},
            "old_high": len(old_h), "new_high": len(new_h),
            "lost_review_items": sorted(map(list, old_q - new_q - new_h)), "promoted_to_high": len((old_q & new_h)),
            "lost_high_relations": sorted(map(list, old_h - new_h)), "new_high_relations": len(new_h - old_h),
            "conflicting_pairs_in_high_and_queue": len(new_q & new_h),
            "pairs_with_conflicting_properties": sum(len(v) > 1 for v in by_pair.values()),
            "largest_groups": [{k: g[k] for k in ("group_id", "category", "size", "roles", "proposed_constraint")} for g in new["groups"][:5]]}


def flow(browser, key, out, deadline, label):
    """Three runs: review -> decisions + re-optimisation -> bound approvals of that result + independent verification."""
    def opener():
        return run55.open_page(browser, key)

    def run(tag, patch, **kw):
        ctx, page = opener()
        try:
            return repair8.repair_page(page, out / key / f"{label}_{tag}", patch, deadline, verify_page=opener, **kw)
        finally:
            ctx.close()

    def summary(r):
        rd = r["readiness"]
        return {"status": r["status"], "ready_to_apply": rd["ready_to_apply"], "blocking": rd["blocking_reasons"],
                "pending_items": len(rd.get("pending_review_items", [])), "pending_groups": len(rd.get("pending_review_groups", [])),
                "pending_design": rd.get("pending_design_approvals"), "stale": rd.get("stale_approvals"),
                "verification": rd.get("independent_verification"), "decisions_applied": r.get("review", {}).get("decisions_applied"),
                "design_changes": len(r.get("design_property_changes") or []), "fingerprints": r.get("fingerprints"),
                "critical_regressions": r["semantic"]["critical_regressions"], "uncertain_regressions": r["semantic"]["uncertain_regressions"]}

    steps = {}
    r1 = run("1_review", None)
    steps["run1_review"] = summary(r1) | {"raw_items": r1["review"]["raw_items"], "groups": r1["review"]["group_count"]}
    cats = {g["category"] for g in r1["review"]["groups"]}
    decisions = {c: SCRIPTED[c] for c in cats}
    r2 = run("2_decisions", {"approvals": repair8.approvals_from(r1, category_decisions=decisions)})
    steps["run2_decisions_reoptimised"] = summary(r2)
    a3 = repair8.approvals_from(r2, category_decisions=decisions, approve_design=True, acknowledge=True)
    r3 = run("3_bound_approvals", {"approvals": a3})
    steps["run3_bound_approvals"] = summary(r3)
    return steps, a3, r3


def timeout(_s, _f):
    raise TimeoutError("release patch reached its 180-second budget")


def main():
    wall = perf_counter()
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    out = p.parse_args().output.resolve()
    if out.exists() and any(out.iterdir()):
        p.error("Use an empty output path")
    os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", str(themes.BROWSER_CACHE))
    signal.signal(signal.SIGALRM, timeout)
    signal.setitimer(signal.ITIMER_REAL, BUDGET)
    res, error = {"queue": [], "flows": {}, "stale": {}, "regression": {}}, None
    deadline = wall + BUDGET - 10
    try:
        with sync_playwright() as pw:
            browser, _ = prior.browser_session(pw)
            for key in ("up_semanticui_bootstrap", "up_spectre_labels", "up_spectre_pagination", "admin", "ext_python_docs_marshal"):
                res["queue"].append(queue_test(browser, key))
                print(f"{perf_counter() - wall:6.1f}s queue {key}", flush=True)
            for key in ("ext_coveragepy_index", "admin"):
                steps, a3, r3 = flow(browser, key, out, deadline, "flow")
                res["flows"][key] = steps
                print(f"{perf_counter() - wall:6.1f}s flow {key} ready={steps['run3_bound_approvals']['ready_to_apply']}", flush=True)
            # Stale: the admin approvals reused for a changed result (separation-first order changes the palette).
            ctx, page = run55.open_page(browser, "admin")
            try:
                r = repair8.repair_page(page, out / "admin" / "stale_changed_result", {"approvals": a3}, deadline, order=(1, 2, 3),
                                        verify_page=lambda: run55.open_page(browser, "admin"))
            finally:
                ctx.close()
            res["stale"]["admin_approvals_on_separation_first_result"] = {"ready_to_apply": r["readiness"]["ready_to_apply"],
                                                                          "stale": r["readiness"]["stale_approvals"], "blocking": r["readiness"]["blocking_reasons"]}
            # Stale: admin approvals applied to a different source.
            ctx, page = run55.open_page(browser, "ext_coveragepy_index")
            try:
                r = repair8.repair_page(page, out / "ext_coveragepy_index" / "stale_other_source", {"approvals": a3}, deadline,
                                        verify_page=lambda: run55.open_page(browser, "ext_coveragepy_index"))
            finally:
                ctx.close()
            res["stale"]["admin_approvals_on_coverage_source"] = {"ready_to_apply": r["readiness"]["ready_to_apply"],
                                                                  "stale": r["readiness"]["stale_approvals"], "blocking": r["readiness"]["blocking_reasons"]}
            print(f"{perf_counter() - wall:6.1f}s stale checks", flush=True)
            ctx, page = run55.open_page(browser, "heldout_darkly_ops")
            try:
                r = repair8.repair_page(page, out / "heldout_darkly_ops" / "separation_first", None, deadline, order=(1, 2, 3))
            finally:
                ctx.close()
            res["regression"]["darkly_separation_first"] = {"status": r["status"], "n2": r["non_collapse_guard"]["n2"]["audit"],
                                                            "critical_regressions": r["semantic"]["critical_regressions"],
                                                            "uncertain_regressions": r["semantic"]["uncertain_regressions"]}
            print(f"{perf_counter() - wall:6.1f}s darkly", flush=True)
            browser.close()
    except Exception as exc:  # noqa: BLE001 - recorded
        error = repr(exc)
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        out.mkdir(parents=True, exist_ok=True)
        res["receipt"] = {"elapsed_s": perf_counter() - wall, "budget_s": BUDGET, "error": error,
                          "implementation_sha256": sha256(b"".join((HERE / f).read_bytes() for f in ("semantics8.py", "review8.py", "repair8.py"))).hexdigest()}
        prior.save(out / "results.json", res)
    print("elapsed", round(perf_counter() - wall, 1), "error", error)


if __name__ == "__main__":
    main()
