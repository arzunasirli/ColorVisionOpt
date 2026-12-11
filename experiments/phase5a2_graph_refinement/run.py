"""Phase 5A2 evaluation: conditions A (Phase 5A), B (automatic refinement), C (human-assisted), D (accepted manual graphs).

    OPENBLAS_NUM_THREADS=1 MPLCONFIGDIR=.cache/phase1a/matplotlib PYTHONPATH=src:experiments:. \
      .venv/bin/python -B -m experiments.phase5a2_graph_refinement.run results
"""
import argparse
import csv
import json
import os
import signal
from pathlib import Path
from time import perf_counter

import numpy as np
from playwright.sync_api import sync_playwright

from colorvisionopt.color_metrics import contrast_ratio
from experiments import render_themes as themes
from experiments.phase4d_real_interfaces import benchmark as prior, render
from experiments.phase5a_graph_extraction import benchmark as b5
from . import refine, verify

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
A_DIR = ROOT / "experiments/phase5a_graph_extraction/results"
KEYS = ("dashboard", "shop", "admin")


def open_page(browser, key):
    if key == "dashboard":
        return b5.dashboard(browser)
    if key == "fixture":
        ctx, page, blocked, errors = b5.local_page(browser, HERE / "fixtures/unseen")
        if blocked or errors:
            raise ValueError("fixture failed to load")
        return ctx, page
    return render.load_page(browser, key)


def apply_css(page, css):
    page.evaluate("""css => { let t = document.getElementById('cvo-palette-css');
        if (!t) { t = document.createElement('style'); t.id = 'cvo-palette-css'; document.head.appendChild(t); }
        t.textContent = css; }""", css)
    page.wait_for_timeout(200)


def expected_audit(page):
    spec = json.loads((HERE / "fixtures/unseen/expected.json").read_text())["contexts"]
    rows = []
    for c in spec:
        samples = page.evaluate("""([sel, bgsel, pseudo]) => [...document.querySelectorAll(sel)].map(el => {
            const layers = []; for (let n = el.closest(bgsel); n; n = n.parentElement) layers.unshift(getComputedStyle(n).backgroundColor);
            return {fg: getComputedStyle(el, pseudo).color, layers}; })""", [c["selector"], c["background"], c["pseudo"]])
        ratios = []
        for s in samples:
            rgb, alpha = render.rgba(s["fg"])
            bg = render.composite(s["layers"])
            ratios.append(float(contrast_ratio(np.asarray(rgb) / 255 * alpha + bg * (1 - alpha), bg)))
        rows.append({"id": c["id"], "ratio": min(ratios), "required": c["threshold"], "passes": min(ratios) >= c["threshold"]})
    return {"failed": [r["id"] for r in rows if not r["passes"]], "contexts": rows,
            "failed_ratios": {r["id"]: round(r["ratio"], 3) for r in rows if not r["passes"]}}


def f1(m, name):
    return {f"{name}_{k}": m[name][k] for k in ("precision", "recall", "f1")}


def base_row(interface, condition):
    return {"interface": interface, "condition": condition}


def check_reference_stage(page, ref):
    return b5.reference_audit(page, ref)


