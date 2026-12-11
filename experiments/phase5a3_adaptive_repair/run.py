"""Phase 5A3 evaluation (300 s budget). Every method's palette is re-audited with the same code on a fresh page.

    OPENBLAS_NUM_THREADS=1 MPLCONFIGDIR=.cache/phase1a/matplotlib PYTHONPATH=src:experiments:. \
      .venv/bin/python -B -m experiments.phase5a3_adaptive_repair.run results [--only-references]
"""
import argparse
import csv
import json
import mimetypes
import os
import signal
from hashlib import sha256
from pathlib import Path
from time import perf_counter
from urllib.parse import urlsplit

import numpy as np
from playwright.sync_api import sync_playwright

from colorvisionopt.color_metrics import delta_e_2000, srgb_to_lab
from experiments import render_themes as themes
from experiments.phase4d_real_interfaces import benchmark as prior, design, render
from experiments.phase4d_real_interfaces.acquire import SOURCES, inventory
from experiments.phase5a_graph_extraction import benchmark as b5
from experiments.phase5a2_graph_refinement import refine as r52, run as run52
from . import audit, capture, model3, repair, verify3

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
A_DIR = ROOT / "experiments/phase5a_graph_extraction/results"
B_DIR = ROOT / "experiments/phase5a2_graph_refinement/results"
REFERENCES = ("dashboard", "shop", "admin")
HELDOUT = ("heldout_lux_billing", "heldout_darkly_ops")
BUDGET = 300.0


# ---------------------------------------------------------------- pages
def heldout_page(browser, name):
    """Offline loader: the page directory, one verified Bootswatch theme, and the pinned Bootstrap Icons runtime files."""
    folder = HERE / "heldout" / name
    spec = json.loads((folder / "page.json").read_text())
    manifest = themes.load_manifest()
    asset = manifest["themes"][spec["theme"]]
    theme_css = (themes.assets_directory(manifest) / asset["local_path"]).read_bytes()
    themes.verify_asset(theme_css, asset)
    runtime = {r["file"]: r["sha256"] for r in inventory()["runtime_local_only"].values()}
    files = {"theme.css": theme_css}
    for f in ("bootstrap-icons.css", "bootstrap-icons.woff2"):
        data = (SOURCES / "runtime" / f).read_bytes()
        if sha256(data).hexdigest() != runtime[f]:
            raise ValueError(f"runtime checksum mismatch: {f}")
        files[f] = data
    context = browser.new_context(**{**themes.SETTINGS, "viewport": design.VIEWPORT})
    blocked = []

    def route(r):
        url = urlsplit(r.request.url)
        name_ = url.path.rsplit("/", 1)[-1] or "index.html"
        if url.hostname != "cvo-heldout.test":
            blocked.append(r.request.url)
            return r.abort()
        if name_ in files:
            return r.fulfill(body=files[name_], content_type=mimetypes.guess_type(name_)[0] or "application/octet-stream")
        path = (folder / name_).resolve()
        if path.parent != folder or not path.is_file() or name_ in ("annotation.json", "page.json"):
            blocked.append(r.request.url)
            return r.abort()
        return r.fulfill(body=path.read_bytes(), content_type=mimetypes.guess_type(name_)[0] or "text/html")

    context.route("**/*", route)
    page = context.new_page()
    page.goto("https://cvo-heldout.test/index.html", wait_until="networkidle", timeout=15000)
    page.evaluate("document.fonts.ready.then(() => true)")
    fonts = [u for u in blocked if urlsplit(u).hostname in ("fonts.googleapis.com", "fonts.gstatic.com")]
    if len(fonts) != len(blocked):             # web-font imports fall back to local fonts, as in the accepted dashboard loader
        raise ValueError(f"held-out page requested blocked resources: {blocked}")
    return context, page


def open_page(browser, key):
    return heldout_page(browser, key) if key.startswith("heldout") else run52.open_page(browser, key)


