"""Phase 5A3 adaptive graph and candidate-domain repair. See FORMULATION.md and RULES.md.

    repair_page(page, dest, patch=None, deadline=None, max_iter=5, generic_edges=True, adaptive=True) -> dict

The loop never receives a reference graph or annotation. Evaluation lives in run.py.
"""
from copy import deepcopy
from time import perf_counter

from experiments.phase4d_real_interfaces import benchmark as prior, design, render
from experiments.phase5a_graph_extraction import extract
from experiments.phase5a2_graph_refinement import refine as r52
from benchmarks.backends import make_backend
from solver_prototype import milp_prototype as solver
from . import capture, edges, model3, verify3

STATUSES = ("CONVERGED_NO_DETECTED_VIOLATIONS", "REVIEW_REQUIRED", "INFEASIBLE", "ABSTAINED", "LIMIT", "UNKNOWN")
GRAPHIC_KINDS = ("glyph", "svg-icon", "svg-text")


def mark_rgba_candidates(graph):
    """Translucent foreground paints that Phase 5A fixed only because of their alpha may later receive RGBA candidates."""
    for n in graph["nodes"].values():
        n["rgba_candidate"] = (not n["editable"] and n["property"] in ("color", "fill") and n["opacity"] is not None
                               and 0 < n["opacity"] < 1 and n["flags"] == ["translucent or unsupported color"])


def materialize_nodes(graph, records, obs_by_path):
    """Create role nodes for glyph / SVG foregrounds without a colour atom (new ids gNNN; existing ids never change)."""
    groups = {}
    for rec in records:
        if not (rec.get("needs_node") and not rec["issues"]):
            continue
        rgb, alpha = verify3.parse(rec["fg"])
        if rgb is None:
            continue
        hexcolor = render.to_hex((rgb * 255).round().astype(int))
        key = (hexcolor, alpha, rec["property"], tuple(sorted(rec["classes"])), rec["kind"])
        if key not in groups:
            nid = f"g{sum(k.startswith('g') for k in graph['nodes']):03}"
            groups[key] = graph["nodes"][nid] = {
                "id": nid, "kind": "text", "subtype": rec["kind"], "property": rec["property"], "hex": hexcolor, "opacity": alpha,
                "family": [], "component_context": [rec["kind"], list(key[3])], "confidence": "computed" if alpha == 1 else "fixed",
                "editable": alpha == 1, "flags": [] if alpha == 1 else ["translucent or unsupported color"], "occurrences": [],
                "origin": "phase5a3-verification", "rgba_candidate": alpha < 1}
        node = groups[key]
        for target in rec["targets"]:
            if target not in {o["path"] for o in node["occurrences"]}:
                node["occurrences"].append({"path": target, "box": obs_by_path[rec["path"]]["box"], "aria_role": "", "aria_label": "",
                                            "declaration_hints": []})
        back = graph["nodes"].get(rec["background"])
        ok = node["editable"] or node["rgba_candidate"] or bool(back and back["editable"])   # same rule as verify3.analyze
        rec.update(foreground=node["id"], needs_node=False, representable=ok, reason_unrepresentable=None if ok else "both paints are fixed")
        rec["key"] = (node["id"], rec["background"], rec["threshold"], round(rec["overlay"], 3))
    for node in graph["nodes"].values():
        node["selector"] = ", ".join(o["path"] for o in node["occurrences"])


def add_contexts(graph, records, observations, iteration, reason):
    graph = deepcopy(graph)
    obs_by_path = {o["path"]: o for o in observations}
    materialize_nodes(graph, records, obs_by_path)
    ambiguous = {(c["foreground"], c["background"]): c["id"] for c in graph["contexts"] if c["confidence"] != "supported"}
    existing, groups, added = verify3.compiled_keys(graph), {}, []
    for rec in records:
        if rec["representable"] and rec["key"] not in existing:
            groups.setdefault(rec["key"], []).append(rec)
    for key, group in groups.items():
        first = group[0]
        fg = graph["nodes"][first["foreground"]]
        ctx = {"id": f"w{iteration}-{len(added):03}", "path": first["path"], "foreground": first["foreground"], "background": first["background"],
               "minimum_ratio": first["threshold"], "foreground_alpha": fg["opacity"], "black_overlay_alpha": first["overlay"],
               "confidence": "supported", "flags": [], "correction": "verification-refinement"}
        graph["contexts"].append(ctx)
        layers = obs_by_path[first["path"]]["layers"]
        added.append({"constraint": ctx["id"], "iteration": iteration, "reason": reason,
                      "resolves_ambiguous_context": ambiguous.get((first["foreground"], first["background"])),
                      "dom_paths": [r["path"] for r in group], "kind": first["kind"], "required_ratio": first["threshold"],
                      "observed_ratio_at_detection": min(r["ratio"] for r in group),
                      "foreground_evidence": {"role": first["foreground"], "computed_color": first["fg"], "property": first["property"],
                                              "paint_targets": first["targets"]},
                      "background_evidence": {"role_or_hex": first["background"], "layers_bottom_to_top": [l["path"] for l in layers],
                                              "black_overlay_alpha": first["overlay"]},
                      "scroll_y": first["scroll_y"]})
    return graph, added


