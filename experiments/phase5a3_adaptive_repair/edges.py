"""Generic semantic separation edges (frozen rules R3, R4; Phase 5A rules R1 status and R2 filled-control boundary are kept).

R3  graphical-object boundary: a supported glyph / SVG icon, or an outline control (transparent background, visible
    border painted in its text colour), is separated from its backing paint.
R4  component surface: an element with its own opaque background role, carrying at least one supported text or
    graphic context, is separated from the opaque paint directly beneath it.
R5  co-located paints: inside one component-sized surface (opaque background, at most COMPONENT_AREA of the viewport),
    the distinct paints of its descendants (text and graphic foregrounds, nested surfaces) are pairwise separated.
    Components with more than COMPONENT_MAX_ROLES distinct paints are skipped and reported.
Both are non-critical (objective only). An edge is proposed only if the two paints are already visibly distinct in the
original design (normal-vision CIEDE2000 >= MIN_ORIGINAL_DE), so the rule preserves an existing distinction instead of
inventing one. No selectors, class names or benchmark identifiers are used.
"""
from colorvisionopt.color_metrics import delta_e_2000, hex_to_srgb, srgb_to_lab

MIN_ORIGINAL_DE = 5.0
COMPONENT_AREA = 0.25
COMPONENT_MAX_ROLES = 8
VIEWPORT_AREA = 1280 * 960

OUTLINE_JS = """() => [...document.querySelectorAll('a, button, [role="button"], input[type="button"], input[type="submit"]')]
  .filter(el => { const s = getComputedStyle(el);
    return (s.backgroundColor === 'rgba(0, 0, 0, 0)' || s.backgroundColor === 'transparent') && s.backgroundImage === 'none' &&
      ['Top','Right','Bottom','Left'].every(k => parseFloat(s['border' + k + 'Width']) >= 1 && s['border' + k + 'Style'] !== 'none' &&
                                               s['border' + k + 'Color'] === s.color); })
  .map(el => { const p = e => e === document.body ? 'body' : p(e.parentElement) + ' > :nth-child(' + ([...e.parentElement.children].indexOf(e) + 1) + ')'; return p(el); })"""


def distinct(a, b):
    return float(delta_e_2000(srgb_to_lab(hex_to_srgb(a)), srgb_to_lab(hex_to_srgb(b)))) >= MIN_ORIGINAL_DE


def generic_edges(graph, records, rows, outline_paths):
    nodes = graph["nodes"]
    index = {(o["path"], n["property"]): k for k, n in nodes.items() for o in n["occurrences"]}
    existing = {tuple(sorted((e["left"], e["right"]))) for e in graph["edges"] if e["confidence"] == "supported"}
    proposals, skipped = {}, []

    def propose(a, b, rule, evidence):
        if a is None or b is None or a == b or a not in nodes or b not in nodes:
            return
        pair = tuple(sorted((a, b)))
        if pair in existing or pair in proposals:
            return
        if not (nodes[a]["editable"] or nodes[b]["editable"]):
            return
        if not distinct(nodes[a]["hex"], nodes[b]["hex"]):
            skipped.append({"pair": list(pair), "rule": rule, "reason": "original paints not visibly distinct"})
            return
        proposals[pair] = {"left": pair[0], "right": pair[1], "kind": rule, "critical": False, "confidence": "supported",
                           "evidence": evidence, "origin": "phase5a3-generic"}

    outline = set(outline_paths)
    for r in records:
        if r["issues"] or r["foreground"] is None or r["background"] not in nodes:
            continue
        if r["kind"] in ("glyph", "svg-icon"):
            propose(r["foreground"], r["background"], "R3_graphic_boundary", [r["path"], r["kind"]])
        elif r["path"] in outline:
            propose(r["foreground"], r["background"], "R3_outline_control_boundary", [r["path"], "border painted in text colour"])
    carriers = {r["background"] for r in records if not r["issues"] and r["background"] in nodes}
    for row in rows:
        surface = index.get((row["path"], "background-color"))
        if surface not in carriers or nodes[surface]["kind"] in ("control", "mark"):
            continue
        beneath = None
        for layer in row["chain"][1:]:
            if layer["image"] != "none" or layer["effect"]:
                break
            if layer["color"] in ("rgba(0, 0, 0, 0)", "transparent"):
                continue
            if layer["color"].startswith("rgba("):
                break                                   # translucent layer: not a single backing paint
            beneath = index.get((layer["path"], "background-color"))
            break
        if beneath is not None:
            propose(surface, beneath, "R4_component_surface", [row["path"], "opaque surface over opaque backing"])
    paints = [(r["path"], r["foreground"]) for r in records if not r["issues"] and r["foreground"] in nodes]
    paints += [(row["path"], index[(row["path"], "background-color")]) for row in rows if (row["path"], "background-color") in index]
    for row in rows:
        surface = index.get((row["path"], "background-color"))
        if surface is None or row["box"][2] * row["box"][3] > COMPONENT_AREA * VIEWPORT_AREA:
            continue
        prefix = row["path"] + " > "
        inside = sorted({role for path, role in paints if path.startswith(prefix) and role != surface})
        if len(inside) > COMPONENT_MAX_ROLES:
            skipped.append({"component": row["path"], "rule": "R5_co_located_paints", "reason": f"{len(inside)} paints exceed the cap"})
            continue
        for i, a in enumerate(inside):
            for b in inside[i + 1:]:
                propose(a, b, "R5_co_located_paints", [row["path"], "distinct paints inside one component"])
    return list(proposals.values()), skipped
