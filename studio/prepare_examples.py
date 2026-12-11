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
FIXTURE = ROOT / "experiments" / "phase5a2_graph_refinement" / "fixtures" / "unseen" / "index.html"

EXAMPLES = [
    {"id": "operations-dashboard", "title": "Operations dashboard (Bootswatch Darkly)", "page": "heldout_darkly_ops",
     "note": "Project-authored page with status tiles, navigation and a chart card; Bootswatch 5.3.8 Darkly theme (MIT)."},
    {"id": "billing-overview", "title": "Billing overview (Bootswatch Lux)", "page": "heldout_lux_billing",
     "note": "Project-authored page with status badges and icons; Bootswatch 5.3.8 Lux theme and Bootstrap Icons (MIT)."},
    {"id": "incident-board", "title": "Incident board (self-contained fixture)", "page": None,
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
            files = {"index.html": FIXTURE.read_bytes()}
        for name, data in files.items():
            (folder / name).parent.mkdir(parents=True, exist_ok=True)
            (folder / name).write_bytes(data)
        index.append({**{k: ex[k] for k in ("id", "title", "note")},
                      "files": {n: sha256(d).hexdigest() for n, d in sorted(files.items())}})
    (OUT / "examples.json").write_text(json.dumps(index, indent=1) + "\n")
    print("\n".join(f"{e['id']}: {', '.join(e['files'])}" for e in index))


if __name__ == "__main__":
    main()