# ---------------------------------------------------------------- compile
ROLE_CAP = 48        # Phase 5A used 32; raised explicitly because generic edges activate more roles (documented in RULES.md)


def compile_graph(g):
    """Phase 5A compile_graph semantics (supported edges, one-step context closure, fixed ends become hex) plus the
    Phase 5A2 v1.2 activation of editable ends of failing supported contexts, with an explicit role cap."""
    pairs = {}
    for e in g["edges"]:
        a, b = e["left"], e["right"]
        if e["confidence"] == "supported" and a != b and all(g["nodes"][r]["editable"] for r in (a, b)):
            p = tuple(sorted((a, b)))
            pairs[p] = pairs.get(p, False) or e["critical"]
    if not pairs:
        raise ValueError("No supported separation edge. Confirm an edge or provide a correction.")
    active = {r for p in pairs for r in p}
    good = [c for c in g["contexts"] if c["confidence"] == "supported"]
    active |= {r for c in good if active.intersection((c["foreground"], c["background"]))
               for r in (c["foreground"], c["background"]) if r in g["nodes"] and g["nodes"][r]["editable"]}
    active |= r52.forced_roles(g)
    if len(active) > ROLE_CAP:
        raise ValueError(f"Editable role cap exceeded ({len(active)} > {ROLE_CAP})")
    roles = {r: design.role(n["selector"], n["property"], "warning" if n["kind"] == "status" else "background")
             for r, n in g["nodes"].items() if r in active}
    contexts = []
    for c in good:
        if not active.intersection((c["foreground"], c["background"])):
            continue
        row = dict(c)
        for prop in ("foreground", "background"):
            if row[prop] not in active and row[prop] in g["nodes"]:
                row[prop] = g["nodes"][row[prop]]["hex"]
        contexts.append(row)
    return {"roles": roles, "contexts": contexts, "edges": [(*p, v) for p, v in pairs.items()]}


# ---------------------------------------------------------------- adaptive domains
def plan_domains(graph, adaptive):
    """Compile, then expand implicated domains of individually unsatisfiable contexts; quarantine what remains."""
    log = []
    while True:
        cfg = compile_graph(graph)
        rgba = {r for r in cfg["roles"] if graph["nodes"][r].get("rgba")}
        doms = {r: (model3.rgba_domain(graph["nodes"][r]["hex"], graph["nodes"][r]["opacity"]) if r in rgba
                    else model3.base_domain(spec["policy_proxy"], graph["nodes"][r]["hex"])) for r, spec in cfg["roles"].items()}
        unsat = [c for c in cfg["contexts"] if model3.best_ratio(c, doms, rgba) < c["minimum_ratio"] - model3.TOL]
        if adaptive:
            for c in unsat:
                for x in (c["foreground"], c["background"]):
                    if x in doms and x not in rgba and len(doms[x]) <= model3.BASE_K:
                        doms[x] = model3.expand_rgb(doms[x])
                        log.append({"step": "E1_rgb_lightness_ladder", "role": x, "context": c["id"], "domain_size": len(doms[x])})
            unsat = [c for c in cfg["contexts"] if model3.best_ratio(c, doms, rgba) < c["minimum_ratio"] - model3.TOL]
            newly = []
            for c in unsat:
                source = next(x for x in graph["contexts"] if x["id"] == c["id"])        # cfg may have replaced the node by its hex
                node = graph["nodes"].get(source["foreground"])
                if node is not None and node.get("rgba_candidate") and not node.get("rgba"):
                    node.update(rgba=True, editable=True, rgba_authorised_by=c["id"])
                    newly.append(node["id"])
            if newly:
                log.append({"step": "E2_rgba_candidates", "roles": newly,
                            "note": "opacity becomes a decision variable; original alpha kept as candidate 0; only higher alphas added"})
                continue                              # recompile: the translucent paint is now an active variable
        break
    quarantined = []
    keep = []
    for c in cfg["contexts"]:
        best = model3.best_ratio(c, doms, rgba)
        if best < c["minimum_ratio"] - model3.TOL:
            quarantined.append({"id": c["id"], "path": c["path"], "foreground": c["foreground"], "background": c["background"],
                                "required_ratio": c["minimum_ratio"], "max_achievable_ratio_in_domain": best,
                                "reason": "individually unsatisfiable after adaptive expansion" if adaptive else "individually unsatisfiable"})
        else:
            keep.append(c)
    cfg = {**cfg, "contexts": keep}
    backing = {}
    for c in keep:
        if c["foreground"] in rgba and c["foreground"] not in backing:
            b = c["background"]
            backing[c["foreground"]] = graph["nodes"][b]["hex"] if b in graph["nodes"] else b
    return cfg, doms, rgba, backing, quarantined, log


