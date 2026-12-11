"""Generate the five user-facing example interfaces (synthetic data, original designs) into studio/fixtures/.

Colour is the functional channel: same-shaped elements differ mainly by colour, names appear only in legends.
Only DOM background-color paints are used (no canvas, raster or SVG paints). Deterministic (fixed seeds).

    python3 studio/fixtures/generate_examples.py
"""
import random
from pathlib import Path

OUT = Path(__file__).resolve().parent
BASE_CSS = """*{box-sizing:border-box}body{margin:0;font:13px/1.4 -apple-system,"Segoe UI",Helvetica,Arial,sans-serif;background:#f4f5f7;color:#1f2933}
header{background:#ffffff;border-bottom:1px solid #d9dde3;padding:12px 24px;display:flex;justify-content:space-between;align-items:center}
header h1{margin:0;font-size:19px}header .sub{color:#52606d;font-size:12.5px}
main{padding:16px 24px;display:grid;gap:14px}.panel{background:#ffffff;border:1px solid #d9dde3;border-radius:8px;padding:14px}
.panel h2{margin:0 0 8px;font-size:14px}.legend{display:flex;flex-wrap:wrap;gap:6px 16px;margin:0;padding:0;list-style:none;font-size:12.5px}
.legend li{display:flex;align-items:center;gap:6px}.key{display:inline-block;width:20px;height:10px;border-radius:3px}
.muted{color:#52606d;font-size:12px}.row{display:grid;gap:14px}"""


