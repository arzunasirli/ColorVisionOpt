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
    # Studio-side DOM inspection: the nearest painted ancestor of each background-colour role (its actual backdrop).
    bg_roles = [(k, n) for k, n in g["nodes"].items() if n["property"] == "background-color" and n.get("selector")]
    found = page.evaluate("""paths => {
      const pathOf = (el) => { if (el === document.body) return "body"; const parts = [];
        while (el && el !== document.body) { parts.unshift(`:nth-child(${[...el.parentElement.children].indexOf(el) + 1})`); el = el.parentElement; }
        return "body > " + parts.join(" > "); };
      return paths.map((p) => { let el = document.querySelector(p); if (!el) return null; el = el.parentElement;
        while (el && el !== document.documentElement) { const c = getComputedStyle(el).backgroundColor;
          if (c && c !== "transparent" && !/rgba\([^)]*,\s*0\)$/.test(c)) return pathOf(el); el = el.parentElement; }
        return null; }); }""", [n["selector"].split(", ")[0] for _, n in bg_roles])
    owner = {sp: k for k, n in bg_roles for sp in n["selector"].split(", ")}
    backdrop = {k: owner.get(f) for (k, _), f in zip(bg_roles, found) if f}
    out.update(
        graph={
            "nodes": [{"id": k, "kind": n["kind"], "subtype": n.get("subtype"), "property": n["property"], "hex": n["hex"],
                       "opacity": n.get("opacity"), "editable": n.get("editable"), "confidence": n.get("confidence"), "backdrop": backdrop.get(k),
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


def build_approvals(params):
    """Bound approvals for a review/approval job, built from the parent's own result with the engine's approvals_from.

    Nothing is approved implicitly: design changes are approved only for the roles the user selected, and the
    unsupported-context acknowledgement only when it was requested. Everything binds to the parent's source, result and
    review-group fingerprints; the configuration binding is checked separately and recorded."""
    from experiments.phase5a7_release_patch import repair8
    parent_dir = JOB.parent / params["parent"]
    parent = json.loads((parent_dir / "out" / "engine_result.json").read_text())
    rv = params["review"]
    approvals = repair8.approvals_from(parent, review_decisions=rv["decisions"], group_decisions=rv["group_decisions"],
                                       category_decisions=rv["category_decisions"], approve_design=False, acknowledge=rv["acknowledge_unsupported"])
    fps = parent["fingerprints"]["design_changes"]
    result_bound = bool(rv["approve_design"]) or bool(rv["acknowledge_unsupported"])
    if not result_bound:
        # A decisions-only job binds to the source and the review groups. Decisions legitimately change the result,
        # so only design approvals and the unsupported-context acknowledgement bind to a specific result.
        approvals.pop("result_fingerprint", None)
    approvals["approved_design_changes"] = sorted(fps[r] for r in rv["approve_design"] if r in fps)
    binding = {"parent_job": params["parent"], "config_sha256": params["config_sha256"], "parent_config_sha256": params["parent_config_sha256"],
               "config_match": params["config_sha256"] == params["parent_config_sha256"],
               "bound_to": {"source_sha256": parent["fingerprints"]["source_sha256"], "result_fingerprint": parent["fingerprints"]["result"] if result_bound else None,
                            "review_groups": len(parent["review"]["groups"])},
               "submitted": {"decisions": len(rv["decisions"]), "group_decisions": len(rv["group_decisions"]), "category_decisions": len(rv["category_decisions"]),
                             "design_changes_approved": len(approvals["approved_design_changes"]), "design_changes_available": len(fps),
                             "unsupported_acknowledged": bool(rv["acknowledge_unsupported"])}}
    return approvals, binding


def categorical_corrections(graph, groups):
    """Translate user-confirmed colour groups into the engine's existing graph-correction keys.

    For each confirmed colour, every editable role with that paint is merged into one role (so a legend key and the
    line it labels keep the same colour), then every pair of colours in the group gets a critical separation edge
    (a hard floor, including pairs that are below the floor today). Colours that cannot be found raise an error."""
    nodes = graph["nodes"]
    merge, reps, report = {}, {}, []
    for g in groups:
        members = {}
        for c in g["colors"]:
            ids = [n["id"] for n in nodes if n.get("editable") and n["property"] == g["property"] and (n["hex"] or "").lower() == c]
            if not ids:
                raise ValueError(f"Colour {c} ({g['property']}) of group '{g['name']}' is not an editable colour role on this page.")
            members[c] = ids
            for other in ids[1:]:
                merge[other] = ids[0]
            reps[(g["name"], c)] = ids[0]
        report.append({"name": g["name"], "property": g["property"], "colors": {c: {"role": ids[0], "merged_roles": len(ids)} for c, ids in members.items()}})
    # Visibility guard (existing contrast-context mechanism): each confirmed colour keeps at least min(3:1, its original
    # contrast) against every backdrop it actually sits on, so separating colours can never make a line or chip vanish.
    from colorvisionopt.color_metrics import contrast_ratio
    hexof = {n["id"]: (n["hex"] or "").lower() for n in nodes}
    srgb = lambda h: tuple(int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))
    grouped = {i for ids in merge.items() for i in ids} | set(reps.values())
    contexts, k = [], 0
    for g, rep_report in zip(groups, report):
        for c, info in rep_report["colors"].items():
            members = [info["role"]] + [m for m, d in merge.items() if d == info["role"]]
            backs = {(y if x in members else x) for e in graph["edges"] for x, y in ((e["left"], e["right"]),)
                     if (x in members) != (y in members) and (x in members or y in members)}
            backs |= {n["backdrop"] for n in nodes if n["id"] in members and n.get("backdrop")}     # painted ancestor in the DOM
            backs = sorted(b for b in backs - grouped if b in hexof)
            info["backdrops"] = []
            for bk in backs:
                orig = float(contrast_ratio(srgb(c), srgb(hexof[bk])))
                floor = round(min(3.0, orig) - 0.005, 3)
                contexts.append({"id": f"ucat{k}", "path": (next(n for n in nodes if n["id"] == info["role"]).get("selector") or "").split(", ")[0],
                                 "foreground": info["role"], "background": bk, "minimum_ratio": floor, "foreground_alpha": 1.0,
                                 "black_overlay_alpha": 0.0, "confidence": "supported", "flags": []})
                info["backdrops"].append({"role": bk, "hex": hexof[bk], "original_ratio": orig, "floor": floor})
                k += 1
    edges = []
    for g in groups:
        for i, a in enumerate(g["colors"]):
            for b in g["colors"][i + 1:]:
                edges.append({"left": reps[(g["name"], a)], "right": reps[(g["name"], b)], "kind": "user_confirmed_categorical", "critical": True,
                              "confidence": "supported", "evidence": [f"Confirmed by the user: '{g['name']}' colours must stay distinguishable"]})
    return {"merge": merge, "add_edges": edges, "add_contexts": contexts}, report


def categorical_audit(report, palette):
    """Worst-case robust separation (normal, protan, deutan, tritan) of every confirmed pair, before and after."""
    from experiments.phase5a4_semantic_preservation.semantics import robust, hex_to_srgb
    out = []
    for g in report:
        cols = list(g["colors"].items())
        pairs = []
        for i, (a, ra) in enumerate(cols):
            for b, rb in cols[i + 1:]:
                na, nb = (palette or {}).get(ra["role"], {}).get("hex"), (palette or {}).get(rb["role"], {}).get("hex")
                pairs.append({"colors": [a, b], "after_colors": [na, nb], "before_de00": robust(hex_to_srgb(a), hex_to_srgb(b)),
                              "after_de00": robust(hex_to_srgb(na), hex_to_srgb(nb)) if na and nb else None})
        from colorvisionopt.color_metrics import contrast_ratio
        srgb = lambda h: tuple(int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))
        vis = []
        for c, info in g["colors"].items():
            new = (palette or {}).get(info["role"], {}).get("hex")
            for b in info.get("backdrops", []):
                bnew = (palette or {}).get(b["role"], {}).get("hex") or b["hex"]
                vis.append({"color": c, "after_color": new, "backdrop": b["hex"], "floor": b["floor"], "before_ratio": b["original_ratio"],
                            "after_ratio": float(contrast_ratio(srgb(new.lower()), srgb(bnew.lower()))) if new else None})
        out.append({**g, "pairs": pairs, "floor_de00": 5.0, "visibility": vis})
    return out


def swatches(s):
    """Before/after colours of the confirmed task colours (or, without groups, of the changed roles), each also shown
    as simulated by the project's CVD implementation, so the Results swatches follow the selected vision mode."""
    import numpy as np
    from experiments.phase4d_real_interfaces import render
    pal, orig = s.get("palette") or {}, s.get("original_roles") or {}
    rows = []
    for g in s.get("categorical") or []:
        for c, info in g["colors"].items():
            rows.append({"group": g["name"], "before": c, "after": (pal.get(info["role"]) or {}).get("hex", c).lower()})
    if not rows:
        for k, v in pal.items():
            o = (orig.get(k) or {}).get("hex")
            if o and o.lower() != v["hex"].lower():
                rows.append({"group": None, "before": o.lower(), "after": v["hex"].lower()})
        rows = list({(r["before"], r["after"]): r for r in rows}.values())[:24]
    hexes = sorted({h for r in rows for h in (r["before"], r["after"])})
    if not hexes:
        return []
    rgb = np.array([[int(h[i:i + 2], 16) for i in (1, 3, 5)] for h in hexes], dtype=np.uint8)
    sim = {sc: {h: "#%02x%02x%02x" % tuple(int(x) for x in m) for h, m in zip(hexes, mapped)} for sc, mapped in render.simulations(rgb)}
    return [{**r, "views": {sc: {"before": sim[sc][r["before"]], "after": sim[sc][r["after"]]} for sc in sim}} for r in rows]


def summarize(r, params, studio_binding=None):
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
    css_path = Path(r.get("css_override_path") or "")
    css_sha = None
    if css_path.is_file():
        import hashlib
        css_sha = hashlib.sha256(css_path.read_bytes()).hexdigest()
    ver = rd.get("independent_verification") or {}
    blockers = list(rd.get("blocking_reasons") or [])
    if studio_binding and not studio_binding["config_match"]:
        blockers.append("The approvals were made for a different configuration than the one used for this result.")
    application = {"ready": bool(rd.get("ready_to_apply")) and bool(ver.get("passed")) and bool(css_sha) and not (studio_binding and not studio_binding["config_match"]),
                   "blocking_reasons": blockers, "css_sha256": css_sha, "css_bytes": css_path.stat().st_size if css_sha else None}
    return {
        "studio_binding": studio_binding, "application": application,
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
                           for k, n in ((r.get("final_graph") or r.get("initial_graph") or {}).get("nodes") or {}).items()},
        "contrast": {"initial_detected": r.get("initial_detected_violations"), "final_detected": r.get("final_detected_violations"),
                     "render_verification": r.get("render_verification"), "quarantined": r.get("quarantined_contexts")},
        "semantic": {k: sem.get(k) for k in ("policy", "high_confidence", "uncertain", "critical_regressions", "uncertain_regressions",
                                             "audit_unsupported", "individually_infeasible_relations", "not_compiled_critical", "review_decisions")}
        | {"compiled_critical": [{k: c.get(k) for k in ("a", "b", "property", "states", "floor", "roles", "original_robust_de00")} for c in sem.get("compiled_critical", [])],
           "review_queue": [{k: q.get(k) for k in ("review_id", "members", "property", "roles", "original_robust_de00", "approval")} for q in sem.get("review_queue", [])]}
        | {"audit_high": [{k: a.get(k) for k in ("property", "states", "original_robust_de00", "rendered_robust_de00", "status", "floor")} for a in sem.get("audit_high", [])]},
        "non_collapse_guard": {k: (r.get("non_collapse_guard") or {}).get(k) for k in ("enabled", "floor", "guards")},
        "role_budget": r.get("role_budget"), "preflight": r.get("preflight"),
        "unsupported_contexts": r.get("unsupported_contexts"),
        "review": {k: (r.get("review") or {}).get(k) for k in ("raw_items", "group_count", "groups", "by_category", "pending_ids", "pending_group_ids", "decisions_applied", "high_confidence_prepass")},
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

        approvals = studio_binding = None
        corrections, cat_report = {}, []
        if o.get("categorical_groups"):
            try:
                corrections, cat_report = categorical_corrections(a["graph"], o["categorical_groups"])
            except ValueError as exc:
                return finish("INVALID_CORRECTION", detail=str(exc))
        if params.get("parent"):
            approvals, studio_binding = build_approvals(params)
        ctx, page, _ = load()
        try:
            r = repair8.repair_page(page, OUT / "engine", ({**corrections, **({"approvals": approvals} if approvals else {})} or None), T0 + budget, order=tuple(o["order"]), policy=o["policy"],
                                    role_budget=int(o["role_budget"]), group_roles=bool(o["group_roles"]), verify_page=opener)
        finally:
            ctx.close()
        browser.close()
    r.pop("_original_image", None)
    dump(OUT / "engine_result.json", r)
    status("running", "rendering vision views")
    s = summarize(r, params, studio_binding)
    if cat_report:
        s["categorical"] = categorical_audit(cat_report, r.get("palette"))
    s["swatches"] = swatches(s)
    if approvals is not None and r.get("review"):
        # The engine ignores "defer" before it logs decisions, so the effective decision per item (id > group > category)
        # is recomputed with the engine's own resolver. A deferred item simply stays pending.
        from experiments.phase5a7_release_patch import review8
        effective, _ = review8.expand(approvals, r["review"]["groups"])
        s["review"]["effective_decisions"] = effective
        s["review"]["deferred_ids"] = sorted(i for i, v in effective.items() if v == "defer")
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
