"""Corrected held-out audit: measure the paints that are actually rendered inside each annotated element.

The Phase 5A audit read the annotated element's own `color` (for example a `.chart-labels` container). The visible text,
icon-font glyphs and SVG paints are often descendants with their own computed paint. This audit enumerates those
*paint carriers* and composites each against its ancestor background chain (the established Phase 3A/4D convention,
independent of the repair inspector's hit-stack code). Background-paint (graphical mark) contexts keep the Phase 5A
measurement because the element's background is already the rendered paint.

Text carriers use the annotated requirement; icon-font glyphs and SVG icons are non-text graphics and use
min(requirement, 3) (WCAG 1.4.11). Per context: FAILED if any supported carrier is below its requirement, UNSUPPORTED if none fails but a carrier cannot be
measured (background image, opacity/filter/blend in the chain, unparseable or multi-paint), PASSED otherwise.
Unsupported is never counted as passed. The whole document is audited, not only the initial viewport.
"""
import numpy as np

from colorvisionopt.color_metrics import contrast_ratio, delta_e_2000
from experiments.phase4d_real_interfaces import render
from experiments.phase4d_real_interfaces.model import PRIMARY
from experiments.phase5a_graph_extraction import benchmark as b5
from math9b.core import scenario_labs

CARRIERS_JS = """sel => {
  const P = e => e === document.body ? 'body' : e === document.documentElement ? 'html' :
      P(e.parentElement) + ' > :nth-child(' + ([...e.parentElement.children].indexOf(e) + 1) + ')';
  const seen = (el) => { const s = getComputedStyle(el), b = el.getBoundingClientRect();
      return s.display !== 'none' && s.visibility === 'visible' && b.width > 0 && b.height > 0 && (!el.checkVisibility || el.checkVisibility({checkOpacity: true, checkVisibilityCSS: true})); };
  const chain = el => { const layers = [], issues = [];
      for (let n = el; n; n = n.parentElement) { const s = getComputedStyle(n);
        layers.unshift(s.backgroundColor);
        if (s.backgroundImage !== 'none') issues.push('background image in ancestor chain');
        if (s.opacity !== '1' || s.filter !== 'none' || s.mixBlendMode !== 'normal') issues.push('opacity, filter or blend in chain'); }
      return {layers, issues}; };
  const text = el => [...el.childNodes].some(n => n.nodeType === 3 && n.textContent.trim());
  const out = [];
  for (const root of document.querySelectorAll(sel)) {
    const group = [];
    for (const el of [root, ...root.querySelectorAll('*')]) {
      if (!seen(el)) continue;
      const svg = el.namespaceURI === 'http://www.w3.org/2000/svg';
      let kind = null, fg = null; const extra = [];
      if (!svg && text(el)) { kind = 'text'; fg = getComputedStyle(el).color; }
      else if (!svg) { for (const w of ['::before', '::after']) { const p = getComputedStyle(el, w);
          if (p.content !== 'none' && p.content !== 'normal' && p.content.replace(/["']/g, '').trim() && p.display !== 'none') {
            kind = 'glyph'; fg = p.color; if (p.backgroundColor !== 'rgba(0, 0, 0, 0)') extra.push('pseudo-element background'); break; } } }
      else if (el.localName === 'text' && el.textContent.trim()) { kind = 'svg-text'; fg = getComputedStyle(el).fill; }
      else if (el.localName === 'svg' && !el.parentElement.closest('svg') && !el.querySelector('text')) {
        const fills = new Set([...el.querySelectorAll('path,rect,circle,ellipse,polygon,polyline,use')].map(s => getComputedStyle(s))
                       .filter(s => s.fill !== 'none').map(s => s.fill));
        if (fills.size) { kind = 'svg-icon'; fg = [...fills][0]; if (fills.size > 1) extra.push('multi-paint SVG'); } }
      if (!kind) continue;
      const c = chain(el), s = getComputedStyle(el), b = el.getBoundingClientRect();
      group.push({path: P(el), kind, fg, layers: c.layers, issues: [...new Set([...c.issues, ...extra])],
                  font: parseFloat(s.fontSize), bold: Number(s.fontWeight) >= 700, top: b.top + scrollY});
    }
    out.push(group);
  }
  return out;
}"""


