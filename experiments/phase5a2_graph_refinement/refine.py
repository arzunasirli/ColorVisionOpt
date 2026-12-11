"""Verification-guided semantic graph refinement (Phase 5A2). See FORMULATION.md.

    refine_page(page, dest, patch=None, mode="eager", deadline=..., max_iter=5) -> dict

The loop never receives a reference graph: held-out evaluation lives in run.py.
"""
from contextlib import contextmanager
from copy import deepcopy
from time import perf_counter

import numpy as np

from colorvisionopt.color_metrics import hex_to_srgb
from colorvisionopt.dashboard_graph import candidate_colors
from experiments.phase4d_real_interfaces import benchmark as prior, design, model, render
from experiments.phase5a_graph_extraction import benchmark as b5, extract
from . import verify

COMPILE_5A = b5.compile_graph
STATUSES = ("CONVERGED_NO_DETECTED_VIOLATIONS", "REVIEW_REQUIRED", "INFEASIBLE", "ABSTAINED", "LIMIT", "UNKNOWN")


def original_ratio(graph, c):
    """Analytic ratio of a context at the original (node hex) paints."""
    def paint(ref):
        return hex_to_srgb(graph["nodes"][ref]["hex"] if ref in graph["nodes"] else ref)
    return float(model.design_contrast(c, paint(c["foreground"]), paint(c["background"])))


def forced_roles(graph):
    """Editable endpoints of supported contexts (extracted or refinement-added) that already fail at the original paint.

    Phase 5A activates only roles on separation edges (and their context neighbours). A context between two
    non-activated paints is dropped there, which is harmless when it passes (neither paint moves) but leaves a
    failing context unfixable and silently uncompiled. Activating its editable endpoints only enlarges the decision space.
    (v1.1 applied this to refinement-added contexts only; v1.2 applies it to every supported context.)
    """
    forced = set()
    for c in graph["contexts"]:
        if c["confidence"] == "supported" and original_ratio(graph, c) < c["minimum_ratio"] - verify.TOL:
            forced |= {r for r in (c["foreground"], c["background"]) if r in graph["nodes"] and graph["nodes"][r]["editable"]}
    return forced


SETTINGS = {"quarantine": True}
LAST = {}


def quarantine(g, cfg):
    """Remove (and report) contexts that no candidate pair can satisfy; each is individually unsatisfiable, a certificate.

    Phase 5A candidate domains (k = 8) are rebuilt exactly as model.build does. Strict mode (quarantine off) keeps
    them, so the solver returns INFEASIBLE.
    """
    LAST["quarantined"] = []
    if not SETTINGS["quarantine"]:
        return cfg
    domains = {r: np.stack([hex_to_srgb(c) for c in candidate_colors(spec["policy_proxy"], g["nodes"][r]["hex"], 8)])
               for r, spec in cfg["roles"].items()}
    keep = []
    for c in cfg["contexts"]:
        def paint(ref):
            return domains[ref] if ref in domains else hex_to_srgb(ref)[None, :]
        best = float(np.max(model.design_contrast(c, paint(c["foreground"])[:, None], paint(c["background"])[None, :])))
        if best < c["minimum_ratio"] - verify.TOL:
            LAST["quarantined"].append({"id": c["id"], "path": c["path"], "foreground": c["foreground"], "background": c["background"],
                                        "required_ratio": c["minimum_ratio"], "max_achievable_ratio_in_domain": best,
                                        "reason": "no candidate pair satisfies this context (individually unsatisfiable)"})
        else:
            keep.append(c)
    return {**cfg, "contexts": keep, "quarantined": LAST["quarantined"]}


def compile_refined(g):
    cfg = _compile_refined(g)
    return quarantine(g, cfg)


