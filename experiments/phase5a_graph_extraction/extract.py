"""Evidence-based graph proposals from a browser's visible paint observations."""
from collections import defaultdict
from copy import deepcopy
from itertools import combinations
from pathlib import Path
import re

from experiments.phase4d_real_interfaces.render import rgba, to_hex

DOM = Path(__file__).with_name("dom.js")
STATUS = re.compile(r"^(?:status-|bg-|alert-|badge-)(primary|success|danger|warning|info|error|ok|offline|online)$")
FAMILIES = {"primary", "success", "danger", "warning", "info", "error", "ok", "offline", "online"}


def parsed(value):
    try:
        color, alpha = rgba(value)
        return to_hex(color), alpha
    except ValueError:
        return None, None


def evidence(row, prop):
    choices = [m for c in row["classes"] if (m := STATUS.fullmatch(c))]
    if prop == "background-color" and choices:
        return "status", choices[0][1]
    if row["control"]:
        return "control", row["aria"] or row["tag"]
    if prop == "background-color" and row["graphic_context"]:
        return "mark", "aria-graphic-child"
    if prop == "background-color":
        return "surface", row["aria"] or row["tag"]
    return "text", row["aria"] or row["tag"]


def graph(observation):
    rows = observation["rows"]
    by_path = {r["path"]: r for r in rows}
    groups, index, warnings = {}, {}, []
    for row in rows:
        if row["image"] or row["svg"]:
            warnings.append({"path": row["path"], "reason": "image/canvas/SVG interior is fixed"})
        for prop, field, rules in (("background-color", "bg", "bg_rules"), ("color", "fg", "fg_rules")):
            if prop == "color" and not (row["direct"] or row["control"]):
                continue
            if prop == "background-color" and row["image"]:
                continue
            color, alpha = parsed(row[field])
            if alpha == 0:
                continue
            kind, subtype = evidence(row, prop)
            flags = []
            if alpha != 1:
                flags.append("translucent or unsupported color")
            if any(layer["effect"] for layer in row["chain"]):
                flags.append("compositing effect")
            if prop == "background-color" and row["chain"][0]["image"] != "none":
                flags.append("background image")
            signature = tuple(sorted(row["classes"]))
            family = tuple(c for c in signature if not STATUS.fullmatch(c))
            context = (row["parent_tag"], tuple(row["parent_classes"]))
            key = prop, kind, subtype, signature, context, row[field], tuple(flags)
            if key not in groups:
                groups[key] = {"id": f"r{len(groups):03}", "kind": kind, "subtype": subtype,
                               "property": prop, "hex": color, "opacity": alpha,
                               "family": list(family), "component_context": list(context),
                               "confidence": "fixed" if flags else "computed",
                               "editable": not flags,
                               "flags": flags, "occurrences": []}
            node = groups[key]
            node["occurrences"].append({"path": row["path"], "box": row["box"],
                                        "aria_role": row["aria"], "aria_label": row["label"],
                                        "declaration_hints": row[rules]})
            index[row["path"], prop] = node["id"]
    nodes = {n["id"]: n for n in groups.values()}
    for n in nodes.values():
        n["selector"] = ", ".join(x["path"] for x in n["occurrences"])
    contrasts, edges = [], []

    def backing(row, parent=False):
        overlay = 0.
        issues = ["potential occlusion"] if row["covered"] else []
        for layer in row["chain"][int(parent):]:
            if layer["image"] != "none" or layer["effect"]:
                issues.append("unsupported backdrop")
            rgb, alpha = parsed(layer["color"])
            if alpha == 0:
                continue
            if alpha == 1:
                alias = index.get((layer["path"], "background-color"))
                if alias and not nodes[alias]["editable"]:
                    issues.append("unsupported backing role")
                return alias or rgb, overlay, issues
            if rgb == "#000000" and alpha is not None:
                overlay = 1 - (1 - overlay) * (1 - alpha)
            else:
                issues.append("unsupported translucent backdrop")
        return "#ffffff", overlay, issues

    for row in rows:
        text = index.get((row["path"], "color"))
        fill = index.get((row["path"], "background-color"))
        if text:
            bg, level, flags = backing(row)
            node = nodes[text]
            if node["opacity"] is None or "compositing effect" in node["flags"]:
                flags.append("unsupported foreground")
            threshold = 3. if (row["font"] >= 24 or row["bold"] and row["font"] >= 18.667 or
                               row["svg"] and not row["direct"]) else 4.5
            contrasts.append({"id": f"c{len(contrasts)}", "path": row["path"],
                              "foreground": text, "background": bg, "minimum_ratio": threshold,
                              "foreground_alpha": node["opacity"], "black_overlay_alpha": level,
                              "confidence": "ambiguous" if flags else "supported", "flags": flags})
        if fill and nodes[fill]["kind"] in {"mark", "control"}:
            bg, alpha, flags = backing(row, parent=True)
            if bg in nodes and not flags and alpha == 0 and nodes[fill]["editable"]:
                edges.append({"left": fill, "right": bg, "kind": "boundary", "critical": False,
                              "confidence": "supported", "evidence": [row["path"], "opaque backdrop"]})
                if nodes[fill]["kind"] == "mark":
                    contrasts.append({"id": f"c{len(contrasts)}", "path": row["path"],
                                      "foreground": fill, "background": bg, "minimum_ratio": 3.,
                                      "foreground_alpha": 1., "black_overlay_alpha": 0.,
                                      "confidence": "supported", "flags": [], "paint": "background-color"})
    status = [n for n in nodes.values() if n["kind"] == "status" and n["editable"]]
    for a, b in combinations(status, 2):
        if a["subtype"] != b["subtype"] and a["family"] and a["family"] == b["family"] and a["component_context"] == b["component_context"]:
            edges.append({"left": a["id"], "right": b["id"], "kind": "status_distinction",
                          "confidence": "supported", "critical": True, "evidence": [a["subtype"], b["subtype"], a["family"]]})
    surfaces = [r for r in rows if (r["path"], "background-color") in index]
    for a, b in combinations(surfaces[:180], 2):
        x, y, w, h = a["box"]
        u, v, z, q = b["box"]
        horizontal = min(abs(x+w-u), abs(u+z-x)) <= 24 and min(y+h,v+q) > max(y,v)
        vertical = min(abs(y+h-v), abs(v+q-y)) <= 24 and min(x+w,u+z) > max(x,u)
        ra, rb = [index[r["path"], "background-color"] for r in (a,b)]
        if (horizontal or vertical) and ra != rb:
            edges.append({"left":ra,"right":rb,"kind":"geometric_adjacency","confidence":"ambiguous",
                          "critical":False,"evidence":[a["path"],b["path"]]})
    if len(surfaces)>180:
        warnings.append({"reason":"adjacency scan capped at 180 surfaces"})
    if observation["inaccessible_stylesheets"]:
        warnings.append({"reason":"some stylesheet declarations are not readable via CSSOM",
                         "count":observation["inaccessible_stylesheets"]})
    return {"nodes":nodes,"edges":edges,"contexts":contrasts,"warnings":warnings}


def correct(raw, patch):
    result = deepcopy(raw)
    for name, edits in patch.get("edit_nodes", {}).items():
        result["nodes"][name].update(edits, correction="manual")
    for source, dest in patch.get("merge", {}).items():
        a, b = result["nodes"][source], result["nodes"][dest]
        if (a["hex"],a["property"]) != (b["hex"],b["property"]):
            raise ValueError("Only same-paint roles can be merged")
        b["selector"] += ", " + a["selector"]
        b["occurrences"] += a["occurrences"]
        b["correction"] = "manual"
        del result["nodes"][source]
        for row in result["edges"] + result["contexts"]:
            for k in ("left","right","foreground","background"):
                if row.get(k) == source:
                    row[k] = dest
    for plural in ("edges", "contexts"):
        result[plural] = [v for i,v in enumerate(result[plural]) if i not in patch.get("drop_"+plural, [])]
        result[plural].extend(dict(v, correction="manual") for v in patch.get("add_"+plural, []))
    return result
