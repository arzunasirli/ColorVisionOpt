"""Release patch: Phase 5A7 repair + grouped review queue, bound approvals and an independent fresh-page verification gate.

    repair_page(page, dest, patch=None, deadline=None, ..., verify_page=None) -> dict   (Phase 5A7 keys kept; `review`,
    `approval_binding` and a stricter `readiness` added)

Bound approvals live in patch["approvals"] = {"source_sha256", "result_fingerprint"?, "groups"?, "review_decisions"?,
"review_group_decisions"?, "review_category_decisions"?, "approved_design_changes": [fingerprints], "acknowledge_unsupported": fingerprint}.
Phase 5A7 top-level keys (review_decisions, approved_design_changes, acknowledge_unsupported) are still accepted but are
*unbound*: they are applied for compatibility and readiness stays false.
"""
import json
from contextlib import contextmanager
from hashlib import sha256

from experiments.phase4d_real_interfaces import render
from experiments.phase5a_graph_extraction import extract
from experiments.phase5a3_adaptive_repair import capture, model3, run as run53
from experiments.phase5a4_semantic_preservation import semantics as s4
from experiments.phase5a5_final_validation import repair5
from experiments.phase5a6_release_gate import semantics6
from experiments.phase5a7_final_release import repair7
from . import review8, semantics8

LEGACY_KEYS = ("review_decisions", "approved_design_changes", "acknowledge_unsupported")


@contextmanager
def hooks8():
    saved = (semantics6.SCAN6_JS, semantics6.WORDS6, semantics6.make_relations, semantics6.BASE_JS)
    semantics6.SCAN6_JS, semantics6.WORDS6 = semantics8.SCAN8_JS, semantics8.WORDS8
    semantics6.make_relations, semantics6.BASE_JS = semantics8.make_relations, repair7.BASE7_JS
    try:
        yield
    finally:
        semantics6.SCAN6_JS, semantics6.WORDS6, semantics6.make_relations, semantics6.BASE_JS = saved


@contextmanager
def detector8():
    """Patch the Phase 5A4 entry points as the repair does, for audits outside a repair."""
    with hooks8():
        saved = s4.scan, s4.relations
        s4.scan, s4.relations = semantics6.scan, semantics8.make_relations({})[0]
        try:
            yield
        finally:
            s4.scan, s4.relations = saved


def source_hash(page):
    return sha256(json.dumps(render.signature(page), sort_keys=True).encode()).hexdigest()


def queue_items(unc, mixed, index):
    items = []
    for r in unc + mixed:
        roles = None
        if r["property"] != "mixed":
            a, b = index.get((r["a"], r["property"])), index.get((r["b"], r["property"]))
            roles = [a, b] if a and b and a != b else None
        items.append({"review_id": semantics6.review_id(r["a"], r["b"], r["property"]), "members": [r["a"], r["b"]], "property": r["property"],
                      "states": r["states"], "evidence": r["evidence"], "family": r["family"], "reason": r["reason"],
                      "original_robust_de00": r["original_robust_de00"], "roles": roles})
    return items


def prepass(page, policy="F5"):
    """Detection on the unpainted page (no solve): raw items, groups, high relations; roles from the Phase 5A extraction."""
    with hooks8():
        items = semantics6.scan(page)
        rel, applied = semantics8.make_relations({})
        high, unc, _ = rel(items)
        mixed = applied["mixed_items"] or []
    dom, _, _, _ = capture.capture(page)
    graph = extract.graph(dom)
    index = {(o["path"], n["property"]): k for k, n in graph["nodes"].items() for o in n["occurrences"]}
    q = queue_items(unc, mixed, index)
    return {"items": q, "groups": review8.group_items(q, policy), "high": high}


def verify_fresh(page, css_text, policy="F5"):
    """Independent check on a freshly loaded page: computed paints only, no solver tables."""
    empty = {"nodes": {}, "edges": [], "contexts": []}
    page.screenshot(**render.SCREENSHOT)
    sig = render.signature(page)
    with detector8():
        before = run53.measure_state(page, empty)
        high, unc, _ = s4.relations(s4.scan(page))
        model3.apply_css(page, css_text)
        after = run53.measure_state(page, empty)
        scan_after = s4.scan(page)
    a_high = s4.audit(high, scan_after, policy)
    a_unc = s4.audit(unc, scan_after, "F5")
    model3.reset(page)
    out = {"run": True, "detected_after": len(after["detected"]), "new_violations": len(set(after["detected"]) - set(before["detected"])),
           "critical_regressions": sum(r["status"] == "regressed" for r in a_high), "uncertain_regressions": sum(r["status"] == "regressed" for r in a_unc),
           "structure_preserved": render.signature(page) == sig, "supported_contexts": after["supported"], "scroll_positions": len(after["positions"])}
    out["passed"] = out["detected_after"] == 0 and out["new_violations"] == 0 and not out["critical_regressions"] \
        and not out["uncertain_regressions"] and out["structure_preserved"]
    return out