def _compile_refined(g):
    """Phase 5A compile_graph with `forced_roles` added to the active set (same context and role handling)."""
    cfg = COMPILE_5A(g)                           # raises exactly as before when no supported separation edge
    forced = forced_roles(g)
    if forced <= set(cfg["roles"]):
        return cfg
    pairs = {(min(a, b), max(a, b)): hard for a, b, hard in cfg["edges"]}
    active = {r for p in pairs for r in p}
    good = [c for c in g["contexts"] if c["confidence"] == "supported"]
    active |= {r for c in good if active.intersection((c["foreground"], c["background"]))
               for r in (c["foreground"], c["background"]) if r in g["nodes"] and g["nodes"][r]["editable"]}
    active |= forced
    if len(active) > 32:
        raise ValueError(f"Editable role cap exceeded ({len(active)} > 32)")
    roles = {r: design.role(n["selector"], n["property"], "warning" if n["kind"] == "status" else "background")
             for r, n in g["nodes"].items() if r in active}
    contexts = []
    for c in good:
        if not active.intersection((c["foreground"], c["background"])):
            continue
        row = dict(c)
        for prop in ("foreground", "background"):
            v = row[prop]
            if v not in active and v in g["nodes"]:
                row[prop] = g["nodes"][v]["hex"]
        contexts.append(row)
    return {"roles": roles, "contexts": contexts, "edges": cfg["edges"], "forced_roles": sorted(forced)}


@contextmanager
def refined_compile():
    b5.compile_graph = compile_refined
    try:
        yield
    finally:
        b5.compile_graph = COMPILE_5A


def reset(page):
    page.evaluate("document.getElementById('cvo-palette-css')?.remove()")
    page.wait_for_timeout(200)


def inspect(page):
    return page.evaluate(verify.INSPECT.read_text())


def materialize_glyph_nodes(graph, records, obs_by_path):
    """Append role nodes for glyph foregrounds that have no color atom yet. Existing ids are never renumbered."""
    groups = {}
    for rec in records:
        if rec.get("needs_node") and rec["kind"] == "glyph" and not rec["issues"]:
            o = obs_by_path[rec["path"]]
            rgb, alpha = verify._parse(o["fg"])
            if rgb is None:
                continue
            hexcolor = render.to_hex((rgb * 255).round().astype(int))
            key = (hexcolor, alpha, tuple(sorted(rec["classes"])))
            if key not in groups:
                groups[key] = {"id": f"g{sum(n.startswith('g') for n in graph['nodes']):03}", "kind": "text", "subtype": "glyph",
                               "property": "color", "hex": hexcolor, "opacity": alpha, "family": [],
                               "component_context": ["glyph", list(key[2])], "confidence": "computed" if alpha == 1 else "fixed",
                               "editable": alpha == 1, "flags": [] if alpha == 1 else ["translucent or unsupported color"],
                               "occurrences": [], "origin": "verification-refinement"}
                graph["nodes"][groups[key]["id"]] = groups[key]
            node = groups[key]
            node["occurrences"].append({"path": rec["path"], "box": o["box"], "aria_role": "", "aria_label": "",
                                        "declaration_hints": []})
            rec["foreground"], rec["needs_node"] = node["id"], False
            rec["key"] = (node["id"], rec["background"], rec["threshold"], round(rec["overlay"], 3))
            rec["representable"], rec["reason_unrepresentable"] = node["editable"], None if node["editable"] else "foreground fixed"
    for node in graph["nodes"].values():
        node["selector"] = ", ".join(x["path"] for x in node["occurrences"])


def add_contexts(graph, records, observations, iteration, reason, ratios):
    """Return (new graph, provenance list). Previously compiled constraints are copied unchanged (monotone)."""
    graph = deepcopy(graph)
    obs_by_path = {o["path"]: o for o in observations}
    materialize_glyph_nodes(graph, records, obs_by_path)
    ambiguous = {(c["foreground"], c["background"]): c["id"] for c in graph["contexts"] if c["confidence"] != "supported"}
    existing, new_by_key, added = verify.compiled_keys(graph), {}, []
    for rec in records:
        if not rec["representable"] or rec["key"] in existing:
            continue
        new_by_key.setdefault(rec["key"], []).append(rec)
    for key, group in new_by_key.items():
        first = group[0]
        o = obs_by_path[first["path"]]
        fg = graph["nodes"][first["foreground"]]
        ctx = {"id": f"v{iteration}-{len(added):03}", "path": first["path"], "foreground": first["foreground"],
               "background": first["background"], "minimum_ratio": first["threshold"],
               "foreground_alpha": fg["opacity"], "black_overlay_alpha": first["overlay"],
               "confidence": "supported", "flags": [], "correction": "verification-refinement"}
        graph["contexts"].append(ctx)
        prov = {"constraint": ctx["id"], "iteration": iteration, "reason": reason,
                "resolves_ambiguous_context": ambiguous.get((first["foreground"], first["background"])),
                "dom_paths": [r["path"] for r in group], "required_ratio": first["threshold"],
                "observed_ratio_at_detection": min(r["ratio"] for r in group),
                "foreground_evidence": {"role": first["foreground"], "computed_color": o["fg"], "kind": first["kind"],
                                        "declaration_hints": fg["occurrences"][0].get("declaration_hints", [])},
                "background_evidence": {"role_or_hex": first["background"], "layers_bottom_to_top": [l["path"] for l in o["layers"]],
                                        "black_overlay_alpha": first["overlay"]},
                "rule": "frozen verifier: topmost opaque painted layer in the hit stack"}
        added.append(prov)
    return graph, added