def page(title, sub, css, body):
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>{title}</title>
<style>
{BASE_CSS}
{css}
</style></head><body>
<header><div><h1>{title}</h1><div class="sub">{sub}</div></div><div class="muted">Synthetic demonstration data</div></header>
<main>
{body}
</main></body></html>
"""


def write(name, html):
    d = OUT / name
    d.mkdir(parents=True, exist_ok=True)
    (d / "index.html").write_text(html)


def palette_css(sels, attr, colors):
    return "\n".join(f'{s}[data-{attr}="{k}"]{{background-color:{v}}}' for s in sels for k, v in colors.items())


def legend(attr, colors, names):
    return "".join(f'<li><span class="key" data-{attr}="{k}"></span>{names[k]}</li>' for k in colors)


# ---------------------------------------------------------------- 1 Metro: parallel bundles, unlabelled lines
LINES = {"north": "#c8102e", "river": "#3c8d2f", "harbor": "#8a6d3b", "airport": "#d88c1a", "park": "#7a9a2e",
         "orbital": "#2b6cb0", "coast": "#2f8f8a", "valley": "#b04a6e", "east": "#a5662c"}
LNAMES = {"north": "North Line", "river": "River Line", "harbor": "Harbor Line", "airport": "Airport Express", "park": "Park Line",
          "orbital": "Orbital", "coast": "Coast Line", "valley": "Valley Line", "east": "East Branch"}
PATHS = {"north": [(120, 50), (120, 330), (560, 330), (560, 610)], "river": [(40, 330), (1000, 330), (1000, 600)],
         "harbor": [(200, 610), (200, 450), (760, 450), (760, 200), (1100, 200)], "airport": [(560, 50), (560, 330), (900, 330), (900, 610)],
         "park": [(320, 120), (320, 450), (760, 450), (760, 610)], "orbital": [(200, 200), (900, 200), (900, 450), (200, 450), (200, 200)],
         "coast": [(40, 560), (400, 560), (400, 330), (560, 330), (560, 120), (1100, 120)], "valley": [(320, 50), (320, 330), (760, 330), (760, 50)],
         "east": [(560, 450), (1100, 450), (1100, 610)]}
segs = []
for i, (line, pts) in enumerate(PATHS.items()):
    off = (i - 4) * 6
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        if y1 == y2:
            segs.append(f'<div class="seg" data-line="{line}" style="left:{min(x1, x2) - 2}px;top:{y1 + off - 2}px;width:{abs(x2 - x1) + 5}px;height:5px"></div>')
        else:
            segs.append(f'<div class="seg" data-line="{line}" style="left:{x1 + off - 2}px;top:{min(y1, y2) - 2}px;width:5px;height:{abs(y2 - y1) + 5}px"></div>')
STOPS = [("Old Town", 120, 330), ("North End", 120, 50), ("Central", 560, 330), ("Museum Quarter", 560, 200), ("Union Square", 320, 330), ("Harbor Gate", 200, 450),
         ("Market Hall", 400, 450), ("Riverside", 1000, 330), ("Docks", 760, 450), ("Stadium", 900, 450), ("Airport", 900, 610), ("Lakeside", 760, 610),
         ("Foundry", 760, 200), ("Observatory", 760, 50), ("Seafront", 400, 560), ("University", 320, 120), ("Tech Park", 1100, 120), ("Eastgate", 1100, 450),
         ("Mill Lane", 900, 200), ("South Pier", 560, 610)]
stops = "".join(f'<div class="stop" style="left:{x - 9}px;top:{y - 9}px"></div><div class="stop-name" style="left:{x + 14}px;top:{y - 24}px">{n}</div>' for n, x, y in STOPS)
journey = [("north", "Old Town", "towards Central"), ("valley", "Central", "towards Observatory"), ("harbor", "Foundry", "towards Docks"), ("park", "Docks", "towards Lakeside")]
jhtml = "".join(f'<li><span class="key" data-line="{l}"></span><span>from <b>{a}</b> {b}</span></li>' for l, a, b in journey)
write("metro-route-planner", page("Metro Route Planner", "Old Town to Lakeside · weekday service", """
.map{position:relative;height:650px;background-color:#fbfbf8;border:1px solid #e3e5e8;border-radius:6px;overflow:hidden}
.seg{position:absolute;border-radius:3px}.stop{position:absolute;width:18px;height:18px;border-radius:50%;background-color:#ffffff;outline:3px solid #1f2933}
.stop-name{position:absolute;font-size:11.5px;font-weight:600;color:#1f2933;background-color:#fbfbf8;padding:0 2px;white-space:nowrap}
.trip{list-style:none;margin:0;padding:0;display:grid;gap:6px}.trip li{display:flex;gap:8px;align-items:center}
.row{grid-template-columns:3fr 1fr}
""" + palette_css([".seg", ".key"], "line", LINES), f"""
<div class="row"><section class="panel"><h2>Network map</h2><div class="map">{''.join(segs)}{stops}</div></section>
<div class="row" style="grid-template-columns:1fr;align-content:start"><section class="panel"><h2>Suggested journey</h2><ol class="trip">{jhtml}</ol><p class="muted">Change trains where the colour changes.</p></section>
<section class="panel"><h2>Lines</h2><ul class="legend" style="flex-direction:column">{legend("line", LINES, LNAMES)}</ul></section></div></div>"""))

# ---------------------------------------------------------------- 2 Financial analytics: stacked series, no bar labels
SERIES = {"equities": "#2f6db5", "bonds": "#3f7fbf", "commodities": "#d6604d", "cash": "#b8860b", "realestate": "#c0703a", "private": "#4f8fa6"}
SNAMES = {"equities": "Equities", "bonds": "Bonds", "commodities": "Commodities", "cash": "Cash", "realestate": "Real estate", "private": "Private equity"}
rnd = random.Random(7)
months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
cols = []
for m in months:
    parts = "".join(f'<div class="part" data-series="{k}" style="height:{rnd.randint(14, 52)}px"></div>' for k in SERIES)
    cols.append(f'<div class="col"><div class="stack">{parts}</div><div class="tick">{m}</div></div>')
regions = ["North America", "Western Europe", "Nordics", "Japan", "Emerging Asia", "Latin America", "Middle East", "Oceania"]
alloc = []
for r in regions:
    w = [rnd.randint(4, 30) for _ in SERIES]
    tot = sum(w)
    alloc.append(f'<div class="arow"><div class="alab">{r}</div><div class="abar">' + "".join(f'<div class="apart" data-series="{k}" style="width:{x * 100 / tot:.2f}%"></div>' for k, x in zip(SERIES, w)) + "</div></div>")
grid = "".join(f'<div class="grid" style="bottom:{22 + i * 50}px"></div><div class="yl" style="bottom:{16 + i * 50}px">{i * 50}</div>' for i in range(7))
write("financial-analytics", page("Portfolio Analytics", "Contribution and allocation by asset class · fiscal year 2026 (EUR m)", """
.chart{position:relative;height:350px;padding-left:40px;display:flex;align-items:flex-end;gap:12px;border-bottom:1px solid #9aa5b1}
.grid{position:absolute;left:40px;right:0;height:1px;background-color:#e4e7eb}.yl{position:absolute;left:0;width:32px;text-align:right;font-size:11px;color:#52606d}
.col{flex:1;display:flex;flex-direction:column;align-items:center;gap:4px}.stack{display:flex;flex-direction:column-reverse;width:30px;gap:1px}
.part{width:100%}.tick{font-size:11px;color:#52606d}
.arow{display:grid;grid-template-columns:120px 1fr;align-items:center;gap:10px;margin:5px 0}.alab{font-size:12px}
.abar{display:flex;height:18px;gap:1px;border-radius:3px;overflow:hidden}.apart{height:100%}
.row{grid-template-columns:3fr 2fr}
""" + palette_css([".part", ".apart", ".key"], "series", SERIES), f"""
<section class="panel"><ul class="legend">{legend("series", SERIES, SNAMES)}</ul></section>
<div class="row"><section class="panel"><h2>Monthly contribution</h2><div class="chart">{grid}{''.join(cols)}</div></section>
<section class="panel"><h2>Allocation by region</h2>{''.join(alloc)}<p class="muted">Share of regional assets under management.</p></section></div>"""))

# ---------------------------------------------------------------- 3 Network monitoring: many chips, colour-only status
STATUS = {"online": "#6b9a3a", "degraded": "#b89a2c", "offline": "#a86a3a", "warning": "#c78a33", "pending": "#7f8f6a"}
STNAMES = {"online": "Healthy", "degraded": "Degraded", "offline": "Unreachable", "warning": "Threshold exceeded", "pending": "Provisioning"}
rnd = random.Random(11)
sites = ["FRA-2", "AMS-1", "LHR-3", "CDG-1", "MAD-2", "WAW-1"]
site_html = []
for s in sites:
    chips = "".join(f'<div class="node"><span class="chip" data-status="{rnd.choices(list(STATUS), [62, 10, 6, 12, 10])[0]}"></span><span class="nid">{s.split("-")[0].lower()}-{k:02d}</span></div>' for k in range(1, 13))
    site_html.append(f'<section class="panel site"><h2>{s}</h2><div class="nodes">{chips}</div></section>')
heat = []
for d in range(12):
    cells = "".join(f'<div class="cell" data-status="{rnd.choices(list(STATUS), [70, 10, 6, 10, 4])[0]}"></div>' for _ in range(24))
    heat.append(f'<div class="hrow"><div class="hlab">core-{d + 1:02d}</div>{cells}</div>')
write("network-monitoring", page("Network Operations", "Six sites · live status and last 24 hours", """
.sites{display:grid;grid-template-columns:repeat(3,1fr);gap:14px}.nodes{display:grid;grid-template-columns:repeat(4,1fr);gap:6px}
.node{display:flex;align-items:center;gap:6px;font:11.5px ui-monospace,Menlo,monospace;color:#3e4c59}.chip{width:16px;height:16px;border-radius:4px;flex:none}
.hrow{display:grid;grid-template-columns:70px repeat(24,1fr);gap:2px;margin-bottom:2px}.cell{height:16px;border-radius:2px}.hlab{font:11px ui-monospace,Menlo,monospace;color:#52606d}
""" + palette_css([".chip", ".cell", ".key"], "status", STATUS), f"""
<section class="panel"><ul class="legend">{legend("status", STATUS, STNAMES)}</ul></section>
<div class="sites">{''.join(site_html)}</div>
<section class="panel"><h2>Core availability, hourly</h2>{''.join(heat)}</section>"""))

# ---------------------------------------------------------------- 4 Geographic explorer: irregular adjacent parcels
LAND = {"residential": "#e3a33b", "commercial": "#d9534f", "industrial": "#8b6f47", "parkland": "#5a9e4b", "agriculture": "#a3b44a", "water": "#4a90c2", "mixed": "#c96b3c"}
LNAMES2 = {"residential": "Residential", "commercial": "Commercial", "industrial": "Industrial", "parkland": "Parkland", "agriculture": "Agriculture", "water": "Water", "mixed": "Mixed use"}
rnd = random.Random(23)


def split(x, y, w, h, depth):
    if depth == 0 or (w < 150 and h < 110):
        return [(x, y, w, h)]
    if w >= h:
        c = rnd.randint(int(w * 0.35), int(w * 0.65))
        return split(x, y, c, h, depth - 1) + split(x + c, y, w - c, h, depth - 1)
    c = rnd.randint(int(h * 0.35), int(h * 0.65))
    return split(x, y, w, c, depth - 1) + split(x, y + c, w, h - c, depth - 1)


parcels = split(0, 0, 1180, 560, 6)
cats = list(LAND)
pc = []
for i, (x, y, w, h) in enumerate(parcels):
    c = cats[(i * 3 + rnd.randint(0, 2)) % len(cats)]
    pc.append(f'<div class="parcel" data-use="{c}" style="left:{x}px;top:{y}px;width:{w - 3}px;height:{h - 3}px"><span>{i + 1}</span></div>')
write("geographic-explorer", page("Land Use Explorer", f"Riverton municipality · {len(parcels)} parcels · zoning plan draft 2027", """
.map{position:relative;height:560px;background-color:#ffffff}.parcel{position:absolute;border-radius:2px}
.parcel span{position:absolute;left:4px;top:3px;font-size:10.5px;color:#1f2933;background-color:#ffffff;padding:0 3px;border-radius:2px}
""" + palette_css([".parcel", ".key"], "use", LAND), f"""
<section class="panel"><ul class="legend">{legend("use", LAND, LNAMES2)}</ul></section>
<section class="panel"><h2>Parcel map</h2><div class="map">{''.join(pc)}</div></section>"""))

# ---------------------------------------------------------------- 5 Resource scheduling: dense unlabelled timeline
TASK = {"feature": "#4c78a8", "review": "#5b8fb9", "testing": "#54a24b", "deployment": "#88a34b", "incident": "#e45756", "research": "#b5746a"}
TNAMES = {"feature": "Feature work", "review": "Code review", "testing": "Testing", "deployment": "Deployment", "incident": "Incident response", "research": "Research"}
people = ["A. Okafor", "B. Lindqvist", "C. Moreau", "D. Haddad", "E. Tanaka", "F. Rossi", "G. Novak", "H. Silva", "I. Kowalski", "J. Mensah"]
rnd = random.Random(5)
rows = []
for p in people:
    t, blocks = 0, []
    while t < 30:
        span = min(rnd.randint(1, 4), 30 - t)
        blocks.append(f'<div class="alloc" data-task="{rnd.choice(list(TASK))}" style="grid-column:{t + 1}/span {span}" title="{p}"></div>')
        t += span
    rows.append(f'<div class="srow"><div class="who">{p}</div><div class="lane">{"".join(blocks)}</div></div>')
days = "".join(f'<div style="grid-column:span 2">{d}</div>' for d in ["Mo 5", "Tu 6", "We 7", "Th 8", "Fr 9", "Mo 12", "Tu 13", "We 14", "Th 15", "Fr 16", "Mo 19", "Tu 20", "We 21", "Th 22", "Fr 23"])
write("resource-scheduling", page("Team Schedule", "Platform engineering · sprints 41-43 · half-day slots", """
.days,.lane{display:grid;grid-template-columns:repeat(30,1fr);gap:2px}.days{margin-left:110px;font-size:10.5px;color:#52606d;margin-bottom:4px}
.srow{display:grid;grid-template-columns:110px 1fr;align-items:center;margin-bottom:4px}.who{font-size:12px;font-weight:600}
.alloc{height:24px;border-radius:3px}
""" + palette_css([".alloc", ".key"], "task", TASK), f"""
<section class="panel"><ul class="legend">{legend("task", TASK, TNAMES)}</ul></section>
<section class="panel"><h2>Allocations</h2><div class="days">{days}</div>{''.join(rows)}</section>"""))
# Task-group metadata (suggestions only; the user still confirms them explicitly in the Studio).
import json
for name, label, colors in (("metro-route-planner", "Route lines", LINES), ("financial-analytics", "Asset classes", SERIES),
                            ("network-monitoring", "Status colours", STATUS), ("geographic-explorer", "Zoning categories", LAND),
                            ("resource-scheduling", "Task types", TASK)):
    (OUT / name / "task_groups.json").write_text(json.dumps([{"name": label, "property": "background-color", "colors": sorted(colors.values())}], indent=1) + "\n")
print("generated", ", ".join(sorted(p.name for p in OUT.iterdir() if p.is_dir())))
