"""End-to-end checks for the research studio (Playwright + Chromium from the existing project env).

Expected values are computed here directly from the accepted source artifacts, independently of
studio/web/data, and compared with what the pages display.

Usage (repository root):
    PLAYWRIGHT_BROWSERS_PATH="$PWD/.cache/phase1a/chromium" .venv/bin/python -B studio/tests/test_studio.py
Screenshots are written to studio/screenshots/.
"""

import csv
import os
import hashlib
import json
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
SHOTS = ROOT / "studio" / "screenshots"

def shot(pg, **kw):
    """Screenshots are opt-in (STUDIO_SHOTS=1); the default run captures none."""
    if os.environ.get("STUDIO_SHOTS"):
        pg.screenshot(**kw)

PORT = 8799
BASE = f"http://127.0.0.1:{PORT}/"
RESULTS = []


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond), detail))
    print(("PASS " if cond else "FAIL ") + name + (f" — {detail}" if detail and not cond else ""))


def src_json(p):
    return json.loads((ROOT / p).read_text())


def main():
    SHOTS.mkdir(parents=True, exist_ok=True)
    server = subprocess.Popen([sys.executable, "-B", "studio/server.py", "--port", str(PORT)], cwd=ROOT, env={**os.environ, "STUDIO_TEST_JOBS": "1"},
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(50):
            try:
                urllib.request.urlopen(BASE, timeout=1)
                break
            except OSError:
                time.sleep(0.1)
        run()
    finally:
        server.terminate()
        server.wait(timeout=5)
    failed = [r for r in RESULTS if not r[1]]
    print(f"\n{len(RESULTS) - len(failed)}/{len(RESULTS)} checks passed")
    sys.exit(1 if failed else 0)


def run():
    # ------------------------------------------------------------------ server-level checks
    renders = ROOT / "experiments" / "phase3a" / "renders"
    bad = []
    for f in sorted(renders.glob("*.png")):
        served = urllib.request.urlopen(BASE + "renders/" + f.name).read()
        if hashlib.sha256(served).digest() != hashlib.sha256(f.read_bytes()).digest():
            bad.append(f.name)
    check("all 108 stored renders served byte-identical", len(list(renders.glob("*.png"))) == 108 and not bad, str(bad[:3]))
    for path, code in (("renders/../../README.md", 404), ("renders/nope.png", 404), ("api/optimize", 501), ("../PROJECT_SPEC.md", 404)):
        try:
            urllib.request.urlopen(BASE + path)
            got = 200
        except urllib.error.HTTPError as e:
            got = e.code
        check(f"server refuses {path} ({code})", got == code, f"got {got}")

    # independent expectations from accepted artifacts
    levels = src_json("math13b/results/inputs.json")
    lv, pref, q = levels["levels_raw"], levels["P_REF"], levels["Q"]
    rec = {(r["instance"], r["selection"]): r for r in src_json("experiments/phase3a/results.json")["records"]}
    m5 = {i["id"]: i for i in src_json("triobjective/results/math5_results.json")["instances"]}

    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        page = ctx.new_page()
        console, failed_req = [], []
        page.on("console", lambda m: m.type in ("error", "warning") and console.append(f"{m.type}: {m.text}"))
        page.on("pageerror", lambda e: console.append(f"pageerror: {e}"))
        page.on("response", lambda r: r.status >= 400 and failed_req.append(f"{r.status} {r.url}"))

        def ready(pg=None):
            (pg or page).wait_for_function("document.getElementById('view').dataset.ready === location.hash")
            (pg or page).wait_for_load_state("networkidle")

        def goto(h):
            page.goto(BASE + "#/" + h)
            ready()

        def click(sel):
            page.click(sel)
            ready()

        # ------------------------------------------------------------------ overview
        goto("overview")
        check("overview heading", "stay distinguishable" in page.inner_text("h1"))
        check("overview is concise: four evidence stats, no long findings list", page.locator(".stats .stat").count() == 4 and page.locator("ol.findings li").count() == 0 and len(page.inner_text("main")) < 3500)
        check("primary navigation has exactly four sections", page.locator("nav[aria-label=Primary] a").evaluate_all("els => els.map(e => e.firstChild.textContent.trim())") == ["Overview", "Optimization", "Comparison", "Pareto Explorer"])
        goto("evidence?tab=findings")
        check("research evidence keeps the 12 ledger findings", page.locator("ol.findings li").count() == 12)
        goto("overview")
        check("sidebar marks current route", page.get_attribute('nav a[data-route="overview"]', "aria-current") == "page")
        shot(page, path=SHOTS / "desktop-overview.png")

        # ------------------------------------------------------------------ visual comparison: selectors by clicking
        goto("compare")
        click('[data-seg="theme"] button[data-value="darkly"]')
        click('[data-seg="k"] button[data-value="16"]')
        click('[data-seg="palette"] button[data-value="maximum_separation"]')
        click('[data-seg="vision"] button[data-value="deuteranopia"]')
        page.wait_for_load_state("networkidle")
        imgs = page.locator("figure.render img")
        srcs = [imgs.nth(i).get_attribute("src") for i in range(imgs.count())]
        check("selectors drive the URL", all(s in page.url for s in ("theme=darkly", "k=16", "palette=maximum_separation", "vision=deuteranopia")), page.url)
        check("selected renders match the selection",
              srcs == ["renders/darkly-original-deuteranopia.png", "renders/darkly-16-maximum_separation-deuteranopia.png"], str(srcs))
        page.wait_for_function("[...document.querySelectorAll('figure.render img')].every(i => i.complete && i.naturalWidth === 960)")
        check("both renders decoded at 960 px", True)
        r = rec[("darkly-16", "maximum_separation")]
        table_text = page.inner_text("main table")
        exp = [f"{r['separation_delta_e2000']:.2f}", f"{r['fidelity_weighted_delta_e2000']:.2f}", f"{r['full_mW_per_pixel'] * 1000:.4f}",
               f"{r['approx_mW_per_pixel'] * 1000:.4f}", f"+{r['modeled_percent_change']:.2f}%"]
        check("comparison metrics equal stored render records", all(e in table_text for e in exp), str([e for e in exp if e not in table_text]))
        hexes = page.locator("main table").nth(1).inner_text()
        check("optimized swatches equal stored assignment", all(h in hexes for h in r["metrics"]["assignment"].values()))
        shot(page, path=SHOTS / "desktop-compare.png")

        # every theme x K x palette x vision combination loads its stored renders
        missing = []
        for theme in ("flatly", "darkly", "lux"):
            for k in ("8", "16"):
                for pal in ("minimum_deviation", "maximum_separation", "minimum_power", "balanced"):
                    for v in ("normal", "protanopia", "deuteranopia", "tritanopia"):
                        goto(f"compare?theme={theme}&k={k}&palette={pal}&vision={v}")
                        ok = page.evaluate("[...document.querySelectorAll('figure.render img')].length") == 2
                        if not ok:
                            missing.append((theme, k, pal, v))
        check("all 96 comparison combinations show two stored renders", not missing, str(missing[:3]))

        # ------------------------------------------------------------------ Pareto explorer
        goto("pareto?instance=darkly-8")
        n_exact = len(src_json("math7/state/darkly-8.followup.json")["points"])
        n_coarse = len(src_json("math10/state/darkly-8-coarse.json")["points"])
        n_samp = len(m5["darkly-8"]["front"])
        roles = list(m5["darkly-8"]["original"]["candidate_ids"])
        pts = [(tuple(v), [int(x[1:]) if isinstance(x, str) else x for x in c]) for v, c in src_json("math7/state/darkly-8.followup.json")["points"]]
        pts += [((x["F1_rank"], x["F2_encoded"], x["F3_encoded"]), [int(x["candidate_ids"][r][1:]) for r in roles]) for x in m5["darkly-8"]["front"]]
        reps = {tuple(v) for v in m5["darkly-8"]["representatives"].values()}
        def assign_of(sel):
            return [int(x[1:]) for x in rec[("darkly-8", sel)]["metrics"]["candidate_ids"].values()]
        n_reps = sum(1 for sel in ("minimum_deviation", "maximum_separation", "minimum_power", "balanced")
                     if any(v == tuple(m5["darkly-8"]["representatives"][sel]) and c == assign_of(sel) for v, c in pts))
        got = int(page.get_attribute("#pareto-plot", "data-points"))
        check("darkly-8 plot holds exact + coarse cover + sampled + representatives from checkpoints",
              got == n_exact + n_coarse + n_samp + n_reps, f"{got} vs {n_exact}+{n_coarse}+{n_samp}+{n_reps}")
        click('[data-seg="tol"] button[data-value="fine"]')
        page.wait_for_load_state("networkidle")
        n_fine = len(src_json("math10/state/darkly-8-fine.json")["points"])
        check("tolerance selector switches cover (fine)", "tol=fine" in page.url and int(page.get_attribute("#pareto-plot", "data-points")) == n_exact + n_fine + n_samp + n_reps)
        page.select_option('select[data-k="x"]', "p")
        ready()
        check("axis selector changes horizontal objective", "Modeled power" in page.inner_text("#pareto-plot") and "x=p" in page.url)

        # click a stored point and verify the inspector against source artifacts
        vec = m5["darkly-8"]["representatives"]["maximum_separation"]
        x_val, y_val = vec[2] * pref / q * 1000, lv["darkly-8"][vec[0]]
        pt = page.evaluate(f"document.getElementById('pareto-plot').studioPlot.screenPoint({x_val}, {y_val})")
        page.mouse.click(pt["x"], pt["y"])
        insp = page.inner_text("#inspector")
        check("clicking a point fills the inspector", "Encoded vector" in insp)
        check("clicked point is the maximum-separation representative",
              f"({vec[0]:,}, {vec[1]:,}, {vec[2]:,})" in insp and "pt=" in page.url, insp[:200])
        check("inspector objectives equal source values",
              f"{lv['darkly-8'][vec[0]]:.2f} ΔE00" in insp and f"{vec[1] / 1e6:.2f} ΔE00" in insp and f"{vec[2] * pref / q * 1000:.4f} µW/px" in insp)
        rec_ms = rec[("darkly-8", "maximum_separation")]
        check("inspector palette equals stored render assignment", all(h in insp for h in rec_ms["metrics"]["assignment"].values()))
        check("inspector reports full-render power for rendered point", f"{rec_ms['full_mW_per_pixel'] * 1000:.4f}" in insp)
        dom0 = page.evaluate("document.getElementById('pareto-plot').studioPlot.domain()")
        page.click('[data-zoom="0.7"]')
        dom1 = page.evaluate("document.getElementById('pareto-plot').studioPlot.domain()")
        page.click('[data-zoom="reset"]')
        dom2 = page.evaluate("document.getElementById('pareto-plot').studioPlot.domain()")
        check("zoom in narrows and reset restores the view", (dom1["x"][1] - dom1["x"][0]) < (dom0["x"][1] - dom0["x"][0]) and dom2 == dom0)
        page.mouse.move(pt["x"], pt["y"])
        check("hover shows a tooltip", page.is_visible("#tooltip"))
        shot(page, path=SHOTS / "desktop-pareto.png")

        # non-rendered point: no fabricated render or full-render power
        other = next(v for v, _ in src_json("math7/state/darkly-8.followup.json")["points"] if tuple(v) not in reps)
        goto(f"pareto?instance=darkly-8&pt={other[0]},{other[1]},{other[2]}")
        insp = page.inner_text("#inspector")
        check("non-rendered point states that no render is stored", "No render or full-render power is stored" in insp)
        goto("pareto?instance=darkly-16")
        check("unavailable tolerance is disabled (darkly-16 fine)", page.is_disabled('[data-seg="tol"] button[data-value="fine"]'))
        check("not-attempted sets are listed", "Not attempted" in page.inner_text("main"))
        goto("pareto?instance=flatly-16&tol=medium")
        check("partial cover labelled partial", "partial" in page.inner_text("main table").lower())

        # ------------------------------------------------------------------ results and certificates
        goto("results")
        txt = page.inner_text("main")
        best = {x["method"]: x for x in csv.DictReader(open(ROOT / "benchmarks/results/summary_best_of_seeds.csv"))}
        check("heuristic table shows best-of-seeds optimum from source", f"{best['local_search']['cells_with_optimal_best']} / 108" in txt)
        check("heuristic per-run optimal rate 47.1%", "47.1%" in txt)
        check("results render three plots", page.locator(".plot svg").count() == 3)
        check("negative findings preserved", page.locator("#negative tbody tr").count() >= 20)
        shot(page, path=SHOTS / "desktop-results.png", full_page=True)
        goto("certificates")
        txt = page.inner_text("main")
        m13 = src_json("math13/results/math13_results.json")
        cov = src_json("math13b/results/coverage_results.json")
        n_cert = sum(c["encoded"]["verdict"] == "CERTIFIED_COVERED" for c in cov["covers"])
        check("certificates show 626 / 0", f"{sum(x['checks'] for x in m13['small']):,} / 0" in txt)
        check("certificates show complete darkly-8 set", f"{m13['darkly8']['math7_points']}" in txt and "INFEASIBLE — complete" in txt)
        check("certificates show 13 / 13 covers", f"{n_cert} / {len(cov['covers'])}" in txt and n_cert == 13)
        check("member nondominance shown separately from coverage", "not CP-SAT-checked" in txt)
        shot(page, path=SHOTS / "desktop-certificates.png")

        normal_console, normal_failed = list(console), list(failed_req)
        check("no console errors or warnings in normal use", not normal_console, str(normal_console[:3]))
        check("no failed requests in normal use", not normal_failed, str(normal_failed[:3]))

        # ------------------------------------------------------------------ missing-data handling
        page.route("**/data/pareto/lux-16.json", lambda route: route.fulfill(status=404, body="missing"))
        goto("pareto?instance=lux-16")
        check("missing data file shows an error message", "Data unavailable" in page.inner_text("main"))
        page.unroute("**/data/pareto/lux-16.json")
        goto("pareto?instance=nope-3")
        check("unknown instance handled", "Unknown instance" in page.inner_text("main"))
        goto("compare?theme=flatly&k=32")
        check("unknown candidate size handled", "No stored palette" in page.inner_text("main"))
        page.route("**/renders/lux-8-balanced.png", lambda route: route.fulfill(status=404, body=""))
        goto("compare?theme=lux&k=8&palette=balanced&vision=normal")
        page.wait_for_selector("figure.render .notice.error")
        check("unloadable render replaced by an explicit notice", page.locator("figure.render img").count() == 1)
        check("no uncaught page errors during missing-data tests", not [c for c in console if c.startswith("pageerror")])

        # ------------------------------------------------------------------ mobile
        mctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
        mp = mctx.new_page()
        merr = []
        mp.on("pageerror", lambda e: merr.append(str(e)))
        for h, name in (("overview", "overview"), ("compare?theme=darkly&k=8&palette=balanced&vision=protanopia", "compare"),
                        ("pareto?instance=darkly-8", "pareto"), ("results", "results"), ("certificates", "certificates")):
            mp.goto(BASE + "#/" + h)
            ready(mp)
            overflow = mp.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
            check(f"mobile {name}: no horizontal page overflow", overflow <= 1, f"{overflow}px")
            shot(mp, path=SHOTS / f"mobile-{name}.png")
        check("no page errors on mobile", not merr, str(merr[:2]))
        browser.close()


if __name__ == "__main__":
    main()
