"""Regression for the lost-colour-group bug (stored job bed237f162cd submitted categorical_groups=[]): the user's browser
workflow on all five bundled examples, with real clicks.

    PLAYWRIGHT_BROWSERS_PATH="$PWD/.cache/phase1a/chromium" .venv/bin/python -B studio/tests/test_categorical_ui.py
"""
import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "experiments"), str(ROOT)]
from experiments.phase5a4_semantic_preservation.semantics import robust, hex_to_srgb  # noqa: E402

JOBS = ROOT / "studio" / "runtime" / "jobs"
BASE = "http://127.0.0.1:8786/"
EXAMPLES = {"resource-scheduling": ["#4c78a8", "#5b8fb9", "#54a24b", "#88a34b", "#e45756", "#b5746a"],
            "metro-route-planner": ["#c8102e", "#3c8d2f", "#8a6d3b", "#d88c1a", "#7a9a2e", "#2b6cb0", "#2f8f8a", "#b04a6e", "#a5662c"],
            "financial-analytics": ["#2f6db5", "#3f7fbf", "#d6604d", "#b8860b", "#c0703a", "#4f8fa6"],
            "network-monitoring": ["#6b9a3a", "#b89a2c", "#a86a3a", "#c78a33", "#7f8f6a"],
            "geographic-explorer": ["#e3a33b", "#d9534f", "#8b6f47", "#5a9e4b", "#a3b44a", "#4a90c2", "#c96b3c"]}
RES = []


def check(n, c, d=""):
    RES.append(bool(c))
    print(("PASS " if c else "FAIL ") + n + (f" — {str(d)[:250]}" if d and not c else ""), flush=True)


def pixels(path, hexes):
    img = np.asarray(Image.open(path).convert("RGB")).reshape(-1, 3)
    return {h: int((img == np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)])).all(axis=1).sum()) for h in hexes}