def reference(key):
    """Annotations are read only here, after a method has produced its palette."""
    if not key.startswith("heldout"):
        return b5.reference_config(key)
    a = json.loads((HERE / "heldout" / key / "annotation.json").read_text())
    return {"roles": {r: design.role(s, p) for r, (s, p) in a["roles"].items()},
            "contexts": [design.context(c["id"], c["selector"], c["foreground"], c["background"], c["minimum_ratio"]) for c in a["contexts"]],
            "edges": [tuple(e) for e in a["edges"]]}


# ---------------------------------------------------------------- common measurements
def paint_fingerprint(records):
    out = {}
    for r in records:
        if r["issues"] or r["ratio"] is None:
            continue
        out[r["path"]] = r
    return out


def displayed(rec, obs):
    rgb, a = verify3.parse(obs["fg"])
    bg = np.ones(3)
    for layer in obs["layers"]:
        c, al = verify3.parse(layer["color"])
        bg = al * c + (1 - al) * bg
    return rgb * a + bg * (1 - a), bg


def measure_state(page, empty_graph):
    _, obs, unsupported, scope = capture.capture(page)
    recs = verify3.analyze(obs, empty_graph)
    by_path = {o["path"]: o for o in obs}
    shown = {r["path"]: displayed(r, by_path[r["path"]]) for r in recs if not r["issues"] and r["ratio"] is not None}
    bad = verify3.failing(recs)
    return {"detected": sorted({r["path"] for r in bad}), "supported": sum(not r["issues"] for r in recs),
            "unsupported": sum(bool(r["issues"]) for r in recs) + len(unsupported), "shown": shown, "positions": scope["positions"]}


def change(before, after):
    common = sorted(set(before["shown"]) & set(after["shown"]))
    if not common:
        return None
    d = [float(delta_e_2000(srgb_to_lab(before["shown"][p][i]), srgb_to_lab(after["shown"][p][i]))) for p in common for i in (0, 1)]
    return float(np.mean(d))


def evaluate_css(browser, key, label, apply, extra=None):
    """Fresh page; apply a method's paint; audit with shared code."""
    ctx, page = open_page(browser, key)
    empty = {"nodes": {}, "edges": [], "contexts": []}
    page.screenshot(**render.SCREENSHOT)          # warm-up: Playwright's caret hiding adds style="" to inputs once
    signature = render.signature(page)
    before = measure_state(page, empty)
    if apply is not None:
        apply(page)
    after = measure_state(page, empty)
    ref = reference(key)
    a = audit.audit(page, ref)
    image = render.read_rgb(page.screenshot(**render.SCREENSHOT))
    model3.reset(page)
    structure = render.signature(page) == signature
    ctx.close()
    row = {"interface": key, "condition": label, "corrected_failed": len(a["corrected"]["failed"]),
           "corrected_unsupported": len(a["corrected"]["unsupported"]), "corrected_passed": len(a["corrected"]["passed"]),
           "corrected_failed_ids": a["corrected"]["failed"], "corrected_unsupported_ids": a["corrected"]["unsupported"],
           "legacy_failed": len(a["legacy"]["failed_wcag"]) if a["legacy"].get("failed_wcag") is not None else None,
           "legacy_failed_ids": a["legacy"].get("failed_wcag"), "legacy_status": a["legacy"]["status"],
           "reference_cvd_worst_corrected": a["corrected_edges"].get("raw_worst"),
           "reference_critical_corrected": len(a["corrected_edges"].get("critical_violations", [])) if a["corrected_edges"]["status"] == "evaluated" else None,
           "render_detected_violations": len(after["detected"]), "render_detected_original": len(before["detected"]),
           "new_render_violations": len(set(after["detected"]) - set(before["detected"])),
           "render_supported": after["supported"], "render_unsupported": after["unsupported"], "scroll_positions": len(after["positions"]),
           "mean_rendered_delta_e00_change": change(before, after) if apply else 0.0,
           "full_render_modeled_power_uW_px": render.render_power(image) * 1e6,
           "structure_preserved": structure}
    row.update(extra or {})
    return row, a


