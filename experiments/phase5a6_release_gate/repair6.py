"""Phase 5A6 repair: Phase 5A5 (resource preflight, selection semantics, strict policies) plus B1-B3 detection, an explicit
role budget with optional safe role grouping (G1), and an optional non-collapse guard (N1). Earlier code is reused unchanged.

    repair_page(page, dest, patch=None, deadline=None, max_iter=5, generic_edges=True, adaptive=True, order=(2, 1, 3),
                policy="F5", role_budget=48, group_roles=False, guard=False) -> dict
"""
from contextlib import contextmanager
from copy import deepcopy
from time import perf_counter

import numpy as np

from colorvisionopt.color_metrics import delta_e_2000, hex_to_srgb
from experiments.phase5a3_adaptive_repair import repair as r53
from experiments.phase5a4_semantic_preservation import repair4, semantics as s4
from experiments.phase5a5_final_validation import repair5
from math9b.core import scenario_labs
from . import semantics6

GUARD_FLOOR = 3.0              # N1: robust dE00 floor min(3, original) on reliable structural edges (R3, R4)
GUARD_RULES = ("R3_graphic_boundary", "R3_outline_control_boundary", "R4_component_surface")


def safe_groups(graph, protected):
    """G1: merge role nodes that are identical in paint, property, opacity, kind, subtype and class family and differ only in
    parent context. Nodes that are protected (in a semantic relation, a status node or on a critical edge) are never merged."""
    groups = {}
    for k, n in graph["nodes"].items():
        if k in protected or n["kind"] == "status" or not n["editable"]:
            continue
        key = (n["property"], n["hex"], n["opacity"], n["kind"], n.get("subtype"), tuple(n.get("family") or ()))
        groups.setdefault(key, []).append(k)
    return [sorted(v) for v in groups.values() if len(v) > 1]


def apply_groups(graph, groups):
    g = deepcopy(graph)
    rename = {}
    for members in groups:
        head = members[0]
        for m in members[1:]:
            g["nodes"][head]["occurrences"] += g["nodes"][m]["occurrences"]
            del g["nodes"][m]
            rename[m] = head
        g["nodes"][head]["selector"] = ", ".join(o["path"] for o in g["nodes"][head]["occurrences"])
    for row in g["edges"]:
        row["left"], row["right"] = rename.get(row["left"], row["left"]), rename.get(row["right"], row["right"])
    g["edges"] = [e for e in g["edges"] if e["left"] != e["right"]]
    for c in g["contexts"]:
        c["foreground"], c["background"] = rename.get(c["foreground"], c["foreground"]), rename.get(c["background"], c["background"])
    return g


def robust_hex(a, b):
    la, lb = scenario_labs(hex_to_srgb(a)[None, :]), scenario_labs(hex_to_srgb(b)[None, :])
    return min(float(delta_e_2000(la[s][0], lb[s][0])) for s in s4.PRIMARY)


