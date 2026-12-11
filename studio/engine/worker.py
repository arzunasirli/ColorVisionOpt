"""Isolated job worker for the live Studio engine (run by studio/jobs.py in its own process group).

    <project .venv>/bin/python -B studio/engine/worker.py <job_dir>

Reads <job_dir>/params.json and <job_dir>/input/, writes only under <job_dir>/out/ and <job_dir>/status.json.
Uses the accepted release-patch pipeline unchanged: experiments.phase5a7_release_patch.repair8.repair_page with
result-bound readiness and the independent fresh-page verifier. No approvals are ever submitted in this stage.

Modes
  analyze   load the page, run the analyzer preflight, Phase 5A extraction and the release-patch review prepass
  optimize  analyze, then repair8.repair_page with the requested order / policy / role budget / grouping
"""

import json
import os
import sys
import traceback
from pathlib import Path
from time import perf_counter, time

JOB = Path(sys.argv[1]).resolve()
OUT = JOB / "out"
FONT_HOSTS = {"fonts.googleapis.com", "fonts.gstatic.com"}   # accepted loaders fall back to local fonts for these
T0 = perf_counter()


def dump(path, obj):
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o), allow_nan=False))
    tmp.replace(path)


def status(state, phase, **extra):
    dump(JOB / "status.json", {"state": state, "phase": phase, "elapsed_s": round(perf_counter() - T0, 2), "updated": time(), **extra})


def finish(outcome, **extra):
    import resource
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2**20   # bytes on macOS
    status("finished", "done", outcome=outcome, worker_peak_rss_mb=round(peak, 1), **extra)


def analysis(page, load, policy):
    from experiments.phase4d_real_interfaces import render
    from experiments.phase5a_graph_extraction import extract
    from experiments.phase5a3_adaptive_repair import capture
    from experiments.phase5a5_final_validation import repair5
    from experiments.phase5a7_release_patch import repair8

    pre_flight = repair5.preflight(page)
    shot = page.screenshot(full_page=True, **render.SCREENSHOT)
    (OUT / "original.png").write_bytes(shot)
    render.export_simulations(OUT / "original.png", render.read_rgb(shot))
    out = {"load": load, "preflight": pre_flight}
    if pre_flight["exceeded"]:
        return out
    dom, *_ = capture.capture(page)
    g = extract.graph(dom)
    pre = repair8.prepass(page, policy)
    out.update(
        graph={
            "nodes": [{"id": k, "kind": n["kind"], "subtype": n.get("subtype"), "property": n["property"], "hex": n["hex"],
                       "opacity": n.get("opacity"), "editable": n.get("editable"), "confidence": n.get("confidence"),
                       "flags": n.get("flags", []), "selector": n.get("selector"), "occurrences": len(n.get("occurrences", []))}
                      for k, n in g["nodes"].items()],
            "edges": [{k: e.get(k) for k in ("left", "right", "kind", "critical", "confidence")} for e in g["edges"]],
            "contexts": [{k: c.get(k) for k in ("id", "foreground", "background", "minimum_ratio", "foreground_alpha", "confidence", "flags")}
                         for c in g.get("contexts", [])],
            "warnings": g.get("warnings", []),
        },
        semantic={"high_confidence": [{k: r.get(k) for k in ("a", "b", "property", "states", "original_robust_de00", "reason")} for r in pre["high"]],
                  "review_items": len(pre["items"]), "review_groups": pre["groups"]},
        source_sha256=repair8.source_hash(page),
    )
    return out