def run_refinement(browser, key, mode, patch, dest, deadline, condition, quarantine=True):
    ctx, page = open_page(browser, key)
    started = perf_counter()
    ref = None if key == "fixture" else b5.reference_config(key)
    before = expected_audit(page) if key == "fixture" else check_reference_stage(page, ref)
    res = refine.refine_page(page, dest, patch, mode, deadline, quarantine_unsatisfiable=quarantine)
    row = base_row(key, condition)
    row.update(status=res["status"], mode=mode, iterations=res["iterations"], added_constraints=res["added_constraint_count"],
               initial_detected_violations=len(res["initial_detected_violations"]),
               final_detected_violations=len(res.get("final_detected_violations") or []) if res.get("palette") else None,
               unsupported_context_kinds=len(res.get("unsupported_contexts", [])),
               unsupported_context_count=sum(u["count"] for u in res.get("unsupported_contexts", [])),
               review_items=len(res.get("review") or []), quarantined_contexts=len(res.get("quarantined_contexts", [])), abstain_reason=res.get("abstain_reason"),
               worst_case_cvd_delta_e00=res.get("worst_case_cvd_delta_e00"), fidelity_delta_e00=res.get("fidelity_delta_e00"),
               full_render_modeled_power=res.get("full_render_modeled_power"), optimized_pixel_coverage=res.get("optimized_pixel_coverage"),
               solver_s=sum(h.get("solve_s", 0) for h in res["history"]), constraints_preserved=res["preserved_constraints_still_present"],
               original_modeled_power=render.render_power(res["_original_image"]))
    detail = {"quarantined": res.get("quarantined_contexts"), "added": res["added_constraints"], "review": res.get("review"), "history": res["history"]}
    if key == "fixture":
        row["heldout_failed_before"] = before["failed"]
        after = expected_audit(page) if res.get("palette") else None
        row["heldout_failed_after"] = after["failed"] if after else None
        row["heldout_failed_after_ratios"] = after["failed_ratios"] if after else None
    else:
        after = check_reference_stage(page, ref) if res.get("palette") else None
        row["heldout_failed_before"] = before.get("failed_wcag")
        row["heldout_failed_after"] = after.get("failed_wcag") if after else None
        row["heldout_failed_after_ratios"] = {c["id"]: round(c["ratio"], 3) for c in after["contrast"] if not c["passes"]} if after else None
        row["critical_failures_after"] = after.get("critical_violations") if after else None
        row["reference_raw_worst_after"] = after.get("raw_worst") if after else None
        refine.reset(page)
        match = b5.match_graph(page, res["final_graph"], ref)
        for name in ("role_matching", "separation", "contrast"):
            row.update(f1(match, name))
        detail["match"] = match
    row["wall_s"] = perf_counter() - started
    prior.save(dest / "evaluation.json", {"row": row, **detail})
    ctx.close()
    return row


def run_condition_a(browser, key):
    """Phase 5A as saved, re-verified with the frozen render verifier (no new solve)."""
    evaluation = json.loads((A_DIR / key / "evaluation.json").read_text())
    graph = json.loads((A_DIR / key / "graph.json").read_text())
    opt = evaluation["optimization"]
    ctx, page = open_page(browser, key)
    patch = json.loads((ROOT / "experiments/phase5a_graph_extraction/shop_review.json").read_text()).get(key) if key == "shop" else None
    g = b5.extract.correct(graph, patch) if patch else graph
    css = (A_DIR / key / "override.css").read_text()
    initial = verify.analyze(refine.inspect(page)["observations"], g)
    apply_css(page, css)
    final = verify.analyze(refine.inspect(page)["observations"], g)
    ctx.close()
    point = opt.get("point", {})
    after = opt.get("reference_after") or {}
    row = base_row(key, "A_phase5a_" + ("manual_edge" if patch else "automatic"))
    match = evaluation["corrected_match"] if patch else evaluation["automatic_match"]
    row.update(status=opt["status"], iterations=1, added_constraints=0, initial_detected_violations=len(verify.failing(initial)),
               final_detected_violations=len(verify.failing(final)),
               unsupported_context_count=sum(bool(r["issues"]) for r in final), heldout_failed_before=evaluation["reference_before"]["failed_wcag"],
               heldout_failed_after=after.get("failed_wcag"), critical_failures_after=after.get("critical_violations"),
               reference_raw_worst_after=after.get("raw_worst"), worst_case_cvd_delta_e00=point.get("raw_worst_delta_e00"),
               fidelity_delta_e00=point.get("fidelity_delta_e00"), full_render_modeled_power=opt.get("full_render_modeled_power"),
               optimized_pixel_coverage=opt.get("coverage"), solver_s=opt.get("solve_s"), wall_s=None,
               original_modeled_power=evaluation["original_modeled_power"])
    for name in ("role_matching", "separation", "contrast"):
        row.update(f1(match, name))
    return row


def run_condition_a_shop_automatic():
    evaluation = json.loads((A_DIR / "shop/evaluation.json").read_text())
    row = base_row("shop", "A_phase5a_automatic")
    row.update(status="ABSTAINED", abstain_reason=evaluation["automatic_compile"], heldout_failed_before=evaluation["reference_before"]["failed_wcag"])
    for name in ("role_matching", "separation", "contrast"):
        row.update(f1(evaluation["automatic_match"], name))
    return row