def summarize_unsupported(records, inspected):
    reasons = {}
    for r in records:
        for issue in r["issues"]:
            reasons.setdefault(issue, []).append(r["path"])
    items = [{"reason": k, "count": len(v), "example_paths": v[:3]} for k, v in sorted(reasons.items())]
    for u in inspected["unsupported"]:
        items.append({"reason": u["reason"], "count": 1, "example_paths": [u["path"]]})
    unrep = [r for r in records if not r["issues"] and not r["representable"] and r["reason_unrepresentable"]]
    return items, unrep


def refine_page(page, dest, patch=None, mode="eager", deadline=None, max_iter=5, quarantine_unsatisfiable=True):
    clock = perf_counter()
    SETTINGS["quarantine"] = quarantine_unsatisfiable
    deadline = deadline or clock + 120
    raw_obs = page.evaluate(extract.DOM.read_text())
    raw = extract.graph(raw_obs)
    original = prior.screenshot(page, dest / "before.png")
    signature = render.signature(page)
    graph = extract.correct(raw, patch) if patch else deepcopy(raw)
    result = {"mode": mode, "quarantine_unsatisfiable": quarantine_unsatisfiable, "quarantined_contexts": [], "condition": "human-assisted" if patch else "automatic", "history": [], "added_constraints": [],
              "initial_graph_contexts_supported": sum(c["confidence"] == "supported" for c in graph["contexts"]),
              "initial_graph": raw, "status": "UNKNOWN", "palette": None, "objectives": None}
    prior.save(dest / "graph_initial.json", raw)
    ins0 = inspect(page)
    rec0 = verify.analyze(ins0["observations"], graph)
    result["initial_detected_violations"] = [{k: r[k] for k in ("path", "ratio", "threshold")} for r in verify.failing(rec0)]
    result["initial_observations"] = {"supported": sum(not r["issues"] for r in rec0), "unsupported": sum(bool(r["issues"]) for r in rec0)}
    preserved = verify.compiled_keys(graph)
    if mode == "eager":
        graph, added = add_contexts(graph, rec0, ins0["observations"], 0, "supported relationship missing from the compiled graph",
                                    None)
        result["added_constraints"] += added
    last_good, final = None, None
    for it in range(1, max_iter + 1):
        step = {"iteration": it, "constraints_before": sum(c["confidence"] == "supported" for c in graph["contexts"])}
        if perf_counter() > deadline:
            result["status"] = "LIMIT"
            break
        reset(page)
        started = perf_counter()
        try:
            with refined_compile():
                sol = b5.solve_page(page, dest / f"iter{it}", graph, None, original, deadline)
        except ValueError as error:
            step.update(solver="ABSTAINED", reason=str(error))
            result.update(status="ABSTAINED", abstain_reason=str(error))
            result["history"].append(step)
            break
        quarantined = list(LAST.get("quarantined", []))
        by_id = {x["id"]: x for x in graph["contexts"]}
        qkeys = {verify.context_key(by_id[c["id"]]) for c in quarantined}
        result["quarantined_contexts"] = quarantined
        step.update(solver=sol["status"], certified=sol["certified"], solve_s=sol["solve_s"], quarantined=len(quarantined))
        if not sol["certified"]:
            result["status"] = "INFEASIBLE" if sol["status"] == "INFEASIBLE" else "UNKNOWN"
            result["history"].append(step)
            break
        inspected = inspect(page)                       # the palette is currently painted
        recs = verify.analyze(inspected["observations"], graph)
        bad = verify.failing(recs)
        step.update(detected_violations=len(bad), supported_contexts=sum(not r["issues"] for r in recs),
                    unsupported_contexts=sum(bool(r["issues"]) for r in recs), wall_s=perf_counter() - started)
        graph_prev = graph
        mismatch = [r for r in bad if r.get("compiled") and r["key"] not in qkeys]
        known = [r for r in bad if r["key"] in qkeys]
        fresh = [r for r in bad if (r["representable"] or r.get("needs_node")) and not r.get("compiled")]
        fresh_graph, added = add_contexts(graph, fresh, inspected["observations"], it, "violated by the rendered optimized palette", None)
        step["added"] = len(added)
        result["history"].append(step)
        final = {"sol": sol, "dir": dest / f"iter{it}", "records": recs, "inspected": inspected, "graph": graph_prev, "bad": bad}
        if mismatch:
            result.update(status="REVIEW_REQUIRED", review=[{"path": r["path"], "reason": "compiled constraint violated in render"} for r in mismatch])
            break
        if added:
            last_good = final
            graph = fresh_graph
            result["added_constraints"] += added
            continue
        result["status"] = "CONVERGED_NO_DETECTED_VIOLATIONS" if not bad else "REVIEW_REQUIRED"
        if bad:
            result["review"] = [{"path": r["path"], "ratio": r["ratio"], "threshold": r["threshold"],
                                 "reason": "quarantined: individually unsatisfiable in the candidate domain" if r in known
                                 else (r["reason_unrepresentable"] or "not representable")} for r in bad]
        break
    else:
        result["status"] = "LIMIT"
    if result["status"] in ("INFEASIBLE", "UNKNOWN", "LIMIT") and last_good is not None:
        result["fallback_previous_palette"] = {"note": "previous iteration palette; it violates the constraints that made the last model infeasible",
                                               "dir": str(last_good["dir"].name)}
    chosen = final if result["status"] in ("CONVERGED_NO_DETECTED_VIOLATIONS", "REVIEW_REQUIRED") and final else None
    result["final_graph"] = graph
    result["preserved_constraints_still_present"] = preserved <= verify.compiled_keys(graph)
    if chosen:
        sol = chosen["sol"]
        unsupported, unrep = summarize_unsupported(chosen["records"], chosen["inspected"])
        result.update(palette=sol["point"]["hex"], objectives=sol["point"]["objectives"],
                      solver={k: sol[k] for k in ("status", "certified", "solve_s", "editable_roles")},
                      worst_case_cvd_delta_e00=sol["point"]["raw_worst_delta_e00"], fidelity_delta_e00=sol["point"]["fidelity_delta_e00"],
                      full_render_modeled_power=sol["full_render_modeled_power"], optimized_pixel_coverage=sol["coverage"],
                      final_detected_violations=[{k: r[k] for k in ("path", "ratio", "threshold")} for r in chosen["bad"]],
                      render_verification={"supported_contexts": sum(not r["issues"] for r in chosen["records"]),
                                           "compiled_contexts_satisfied": sum(1 for r in chosen["records"] if r.get("compiled") and not r["issues"] and r["ratio"] >= r["threshold"] - verify.TOL),
                                           "structure_preserved": sol["structure_preserved"]},
                      unsupported_contexts=unsupported, unrepresentable_supported_contexts=[{k: r[k] for k in ("path", "reason_unrepresentable")} for r in unrep],
                      render_paths={"original": str(dest / "before.png"), "optimized": str(dest / "after.png")},
                      css_override_path=str(dest / "override.css"))
        (dest / "override.css").write_text((chosen["dir"] / "override.css").read_text())
        (dest / "after.png").write_bytes((chosen["dir"] / "after.png").read_bytes())
    else:
        result["unsupported_contexts"] = summarize_unsupported(rec0, ins0)[0]
    if render.signature(page) != signature:
        raise ValueError("Refinement changed page structure")
    result["iterations"] = len(result["history"])
    result["added_constraint_count"] = len(result["added_constraints"])
    result["wall_s"] = perf_counter() - clock
    prior.save(dest / "graph_final.json", result["final_graph"])
    prior.save(dest / "refinement.json", {k: v for k, v in result.items() if k not in ("initial_graph", "final_graph")})
    result["_original_image"] = original
    return result