def solve(page, target, graph, original, deadline, adaptive, order=(1, 2, 3)):
    cfg, doms, rgba, backing, quarantined, log = plan_domains(graph, adaptive)
    roles = cfg["roles"]
    observed = model3.extract(page, roles)
    for r, (rgb, alpha) in observed.items():
        if render.to_hex(rgb) != graph["nodes"][r]["hex"] or abs(alpha - (graph["nodes"][r]["opacity"] or 1)) > 1e-6:
            raise ValueError(f"Role {r} paint differs from its extracted node")
    shown0 = model3.displayed({r: [(graph["nodes"][r]["hex"], observed[r][1])] for r in roles}, backing)
    display = {r: tuple(int(v) for v in (shown0[r][0] * 255).round()) for r in roles}
    masks, markers = render.measure(page, roles)
    areas = render.count(original, masks, display, markers)
    spec, info, shown, labs = model3.build(cfg, display, areas, render.render_power(original), doms, backing, rgba)
    prior.save(target / "instance.json", {"config": cfg, "solver": spec, "tables": info, "pixel_counts": areas,
                                          "quarantined": quarantined, "domain_log": log})
    inst = solver.parse_instance(spec)
    start = perf_counter()
    attempts = []
    for presolve in (False, True):                  # Phase 5A backend first; Math 7 presolve fallback if uncertified
        result = solver.lexicographic_optimum(inst, order, "threshold", min(12, max(0.5, deadline - perf_counter())),
                                              make_backend(presolve=presolve, reduce_coefficients=True))
        attempts.append({"presolve": presolve, "status": result.status, "certified": result.certified})
        if result.certified or result.status == "INFEASIBLE":
            break
    out = {"status": result.status, "certified": result.certified, "solve_s": perf_counter() - start, "editable_roles": len(roles),
           "solver_attempts": attempts,
           "coverage": sum(areas[r] for r in roles) / sum(areas.values()), "quarantined": quarantined, "domain_log": log,
           "domain_sizes": info["domain_sizes"], "rgba_roles": sorted(rgba)}
    if not result.certified:
        return out
    point = model3.evaluate(cfg, inst, info, shown, labs, result.assignment, rgba, doms, result.objectives)
    signature = render.signature(page)
    text = model3.css(roles, point["palette"])
    model3.apply_css(page, text)
    painted = model3.extract(page, roles)
    for r, entry in point["palette"].items():
        rgb, alpha = painted[r]
        if render.to_hex(rgb) != entry["hex"] or abs(alpha - entry["alpha"]) > 1e-3:
            raise ValueError(f"Painted value of {r} differs from the selected candidate")
    if render.signature(page) != signature:
        raise ValueError("Painting changed page structure")
    (target / "override.css").write_text(text + "\n")
    image = prior.screenshot(page, target / "after.png")
    out.update(point=point, full_render_modeled_power=render.render_power(image), structure_preserved=True,
               design_property_changes=[{"role": r, "property": "opacity (alpha of " + graph["nodes"][r]["property"] + ")",
                                         "original_alpha": graph["nodes"][r]["opacity"], "selected_alpha": point["palette"][r]["alpha"]}
                                        for r in rgba if point["palette"][r]["alpha"] != graph["nodes"][r]["opacity"]])
    prior.save(target / "solve.json", {k: v for k, v in out.items()})
    return out