def css_applier(path):
    text = Path(path).read_text()
    return lambda page: model3.apply_css(page, text)


def manual_applier(key):
    if key == "dashboard":
        sel = json.loads((ROOT / "triobjective/results/math5_selected_palettes.json").read_text())["palettes"]["flatly-8"]["maximum_separation"]
        palette = {r: tuple(bytes.fromhex(v[1:])) for r, v in sel["assignment_hex"].items()}
        return lambda page: (themes.screenshot(page, palette), page.wait_for_timeout(200))
    solve = json.loads((ROOT / f"experiments/phase4d_real_interfaces/results/solves/{key}-8.json").read_text())
    palette = {r: tuple(bytes.fromhex(v[1:])) for r, v in solve["representatives"]["maximum_separation"]["hex"].items()}
    return lambda page: render.paint(page, design.INTERFACES[key]["roles"], palette)


# ---------------------------------------------------------------- method runs on a page
def graph_match(browser, key, graph):
    if graph is None:
        return {}
    ctx, page = open_page(browser, key)
    try:
        m = b5.match_graph(page, graph, reference(key))
    finally:
        ctx.close()
    return {f"{n}_{f}": m[n][f] for n in ("role_matching", "separation", "contrast") for f in ("precision", "recall", "f1")}


def run_5a3(browser, key, dest, deadline, **kw):
    ctx, page = open_page(browser, key)
    t0 = perf_counter()
    try:
        res = repair.repair_page(page, dest, None, deadline, **kw)
    finally:
        ctx.close()
    info = {"status": res["status"], "iterations": res["iterations"], "added_constraints": res["added_constraint_count"],
            "generic_edges": len(res["generic_edges_added"]), "quarantined": len(res["quarantined_contexts"]),
            "expanded_roles": len({x["role"] for x in res.get("domain_log") or [] if "role" in x}),
            "rgba_roles_changed": len(res.get("design_property_changes") or []), "method_wall_s": perf_counter() - t0,
            "solver_s": sum(h.get("solve_s", 0) for h in res["history"]), "abstain_reason": res.get("abstain_reason"),
            "preserved": res["preserved_constraints_still_present"], "own_graph_cvd": res.get("worst_case_cvd_delta_e00"),
            "coverage": res.get("optimized_pixel_coverage")}
    prior.save(dest / "evaluation_detail.json", {"review": res.get("review"), "quarantined": res["quarantined_contexts"],
                                                 "domain_log": res.get("domain_log"), "design_property_changes": res.get("design_property_changes"),
                                                 "generic_edges": res["generic_edges_added"], "history": res["history"]})
    return (dest / "override.css") if res.get("palette") else None, info, res["final_graph"]


def run_5a2(browser, key, dest, deadline):
    ctx, page = open_page(browser, key)
    t0 = perf_counter()
    try:
        res = r52.refine_page(page, dest, None, "eager", deadline)
    finally:
        ctx.close()
    return (dest / "override.css") if res.get("palette") else None, {"status": res["status"], "method_wall_s": perf_counter() - t0,
                                                                      "abstain_reason": res.get("abstain_reason")}, res["final_graph"]


def run_5a(browser, key, dest, deadline):
    ctx, page = open_page(browser, key)
    t0 = perf_counter()
    try:
        stats = b5.process(page, dest, None, deadline)
    finally:
        ctx.close()
    opt = stats["optimization"]
    graph = json.loads((dest / "graph.json").read_text())
    return (dest / "override.css") if opt.get("point") else None, {"status": opt.get("status"), "method_wall_s": perf_counter() - t0,
                                                                    "abstain_reason": opt.get("reason")}, graph


def timeout(_s, _f):
    raise TimeoutError("Phase 5A3 reached its 300-second budget")