srv = subprocess.Popen([sys.executable, "-B", "studio/server.py", "--port", "8786"], cwd=ROOT, env={**os.environ, "STUDIO_TEST_JOBS": "1"}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
try:
    for _ in range(50):
        try:
            urllib.request.urlopen(BASE + "api/examples", timeout=1)
            break
        except OSError:
            time.sleep(0.1)
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(viewport={"width": 1440, "height": 900})
        errs, posts = [], []
        page.on("pageerror", lambda e: errs.append(str(e)))
        page.on("request", lambda r: r.method == "POST" and r.url.endswith("/api/jobs") and posts.append(json.loads(r.post_data)))
        ready = lambda: page.wait_for_function("document.getElementById('view').dataset.ready === location.hash", timeout=240000)
        for ex, cols in EXAMPLES.items():
            page.goto(BASE + "#/optimization")
            ready()
            page.select_option("#example", ex)
            page.click("#go")
            page.wait_for_function("location.hash.includes('job=')")
            ready()
            aid = page.url.split("job=")[1].split("&")[0]
            page.click('.stepper a[href*="step=optimize"]')
            ready()
            offered = page.eval_on_selector_all(".colour-opt input", "e => e.map(x => x.dataset.colour)")
            check(f"{ex}: every task colour is offered in the picker", set(cols) <= set(offered), offered)
            for c in cols:
                page.check(f'.colour-opt input[data-colour="{c}"]')
            n_posts = len(posts)
            page.click("#go")                                   # the user's original action: Run without confirming
            page.wait_for_selector("#submit-msg .notice.error")
            check(f"{ex}: ticked but unconfirmed colours block the run with an explanation (no silent drop)",
                  len(posts) == n_posts and "not yet confirmed" in page.inner_text("#submit-msg") and aid in page.url)
            sugg = page.locator(".suggestion").all_inner_texts()
            sug_cols = page.eval_on_selector_all(".suggestion .sw", "e => e.map(x => x.getAttribute('title'))")
            check(f"{ex}: the verified task group is suggested but not applied until confirmed", len(sugg) == 1 and sorted(sug_cols) == sorted(cols) and page.inner_text("#groups").strip() == "")
            if ex == "resource-scheduling":                      # the user's example: confirm the suggestion with one click
                for c in cols:
                    page.uncheck(f'.colour-opt input[data-colour="{c}"]')
                page.click("[data-suggest]")
                gname = page.inner_text(".suggestion strong").split(": ", 1)[1]
            else:                                                # manual selection, as for uploaded interfaces
                gname = "Task colours"
                page.fill("#group-name", gname)
                page.click("#add-group")
            page.click('.stepper a[href*="step=select"]')      # navigate away and back
            ready()
            page.click('.stepper a[href*="step=optimize"]')
            ready()
            check(f"{ex}: confirmed group survives step navigation", gname in page.inner_text("#groups"))
            page.click("#go")
            page.wait_for_function("id => !location.hash.includes(id)", arg=aid, timeout=30000)
            ready()
            oid = page.url.split("job=")[1].split("&")[0]
            check(f"{ex}: request payload carries the confirmed group", posts[-1]["options"]["categorical_groups"] == [{"name": gname, "property": "background-color", "colors": sorted(cols)}])
            job = json.loads(urllib.request.urlopen(BASE + f"api/jobs/{oid}").read())
            check(f"{ex}: backend configuration stores the group", job["params"]["options"]["categorical_groups"][0]["colors"] == sorted(cols))
            r = json.loads((JOBS / oid / "out" / "engine_result.json").read_text())
            s = json.loads((JOBS / oid / "out" / "summary.json").read_text())
            cat = s["categorical"][0]
            reps = {c: cat["colors"][c]["role"] for c in cols}
            edges = {frozenset((e["left"], e["right"])) for e in r["final_graph"]["edges"] if e.get("kind") == "user_confirmed_categorical" and e["critical"]}
            n = len(cols)
            check(f"{ex}: all {n * (n - 1) // 2} confirmed pairs are critical edges in the solved graph",
                  edges == {frozenset((reps[a], reps[b])) for i, a in enumerate(cols) for b in cols[i + 1:]})
            feasible = r["status"] == "CONVERGED_NO_DETECTED_VIOLATIONS" and r["solver"]["certified"]
            new = {c: r["palette"][reps[c]]["hex"].lower() for c in cols} if r.get("palette") else {}
            worst = min(robust(hex_to_srgb(new[a]), hex_to_srgb(new[b])) for i, a in enumerate(cols) for b in cols[i + 1:]) if new else None
            check(f"{ex}: certified feasible result meets the 5 ΔE00 floor on every pair (recomputed: {worst and round(worst, 2)})", feasible and worst >= 5 - 1e-6, r["status"])
            px = pixels(JOBS / oid / "out" / "optimized-render.png", set(new.values()))
            check(f"{ex}: the optimized render actually shows every solved task colour", all(v > 0 for v in px.values()), px)
            changed = [c for c in cols if new[c] != c]
            gone = pixels(JOBS / oid / "out" / "optimized-render.png", changed)
            check(f"{ex}: replaced task colours no longer appear in the optimized render", all(v == 0 for v in gone.values()), gone)
            txt = page.inner_text("main")
            vis = cat["visibility"]
            check(f"{ex}: every confirmed colour keeps its visibility against its real backdrop (min(3:1, original))", vis and all(v["after_ratio"] >= v["floor"] - 1e-6 for v in vis) and all(c["backdrops"] for c in cat["colors"].values()), [(v["color"], round(v["after_ratio"], 2), v["floor"]) for v in vis if v["after_ratio"] < v["floor"]])
            check(f"{ex}: displayed result matches the solution", f"{gname}: worst pair" in txt and "every pair at least 5 ΔE00" in txt and f"{s['fidelity_de00']:.2f} ΔE00" in txt and "no colour became less visible" in txt)
            nchg = len({s["original_roles"][k]["hex"].lower() for k, v in s["palette"].items() if s["original_roles"].get(k) and s["original_roles"][k]["hex"].lower() != v["hex"].lower()})
            check(f"{ex}: changed-colour count and task separation shown as computed", f"Changed colours\n{nchg}" in page.inner_text(".result-metrics") and f"{min(pp['before_de00'] for pp in cat['pairs']):.2f} → {worst:.2f} ΔE00" in page.inner_text(".result-metrics"))
            page.click('.stepper a[href*="step=results"]')
            ready()
            shown = set(page.eval_on_selector_all(".sw", "e => e.map(x => x.getAttribute('title') || '')"))
            check(f"{ex}: compare step lists the solved colours", all(any(h in t.lower() for t in shown) for h in set(new.values()) - set(cols)), sorted(shown)[:6])
            print(f"   {ex}: worst {min(pp['before_de00'] for pp in cat['pairs']):.2f} -> {worst:.2f} ΔE00, deviation {s['fidelity_de00']:.2f}", flush=True)
        check("no page errors", not errs, errs)
        b.close()
finally:
    srv.terminate()
    srv.wait(5)
print(f"\n{sum(RES)}/{len(RES)} checks passed")
sys.exit(0 if all(RES) else 1)