def run_condition_d():
    rows = []
    p4 = {r["interface"]: r for r in csv.DictReader((ROOT / "experiments/phase4d_real_interfaces/results/summary.csv").open())
          if r["candidate_count"] == "8" and r["palette"] == "maximum_separation"}
    p3 = next(r for r in csv.DictReader((ROOT / "experiments/phase3a/results.csv").open())
              if r["instance"] == "flatly-8" and r["selection"] == "maximum_separation")
    for key in KEYS:
        row = base_row(key, "D_accepted_manual_graph")
        if key == "dashboard":
            row.update(status="accepted", heldout_failed_after_count=int(p3["wcag_failures"]), critical_failures_after=int(p3["critical_failures"]),
                       worst_case_cvd_delta_e00=float(p3["separation_delta_e2000"]), fidelity_delta_e00=float(p3["fidelity_weighted_delta_e2000"]),
                       full_render_modeled_power=float(p3["full_mW_per_pixel"]))
        else:
            r = p4[key]
            row.update(status="accepted", heldout_failed_after_count=int(r["wcag_failures"]), critical_failures_after=int(r["extended_critical_violations"] or 0),
                       worst_case_cvd_delta_e00=float(r["raw_worst_delta_e00"]), fidelity_delta_e00=float(r["fidelity_delta_e00"]),
                       full_render_modeled_power=float(r["modeled_full_render_mW_per_pixel"]))
        rows.append(row)
    return rows


def run_fixture_a(browser, dest, deadline):
    ctx, page = open_page(browser, "fixture")
    before = expected_audit(page)
    stats = b5.process(page, dest, None, deadline)
    opt = stats["optimization"]
    row = base_row("fixture", "A_phase5a_automatic")
    row.update(status=opt.get("status"), abstain_reason=opt.get("reason"), heldout_failed_before=before["failed"], iterations=1, added_constraints=0)
    if opt.get("point"):
        g = json.loads((dest / "graph.json").read_text())
        row.update(heldout_failed_after=expected_audit(page)["failed"],
                   final_detected_violations=len(verify.failing(verify.analyze(refine.inspect(page)["observations"], g))),
                   worst_case_cvd_delta_e00=opt["point"]["raw_worst_delta_e00"], fidelity_delta_e00=opt["point"]["fidelity_delta_e00"],
                   full_render_modeled_power=opt["full_render_modeled_power"], optimized_pixel_coverage=opt["coverage"], solver_s=opt["solve_s"])
    ctx.close()
    return row


def timeout(_sig, _frame):
    raise TimeoutError("Phase 5A2 reached the 300-second budget; partial results remain")


def main():
    wall = perf_counter()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    out = parser.parse_args().output.resolve()
    if out.exists() and any(out.iterdir()):
        parser.error("Use an empty output path")
    os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", str(themes.BROWSER_CACHE))
    signal.signal(signal.SIGALRM, timeout)
    signal.setitimer(signal.ITIMER_REAL, max(.001, 300 - (perf_counter() - wall)))
    patch_shop = json.loads((ROOT / "experiments/phase5a_graph_extraction/shop_review.json").read_text())["shop"]
    rows = []
    error = None
    try:
        with sync_playwright() as pw:
            browser, info = prior.browser_session(pw)
            for key in KEYS:
                rows.append(run_condition_a(browser, key) if key != "shop" else run_condition_a_shop_automatic())
            rows.append(run_condition_a(browser, "shop"))
            rows += run_condition_d()
            plan = [(k, m, None, f"B_{m}") for m in ("eager", "lazy") for k in KEYS] + \
                   [("shop", m, patch_shop, f"C_{m}") for m in ("eager", "lazy")]
            for key, mode, patch, label in plan:
                rows.append(run_refinement(browser, key, mode, patch, out / key / label, wall + 280, label))
                print(label, key, rows[-1]["status"], f"{perf_counter()-wall:.0f}s", flush=True)
            rows.append(run_fixture_a(browser, out / "fixture/A_phase5a", wall + 280))
            for mode in ("eager", "lazy"):
                rows.append(run_refinement(browser, "fixture", mode, None, out / "fixture" / f"B_{mode}", wall + 280, f"B_{mode}"))
                print("fixture", mode, rows[-1]["status"], f"{perf_counter()-wall:.0f}s", flush=True)
            browser.close()
    except Exception as exc:  # noqa: BLE001 - recorded in the receipt, never hidden
        error = repr(exc)
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        fields = list(dict.fromkeys(k for r in rows for k in r))
        out.mkdir(parents=True, exist_ok=True)
        with (out / "comparison.csv").open("w", newline="") as stream:
            w = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
            w.writeheader()
            w.writerows([{k: (json.dumps(v) if isinstance(v, (list, dict)) else v) for k, v in r.items()} for r in rows])
        prior.save(out / "comparison.json", rows)
        prior.save(out / "receipt.json", {"elapsed_s": perf_counter() - wall, "limit_s": 300, "error": error,
                                          "rows": len(rows), "browser": locals().get("info")})
    print("elapsed", f"{perf_counter()-wall:.1f}s", "error", error)


if __name__ == "__main__":
    main()
