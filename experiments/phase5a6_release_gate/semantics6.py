"""Phase 5A6 detector: Phase 5A4/5A5 rules plus B1-B3 (RULES.md). Earlier rules are unchanged except B1.

B1 own-class selection markers. Selection words (active, current, selected, pressed, checked) are stemmed in the family key like
   state words, so `a.button.current` and its sibling `a.button` share one family. The selected member keeps its structured
   state ("current"); its unmarked siblings become "default" (Phase 5A5 A2).
B2 base-component review rule. Elements with the same tag, the same first class token and the same parent tag form a *base
   family*. Two members from different Phase 5A4 families whose own paints differ, where at least one carries a state or
   selection word, become an **uncertain** review item (never a hard constraint). Originals below the floor are included.
   This surfaces variants whose words are outside the vocabulary (for example `admonition warning` vs `admonition note`).
B3 review decisions. `{"review_decisions": {review_id: "accept" | "reject"}}` in the corrections input. An accepted item becomes a
   high-confidence relation (human-accepted, floor by policy). A rejected item is removed from the suggestions and audit.
"""
from experiments.phase5a4_semantic_preservation import semantics as s4
from experiments.phase5a5_final_validation import semantics5 as s5

WORDS6 = sorted(set(s4.STATE_WORDS) | set(s5.SELECT_WORDS))
SCAN4, RELATIONS4 = s5.SCAN4, s5.RELATIONS4

BASE_JS = """() => { const P = e => e === document.body ? 'body' : P(e.parentElement) + ' > :nth-child(' + ([...e.parentElement.children].indexOf(e) + 1) + ')';
  const out = {}; for (const el of document.body.querySelectorAll('[class]')) { if (el.namespaceURI !== 'http://www.w3.org/1999/xhtml' || !el.classList.length) continue;
    out[P(el)] = el.localName + '|' + el.classList[0] + '|' + el.parentElement.localName; } return out; }"""


_STEM = "return parts.slice(0, i).join('-') + '-*'; });"
assert _STEM in s4.SCAN_JS
# B1: a class token whose state component is a selection word is dropped from the family key (not replaced by a stem),
# so a marked member and its unmarked siblings share one key. Its state is still recorded.
SCAN6_JS = s4.SCAN_JS.replace("const W = new Set(words);", "const W = new Set(words), SEL = new Set(" + str(list(s5.SELECT_WORDS)).replace("'", '"') + ");") \
    .replace(_STEM, "return SEL.has(parts[i]) ? null : parts.slice(0, i).join('-') + '-*'; }).filter(x => x !== null);")


def scan(page):
    items = page.evaluate(SCAN6_JS, WORDS6)                            # B1
    extra = page.evaluate(s5.SELECT_JS, [list(s5.SELECT_WORDS), list(s5.RATING_WORDS)])
    base = page.evaluate(BASE_JS)
    for it in items:
        e = extra.get(it["path"])
        it["selection"] = e and e["selection"] and {"state": e["selection"][0], "evidence": e["selection"][1], "via": e["via"]}
        it["rating"] = e and e["rating"] and {"word": e["rating"][0], "evidence": e["rating"][1]}
        it["base"] = base.get(it["path"])
    return items


def review_id(a, b, prop):
    return s5.review_queue([{"a": a, "b": b, "property": prop, "states": [], "evidence": [], "family": "", "reason": "",
                             "original_robust_de00": None}])[0]["review_id"]


def base_family_reviews(items, existing):
    """B2: review-only relations within a base component across different Phase 5A4 families."""
    seen = {tuple(sorted((r["a"], r["b"]))) for r in existing}
    groups = {}
    for it in items:
        if it.get("base"):
            groups.setdefault(it["base"], []).append(it)
    out = []
    for key, members in groups.items():
        reps = {}
        for m in members:
            p = s4.paint_of(m)
            if p:
                reps.setdefault((m["key"], p[0], p[1]), (m, p))
        reps = list(reps.values())[:s4.MAX_FAMILY]
        for i, (a, pa) in enumerate(reps):
            for b, pb in reps[i + 1:]:
                if a["key"] == b["key"] or pa[0] != pb[0] or pa[1] == pb[1] or tuple(sorted((a["path"], b["path"]))) in seen:
                    continue
                if not (a["state"] or b["state"] or a.get("selection") or b.get("selection")):
                    continue
                (ca, aa), (cb, ab) = s4.srgb(pa[1]), s4.srgb(pb[1])
                d = s4.robust(ca, cb) if aa == 1 and ab == 1 else None
                out.append({"a": a["path"], "b": b["path"], "property": pa[0], "states": [a["state"], b["state"]],
                            "evidence": [a["evidence"], b["evidence"]], "original_robust_de00": d, "family": key,
                            "reason": "variant within a base component; state word on one member only" +
                                      (" (originally below the floor)" if d is not None and d < 5 else "")})
    return out


def make_relations(decisions):
    """Relations function with B2 and B3 applied (decisions: review_id -> accept|reject)."""
    applied = {"accepted": [], "rejected": [], "unknown_ids": sorted(decisions)}

    def relations(items):
        high, unc, summary = s5.relations(items)                    # Phase 5A4 rules + 5A5 A1-A3 (calls RELATIONS4)
        unc = unc + base_family_reviews(items, high + unc)
        keep = []
        for r in unc:
            rid = review_id(r["a"], r["b"], r["property"])
            decision = decisions.get(rid)
            if rid in applied["unknown_ids"]:
                applied["unknown_ids"].remove(rid)
            if decision == "accept" and r["original_robust_de00"] is not None:
                high.append({**r, "reason": "human-accepted review item " + rid, "review_id": rid})
                applied["accepted"].append(rid)
            elif decision == "reject":
                applied["rejected"].append(rid)
            else:
                keep.append(r)
        return high, keep, summary

    return relations, applied
