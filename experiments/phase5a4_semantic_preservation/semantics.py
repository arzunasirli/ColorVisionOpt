"""Generic sibling-component semantic relations and an independent non-regression audit (Phase 5A4, frozen rules S1-S6).

A *component family* is a set of elements that share a structural key: tag, class tokens with state words removed,
`data-*` attribute names and the parent's tag. Members that carry different **state words** are semantically different
states of one component (success vs danger tile, paid vs failed badge, run vs missed line). Their own paints must stay
distinguishable.

Evidence is ranked. *Structured* evidence is a state word as a hyphen/underscore component of a class token, a state
attribute value (`data-state|status|variant|severity|level|tone|intent|kind`), or ARIA (`aria-label`, `aria-roledescription`,
or `role=status|alert` with a state word in its label). *Weak* evidence is a state word in the element's own short text or
its `title`. No framework class names are hard-coded. Bootstrap `text-bg-success` is recognised only because `success` is a
component of the token.
"""
import numpy as np

from colorvisionopt.color_metrics import delta_e_2000, hex_to_srgb
from experiments.phase4d_real_interfaces import render
from experiments.phase4d_real_interfaces.design import CRITICAL_FLOOR
from math9b.core import CONFIGS, scenario_labs

PRIMARY = CONFIGS["C3_accepted"]
STATE_WORDS = sorted("""success ok okay pass passed paid done complete completed healthy online active up good valid
    warning warn caution pending degraded partial attention danger error fail failed failure critical down offline invalid
    blocked void cancelled canceled info information notice primary secondary neutral inactive disabled excluded missing
    skipped new beta draft archived expired overdue open closed resolved""".split())
MAX_FAMILY = 24                     # larger families (for example long tables) are summarised, not paired exhaustively

SCAN_JS = """words => {
  const W = new Set(words);
  const P = e => e === document.body ? 'body' : P(e.parentElement) + ' > :nth-child(' + ([...e.parentElement.children].indexOf(e) + 1) + ')';
  const stateOf = s => (s || '').toLowerCase().split(/[^a-z]+/).find(t => W.has(t)) || null;
  const out = [];
  for (const el of document.body.querySelectorAll('*')) {
    if (el.namespaceURI !== 'http://www.w3.org/1999/xhtml') continue;
    const st = getComputedStyle(el), b = el.getBoundingClientRect();
    if (st.display === 'none' || st.visibility !== 'visible' || !b.width || !b.height) continue;
    const classes = [...el.classList];
    let state = null; const evidence = [];
    const stems = classes.map(c => { const parts = c.toLowerCase().split(/[-_]/); const i = parts.findIndex(p => W.has(p));
      if (i < 0) return c; if (!state) { state = parts[i]; evidence.push('class:' + c); } return parts.slice(0, i).join('-') + '-*'; });
    const dataNames = [...el.attributes].map(a => a.name).filter(n => n.startsWith('data-')).sort();
    for (const n of ['data-state', 'data-status', 'data-variant', 'data-severity', 'data-level', 'data-tone', 'data-intent', 'data-kind']) {
      const s = stateOf(el.getAttribute(n)); if (s && !state) { state = s; evidence.push('attr:' + n); } }
    const aria = stateOf(el.getAttribute('aria-label')) || stateOf(el.getAttribute('aria-roledescription'));
    if (aria && !state) { state = aria; evidence.push('aria'); }
    let weak = null;
    const own = [...el.childNodes].filter(n => n.nodeType === 3).map(n => n.textContent).join(' ').trim();
    if (!state && own.length <= 24) { weak = stateOf(own); if (weak) evidence.push('text'); }
    if (!state && !weak) { weak = stateOf(el.getAttribute('title')); if (weak) evidence.push('title'); }
    const bg = st.backgroundColor, opaque = !/^rgba\\(.*,\\s*0\\)$/.test(bg) && bg !== 'transparent' && !bg.startsWith('rgba(');
    out.push({path: P(el), tag: el.localName, key: [el.localName, stems.slice().sort().join('.'), dataNames.join(','), el.parentElement.localName].join('|'),
              state: state || weak, structured: !!state, evidence, bg, color: st.color, opaque_bg: opaque,
              text: own.length > 0, area: b.width * b.height, top: b.top + scrollY});
  }
  return out;
}"""


def scan(page):
    return page.evaluate(SCAN_JS, STATE_WORDS)


def paint_of(item):
    """The member's own paint: its opaque background, else its text colour. Returns (property, css colour) or None."""
    if item["opaque_bg"]:
        return "background-color", item["bg"]
    if item["text"]:
        return "color", item["color"]
    return None


def robust(a, b):
    """Worst-case CIEDE2000 over the primary CVD scenarios for two sRGB colours (0..1)."""
    la, lb = scenario_labs(np.asarray([a])), scenario_labs(np.asarray([b]))
    return min(float(delta_e_2000(la[s][0], lb[s][0])) for s in PRIMARY)


def srgb(css):
    rgb, alpha = render.rgba(css)
    return np.asarray(rgb) / 255, alpha


