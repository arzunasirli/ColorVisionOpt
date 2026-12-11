"""Classification of inspector observations against a role graph (Phase 5A2 verify, extended to SVG paints)."""
import numpy as np

from colorvisionopt.color_metrics import contrast_ratio
from experiments.phase4d_real_interfaces.render import rgba, to_hex
from experiments.phase5a2_graph_refinement.verify import compiled_keys, context_key  # noqa: F401  (re-exported)

TOL = 1e-9
GRAPHIC = {"glyph", "svg-icon"}


def threshold(o):
    if o["kind"] in GRAPHIC:
        return 3.0
    return 3.0 if (o["font"] >= 24 or o["bold"] and o["font"] >= 18.667) else 4.5


def parse(value):
    try:
        rgb, alpha = rgba(value)
        return np.asarray(rgb, float) / 255, alpha
    except ValueError:
        return None, None


def node_index(graph):
    return {(o["path"], n["property"]): name for name, n in graph["nodes"].items() for o in n["occurrences"]}


def analyze(observations, graph):
    index, nodes = node_index(graph), graph["nodes"]
    done = compiled_keys(graph)
    out = []
    for o in observations:
        rec = {"path": o["path"], "kind": o["kind"], "text": o["text"], "tag": o["tag"], "classes": o["classes"], "property": o.get("property", "color"),
               "targets": o.get("targets", [o["path"]]), "threshold": threshold(o), "ratio": None, "issues": list(o["issues"]),
               "representable": False, "reason_unrepresentable": None, "key": None, "foreground": None, "background": None,
               "overlay": 0.0, "scroll_y": o.get("scroll_y", 0), "fg": o["fg"]}
        out.append(rec)
        if o["effect"]:
            rec["issues"].append("opacity, filter or blend effect on the element or an ancestor")
        if o["layers"] is None:
            rec["issues"] = sorted(set(rec["issues"])) or ["no backdrop"]
            continue
        fg, fa = parse(o["fg"])
        if fg is None:
            rec["issues"].append("unsupported foreground color syntax")
            rec["issues"] = sorted(set(rec["issues"]))
            continue
        bg, parsed = np.ones(3), []
        for layer in o["layers"]:
            rgb, a = parse(layer["color"])
            if rgb is None:
                rec["issues"].append("unsupported backdrop color syntax")
                break
            parsed.append((layer, rgb, a))
            bg = a * rgb + (1 - a) * bg
        else:
            rec["ratio"] = float(contrast_ratio(fg * fa + bg * (1 - fa), bg))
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
        fgref = index.get((o["path"], rec["property"]))
        rec.update(foreground=fgref, background=bgref, overlay=overlay, fg_alpha=fa)
        if fgref is None:
            rec["reason_unrepresentable"] = "foreground paint has no role node"
            rec["needs_node"] = rec["kind"] in GRAPHIC | {"svg-text"}
        elif not (nodes[fgref]["editable"] or (bgref in nodes and nodes[bgref]["editable"]) or nodes[fgref].get("rgba_candidate")):
            rec["reason_unrepresentable"] = "both paints are fixed"
        else:
            rec["representable"] = True
        rec["key"] = (fgref, bgref, rec["threshold"], round(overlay, 3))
        rec["compiled"] = rec["key"] in done
    return out


def failing(records):
    return [r for r in records if r["ratio"] is not None and not r["issues"] and r["ratio"] < r["threshold"] - TOL]
