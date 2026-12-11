"""Multi-position capture: Phase 5A DOM rows and Phase 5A3 inspector observations at up to SCROLL_CAP scroll positions."""
import json
from pathlib import Path

from experiments.phase4d_real_interfaces import render
from experiments.phase5a_graph_extraction import extract

INSPECT = Path(__file__).with_name("inspect3.js")
SCROLL_CAP = 3


def scroll(page, y):
    page.evaluate("y => window.scrollTo({top: y, left: 0, behavior: 'instant'})", y)
    page.wait_for_timeout(80)
    return page.evaluate("scrollY")


def positions(page):
    h, total = page.evaluate("[innerHeight, document.documentElement.scrollHeight]")
    return [k * h for k in range(SCROLL_CAP) if k * h < total]


def capture(page):
    """Return (dom observation for extract.graph, inspector observations, unsupported, scope record)."""
    signature = render.signature(page)
    rows, seen, per_position, unsupported, scope = [], set(), [], [], {"positions": [], "reliable": True}
    for target in positions(page):
        actual = scroll(page, target)
        if scope["positions"] and actual in scope["positions"]:
            break
        dom = page.evaluate(extract.DOM.read_text())
        for row in dom["rows"]:
            if row["path"] not in seen:
                seen.add(row["path"])
                row = dict(row, box=[row["box"][0], row["box"][1] + actual, *row["box"][2:]], scroll_y=actual)
                rows.append(row)
        ins = page.evaluate(INSPECT.read_text())
        per_position.append((actual, ins["observations"]))
        unsupported += [dict(u, scroll_y=actual) for u in ins["unsupported"]]
        scope["positions"].append(actual)
        inaccessible = dom["inaccessible_stylesheets"]
    scroll(page, 0)
    if render.signature(page) != signature:
        scope["reliable"] = False                    # page changed while scrolling: keep only the initial viewport
        rows = [r for r in rows if r["scroll_y"] == 0]
        per_position = per_position[:1]
        unsupported.append({"path": "document", "reason": "page state changed while scrolling; extra positions discarded", "scroll_y": None})
    obs = merge(per_position)
    scope["height"] = page.evaluate("document.documentElement.scrollHeight")
    scope["viewport_height"] = page.evaluate("innerHeight")
    return {"rows": rows, "inaccessible_stylesheets": inaccessible}, obs, unsupported, scope


def merge(per_position):
    """One observation per path: the first supported one; supported ones must agree on their backdrop layers."""
    by_path = {}
    for y, observations in per_position:
        for o in observations:
            by_path.setdefault(o["path"], []).append(dict(o, scroll_y=y))
    out = []
    for path, group in by_path.items():
        good = [o for o in group if not o["issues"] and o["layers"] is not None]
        if not good:
            first = dict(group[0])
            first["issues"] = sorted({i for o in group for i in o["issues"]})
            out.append(first)
            continue
        chosen = dict(good[0])
        if len({json.dumps(o["layers"]) for o in good}) > 1 or len({o["fg"] for o in good}) > 1:
            chosen["issues"] = ["paint differs between scroll positions"]
        out.append(chosen)
    return out
