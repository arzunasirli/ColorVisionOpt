"""Phase 5A4: Phase 5A3 repair plus semantic sibling relations with hard CVD floors and a non-regression audit.

    repair_page(page, dest, patch=None, deadline=None, max_iter=5, generic_edges=True, adaptive=True,
                order=(2, 1, 3), policy="F5") -> dict   (Phase 5A3 result keys plus result["semantic"])

The Phase 5A3 loop is reused unchanged. Two scoped hooks (restored in `finally`) add (a) the sibling relations to the
proposed edges and (b) the per-scenario floor conflicts to the compiled model. No reference annotation is read here.
"""
from contextlib import contextmanager

import numpy as np

from colorvisionopt.color_metrics import delta_e_2000, hex_to_srgb
from experiments.phase5a3_adaptive_repair import edges as e53, model3, repair as r53
from math9b.core import scenario_labs
from . import semantics

ORIGINAL_GENERIC = e53.generic_edges
ORIGINAL_BUILD = model3.build
POLICIES = ("F5", "P")


@contextmanager
def hooks(state):
    def generic(graph, records, rows, outline):
        found, skipped = ORIGINAL_GENERIC(graph, records, rows, outline)
        nodes = graph["nodes"]
        index = {(o["path"], n["property"]): k for k, n in nodes.items() for o in n["occurrences"]}
        state["nodes"] = {k: (n["hex"], n["opacity"]) for k, n in nodes.items()}
        extra = []
        for rel, floor in zip(state["high"], semantics.floors(state["high"], state["policy"])):
            pair, why = semantics.original_hex_check(rel, nodes, index)
            if pair is None:
                state["not_compiled"].append({**rel, "reason_not_compiled": why})
                continue
            a, b = pair
            if not (nodes[a]["editable"] or nodes[b]["editable"]):
                state["not_compiled"].append({**rel, "reason_not_compiled": "both paints fixed; audited only"})
                continue
            state["compiled"].append({**rel, "roles": [a, b], "floor": floor})
            if nodes[a]["editable"] and nodes[b]["editable"]:
                extra.append({"left": min(a, b), "right": max(a, b), "kind": "S2_sibling_state", "critical": True,
                              "confidence": "supported", "evidence": [rel["a"], rel["b"], rel["states"], rel["reason"]], "origin": "phase5a4"})
        for rel in state["uncertain"]:
            pair, why = semantics.original_hex_check(rel, nodes, index)
            usable = pair is not None and rel["original_robust_de00"] is not None and rel["original_robust_de00"] >= 5 \
                and nodes[pair[0]]["editable"] and nodes[pair[1]]["editable"]
            state["suggested"].append({**rel, "roles": list(pair) if pair else None, "added_as_noncritical_edge": usable,
                                       "requires_human_review": True})
            if usable:
                extra.append({"left": min(pair), "right": max(pair), "kind": "S3_S4_sibling_suggestion", "critical": False,
                              "confidence": "supported", "evidence": [rel["a"], rel["b"], rel["reason"]], "origin": "phase5a4"})
        return found + extra, skipped

    def build(config, original, areas, full_power, domains, backing, rgba_roles):
        raw, info, shown, labs = ORIGINAL_BUILD(config, original, areas, full_power, domains, backing, rgba_roles)
        names, added, infeasible = raw["roles"], set(), []
        roles = list(names)
        for rel in state["compiled"]:
            a, b = rel["roles"]
            if a not in names and b not in names:
                continue                                   # neither paint moves: nothing to enforce, audited later

            def lab(r):
                if r in names:
                    return labs[r]
                hexcolor, alpha = state["nodes"][r]
                return scenario_labs(hex_to_srgb(hexcolor)[None, :])
            la, lb = lab(a), lab(b)
            table = np.min([delta_e_2000(la[s][:, None], lb[s][None, :]) for s in semantics.PRIMARY], axis=0)
            bad = np.argwhere(table < rel["floor"] - 1e-9)
            if len(bad) == table.size:
                infeasible.append({"relation": [rel["a"], rel["b"]], "floor": rel["floor"], "best": float(table.max())})
            for i, j in bad:
                if a in names and b in names:
                    added.add(tuple(sorted([(a, names[a][i]), (b, names[b][j])])))
                else:
                    r, k = (a, i) if a in names else (b, j)
                    other = next(x for x in roles if x != r)   # unary restriction in the accepted pairwise encoding
                    added.update(tuple(sorted([(r, names[r][k]), (other, c)])) for c in names[other])
        raw["conflicts"] = sorted(set(map(tuple, (tuple(map(tuple, c)) for c in raw["conflicts"]))) | added)
        info["semantic_floor_conflicts"] = len(added)
        state["individually_infeasible_relations"] = infeasible
        return raw, info, shown, labs

    e53.generic_edges, model3.build = generic, build
    try:
        yield
    finally:
        e53.generic_edges, model3.build = ORIGINAL_GENERIC, ORIGINAL_BUILD


def repair_page(page, dest, patch=None, deadline=None, max_iter=5, generic_edges=True, adaptive=True, order=(2, 1, 3), policy="F5"):
    if policy not in POLICIES:
        raise ValueError(f"policy must be one of {POLICIES}")
    before = semantics.scan(page)
    high, uncertain, families = semantics.relations(before)
    state = {"policy": policy, "high": high, "uncertain": uncertain, "compiled": [], "not_compiled": [], "suggested": [],
             "individually_infeasible_relations": []}
    with hooks(state):
        result = r53.repair_page(page, dest, patch, deadline, max_iter, generic_edges, adaptive, order)
    after = semantics.scan(page) if result.get("palette") else before    # repair leaves the chosen palette painted
    audit_high = semantics.audit(high, after, policy)
    audit_unc = semantics.audit(uncertain, after, "F5")
    reg_high = [r for r in audit_high if r["status"] == "regressed"]
    reg_unc = [r for r in audit_unc if r["status"] == "regressed"]
    result["semantic"] = {"policy": policy, "high_confidence": len(high), "uncertain": len(uncertain),
                          "compiled_critical": state["compiled"], "not_compiled_critical": state["not_compiled"],
                          "suggestions_for_review": state["suggested"], "families": families,
                          "individually_infeasible_relations": state["individually_infeasible_relations"],
                          "audit_high": audit_high, "audit_uncertain": audit_unc,
                          "critical_regressions": len(reg_high), "uncertain_regressions": len(reg_unc),
                          "audit_unsupported": sum(r["status"] == "unsupported" for r in audit_high + audit_unc)}
    if result.get("palette") and (reg_high or reg_unc):
        result["status"] = "REVIEW_REQUIRED"           # never an unqualified convergence with a detected regression
        result.setdefault("review", [])
        result["review"] = (result["review"] or []) + [
            {"relation": [r["a"], r["b"]], "states": r["states"], "rendered_robust_de00": r["rendered_robust_de00"],
             "required": r["required"], "reason": ("critical" if r in reg_high else "uncertain") + " semantic regression"}
            for r in reg_high + reg_unc]
    result["schema_stage"] = "phase5a4"
    return result