def measure(carrier):
    try:
        rgb, alpha = render.rgba(carrier["fg"])
        bg = render.composite(carrier["layers"])
    except ValueError:
        return None, ["unparseable paint"]
    shown = np.asarray(rgb) / 255 * alpha + bg * (1 - alpha)
    return float(contrast_ratio(shown, bg)), carrier["issues"], shown


def contrast(page, ref, legacy):
    legacy_by_id = {c["id"]: c for c in legacy.get("contrast", [])}
    rows = []
    for c in ref["contexts"]:
        if c["id"] in ("chart-bars", "search-boundary-against-input") and c["id"] in legacy_by_id:
            v = legacy_by_id[c["id"]]
            rows.append({"id": c["id"], "status": "passed" if v["passes"] else "failed", "min_ratio": v["ratio"],
                         "required": c["minimum_ratio"], "carriers": None, "method": "background paint (Phase 5A measurement)"})
            continue
        groups = page.evaluate(CARRIERS_JS, c["selector"])
        carriers = [x for g in groups for x in g]
        measured = []
        for x in carriers:
            m = measure(x)
            measured.append((x, m[0], m[1]))
        ok = [(x, r) for x, r, issues in measured if r is not None and not issues]
        need = lambda x: min(c["minimum_ratio"], 3.0) if x["kind"] in ("glyph", "svg-icon") else c["minimum_ratio"]
        failing = [(x, r) for x, r in ok if r < need(x) - 1e-9]
        unsupported = [x for x, r, issues in measured if r is None or issues]
        status = "failed" if failing else ("unsupported" if unsupported or not carriers else "passed")
        rows.append({"id": c["id"], "status": status, "min_ratio": min((r for _, r in ok), default=None), "required": c["minimum_ratio"],
                     "carriers": len(carriers), "unsupported_carriers": len(unsupported), "failing_carriers": len(failing),
                     "failing_paths": [x["path"] for x, _ in failing][:5], "method": "rendered paint carriers, ancestor composite"})
    return rows


def edges(page, ref):
    """CVD separation on the reference edges using rendered paints (carrier composites for colour roles)."""
    palette = {}
    for role, spec in ref["roles"].items():
        if spec["property"] == "color":
            values = [measure(x) for g in page.evaluate(CARRIERS_JS, spec["selector"]) for x in g]
            shown = [m[2] for m in values if m[0] is not None and not m[1]]
        else:
            vals = page.evaluate("""([s, p]) => [...document.querySelectorAll(s)].map(e => getComputedStyle(e).getPropertyValue(p))""",
                                 [spec["selector"], spec["property"]])
            shown = [np.asarray(render.rgba(v)[0]) / 255 for v in vals if render.rgba(v)[1] == 1]
        if not shown:
            return {"status": "unsupported role paint", "role": role}
        palette[role] = np.unique(np.round(np.stack(shown), 6), axis=0)
    labs = {r: scenario_labs(v) for r, v in palette.items()}
    out = []
    for a, b, hard in ref["edges"]:
        value = min(float(np.min(delta_e_2000(labs[a][s][:, None], labs[b][s][None, :]))) for s in PRIMARY)
        out.append({"pair": [a, b], "delta_e00": value, "critical": hard})
    return {"status": "evaluated", "raw_worst": min(e["delta_e00"] for e in out),
            "critical_violations": [e["pair"] for e in out if e["critical"] and e["delta_e00"] < 5], "edges": out}


def audit(page, ref):
    legacy = b5.reference_audit(page, ref)
    rows = contrast(page, ref, legacy)
    return {"legacy": {k: legacy.get(k) for k in ("status", "failed_wcag", "critical_violations", "raw_worst")},
            "corrected": {"failed": [r["id"] for r in rows if r["status"] == "failed"],
                          "unsupported": [r["id"] for r in rows if r["status"] == "unsupported"],
                          "passed": [r["id"] for r in rows if r["status"] == "passed"], "contexts": rows},
            "corrected_edges": edges(page, ref)}
