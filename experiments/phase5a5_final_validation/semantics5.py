"""Phase 5A5 additions to the Phase 5A4 detector (rules A1-A4 in RULES.md). The Phase 5A4 rules are unchanged.

A1 contextual selection state. An element is *selected* when it, or its parent or grandparent, carries structured selection
   evidence: `aria-current` (any value but "false"), `aria-selected="true"`, `aria-pressed="true"`, `aria-checked="true"`, or a
   class token with a component in SELECT_WORDS (for example `active`, `datatable-active`, `is-current`). An ancestor counts only
   if it is itself a repeated item (it has a sibling with the same tag), so a page-level wrapper cannot mark everything as selected.
   Explicit `aria-selected|pressed|checked="false"` marks *not selected*.
A2 In a Phase 5A4 component family where some members are selected and others are not, the unselected members get the
   structured state "default". Selected vs default is then a high-confidence relation under the unchanged Phase 5A4 rule S3
   (same paint property, opaque, original robust dE00 >= 5).
A3 Rating and fill words (`fill`, `filled`, `half`, `empty`, `outline`) in class tokens are *weak* evidence only, so they
   produce uncertain suggestions that require human confirmation, never hard constraints.
A4 Every uncertain suggestion gets a stable review id and full provenance for the Studio approval queue.
"""
import hashlib

from experiments.phase5a4_semantic_preservation import semantics as s4

SCAN4, RELATIONS4 = s4.scan, s4.relations          # bound before any hook replaces them

SELECT_WORDS = ("active", "current", "selected", "pressed", "checked")
RATING_WORDS = ("fill", "filled", "half", "empty", "outline")

SELECT_JS = """([sel, rate]) => {
  const S = new Set(sel), R = new Set(rate);
  const P = e => e === document.body ? 'body' : P(e.parentElement) + ' > :nth-child(' + ([...e.parentElement.children].indexOf(e) + 1) + ')';
  const own = el => {
    const cur = el.getAttribute('aria-current');
    if (cur !== null && cur !== 'false') return ['selected', 'aria-current=' + cur];
    for (const a of ['aria-selected', 'aria-pressed', 'aria-checked']) {
      const v = el.getAttribute(a); if (v === 'true') return ['selected', a]; if (v === 'false') return ['unselected', a + '=false']; }
    for (const c of el.classList) if (c.toLowerCase().split(/[-_]/).some(p => S.has(p))) return ['selected', 'class:' + c];
    return null; };
  const repeated = el => el.parentElement && [...el.parentElement.children].some(x => x !== el && x.localName === el.localName);
  const out = {};
  for (const el of document.body.querySelectorAll('*')) {
    if (el.namespaceURI !== 'http://www.w3.org/1999/xhtml') continue;
    let hit = own(el), via = 'self';
    for (let up = el.parentElement, k = 1; !hit && up && up !== document.body && k <= 2; up = up.parentElement, k++)
      if (repeated(up)) { hit = own(up); via = 'ancestor+' + k; }
    let rating = null;
    for (const c of el.classList) { const p = c.toLowerCase().split(/[-_]/).find(x => R.has(x)); if (p) { rating = [p, 'class:' + c]; break; } }
    if (hit || rating) out[P(el)] = {selection: hit, via, rating};
  }
  return out;
}"""


def scan(page):
    """Phase 5A4 scan, annotated with A1 selection evidence and A3 rating words."""
    items = SCAN4(page)
    extra = page.evaluate(SELECT_JS, [list(SELECT_WORDS), list(RATING_WORDS)])
    for it in items:
        e = extra.get(it["path"])
        it["selection"] = e and e["selection"] and {"state": e["selection"][0], "evidence": e["selection"][1], "via": e["via"]}
        it["rating"] = e and e["rating"] and {"word": e["rating"][0], "evidence": e["rating"][1]}
    return items


def relations(items):
    """Apply A1-A3 to items without a Phase 5A4 state, then the unchanged Phase 5A4 relation rules."""
    families = {}
    for it in items:
        families.setdefault(it["key"], []).append(it)
    out = []
    for members in families.values():
        selected = [m for m in members if m.get("selection") and m["selection"]["state"] == "selected"]
        for m in members:
            m = dict(m)
            if not m["state"]:
                sel = m.get("selection")
                if selected and sel and sel["state"] == "selected":
                    m.update(state="selected", structured=True, evidence=m["evidence"] + [f'{sel["evidence"]} ({sel["via"]})'])
                elif selected and len(selected) < len(members):
                    m.update(state="default", structured=True,
                             evidence=m["evidence"] + [sel["evidence"] if sel else "sibling of a selected member without a selection marker"])
                elif m.get("rating"):
                    m.update(state="rating-" + m["rating"]["word"], structured=False, evidence=m["evidence"] + [m["rating"]["evidence"]])
            out.append(m)
    return RELATIONS4(out)


def review_queue(suggestions):
    """A4: stable ids and provenance for human approval (pending until confirmed in the Studio)."""
    q = []
    for r in suggestions:
        rid = hashlib.sha1(f'{min(r["a"], r["b"])}|{max(r["a"], r["b"])}|{r["property"]}'.encode()).hexdigest()[:12]
        q.append({"review_id": rid, "approval": "pending", "members": [r["a"], r["b"]], "property": r["property"], "states": r["states"],
                  "evidence": r["evidence"], "family": r["family"], "reason": r["reason"], "original_robust_de00": r["original_robust_de00"],
                  "roles": r.get("roles"), "added_as_noncritical_edge": r.get("added_as_noncritical_edge", False)})
    return q
