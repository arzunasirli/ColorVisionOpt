"""Focused checks for the final product pass (Studio D): navigation, stale-view protection, bounded zoom, keyboard
inspection, vector-and-assignment matching, the step-by-step Optimization flow and review-group filtering.

Usage (repository root):
    PLAYWRIGHT_BROWSERS_PATH="$PWD/.cache/phase1a/chromium" .venv/bin/python -B studio/tests/test_final.py
No screenshots are written.
"""

import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
WEB = ROOT / "studio" / "web" / "data"
PORT = 8793
BASE = f"http://127.0.0.1:{PORT}/"
RESULTS = []


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond)))
    print(("PASS " if cond else "FAIL ") + name + (f" — {str(detail)[:300]}" if detail and not cond else ""), flush=True)


def api(path, body=None):
    r = urllib.request.Request(BASE + path, data=None if body is None else json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(r) as resp:
            return resp.status, json.loads(resp.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


def expected_points(inst):
    """Plot points the explorer must hold by default, computed from the prepared data and the stored renders."""
    d = json.loads((WEB / "pareto" / f"{inst}.json").read_text())
    sels = json.loads((WEB / "palettes.json").read_text())["instances"][inst]["selections"]
    tol = next(t for t in ("coarse", "medium", "fine") if any(s["id"] == f"cover-{t}" for s in d["sets"]))
    shown = [s for s in d["sets"] if s["id"] in ("exact", "sampled", f"cover-{tol}")]
    both, vec_only, seen = 0, 0, set()
    for s in d["sets"]:
        for p in s["points"]:
            k = (tuple(p["v"]), tuple(p["c"]))
            if k in seen:
                continue
            seen.add(k)
            hit = [n for n, x in sels.items() if tuple(x["encoded"]) == tuple(p["v"])]
            if any([int(c[1:]) for c in sels[n]["candidate_ids"]] == p["c"] for n in hit):
                both += 1
            elif hit:
                vec_only += 1
    return sum(len(s["points"]) for s in shown) + both, vec_only


def main():
    srv = subprocess.Popen([sys.executable, "-B", "studio/server.py", "--port", str(PORT)], cwd=ROOT, env={**os.environ, "STUDIO_TEST_JOBS": "1"}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(50):
            try:
                urllib.request.urlopen(BASE + "api/examples", timeout=1)
                break
            except OSError:
                time.sleep(0.1)
        run()
    finally:
        srv.terminate()
        srv.wait(5)
    failed = [r for r in RESULTS if not r[1]]
    print(f"\n{len(RESULTS) - len(failed)}/{len(RESULTS)} checks passed")
    sys.exit(1 if failed else 0)


def run():
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        console = []
        page.on("console", lambda m: m.type == "error" and "Failed to load resource" not in m.text and console.append(m.text))
        page.on("pageerror", lambda e: console.append(str(e)))

        def ready(timeout=240000):
            page.wait_for_function("document.getElementById('view').dataset.ready === location.hash", timeout=timeout)

        def goto(h):
            page.goto(BASE + "#/" + h)
            ready()

        # ---------------------------------------------------------------- navigation
        goto("overview")
        links = page.locator("nav[aria-label=Primary] a").evaluate_all("els => els.map(e => [e.firstChild.textContent.trim(), e.getAttribute('href')])")
        check("exactly four primary sections", links == [["Overview", "#/overview"], ["Optimization", "#/optimization"], ["Comparison", "#/compare"], ["Pareto Explorer", "#/pareto"]], links)
        check("research evidence is a separate secondary link", page.locator(".evidence-link").count() == 1)
        for old, new in (("lab", "#/optimization"), ("analyze", "#/optimization"), ("results", "#/evidence?tab=results"), ("certificates", "#/evidence?tab=certificates")):
            goto(old)
            check(f"legacy route #/{old} resolves to {new}", page.evaluate("location.hash").startswith(new), page.evaluate("location.hash"))
        goto("evidence?tab=results")
        check("evidence keeps results, negative findings and external evidence", page.locator("#negative tbody tr").count() >= 20 and "Human dissimilarity" in page.inner_text("main"))
        goto("evidence?tab=certificates")
        check("evidence keeps the certificates", "Complete Pareto set: Darkly" in page.inner_text("main"))
        for route, tag_text in (("compare", "Precomputed"), ("pareto", "Precomputed"), ("optimization", "Live engine")):
            goto(route)
            check(f"{route}: precomputed vs live is labelled", tag_text in page.inner_text("h1"), page.inner_text("h1"))

        # ---------------------------------------------------------------- stale asynchronous views cannot overwrite the active view
        held = []
        page.route("**/data/pareto/lux-16.json", lambda route: held.append(route))
        page.goto(BASE + "#/pareto?instance=lux-16")
        page.wait_for_function("window.__x = 1; true")
        deadline = time.time() + 10
        while not held and time.time() < deadline:
            page.wait_for_timeout(50)
        page.evaluate("location.hash = '#/overview'")
        ready()
        held[0].continue_()
        page.wait_for_timeout(1500)
        check("a late response from a previous view does not overwrite the active view", "stay distinguishable" in page.inner_text("h1") and page.locator("#pareto-plot").count() == 0)
        page.unroute("**/data/pareto/lux-16.json")

        # ---------------------------------------------------------------- Pareto: matching, bounded zoom, keyboard
        for inst in ("darkly-8", "flatly-8", "lux-8", "flatly-16", "darkly-16", "lux-16"):
            goto(f"pareto?instance={inst}")
            want, decoys = expected_points(inst)
            got = int(page.get_attribute("#pareto-plot", "data-points"))
            check(f"{inst}: rendered palettes matched by vector and assignment ({decoys} vector-only decoys)", got == want, f"{got} vs {want}")
        goto("pareto?instance=darkly-8")
        dom0 = page.evaluate("document.getElementById('pareto-plot').studioPlot.domain()")
        for _ in range(60):
            page.evaluate("document.getElementById('pareto-plot').studioPlot.zoom(0.7)")
        z = page.evaluate("document.getElementById('pareto-plot').studioPlot.domain()")
        span0, span = dom0["x"][1] - dom0["x"][0], z["x"][1] - z["x"][0]
        check("zoom-in is bounded at 2% of the data extent", 0.0199 * span0 <= span <= 0.0201 * span0, (span, span0))
        for _ in range(60):
            page.evaluate("document.getElementById('pareto-plot').studioPlot.zoom(1.4)")
        z = page.evaluate("document.getElementById('pareto-plot').studioPlot.domain()")
        check("zoom-out never exceeds the data extent", z == dom0 or (abs(z["x"][0] - dom0["x"][0]) < 1e-9 and abs(z["y"][1] - dom0["y"][1]) < 1e-9), z)
        for _ in range(8):
            page.evaluate("document.getElementById('pareto-plot').studioPlot.zoom(0.5)")
        box = page.locator("#pareto-plot svg").bounding_box()
        page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
        page.mouse.down()
        page.mouse.move(box["x"] + box["width"] / 2 + 3000, box["y"] + box["height"] / 2 - 3000, steps=5)
        page.mouse.up()
        z = page.evaluate("document.getElementById('pareto-plot').studioPlot.domain()")
        check("panning is clamped to the data extent", z["x"][0] >= dom0["x"][0] - 1e-9 and z["x"][1] <= dom0["x"][1] + 1e-9 and z["y"][0] >= dom0["y"][0] - 1e-9 and z["y"][1] <= dom0["y"][1] + 1e-9, z)
        page.click('[data-zoom="reset"]')
        page.focus("#pareto-plot svg")
        check("the plot is keyboard focusable", page.evaluate("document.activeElement.tagName.toLowerCase() === 'svg'"))
        page.keyboard.press("ArrowRight")
        f1 = page.evaluate("document.getElementById('pareto-plot').studioPlot.focused()")
        live = page.inner_text("#pareto-plot [role=status]")
        check("arrow keys move point focus and announce its objectives", f1 is not None and "Separation" in live and "Power" in live, live)
        for _ in range(12):
            page.keyboard.press("ArrowRight")
        fm = page.evaluate("document.getElementById('pareto-plot').studioPlot.focused()")
        page.keyboard.press("ArrowUp")
        f2 = page.evaluate("document.getElementById('pareto-plot').studioPlot.focused()")
        check("focus moves along x, and up/down also yield focused points", fm is not None and fm["x"] > f1["x"] and f2 is not None)
        page.keyboard.press("Enter")
        insp = page.inner_text("#inspector")
        check("Enter inspects the focused point (objectives, palette, URL)", "Encoded vector" in insp and "pt=" in page.url and f"({', '.join(f'{v:,}' for v in f2['raw']['v'])})" in insp, insp[:160])
        page.keyboard.press("+")
        z = page.evaluate("document.getElementById('pareto-plot').studioPlot.domain()")
        check("+ zooms and 0 resets from the keyboard", (z["x"][1] - z["x"][0]) < span0)
        page.keyboard.press("0")
        check("0 restores the full view and clears focus", page.evaluate("document.getElementById('pareto-plot').studioPlot.domain()") == dom0 and page.evaluate("document.getElementById('pareto-plot').studioPlot.focused()") is None)

        # ---------------------------------------------------------------- Optimization: step-by-step flow with real jobs
        code, r = api("api/jobs", {"mode": "optimize", "source_job": "000000000000"})
        check("unknown source job refused (404)", code == 404, r)
        goto("optimization")
        check("no job yet: only Upload is available", page.locator(".stepper li a").count() == 1 and page.locator(".stepper .off").count() == 2)
        page.select_option("#example", "crowded-status-board")
        page.click("#go")
        page.wait_for_function("location.hash.includes('job=')")
        ready()
        a_id = page.url.split("job=")[1].split("&")[0]
        check("Select step shows the analysis result after upload", "step=select" in page.url and page.locator("#graph .gnode").count() > 0 and "unsupported or flagged" in page.inner_text("main"))
        check("only Select and Optimize are enabled after analysis", page.locator(".stepper li a").count() == 2 and page.locator(".stepper .off").count() == 1)
        code, r = api("api/jobs", {"mode": "optimize", "source_job": a_id, "parent": a_id})
        check("parent and source_job together are refused", code == 400, r)
        page.click('.stepper a[href*="step=optimize"]')
        ready()
        check("defaults are minimum design deviation and F5, explained in plain English", page.get_attribute('[data-seg="objective"] button[data-value="minimum_deviation"]', "aria-pressed") == "true" and page.get_attribute('[data-seg="policy"] button[data-value="F5"]', "aria-pressed") == "true" and "Change colours as little as possible" in page.inner_text("main") and "at least 5 ΔE00 apart" in page.inner_text("main"))
        check("Configure shows the engine-supported strategy only", page.locator('[data-seg="objective"] button').count() == 2 and page.locator('[data-seg="policy"] button').count() == 2 and "Minimum-power and balanced" in page.text_content("main"))
        page.click("#go")
        page.wait_for_function("id => !location.hash.includes(id)", arg=a_id, timeout=30000)
        ready()
        o_id = page.url.split("job=")[1].split("&")[0]
        code, job = api(f"api/jobs/{o_id}")
        check("the optimization reuses the analysed source without re-upload", job["params"]["source_job"] == a_id and job["params"]["label"] == api(f"api/jobs/{a_id}")[1]["params"]["label"])
        check("all three steps are enabled after optimization", page.locator(".stepper li a").count() == 3 and page.locator(".stepper .off").count() == 0)
        check("Results show engine status and readiness", "Review required" in page.inner_text("main") and "Not ready to apply" in page.inner_text("#readiness"))
        page.click('.stepper a[href*="step=results"]')
        ready()
        check("Results shows both renders with the live metrics", page.locator("img.live").count() == 2 and "Results" in page.inner_text("#panel h2") and "Design deviation" in page.inner_text(".result-metrics"))

        # ---------------------------------------------------------------- Review-group filtering
        page.click('.stepper a[href*="step=results"]')
        ready()
        count = lambda: page.inner_text("#f-count")
        check("review lists every group before filtering", count() == "Showing 66 of 66 groups", count())
        gid = page.locator(".rv[data-cat]").first.get_attribute("data-gid")
        page.fill("#f-q", gid)
        check("search narrows the groups", count() == "Showing 1 of 66 groups", count())
        page.fill("#f-q", "")
        page.select_option("#f-status", "deferred")
        check("status filter shows no deferred groups before any decision", count() == "Showing 0 of 66 groups", count())
        page.select_option("#f-status", "pending")
        page.select_option("#f-cat", "P1_STATE_BELOW_FLOOR")
        page.check("#f-enf")
        check("category, status and enforceable filters combine", count() == "Showing 66 of 66 groups", count())
        first = page.locator(".rv[data-cat]").first
        check("review row shows original and optimized swatches and the element selector from the engine", first.locator(".sw").count() >= 2 and first.locator(".role-preview code").count() >= 1 and "selector not recorded" not in first.inner_text())
        check("review row shows evidence and whether the item is enforceable", "Hard relation" in first.inner_text())
        check("raw group and item IDs are inside collapsed technical details", gid not in first.locator(".rv-main > .rv-head, .rv-roles").all_inner_texts().__str__() and first.locator("details.technical").first.get_attribute("open") is None)
        check("remaining decisions are counted and explained", "66 of 66 review items still need a decision" in page.inner_text("#review-left") and "Accept" in page.inner_text("main") and "Defer" in page.inner_text("main"))
        page.select_option("#f-status", "")
        page.click("#show-unresolved")
        check("'Show unresolved' filters to pending items", page.input_value("#f-status") == "pending" and count() == "Showing 66 of 66 groups")
        page.select_option('select[data-level="category"][data-key="P1_STATE_BELOW_FLOOR"]', "accept")
        page.fill("#f-q", "zzz-no-match")
        check("hidden rows are really hidden", page.locator(".rv[data-cat]:visible").count() == 0)
        page.fill("#f-q", "")
        check("decisions survive filtering", page.input_value('select[data-level="category"][data-key="P1_STATE_BELOW_FLOOR"]') == "accept")
        page.click('.stepper a[href*="step=results"]')
        ready()
        check("pending/regression result is amber, not red or green-ready", page.locator(".readiness.pending").count() == 1 and page.locator(".result-hero .banner.warn").count() == 1 and page.locator(".readiness.ok, .readiness.blocked").count() == 0)
        check("the next step is a clear button pointing at the unresolved decisions", page.locator("button.primary", has_text="Resolve 66 required review items").count() == 1)
        check("job id and status code are not in the main view", o_id not in page.inner_text("#jobbar") and "REVIEW_REQUIRED" not in page.inner_text("main") and page.locator("details.tech").first.get_attribute("open") is None)
        check("sidebar subtitle reads Color Optimization Studio", page.inner_text(".brand-sub") == "Color Optimization Studio")
        # success vs pending vs failure, on real engine results
        def wait_job(jid):
            for _ in range(400):
                code, j = api(f"api/jobs/{jid}")
                if j["status"].get("final"):
                    return j
                time.sleep(0.5)
        ok = wait_job(api("api/jobs", {"mode": "optimize", "source": {"example": "operations-dashboard"}})[1]["id"])
        page.goto(BASE + f"#/optimization?job={ok['id']}&step=results")
        ready()
        check("a converged result is shown green as a success while decisions stay pending (amber)", page.locator(".banner.good", has_text="Optimization succeeded").count() == 1 and page.locator(".readiness.pending").count() == 1 and page.locator(".tag.warn", has_text="Not ready to apply").count() == 1)
        check("the engine's success is a green job state", page.locator("#jobbar .tag.good").count() == 1)
        bad = wait_job(api("api/jobs", {"mode": "optimize", "parent": o_id, "review": {"category_decisions": {"P1_STATE_BELOW_FLOOR": "accept"}}})[1]["id"])
        page.goto(BASE + f"#/optimization?job={bad['id']}&step=results")
        ready()
        check("an infeasible result is red", bad["status"]["outcome"] == "INFEASIBLE" and page.locator(".banner.bad", has_text="infeasible").count() == 1 and page.locator(".readiness.blocked").count() == 1 and page.locator("#jobbar .tag.bad").count() == 1)
        page.goto(BASE + "#/optimization")
        ready()
        check("job history is collapsed by default and hides test jobs", page.locator("details", has=page.locator("#recent")).get_attribute("open") is None)
        page.evaluate("document.querySelector('details:has(#recent) summary').click()")
        page.wait_for_function("document.querySelector('#recent').textContent.trim().length > 0")
        mine = {a_id, o_id, ok["id"], bad["id"]}
        listed = {j["id"] for j in api("api/jobs")[1]}
        check("this run's test jobs are not listed in the user history", not (mine & listed) and all(i not in page.inner_text("#recent") for i in mine), listed)
        # a real (non-test) job does appear in history: second server without the test marker
        env = {k: v for k, v in __import__("os").environ.items() if k != "STUDIO_TEST_JOBS"}
        s2 = subprocess.Popen([sys.executable, "-B", "studio/server.py", "--port", "8791"], cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            for _ in range(50):
                try:
                    urllib.request.urlopen("http://127.0.0.1:8791/api/examples", timeout=1)
                    break
                except OSError:
                    time.sleep(0.1)
            r = urllib.request.Request("http://127.0.0.1:8791/api/jobs", data=json.dumps({"mode": "analyze", "source": {"example": "incident-board"}}).encode(), headers={"Content-Type": "application/json"})
            real = json.loads(urllib.request.urlopen(r).read())["id"]
            for _ in range(60):
                lst = json.loads(urllib.request.urlopen("http://127.0.0.1:8791/api/jobs").read())
                if any(j["id"] == real and j["status"].get("final") for j in lst):
                    break
                time.sleep(0.5)
            check("a normal (non-test) job does appear in the user history", real in [j["id"] for j in lst] and not (mine & {j["id"] for j in lst}))
        finally:
            s2.terminate()
            s2.wait(5)
        check("they remain reachable for diagnostics", mine <= {j["id"] for j in api("api/jobs?include_test=1")[1]})
        check("no unexpected console errors", not console, console[:3])
        browser.close()


if __name__ == "__main__":
    main()
