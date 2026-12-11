"""Review-queue grouping, bulk decisions and approval binding (release patch).

Groups never hide items: every underlying review_id is listed in exactly one group. Decisions apply only to ids that exist
in the current queue of the same source; anything else is reported as stale and blocks readiness. Nothing is approved,
rejected or discarded implicitly.
"""
import hashlib
import json

CATEGORIES = ("P1_STATE_BELOW_FLOOR", "P2_STATE_VARIANT", "P3_MIXED_PAINT_SELECTION", "P4_UNLABELLED_REPEAT", "P5_UNMEASURABLE")
DECISIONS = ("accept", "reject", "defer")


def sha(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, default=str).encode()).hexdigest()


def category(item):
    r = item["reason"]
    if item["property"] == "mixed":
        return "P3_MIXED_PAINT_SELECTION"
    if "translucent" in r:
        return "P5_UNMEASURABLE"
    if "below the floor" in r:
        return "P1_STATE_BELOW_FLOOR"
    if "no state evidence" in r:
        return "P4_UNLABELLED_REPEAT"
    return "P2_STATE_VARIANT"


def evidence_signature(item):
    toks = set()
    for side in item["evidence"]:
        for e in side:
            toks.add(str(e).split(" (")[0])
    return sorted(toks)


def proposed_constraint(item, policy):
    o = item["original_robust_de00"]
    enforceable = item["property"] != "mixed" and o is not None and bool(item.get("roles"))
    floor = 5.0 if policy == "F5" else (None if o is None else max(5.0, round(o, 1)))
    return {"type": "critical robust CVD floor (all primary scenarios)", "policy": policy, "floor": floor if enforceable else None,
            "enforceable": enforceable}


def group_items(items, policy="F5"):
    """items: review-queue entries with review_id, members, property, states, evidence, family, reason, original_robust_de00, roles."""
    groups = {}
    for it in items:
        roles = tuple(sorted(it["roles"])) if it.get("roles") else None
        cat = category(it)
        prop = proposed_constraint(it, policy)
        key = {"roles": roles, "family": None if roles else it["family"], "states": None if roles else sorted(map(str, it["states"])),
               "category": cat, "property": it["property"], "evidence": evidence_signature(it), "constraint": [prop["floor"], prop["enforceable"]]}
        gid = sha(key)[:12]
        g = groups.setdefault(gid, {"group_id": gid, "category": cat, "priority": CATEGORIES.index(cat) + 1, "roles": list(roles) if roles else None,
                                    "family": it["family"], "property": it["property"], "evidence": key["evidence"], "proposed_constraint": prop,
                                    "member_ids": [], "states_seen": set(), "reasons": set(), "original_robust_de00": []})
        g["member_ids"].append(it["review_id"])
        g["states_seen"].add(tuple(map(str, it["states"])))
        g["reasons"].add(it["reason"])
        if it["original_robust_de00"] is not None:
            g["original_robust_de00"].append(it["original_robust_de00"])
    out = []
    for g in groups.values():
        o = g.pop("original_robust_de00")
        out.append({**g, "member_ids": sorted(set(g["member_ids"])), "size": len(set(g["member_ids"])),
                    "states_seen": sorted(g["states_seen"]), "reasons": sorted(g["reasons"]),
                    "original_robust_de00": {"min": min(o), "max": max(o)} if o else None})
    out.sort(key=lambda g: (g["priority"], -g["size"], g["group_id"]))
    ids = [i for g in out for i in g["member_ids"]]
    assert len(ids) == len(set(ids)) == len({it["review_id"] for it in items}), "every review id must be in exactly one group"
    return out


def expand(approvals, groups):
    """Resolve per-id > group > category decisions for the current groups. Returns (per-id decisions, log)."""
    current = {i: g for g in groups for i in g["member_ids"]}
    by_gid = {g["group_id"]: g for g in groups}
    log = {"stale": [], "conflicts": [], "invalid": []}
    ids = approvals.get("review_decisions", {})
    gdec = approvals.get("review_group_decisions", {})
    cdec = approvals.get("review_category_decisions", {})
    snap = approvals.get("groups", {})
    for src, table in (("review_decisions", ids), ("review_group_decisions", gdec), ("review_category_decisions", cdec)):
        for k, v in table.items():
            if v not in DECISIONS:
                log["invalid"].append({"source": src, "key": k, "value": v})
    for rid in ids:
        if rid not in current:
            log["stale"].append({"kind": "review_id", "key": rid, "reason": "not in the current queue"})
    for gid in gdec:
        g = by_gid.get(gid)
        if g is None:
            log["stale"].append({"kind": "group", "key": gid, "reason": "group no longer exists"})
        elif gid in snap and sorted(snap[gid].get("member_ids", [])) != g["member_ids"]:
            log["stale"].append({"kind": "group", "key": gid, "reason": "group membership changed since approval"})
    for c in cdec:
        if c not in CATEGORIES:
            log["stale"].append({"kind": "category", "key": c, "reason": "unknown category"})
    stale_groups = {s["key"] for s in log["stale"] if s["kind"] == "group"}
    out = {}
    for rid, g in current.items():
        d_id, d_g, d_c = ids.get(rid), (None if g["group_id"] in stale_groups else gdec.get(g["group_id"])), cdec.get(g["category"])
        chosen = d_id or d_g or d_c
        for a, b, la, lb in ((d_id, d_g, "review_decisions", "review_group_decisions"), (d_g, d_c, "review_group_decisions", "review_category_decisions"),
                             (d_id, d_c, "review_decisions", "review_category_decisions")):
            if a and b and a != b:
                log["conflicts"].append({"review_id": rid, "group_id": g["group_id"], "winner": la, "values": {la: a, lb: b}})
        if chosen in DECISIONS:
            out[rid] = chosen
    return out, log


def design_change_fingerprints(result):
    nodes = (result.get("final_graph") or {}).get("nodes", {})
    out = {}
    for c in result.get("design_property_changes") or []:
        n = nodes.get(c["role"], {})
        out[c["role"]] = sha({"role": c["role"], "property": n.get("property"), "original_alpha": c["original_alpha"],
                              "selected_alpha": c["selected_alpha"], "hex": (result.get("palette") or {}).get(c["role"], {}).get("hex"),
                              "targets": sorted(o["path"] for o in n.get("occurrences", []))})[:16]
    return out


def unsupported_fingerprint(result):
    return sha(sorted((u["reason"], u.get("count", 1), tuple(u.get("example_paths", []))) for u in result.get("unsupported_contexts", [])))[:16]


def result_fingerprint(result):
    return sha({"palette": result.get("palette"), "status": result["status"], "design": design_change_fingerprints(result),
                "unsupported": unsupported_fingerprint(result)})[:16]