@contextmanager
def hooks(cfg):
    """Scoped replacements, all restored in `finally`."""
    saved = (s4.scan, s4.relations, r53.ROLE_CAP, r53.compile_graph, repair4.ORIGINAL_GENERIC, repair4.ORIGINAL_BUILD)
    base_compile, base_generic, base_build = r53.compile_graph, repair4.ORIGINAL_GENERIC, repair4.ORIGINAL_BUILD
    relations, applied = semantics6.make_relations(cfg["decisions"])
    cfg["applied"], cfg["groups"], cfg["guards"] = applied, [], []

    def compile_graph(g):
        if cfg["group_roles"]:
            protected = {k for e in g["edges"] if e.get("critical") for k in (e["left"], e["right"])} | cfg.get("protected", set())
            groups = safe_groups(g, protected)
            cfg["groups"] = groups
            g = apply_groups(g, groups)
        return base_compile(g)

    def generic(graph, records, rows, outline):
        found, skipped = base_generic(graph, records, rows, outline)
        nodes = graph["nodes"]
        index = {(o["path"], n["property"]): k for k, n in nodes.items() for o in n["occurrences"]}
        cfg["protected"] = {index.get((p, prop)) for r in cfg.get("relations_seen", []) for p, prop in ((r["a"], r["property"]), (r["b"], r["property"]))} - {None}
        if cfg["guard"]:
            for e in found:
                if e["kind"] in GUARD_RULES:
                    d = robust_hex(nodes[e["left"]]["hex"], nodes[e["right"]]["hex"])
                    cfg["guards"].append({"roles": [e["left"], e["right"]], "floor": min(GUARD_FLOOR, d), "original_robust_de00": d, "rule": e["kind"]})
                    cfg["protected"] |= {e["left"], e["right"]}         # guarded roles are never grouped
        return found, skipped

    def build(config, original, areas, full_power, domains, backing, rgba_roles):
        raw, info, shown, labs = base_build(config, original, areas, full_power, domains, backing, rgba_roles)
        names, roles, added = raw["roles"], list(raw["roles"]), set()
        for gd in cfg["guards"]:
            a, b = gd["roles"]
            if a not in names or b not in names:
                continue                               # a fixed or grouped-away end: the guard is audited, not encoded
            table = np.min([delta_e_2000(labs[a][s][:, None], labs[b][s][None, :]) for s in s4.PRIMARY], axis=0)
            for i, j in np.argwhere(table < gd["floor"] - 1e-9):
                added.add(tuple(sorted([(a, names[a][i]), (b, names[b][j])])))
        raw["conflicts"] = sorted(set(tuple(map(tuple, c)) for c in raw["conflicts"]) | added)
        info["guard_conflicts"] = len(added)
        return raw, info, shown, labs

    def tracked_relations(items):
        high, unc, summary = relations(items)
        cfg["relations_seen"] = high + unc
        return high, unc, summary

    s4.scan, s4.relations, r53.ROLE_CAP = semantics6.scan, tracked_relations, cfg["role_budget"]
    r53.compile_graph, repair4.ORIGINAL_GENERIC, repair4.ORIGINAL_BUILD = compile_graph, generic, build
    try:
        yield
    finally:
        s4.scan, s4.relations, r53.ROLE_CAP, r53.compile_graph, repair4.ORIGINAL_GENERIC, repair4.ORIGINAL_BUILD = saved


def repair_page(page, dest, patch=None, deadline=None, max_iter=5, generic_edges=True, adaptive=True, order=(2, 1, 3),
                policy="F5", role_budget=48, group_roles=False, guard=False):
    decisions = dict((patch or {}).get("review_decisions", {}))
    for rid, v in decisions.items():
        if v not in ("accept", "reject"):
            raise ValueError(f"review decision for {rid} must be 'accept' or 'reject'")
    cfg = {"decisions": decisions, "role_budget": role_budget, "group_roles": group_roles, "guard": guard}
    pre = repair5.preflight(page)
    if pre["exceeded"]:
        return {"status": "RESOURCE_LIMIT", "preflight": pre, "palette": None, "schema_stage": "phase5a6",
                "abstain_reason": "declared resource limit exceeded: " + "; ".join(pre["exceeded"])}
    limit = perf_counter() + repair5.MAX_PAGE_SECONDS
    deadline = min(deadline, limit) if deadline else limit
    with hooks(cfg):
        result = repair4.repair_page(page, dest, patch, deadline, max_iter, generic_edges, adaptive, order, policy)
    guard_audit = []
    if result.get("palette") and cfg["guards"]:              # recomputed from the read-back-verified palette
        nodes = result["final_graph"]["nodes"]
        for gd in cfg["guards"]:
            a, b = (nodes.get(r) for r in gd["roles"])
            if a is None or b is None or result["palette"] is None:
                continue
            ha = result["palette"].get(gd["roles"][0], {"hex": a["hex"]})["hex"]
            hb = result["palette"].get(gd["roles"][1], {"hex": b["hex"]})["hex"]
            d = robust_hex(ha, hb)
            guard_audit.append({**gd, "selected_robust_de00": d, "status": "preserved" if d >= gd["floor"] - 1e-6 else "violated"})
    if any(g["status"] == "violated" for g in guard_audit):
        result["status"] = "REVIEW_REQUIRED"
    if result["status"] == "LIMIT" and perf_counter() >= deadline:
        result["status"] = "RESOURCE_LIMIT"
    result["preflight"] = pre
    result["semantic"]["review_queue"] = repair5.semantics5.review_queue(result["semantic"]["suggestions_for_review"])
    result["semantic"]["review_decisions"] = cfg["applied"]
    result["role_budget"], result["role_groups"] = {"budget": role_budget, "grouping": group_roles, "groups": cfg["groups"]}, cfg["groups"]
    result["non_collapse_guard"] = {"enabled": guard, "floor": GUARD_FLOOR, "rules": GUARD_RULES, "guards": len(cfg["guards"]), "audit": guard_audit}
    result["schema_stage"] = "phase5a6"
    return result
