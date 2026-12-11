"""Phase 5A7 repair: Phase 5A6 plus N2 (sub-5 surface non-collapse floors), C1 (cross-parent review families) and a
readiness gate. Earlier code is reused unchanged through scoped hooks, restored in `finally`.

    repair_page(page, dest, patch=None, deadline=None, max_iter=5, generic_edges=True, adaptive=True, order=(2, 1, 3),
                policy="F5", role_budget=64, group_roles=False, guard=True) -> dict
"""
from contextlib import contextmanager

import numpy as np

from colorvisionopt.color_metrics import delta_e_2000, hex_to_srgb, srgb_to_lab
from experiments.phase5a4_semantic_preservation import repair4, semantics as s4
from experiments.phase5a6_release_gate import repair6, semantics6
from math9b.core import scenario_labs

N2_FLOOR = 3.0                 # floor = min(3, original robust dE00) for reliable surface/backdrop pairs below 5
N2_MIN_NORMAL_DE = 1.0         # the pair must be perceptibly distinct in normal vision to count as an intended distinction
TRANSPARENT = ("rgba(0, 0, 0, 0)", "transparent")
# C1: base family = tag + first class token (the Phase 5A6 key also had the parent tag); review items only.
BASE7_JS = semantics6.BASE_JS.replace(" + '|' + el.parentElement.localName", "")
assert BASE7_JS != semantics6.BASE_JS


def _lab(hexcolor):
    return scenario_labs(hex_to_srgb(hexcolor)[None, :])


def n2_candidates(graph, records, rows):
    nodes = graph["nodes"]
    index = {(o["path"], n["property"]): k for k, n in nodes.items() for o in n["occurrences"]}
    carriers = {r["background"] for r in records if not r["issues"] and r["background"] in nodes}
    out, seen = [], set()
    for row in rows:
        surface = index.get((row["path"], "background-color"))
        if surface not in carriers or nodes[surface]["kind"] in ("control", "mark"):
            continue
        beneath = None
        for layer in row["chain"][1:]:
            if layer["image"] != "none" or layer["effect"]:
                break
            if layer["color"] in TRANSPARENT:
                continue
            if layer["color"].startswith("rgba("):
                break
            beneath = index.get((layer["path"], "background-color"))
            break
        if beneath is None or beneath == surface or not (nodes[surface]["editable"] or nodes[beneath]["editable"]):
            continue
        pair = tuple(sorted((surface, beneath)))
        if pair in seen:
            continue
        seen.add(pair)
        a, b = nodes[pair[0]]["hex"], nodes[pair[1]]["hex"]
        normal = float(delta_e_2000(srgb_to_lab(hex_to_srgb(a)), srgb_to_lab(hex_to_srgb(b))))
        robust = repair6.robust_hex(a, b)
        if normal < N2_MIN_NORMAL_DE or robust >= 5:
            continue                                   # imperceptible (not an intended distinction) or covered by N1/R4
        out.append({"roles": list(pair), "floor": min(N2_FLOOR, robust), "original_robust_de00": robust, "original_normal_de00": normal,
                    "rule": "N2_subtle_surface", "evidence": row["path"]})
    return out


@contextmanager
def hooks(state):
    saved = (repair4.ORIGINAL_GENERIC, repair4.ORIGINAL_BUILD, semantics6.BASE_JS)
    true_generic, true_build = repair4.ORIGINAL_GENERIC, repair4.ORIGINAL_BUILD

    def generic(graph, records, rows, outline):
        found, skipped = true_generic(graph, records, rows, outline)
        state["nodes"] = {k: n["hex"] for k, n in graph["nodes"].items()}
        if state["guard"]:
            state["n2"] = n2_candidates(graph, records, rows)
        return found, skipped                         # N2 adds hard floors only, never objective edges

    def build(config, original, areas, full_power, domains, backing, rgba_roles):
        raw, info, shown, labs = true_build(config, original, areas, full_power, domains, backing, rgba_roles)
        names, roles, added = raw["roles"], list(raw["roles"]), set()
        for gd in state["n2"]:
            a, b = gd["roles"]
            if a not in names and b not in names:
                continue
            la = labs[a] if a in names else _lab(state["nodes"][a])
            lb = labs[b] if b in names else _lab(state["nodes"][b])
            table = np.min([delta_e_2000(la[s][:, None], lb[s][None, :]) for s in s4.PRIMARY], axis=0)
            for i, j in np.argwhere(table < gd["floor"] - 1e-9):
                if a in names and b in names:
                    added.add(tuple(sorted([(a, names[a][i]), (b, names[b][j])])))
                else:
                    r, k = (a, i) if a in names else (b, j)
                    other = next(x for x in roles if x != r)
                    added.update(tuple(sorted([(r, names[r][k]), (other, c)])) for c in names[other])
        raw["conflicts"] = sorted(set(tuple(map(tuple, c)) for c in raw["conflicts"]) | added)
        info["n2_conflicts"] = len(added)
        return raw, info, shown, labs

    repair4.ORIGINAL_GENERIC, repair4.ORIGINAL_BUILD, semantics6.BASE_JS = generic, build, BASE7_JS
    try:
        yield
    finally:
        repair4.ORIGINAL_GENERIC, repair4.ORIGINAL_BUILD, semantics6.BASE_JS = saved


