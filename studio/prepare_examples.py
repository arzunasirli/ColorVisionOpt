"""Assemble the bundled example interfaces under studio/examples/ from accepted, checksum-verified sources.

Each example becomes a self-contained folder (index.html plus the CSS and font files it references), so the
live engine can load bundled examples and uploads through the same local-only loader.

Usage (repository root, project environment):
    PYTHONPATH=src:experiments:. .venv/bin/python -B studio/prepare_examples.py
"""

import json
from hashlib import sha256
from pathlib import Path

from experiments import render_themes as themes
from experiments.phase4d_real_interfaces.acquire import SOURCES, inventory

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "studio" / "examples"
HELDOUT = ROOT / "experiments" / "phase5a3_adaptive_repair" / "heldout"
FIXTURES = ROOT / "studio" / "fixtures"
FIXTURE = ROOT / "experiments" / "phase5a2_graph_refinement" / "fixtures" / "unseen" / "index.html"

REAL_WORLD = [
    ("metro-route-planner", "Metro route planner", "Nine unlabelled lines in parallel bundles; the journey is given by line colour only."),
    ("financial-analytics", "Portfolio analytics dashboard", "Stacked monthly contributions and regional allocation in six series, readable only through the legend colours."),
    ("network-monitoring", "Network monitoring dashboard", "Seventy-two device chips and an availability heatmap whose status is shown by colour only."),
    ("geographic-explorer", "Land use explorer", "Adjacent numbered parcels in seven zoning categories identified by colour."),
    ("resource-scheduling", "Resource scheduling dashboard", "Dense half-day timeline whose task types are identified by colour only."),
]
EXAMPLES = [{"id": i, "title": t, "page": None, "file": f"{i}/index.html", "note": n + " Synthetic data; original design.", "user_facing": True}
            for i, t, n in REAL_WORLD] + [
    {"id": "operations-dashboard", "title": "Regression fixture: operations dashboard (Bootswatch Darkly)", "page": "heldout_darkly_ops",
     "note": "Project-authored page with status tiles, navigation and a chart card; Bootswatch 5.3.8 Darkly theme (MIT)."},
    {"id": "billing-overview", "title": "Regression fixture: billing overview (Bootswatch Lux)", "page": "heldout_lux_billing",
     "note": "Project-authored page with status badges and icons; Bootswatch 5.3.8 Lux theme and Bootstrap Icons (MIT)."},
    {"id": "crowded-status-board", "title": "Regression fixture: crowded status board (controlled infeasibility)", "page": None, "file": "crowded-status-board/index.html",
     "note": "Twelve status tiles in near-identical greys: the hard separation floor between all state pairs cannot be met with the available candidate colours."},
    {"id": "incident-board", "title": "Regression fixture: incident board", "page": None,
     "note": "Project-constructed fixture with inline CSS and colour-coded incident tiles."},
]


def main():
    manifest = themes.load_manifest()
    runtime = {r["file"]: r["sha256"] for r in inventory()["runtime_local_only"].values()}
    index = []
    for ex in EXAMPLES:
        folder = OUT / ex["id"]
        folder.mkdir(parents=True, exist_ok=True)
        files = {}
        if ex["page"]:
            src = HELDOUT / ex["page"]
            spec = json.loads((src / "page.json").read_text())
            asset = manifest["themes"][spec["theme"]]
            css = (themes.assets_directory(manifest) / asset["local_path"]).read_bytes()
            themes.verify_asset(css, asset)
            html = (src / "index.html").read_bytes()
            files = {"index.html": html, "theme.css": css}
            if b"bootstrap-icons.css" in html:
                for f in ("bootstrap-icons.css", "bootstrap-icons.woff2"):
                    data = (SOURCES / "runtime" / f).read_bytes()
                    if sha256(data).hexdigest() != runtime[f]:
                        raise SystemExit(f"runtime checksum mismatch: {f}")
                    files[f"fonts/{f}" if f.endswith(".woff2") else f] = data   # bootstrap-icons.css loads ./fonts/…
        else:
            files = {"index.html": (FIXTURE if ex["id"] == "incident-board" else FIXTURES / ex["file"]).read_bytes()}
        for name, data in files.items():
            (folder / name).parent.mkdir(parents=True, exist_ok=True)
            (folder / name).write_bytes(data)
        groups = []
        meta = FIXTURES / ex["id"] / "task_groups.json"
        if ex.get("user_facing") and meta.is_file():
            groups = json.loads(meta.read_text())
            page_text = files["index.html"].decode().lower()
            for g in groups:                       # verify: every suggested colour is actually painted in the page
                missing = [c for c in g["colors"] if f"background-color:{c}" not in page_text]
                if missing:
                    raise SystemExit(f"{ex['id']}: suggested colours not painted in the page: {missing}")
        index.append({**{k: ex[k] for k in ("id", "title", "note")}, "user_facing": ex.get("user_facing", False), "task_groups": groups,
                      "files": {n: sha256(d).hexdigest() for n, d in sorted(files.items())}})
    (OUT / "examples.json").write_text(json.dumps(index, indent=1) + "\n")
    print("\n".join(f"{e['id']}: {', '.join(e['files'])}" for e in index))


if __name__ == "__main__":
    main()