def repair_page(page, dest, patch=None, deadline=None, max_iter=5, generic_edges=True, adaptive=True, order=(2, 1, 3),
                policy="F5", role_budget=64, group_roles=False, guard=True, verify_page=None):
    patch = dict(patch or {})
    if repair5.preflight(page)["exceeded"]:
        return repair7.repair_page(page, dest, None, deadline, max_iter, generic_edges, adaptive, order, policy, role_budget, group_roles, guard)
    src = source_hash(page)
    pre = prepass(page, policy)
    approvals = patch.pop("approvals", None)
    legacy = {k: patch.pop(k) for k in LEGACY_KEYS if k in patch}
    binding = {"source_sha256": src, "bound": False, "unbound_legacy_keys": sorted(legacy), "stale": [], "conflicts": [], "invalid": []}
    decisions = {}
    if approvals is not None:
        if approvals.get("source_sha256") != src:
            binding["stale"].append({"kind": "source", "reason": "approvals were made for a different source state; none applied"})
        else:
            binding["bound"] = True
            decisions, log = review8.expand(approvals, pre["groups"])
            binding.update(log)
    if legacy.get("review_decisions"):
        decisions = {**legacy["review_decisions"], **decisions}       # 5A7 compatibility; readiness stays false (unbound)
    run_patch = {**patch, **({"review_decisions": {k: v for k, v in decisions.items() if v != "defer"}} if decisions else {})}
    with hooks8():
        result = repair7.repair_page(page, dest, run_patch or None, deadline, max_iter, generic_edges, adaptive, order, policy,
                                     role_budget, group_roles, guard)
    if "semantic" not in result:
        return result
    applied = result["semantic"].get("review_decisions", {})
    applied.pop("mixed_items", None)
    decided = {k for k, v in decisions.items() if v in ("accept", "reject")}
    pending = [i for g in pre["groups"] for i in g["member_ids"] if i not in decided]
    pending_groups = [g["group_id"] for g in pre["groups"] if any(i in pending for i in g["member_ids"])]
    fps = review8.design_change_fingerprints(result)
    ufp = review8.unsupported_fingerprint(result)
    rfp = review8.result_fingerprint(result)
    approved = set((approvals or {}).get("approved_design_changes", [])) if binding["bound"] else set()
    pending_design = [r for r, fp in fps.items() if fp not in approved]
    for fp in sorted(approved - set(fps.values())):
        binding["stale"].append({"kind": "design_change", "key": fp, "reason": "approved change is not in this result"})
    ack = binding["bound"] and (approvals or {}).get("acknowledge_unsupported") == ufp
    if binding["bound"] and (approvals or {}).get("acknowledge_unsupported") not in (None, ufp):
        binding["stale"].append({"kind": "unsupported_ack", "reason": "unsupported contexts changed since acknowledgement"})
    if binding["bound"] and (approvals or {}).get("result_fingerprint") not in (None, rfp):
        binding["stale"].append({"kind": "result", "reason": "approvals reviewed a different optimised result"})
    old = result["readiness"]
    reasons = [r for r in old["blocking_reasons"] if "review items pending" not in r and "opacity changes" not in r and "unsupported contexts" not in r]
    unsupported = old["unsupported_contexts"]
    if pending:
        reasons.append(f"{len(pending)} review items pending in {len(pending_groups)} groups")
    if pending_design:
        reasons.append(f"{len(pending_design)} opacity changes need a bound approval")
    if unsupported and not ack:
        reasons.append(f"{unsupported} unsupported contexts not acknowledged for this result")
    if binding["stale"] or binding["invalid"]:
        reasons.append(f"{len(binding['stale'])} stale and {len(binding['invalid'])} invalid approvals")
    if legacy:
        reasons.append("unbound Phase 5A7 approval keys used: " + ", ".join(sorted(legacy)))
    verification = {"run": False}
    if not reasons and result.get("palette") and verify_page is not None:
        ctx, fresh = verify_page()
        try:
            verification = verify_fresh(fresh, (dest / "override.css").read_text(), policy)
        finally:
            ctx.close()
        if not verification["passed"]:
            reasons.append("independent fresh-page verification failed")
    elif not reasons:
        reasons.append("independent fresh-page verification not run")
    result["review"] = {"raw_items": len(pre["items"]), "groups": pre["groups"], "group_count": len(pre["groups"]),
                        "by_category": {c: sum(g["size"] for g in pre["groups"] if g["category"] == c) for c in review8.CATEGORIES},
                        "groups_by_category": {c: sum(g["category"] == c for g in pre["groups"]) for c in review8.CATEGORIES},
                        "pending_ids": pending, "pending_group_ids": pending_groups, "decisions_applied": applied,
                        "high_confidence_prepass": len(pre["high"])}
    result["approval_binding"] = binding
    result["fingerprints"] = {"source_sha256": src, "result": rfp, "design_changes": fps, "unsupported": ufp}
    result["readiness"] = {**old, "pending_review_items": pending, "pending_review_groups": pending_groups,
                           "pending_design_approvals": pending_design, "unsupported_acknowledged": ack, "approval_binding": "bound" if binding["bound"] else "unbound",
                           "stale_approvals": binding["stale"], "independent_verification": verification,
                           "blocking_reasons": reasons, "ready_to_apply": not reasons and bool(result.get("palette"))}
    result["schema_stage"] = "phase5a7-release-patch"
    return result


def approvals_from(result, review_decisions=None, group_decisions=None, category_decisions=None, approve_design=False, acknowledge=False):
    """What the Studio would submit after a human reviewed `result`: bound to its source and fingerprints."""
    f = result["fingerprints"]
    return {"source_sha256": f["source_sha256"], "result_fingerprint": f["result"],
            "groups": {g["group_id"]: {"member_ids": g["member_ids"]} for g in result["review"]["groups"]},
            "review_decisions": review_decisions or {}, "review_group_decisions": group_decisions or {},
            "review_category_decisions": category_decisions or {},
            "approved_design_changes": sorted(f["design_changes"].values()) if approve_design else [],
            "acknowledge_unsupported": f["unsupported"] if acknowledge else None}