def readiness(result, patch):
    """R1: solver state, detected violations, pending human decisions and unsupported contexts, kept apart."""
    patch = patch or {}
    approved = set(patch.get("approved_design_changes", []))
    pending_design = [c for c in result.get("design_property_changes") or [] if c["role"] not in approved]
    s = result.get("semantic", {})
    pending_reviews = [q["review_id"] for q in s.get("review_queue", [])]
    unsupported = sum(u.get("count", 1) for u in result.get("unsupported_contexts", []))
    violations = len(result.get("final_detected_violations") or [])
    guard_bad = sum(g["status"] == "violated" for g in result.get("non_collapse_guard", {}).get("audit", []))
    reasons = []
    if result["status"] != "CONVERGED_NO_DETECTED_VIOLATIONS":
        reasons.append(f"solver/loop status {result['status']}")
    if violations:
        reasons.append(f"{violations} detected contrast violations")
    if s.get("critical_regressions") or s.get("uncertain_regressions") or guard_bad:
        reasons.append("semantic or non-collapse regression detected")
    if pending_reviews:
        reasons.append(f"{len(pending_reviews)} review items pending")
    if pending_design:
        reasons.append(f"{len(pending_design)} opacity changes need approval")
    if unsupported and not patch.get("acknowledge_unsupported"):
        reasons.append(f"{unsupported} unsupported contexts not acknowledged")
    return {"solver_status": result["status"], "certified": bool((result.get("solver") or {}).get("certified")),
            "detected_violations": violations, "pending_review_items": pending_reviews,
            "pending_design_approvals": [c["role"] for c in pending_design], "unsupported_contexts": unsupported,
            "unsupported_acknowledged": bool(patch.get("acknowledge_unsupported")), "ready_to_apply": not reasons and bool(result.get("palette")),
            "blocking_reasons": reasons}


def repair_page(page, dest, patch=None, deadline=None, max_iter=5, generic_edges=True, adaptive=True, order=(2, 1, 3),
                policy="F5", role_budget=64, group_roles=False, guard=True):
    state = {"guard": guard, "n2": [], "nodes": {}}
    with hooks(state):
        result = repair6.repair_page(page, dest, patch, deadline, max_iter, generic_edges, adaptive, order, policy,
                                     role_budget, group_roles, guard)
    if result["status"] == "RESOURCE_LIMIT" and "semantic" not in result:
        result["readiness"] = {"solver_status": "RESOURCE_LIMIT", "ready_to_apply": False, "blocking_reasons": [result["abstain_reason"]]}
        return result
    audit = []
    if result.get("palette"):
        for gd in state["n2"]:
            ha = result["palette"].get(gd["roles"][0], {"hex": state["nodes"][gd["roles"][0]]})["hex"]
            hb = result["palette"].get(gd["roles"][1], {"hex": state["nodes"][gd["roles"][1]]})["hex"]
            d = repair6.robust_hex(ha, hb)
            audit.append({**gd, "selected_robust_de00": d, "status": "preserved" if d >= gd["floor"] - 1e-6 else "violated"})
    result["non_collapse_guard"]["n2"] = {"floor": f"min({N2_FLOOR:g}, original)", "candidates": len(state["n2"]), "audit": audit}
    result["non_collapse_guard"]["audit"] = result["non_collapse_guard"]["audit"] + audit
    if any(a["status"] == "violated" for a in audit):
        result["status"] = "REVIEW_REQUIRED"
    result["readiness"] = readiness(result, patch)
    result["schema_stage"] = "phase5a7"
    return result