def main():
    wall = perf_counter()
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    p.add_argument("--only-references", action="store_true")
    args = p.parse_args()
    out = args.output.resolve()
    if out.exists() and any(out.iterdir()):
        p.error("Use an empty output path")
    os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", str(themes.BROWSER_CACHE))
    signal.signal(signal.SIGALRM, timeout)
    signal.setitimer(signal.ITIMER_REAL, BUDGET)
    rows, audits, error = [], {}, None
    deadline = wall + BUDGET - 15

    def record(row, a):
        rows.append(row)
        audits[f'{row["interface"]}/{row["condition"]}'] = a
        print(f'{perf_counter() - wall:6.1f}s {row["interface"]:22} {row["condition"]:26} corrected_failed={row["corrected_failed"]} '
              f'unsupported={row["corrected_unsupported"]} legacy={row["legacy_failed"]} detected={row["render_detected_violations"]} '
              f'new={row["new_render_violations"]} status={row.get("status")}', flush=True)

    try:
        with sync_playwright() as pw:
            browser, info = prior.browser_session(pw)
            def method(key, label, fn, match=True, **kw):
                css, inf, graph = fn(browser, key, out / key / label, deadline, **kw)
                if match:
                    inf.update(graph_match(browser, key, graph))
                if css:
                    record(*evaluate_css(browser, key, label, css_applier(css), inf))
                else:
                    rows.append({"interface": key, "condition": label, **inf})
                    print(key, label, inf["status"], inf.get("abstain_reason"), flush=True)

            keys = (() if args.only_references else HELDOUT) + REFERENCES
            for key in keys:                          # held-out interfaces first, so the budget protects them
                record(*evaluate_css(browser, key, "original", None))
                if key.startswith("heldout"):
                    method(key, "A_phase5a", run_5a)
                    method(key, "B_phase5a2_v13", run_5a2)
                else:
                    record(*evaluate_css(browser, key, "A_phase5a" + ("_manual_edge" if key == "shop" else ""),
                                         css_applier(A_DIR / key / "override.css"), {"status": "OPTIMAL"}))
                    record(*evaluate_css(browser, key, "B_phase5a2_v13" + ("_human_edge" if key == "shop" else ""),
                                         css_applier(B_DIR / key / ("C_eager" if key == "shop" else "B_eager") / "override.css")))
                    record(*evaluate_css(browser, key, "D_accepted_manual_graph", manual_applier(key), {"status": "accepted"}))
                method(key, "E_phase5a3", run_5a3)
                method(key, "E_phase5a3_min_deviation", run_5a3, match=False, order=(2, 1, 3))
                if key == "admin":
                    method(key, "E_phase5a3_no_adaptive", run_5a3, match=False, adaptive=False)
                if key == "shop":
                    method(key, "E_phase5a3_no_generic_edges", run_5a3, match=False, generic_edges=False)
            browser.close()
    except Exception as exc:  # noqa: BLE001 - recorded, never hidden
        error = repr(exc)
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        out.mkdir(parents=True, exist_ok=True)
        fields = list(dict.fromkeys(k for r in rows for k in r))
        with (out / "comparison.csv").open("w", newline="") as s:
            w = csv.DictWriter(s, fieldnames=fields, lineterminator="\n")
            w.writeheader()
            w.writerows([{k: json.dumps(v) if isinstance(v, (list, dict)) else v for k, v in r.items()} for r in rows])
        prior.save(out / "comparison.json", rows)
        prior.save(out / "audits.json", audits)
        prior.save(out / "receipt.json", {"elapsed_s": perf_counter() - wall, "budget_s": BUDGET, "error": error, "rows": len(rows),
                                          "rules_sha256": sha256((HERE / "RULES.md").read_bytes()).hexdigest() if (HERE / "RULES.md").exists() else None,
                                          "implementation_sha256": sha256(b"".join((HERE / f).read_bytes() for f in
                                              ("inspect3.js", "capture.py", "verify3.py", "edges.py", "model3.py", "repair.py"))).hexdigest()})
    print("elapsed", round(perf_counter() - wall, 1), "error", error)


if __name__ == "__main__":
    main()
