"""Render-based verification: classify observed text/glyph paints and map them onto an existing role graph.

Pure functions over the observations returned by inspect.js; no browser and no reference graph.
"""
from pathlib import Path

import numpy as np

from colorvisionopt.color_metrics import contrast_ratio
from experiments.phase4d_real_interfaces.render import rgba, to_hex

INSPECT = Path(__file__).with_name("inspect.js")
TOL = 1e-9


def threshold(o):
    if o["kind"] == "glyph":
        return 3.0                                     # graphical object (WCAG 1.4.11)
    return 3.0 if (o["font"] >= 24 or o["bold"] and o["font"] >= 18.667) else 4.5


def _parse(value):
    try:
        rgb, alpha = rgba(value)
        return np.asarray(rgb, float) / 255, alpha
    except ValueError:
        return None, None


def node_index(graph):
    return {(o["path"], n["property"]): name for name, n in graph["nodes"].items() for o in n["occurrences"]}


def compiled_keys(graph):
    return {context_key(c) for c in graph["contexts"] if c["confidence"] == "supported"}


def context_key(c):
    return (c["foreground"], c["background"], float(c["minimum_ratio"]), round(float(c.get("black_overlay_alpha", 0)), 3))


def analyze(observations, graph):
    """One record per observed text/glyph with its measured ratio, support status and compilable representation."""
    index, nodes = node_index(graph), graph["nodes"]
    done = compiled_keys(graph)
    out = []
    for o in observations:
        rec = {"path": o["path"], "kind": o["kind"], "text": o["text"], "tag": o["tag"], "classes": o["classes"],
               "threshold": threshold(o), "ratio": None, "issues": list(o["issues"]), "representable": False,
               "reason_unrepresentable": None, "key": None, "foreground": None, "background": None, "overlay": 0.0}
        out.append(rec)
        if o["effect"]:
            rec["issues"].append("opacity, filter or blend effect on the element or an ancestor")
        if o["layers"] is None:
            continue
        fg, fa = _parse(o["fg"])
        if fg is None:
            rec["issues"].append("unsupported foreground color syntax")
            continue
        bg, parsed = np.ones(3), []
        for layer in o["layers"]:
            rgb, a = _parse(layer["color"])
            if rgb is None:
                rec["issues"].append("unsupported backdrop color syntax")
                break
            parsed.append((layer, rgb, a))
            bg = a * rgb + (1 - a) * bg
        else:
            rec["ratio"] = float(contrast_ratio(fg * fa + bg * (1 - fa), bg))
        # Backing: the topmost opaque layer; translucent black layers above it are the only supported overlay.
        overlay, backing, top = 0.0, None, len(parsed)
        for pos in range(len(parsed) - 1, -1, -1):
            layer, rgb, a = parsed[pos]
            if a == 0:
                continue
            if a == 1:
                backing, top = pos, pos
                break
            if tuple(rgb) == (0.0, 0.0, 0.0):
                overlay = 1 - (1 - overlay) * (1 - a)
            else:
                rec["issues"].append("translucent non-black layer above the backing paint")
                break
        for layer, _, a in parsed[top if backing is not None else 0:]:
            if layer["image"] != "none":
                rec["issues"].append("background image at or above the backing paint")
            if layer["effect"] or layer["replaced"]:
                rec["issues"].append("compositing effect or replaced element at or above the backing paint")
        rec["issues"] = sorted(set(rec["issues"]))
        if rec["issues"]:
            rec["reason_unrepresentable"] = "unsupported context: " + "; ".join(rec["issues"])
            continue
        bgref = "#ffffff" if backing is None else index.get((parsed[backing][0]["path"], "background-color"),
                                                             to_hex((parsed[backing][1] * 255).round().astype(int)))
        fgref = index.get((o["path"], "color"))
        rec.update(foreground=fgref, background=bgref, overlay=overlay, overlay_hint=overlay)
        if fgref is None:
            rec["reason_unrepresentable"] = "foreground paint has no role node"
            rec["needs_node"] = True
        elif not ((nodes[fgref]["editable"]) or (bgref in nodes and nodes[bgref]["editable"])):
            rec["reason_unrepresentable"] = "both paints are fixed"
        else:
            rec["representable"] = True
        rec["key"] = (fgref, bgref, rec["threshold"], round(overlay, 3))
        rec["compiled"] = rec["key"] in done
    return out


def failing(records):
    return [r for r in records if r["ratio"] is not None and not r["issues"] and r["ratio"] < r["threshold"] - TOL]