def repair_page(page, dest, patch=None, deadline=None, max_iter=5, generic_edges=True, adaptive=True, order=(1, 2, 3)):
    clock = perf_counter()
    deadline = deadline or clock + 120
    dom, obs0, unsupported0, scope = capture.capture(page)
    raw = extract.graph(dom)
    original = prior.screenshot(page, dest / "before.png")
    signature = render.signature(page)
    graph = extract.correct(raw, patch) if patch else deepcopy(raw)
    mark_rgba_candidates(graph)
    rec0 = verify3.analyze(obs0, graph)
    result = {"schema_stage": "phase5a3", "condition": "human-assisted" if patch else "automatic", "mode": "eager",
              "generic_edges": generic_edges, "adaptive_domains": adaptive, "objective_order": list(order), "scope": scope, "history": [], "added_constraints": [],
              "status": "UNKNOWN", "palette": None, "objectives": None, "initial_graph": raw, "quarantined_contexts": [],
              "initial_detected_violations": [{k: r[k] for k in ("path", "ratio", "threshold")} for r in verify3.failing(rec0)],
              "generic_edges_added": [], "generic_edges_skipped": []}
    preserved = verify3.compiled_keys(graph)
    preserved_edges = {(e["left"], e["right"], e["critical"]) for e in graph["edges"] if e["confidence"] == "supported"}
    graph, added = add_contexts(graph, rec0, obs0, 0, "supported relationship missing from the compiled graph")
    result["added_constraints"] += added
    if generic_edges:                                # after glyph/SVG roles exist, so graphic boundaries can be proposed
        found, skipped = edges.generic_edges(graph, verify3.analyze(obs0, graph), dom["rows"], page.evaluate(edges.OUTLINE_JS))
        graph["edges"] += found
        result["generic_edges_added"], result["generic_edges_skipped"] = found, skipped
    final, last_good = None, None
    for it in range(1, max_iter + 1):
        step = {"iteration": it}
        if perf_counter() > deadline:
            result["status"] = "LIMIT"
            break
        model3.reset(page)
        try:
            sol = solve(page, dest / f"iter{it}", graph, original, deadline, adaptive, order)
        except ValueError as error:
            step.update(solver="ABSTAINED", reason=str(error))
            result.update(status="ABSTAINED", abstain_reason=str(error))
            result["history"].append(step)
            break
        result["quarantined_contexts"] = sol["quarantined"]
        result["domain_log"] = sol["domain_log"]
        step.update(solver=sol["status"], certified=sol["certified"], solve_s=sol["solve_s"], quarantined=len(sol["quarantined"]),
                    expanded_roles=sorted({x["role"] for x in sol["domain_log"] if "role" in x}), rgba_roles=sol["rgba_roles"])
        if not sol["certified"]:
            result["status"] = "INFEASIBLE" if sol["status"] == "INFEASIBLE" else "UNKNOWN"
            result["history"].append(step)
            break
        _, obs, unsupported, _ = capture.capture(page)       # palette painted; capture restores scroll 0
        recs = verify3.analyze(obs, graph)
        bad = verify3.failing(recs)
        by_id = {c["id"]: c for c in graph["contexts"]}
        qkeys = {verify3.context_key(by_id[q["id"]]) for q in sol["quarantined"] if q["id"] in by_id}
        mismatch = [r for r in bad if r.get("compiled") and r["key"] not in qkeys]
        fresh = [r for r in bad if (r["representable"] or r.get("needs_node")) and not r.get("compiled")]
        new_graph, new = add_contexts(graph, fresh, obs, it, "violated by the rendered optimized palette")
        step.update(detected_violations=len(bad), supported=sum(not r["issues"] for r in recs),
                    unsupported=sum(bool(r["issues"]) for r in recs), added=len(new))
        result["history"].append(step)
        final = {"sol": sol, "dir": dest / f"iter{it}", "recs": recs, "bad": bad, "unsupported": unsupported, "graph": graph}
        if mismatch:
            result.update(status="REVIEW_REQUIRED", review=[{"path": r["path"], "reason": "compiled constraint violated in render"} for r in mismatch])
            break
        if new:
            last_good, graph = final, new_graph
            result["added_constraints"] += new
            continue
        result["status"] = "CONVERGED_NO_DETECTED_VIOLATIONS" if not bad and not sol["quarantined"] else "REVIEW_REQUIRED"
        if bad or sol["quarantined"]:
            seen = {r["path"] for r in bad}
            result["review"] = [{"path": r["path"], "ratio": r["ratio"], "threshold": r["threshold"],
                                 "reason": "quarantined: individually unsatisfiable" if r["key"] in qkeys else (r["reason_unrepresentable"] or "not representable")}
                                for r in bad] + [{"path": q["path"], "context": q["id"], "reason": q["reason"]}
                                                 for q in sol["quarantined"] if q["path"] not in seen]
        break
    else:
        result["status"] = "LIMIT"
    if result["status"] in ("INFEASIBLE", "UNKNOWN", "LIMIT") and last_good is not None:
        result["fallback_previous_palette"] = {"dir": last_good["dir"].name, "note": "violates constraints added afterwards"}
    result["final_graph"] = graph
    result["preserved_constraints_still_present"] = preserved <= verify3.compiled_keys(graph) and preserved_edges <= {
        (e["left"], e["right"], e["critical"]) for e in graph["edges"] if e["confidence"] == "supported"}
    chosen = final if final and result["status"] in ("CONVERGED_NO_DETECTED_VIOLATIONS", "REVIEW_REQUIRED") and "point" in final["sol"] else None
    unsupported_src = (final["recs"], final["unsupported"]) if chosen else (rec0, unsupported0)
    reasons = {}
    for r in unsupported_src[0]:
        for i in r["issues"]:
            reasons.setdefault(i, []).append(r["path"])
    result["unsupported_contexts"] = [{"reason": k, "count": len(v), "example_paths": v[:3]} for k, v in sorted(reasons.items())] + \
        [{"reason": u["reason"], "count": 1, "example_paths": [u["path"]]} for u in unsupported_src[1]]
    if chosen:
        sol, point = chosen["sol"], chosen["sol"]["point"]
        result.update(palette=point["palette"], objectives=point["objectives"],
                      solver={k: sol[k] for k in ("status", "certified", "solve_s", "editable_roles", "domain_sizes", "rgba_roles", "solver_attempts")},
                      worst_case_cvd_delta_e00=point["raw_worst_delta_e00"], fidelity_delta_e00=point["fidelity_delta_e00"],
                      full_render_modeled_power=sol["full_render_modeled_power"], optimized_pixel_coverage=sol["coverage"],
                      design_property_changes=sol["design_property_changes"], expanded_choices=point["expanded_choice"],
                      final_detected_violations=[{k: r[k] for k in ("path", "ratio", "threshold")} for r in chosen["bad"]],
                      render_verification={"supported_contexts": sum(not r["issues"] for r in chosen["recs"]),
                                           "compiled_contexts_satisfied": sum(1 for r in chosen["recs"] if r.get("compiled") and not r["issues"]
                                                                              and r["ratio"] >= r["threshold"] - verify3.TOL),
                                           "structure_preserved": sol["structure_preserved"], "scroll_positions": scope["positions"]},
                      render_paths={"original": str(dest / "before.png"), "optimized": str(dest / "after.png")},
                      css_override_path=str(dest / "override.css"))
        (dest / "override.css").write_text((chosen["dir"] / "override.css").read_text())
        (dest / "after.png").write_bytes((chosen["dir"] / "after.png").read_bytes())
        model3.apply_css(page, (dest / "override.css").read_text())      # leave the chosen palette painted for evaluation
    else:
        model3.reset(page)
    if render.signature(page) != signature:
        raise ValueError("Repair changed page structure")
    result["iterations"] = len(result["history"])
    result["added_constraint_count"] = len(result["added_constraints"])
    result["wall_s"] = perf_counter() - clock
    prior.save(dest / "graph_final.json", graph)
    prior.save(dest / "repair.json", {k: v for k, v in result.items() if k not in ("initial_graph", "final_graph")})
    result["_original_image"] = original
    return result