def relations(items):
    """Return (high-confidence critical relations, uncertain suggestions, family summary).

    S1 family: identical structural key, at least two members.
    S2 HIGH: two members with different *structured* state words, the same paint property, both paints opaque and
       originally distinct (robust dE00 >= 5).
    S3 UNCERTAIN: different states supported only by weak evidence (text/title), or originally below the floor.
    S4 UNCERTAIN: a family without state words whose members' own paints differ (robust dE00 >= 5); possibly decorative.
    """
    families = {}
    for it in items:
        families.setdefault(it["key"], []).append(it)
    high, uncertain, summary = [], [], []
    for key, members in families.items():
        if len(members) < 2:
            continue
        states = {m["state"] for m in members if m["state"]}
        painted = [(m, paint_of(m)) for m in members]
        painted = [(m, p) for m, p in painted if p is not None]
        if len(states) < 2 and not painted:
            continue
        reps = {}
        for m, p in painted:                       # one representative member per (state, property, paint)
            reps.setdefault((m["state"], p[0], p[1]), (m, p))
        reps = list(reps.values())
        if len(reps) > MAX_FAMILY:
            summary.append({"key": key, "members": len(members), "note": "family too large; summarised only"})
            reps = reps[:MAX_FAMILY]
        summary.append({"key": key, "members": len(members), "states": sorted(states)})
        for i, (a, pa) in enumerate(reps):
            for b, pb in reps[i + 1:]:
                if pa[0] != pb[0] or pa[1] == pb[1]:
                    continue
                ca, aa = srgb(pa[1])
                cb, ab = srgb(pb[1])
                if aa < 1 or ab < 1:
                    uncertain.append(_rel(a, b, pa[0], None, "translucent paint", key))
                    continue
                d = robust(ca, cb)
                if a["state"] and b["state"] and a["state"] != b["state"]:
                    if a["structured"] and b["structured"] and d >= CRITICAL_FLOOR:
                        high.append(_rel(a, b, pa[0], d, "different structured states", key))
                    elif d >= CRITICAL_FLOOR:
                        uncertain.append(_rel(a, b, pa[0], d, "different states from text/title only", key))
                    else:
                        uncertain.append(_rel(a, b, pa[0], d, "different states but originally below the floor", key))
                elif not a["state"] and not b["state"] and d >= CRITICAL_FLOOR:
                    uncertain.append(_rel(a, b, pa[0], d, "repeated component with different paints, no state evidence", key))
    return _dedupe(high), _dedupe(uncertain), summary


def _rel(a, b, prop, d, reason, key):
    return {"a": a["path"], "b": b["path"], "property": prop, "states": [a["state"], b["state"]], "evidence": [a["evidence"], b["evidence"]],
            "original_robust_de00": d, "reason": reason, "family": key}


def _dedupe(rows):
    seen, out = set(), []
    for r in rows:
        k = tuple(sorted((r["a"], r["b"]))) + (r["property"],)
        if k not in seen:
            seen.add(k)
            out.append(r)
    return out


def audit(rels, after_items, floor_policy="F5"):
    """S5 non-regression: rendered robust separation of every relation, read from computed paints after rendering.

    A relation regresses if its rendered robust dE00 is below min(5, original), or for policy P below its original value.
    Independent of the MILP: it reads only computed styles before and after.
    """
    now = {i["path"]: i for i in after_items}
    rows = []
    for r in rels:
        a, b = now.get(r["a"]), now.get(r["b"])
        if a is None or b is None:
            rows.append({**r, "status": "unsupported", "detail": "member not rendered"})
            continue
        pa = a["bg"] if r["property"] == "background-color" else a["color"]
        pb = b["bg"] if r["property"] == "background-color" else b["color"]
        (ca, aa), (cb, ab) = srgb(pa), srgb(pb)
        if aa < 1 or ab < 1:
            rows.append({**r, "status": "unsupported", "detail": "translucent rendered paint"})
            continue
        d = robust(ca, cb)
        orig = r["original_robust_de00"]
        need = CRITICAL_FLOOR if orig is None else (orig if floor_policy == "P" else min(CRITICAL_FLOOR, orig))
        rows.append({**r, "rendered_robust_de00": d, "required": need, "status": "regressed" if d < need - 1e-6 else "preserved"})
    return rows


def floors(rels, policy):
    """Per-relation hard floor: S6 policy F5 = 5; policy P = max(5, original robust dE00)."""
    return [CRITICAL_FLOOR if policy == "F5" else max(CRITICAL_FLOOR, r["original_robust_de00"]) for r in rels]


def hex_of(css):
    rgb, _ = render.rgba(css)
    return render.to_hex(rgb)


def original_hex_check(rel, graph_nodes, index):
    """Map a relation to role nodes (or report why it cannot be compiled)."""
    na, nb = index.get((rel["a"], rel["property"])), index.get((rel["b"], rel["property"]))
    if na is None or nb is None:
        return None, "member paint has no role node (outside inspected scope or not extracted)"
    if na == nb:
        return None, "both members share one role node; they cannot be separated by recolouring roles"
    return (na, nb), None


__all__ = ["scan", "relations", "audit", "floors", "robust", "hex_to_srgb"]
