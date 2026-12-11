"""Release-patch detector: Phase 5A6/5A7 rules plus V1 (positive/negative), U1 (spacing-utility normalisation) and M1
(mixed-paint selection review items). Phase 5A4-5A7 modules are reused unchanged and patched only inside scoped hooks.

V1  `positive` and `negative` join the state vocabulary.
U1  Margin/padding spacing utilities (`mr-1`, `mb-2`, `px-3`, `ms-auto`, `-mt-2`, ...) are dropped from the family key only.
    They carry no semantics; no other class is normalised.
M1  In a family with selected and unselected members whose own paints use different properties (for example a filled active
    page vs text-only pages), the pair cannot be represented as one candidate-pair floor. It becomes a review item
    (category P3) that is never compiled or audited as a constraint. Accepting it records an acknowledgement only.
"""
from experiments.phase5a4_semantic_preservation import semantics as s4
from experiments.phase5a5_final_validation import semantics5 as s5
from experiments.phase5a6_release_gate import semantics6

WORDS8 = sorted(set(semantics6.WORDS6) | {"positive", "negative"})
UTIL = r"/^-?[mp][trblsexy]?-(auto|\d+(\.\d+)?)$/"
_MAP = "const stems = classes.map(c => {"
assert _MAP in semantics6.SCAN6_JS
SCAN8_JS = semantics6.SCAN6_JS.replace(_MAP, "const UTIL = " + UTIL + "; const stems = classes.filter(c => !UTIL.test(c)).map(c => {")


def mixed_selection_reviews(items, existing):
    seen = {tuple(sorted((r["a"], r["b"]))) for r in existing}
    fam = {}
    for it in items:
        fam.setdefault(it["key"], []).append(it)
    out = []
    for members in fam.values():
        sel = [m for m in members if m.get("selection") and m["selection"]["state"] == "selected"]
        other = [m for m in members if m not in sel]
        if not sel or not other:
            continue
        reps = {}
        for m in other:
            p = s4.paint_of(m)
            if p:
                reps.setdefault((p[0], p[1]), (m, p))
        for a in sel[:4]:
            pa = s4.paint_of(a)
            if not pa:
                continue
            for b, pb in list(reps.values())[:4]:
                if pa[0] == pb[0] or tuple(sorted((a["path"], b["path"]))) in seen:
                    continue                               # same property: handled by the hard-relation rules
                out.append({"a": a["path"], "b": b["path"], "property": "mixed", "states": ["selected", "default"],
                            "evidence": [a["evidence"] + [a["selection"]["evidence"]], b["evidence"]], "family": a["key"],
                            "original_robust_de00": None, "paints": {"a": [pa[0], pa[1]], "b": [pb[0], pb[1]]},
                            "reason": "mixed-paint selection (" + pa[0] + " vs " + pb[0] + "); not representable as one floor"})
    return out


def make_relations(decisions):
    """Same contract as semantics6.make_relations. Mixed items are kept out of the compiled/audited lists and returned
    through applied["mixed_items"]; decisions on them are recorded as acknowledgement or rejection."""
    applied = {"accepted": [], "rejected": [], "accepted_unenforced": [], "deferred": [], "unknown_ids": sorted(decisions),
               "mixed_items": None}

    def relations(items):
        high, unc, summary = s5.relations(items)
        unc = unc + semantics6.base_family_reviews(items, high + unc)
        mixed = mixed_selection_reviews(items, high + unc)
        keep, mixed_pending = [], []
        for r in unc + mixed:
            rid = semantics6.review_id(r["a"], r["b"], r["property"])
            d = decisions.get(rid)
            if rid in applied["unknown_ids"]:
                applied["unknown_ids"].remove(rid)
            is_mixed = r["property"] == "mixed"
            if d == "accept" and is_mixed:
                applied["accepted_unenforced"].append(rid)
            elif d == "accept" and r["original_robust_de00"] is not None:
                high.append({**r, "reason": "human-accepted review item " + rid, "review_id": rid})
                applied["accepted"].append(rid)
            elif d == "accept":
                applied["accepted_unenforced"].append(rid)   # e.g. translucent paint: acknowledged, not representable
            elif d == "reject":
                applied["rejected"].append(rid)
            else:
                if d == "defer":
                    applied["deferred"].append(rid)
                (mixed_pending if is_mixed else keep).append(r)
        if applied["mixed_items"] is None:
            applied["mixed_items"] = mixed_pending
        return high, keep, summary

    return relations, applied