def summarize(r, params):
    from experiments.phase4d_real_interfaces import render
    from PIL import Image
    import numpy as np

    rd = r.get("readiness", {})
    sem = r.get("semantic", {})
    imgs = {}
    for name, key in (("original", "original"), ("optimized", "optimized")):
        p = Path((r.get("render_paths") or {}).get(key, ""))
        if p.is_file():
            arr = np.asarray(Image.open(p).convert("RGB"))
            Image.fromarray(arr).save(OUT / f"{name}-render.png")
            render.export_simulations(OUT / f"{name}-render.png", arr)
            imgs[name] = {"file": f"{name}-render.png", "full_render_mw_per_px": render.render_power(arr), "size": list(arr.shape[:2])}
    eng_power = r.get("full_render_modeled_power")
    return {
        "engine_status": r.get("status"), "abstain_reason": r.get("abstain_reason"),
        "options": params["options"], "schema_stage": r.get("schema_stage"),
        "solver": {k: (r.get("solver") or {}).get(k) for k in ("status", "certified", "solve_s", "editable_roles", "rgba_roles", "solver_attempts")},
        "iterations": r.get("iterations"), "engine_wall_s": r.get("wall_s"), "history": r.get("history"),
        "objectives_encoded": r.get("objectives"),
        "worst_case_cvd_de00": r.get("worst_case_cvd_delta_e00"), "fidelity_de00": r.get("fidelity_delta_e00"),
        "power": {
            "engine_full_render_mw_per_px": eng_power,
            "worker_full_render_mw_per_px": {k: v["full_render_mw_per_px"] for k, v in imgs.items()},
            "encoded_objective": (r.get("objectives") or [None, None, None])[2],
        },
        "optimized_pixel_coverage": r.get("optimized_pixel_coverage"),
        "palette": r.get("palette"), "design_property_changes": r.get("design_property_changes"),
        "original_roles": {k: {f: n.get(f) for f in ("hex", "opacity", "kind", "property", "selector")}
                           for k, n in ((r.get("initial_graph") or {}).get("nodes") or {}).items()},
        "contrast": {"initial_detected": r.get("initial_detected_violations"), "final_detected": r.get("final_detected_violations"),
                     "render_verification": r.get("render_verification"), "quarantined": r.get("quarantined_contexts")},
        "semantic": {k: sem.get(k) for k in ("policy", "high_confidence", "uncertain", "critical_regressions", "uncertain_regressions",
                                             "audit_unsupported", "individually_infeasible_relations", "not_compiled_critical")}
        | {"audit_high": [{k: a.get(k) for k in ("property", "states", "original_robust_de00", "rendered_robust_de00", "status", "floor")} for a in sem.get("audit_high", [])]},
        "non_collapse_guard": {k: (r.get("non_collapse_guard") or {}).get(k) for k in ("enabled", "floor", "guards")},
        "role_budget": r.get("role_budget"), "preflight": r.get("preflight"),
        "unsupported_contexts": r.get("unsupported_contexts"),
        "review": {k: (r.get("review") or {}).get(k) for k in ("raw_items", "group_count", "groups", "by_category", "pending_ids", "pending_group_ids")},
        "approval_binding": r.get("approval_binding"), "fingerprints": r.get("fingerprints"),
        "readiness": rd, "images": imgs,
    }


def main():
    params = json.loads((JOB / "params.json").read_text())
    OUT.mkdir(exist_ok=True)
    entry = JOB / "input" / params["entry"]
    budget = float(params["engine_budget_s"])
    status("running", "starting browser")
    from playwright.sync_api import sync_playwright
    from experiments.phase4d_real_interfaces import benchmark as prior
    from experiments.phase5a_graph_extraction import benchmark as b5
    from experiments.phase5a7_release_patch import repair8

    with sync_playwright() as pw:
        browser, info = prior.browser_session(pw)

        def load():
            ctx, page, blocked, errors = b5.local_page(browser, entry)
            return ctx, page, {"blocked_hosts": sorted(blocked), "script_errors": errors,
                               "font_only_blocked": bool(blocked) and set(blocked) <= FONT_HOSTS}

        status("running", "loading page")
        ctx, page, ld = load()
        try:
            if ld["script_errors"] or (ld["blocked_hosts"] and not ld["font_only_blocked"]):
                dump(OUT / "analysis.json", {"load": ld})
                missing = "cvo-local.test" in ld["blocked_hosts"]
                external = [h for h in ld["blocked_hosts"] if h not in ("cvo-local.test", *FONT_HOSTS)]
                why = ([("files referenced by the page are missing from the upload")] if missing else []) + \
                      ([f"external requests were blocked ({', '.join(external)})"] if external else []) + \
                      ([f"{len(ld['script_errors'])} script errors"] if ld["script_errors"] else [])
                return finish("INCOMPLETE_LOAD", detail="Page not analysed: " + "; ".join(why) + ".")
            status("running", "analysing page")
            a = analysis(page, ld, params["options"]["policy"])
            dump(OUT / "analysis.json", a)
        finally:
            ctx.close()
        if a["preflight"]["exceeded"]:
            return finish("RESOURCE_LIMIT", detail=f"Analyzer limits exceeded: {', '.join(a['preflight']['exceeded'])}")
        if params["mode"] == "analyze":
            return finish("ANALYZED")

        status("running", "optimizing (solve, render, audit)")
        o = params["options"]

        def opener():
            c, p, _ = load()
            return c, p

        ctx, page, _ = load()
        try:
            r = repair8.repair_page(page, OUT / "engine", None, T0 + budget, order=tuple(o["order"]), policy=o["policy"],
                                    role_budget=int(o["role_budget"]), group_roles=bool(o["group_roles"]), verify_page=opener)
        finally:
            ctx.close()
        browser.close()
    r.pop("_original_image", None)
    dump(OUT / "engine_result.json", r)
    status("running", "rendering vision views")
    s = summarize(r, params)
    s["browser"] = info
    dump(OUT / "summary.json", s)
    finish(s["engine_status"] or "UNKNOWN")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:  # noqa: BLE001 - reported explicitly, never hidden
        (JOB / "traceback.txt").write_text(traceback.format_exc())
        status("finished", "done", outcome="INTERNAL_ERROR", detail=f"{type(exc).__name__}: {exc}")
        sys.exit(2)
