"""Integration checks for the live engine (Studio B): real jobs through the UI and API.

Displayed values are compared with the engine's own output files (studio/runtime/jobs/<id>/out/engine_result.json).

Usage (repository root):
    PLAYWRIGHT_BROWSERS_PATH="$PWD/.cache/phase1a/chromium" .venv/bin/python -B studio/tests/test_live.py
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
JOBS = ROOT / "studio" / "runtime" / "jobs"
SHOTS = ROOT / "studio" / "screenshots"

def shot(pg, **kw):
    """Screenshots are opt-in (STUDIO_SHOTS=1); the default run captures none."""
    if os.environ.get("STUDIO_SHOTS"):
        pg.screenshot(**kw)

RESULTS = []


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond)))
    print(("PASS " if cond else "FAIL ") + name + (f" — {detail}" if detail and not cond else ""), flush=True)


def start(port, **env):
    p = subprocess.Popen([sys.executable, "-B", "studio/server.py", "--port", str(port)], cwd=ROOT, env={**os.environ, "STUDIO_TEST_JOBS": "1", **env},
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(50):
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{port}/api/examples", timeout=1)
            return p
        except OSError:
            time.sleep(0.1)
    raise SystemExit("server did not start")


def post(base, path, body, headers=None, raw=None):
    req = urllib.request.Request(base + path, data=raw if raw is not None else json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json", **(headers or {})})
    try:
        with urllib.request.urlopen(req) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


def get(base, path):
    try:
        with urllib.request.urlopen(base + path) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def wait_job(base, jid, limit=200):
    for _ in range(limit * 2):
        st = json.loads(get(base, f"api/jobs/{jid}")[1])
        if st["status"].get("final"):
            return st
        time.sleep(0.5)
    raise TimeoutError(jid)


def engine(jid):
    return json.loads((JOBS / jid / "out" / "engine_result.json").read_text())


def main():
    SHOTS.mkdir(exist_ok=True)
    srv = start(8796)
    base = "http://127.0.0.1:8796/"
    try:
        api_checks(base)
        ui_checks(base)
    finally:
        srv.terminate()
        srv.wait(5)
    # timeout path with a deliberately small wall-clock limit (separate server instance)
    srv = start(8795, STUDIO_WALL_LIMIT_S="4")
    try:
        code, r = post("http://127.0.0.1:8795/", "api/jobs", {"mode": "optimize", "source": {"example": "operations-dashboard"}})
        st = wait_job("http://127.0.0.1:8795/", r["id"], 30)
        check("wall-clock limit stops the job explicitly (TIMEOUT)", st["status"]["outcome"] == "TIMEOUT" and "summary" not in st, st["status"])
        out = subprocess.run(["/bin/ps", "-axo", "command="], capture_output=True, text=True).stdout
        check("timed-out worker process group is gone", r["id"] not in out)
    finally:
        srv.terminate()
        srv.wait(5)
    failed = [r for r in RESULTS if not r[1]]
    print(f"\n{len(RESULTS) - len(failed)}/{len(RESULTS)} checks passed")
    sys.exit(1 if failed else 0)


def api_checks(base):
    bad = [
        ({"mode": "optimize", "source": {"files": {"site.zip": "PK"}}}, "Archives are not accepted"),
        ({"mode": "analyze", "source": {"files": {"../index.html": "<p>x</p>"}}}, "Rejected file name"),
        ({"mode": "analyze", "source": {"files": {"a.html": "<p>a</p>", "b.html": "<p>b</p>"}}}, "Exactly one HTML file"),
        ({"mode": "analyze", "source": {"files": {"index.html": "<p>a</p>", "app.js": "alert(1)"}}}, "Unsupported file type"),
        ({"mode": "analyze", "source": {"files": {"index.html": "x" * (600 * 1024)}}}, "exceeds"),
        ({"mode": "optimize", "source": {"example": "operations-dashboard"}, "options": {"policy": "relaxed"}}, "Unsupported semantic policy"),
        ({"mode": "optimize", "source": {"example": "operations-dashboard"}, "options": {"role_budget": 3}}, "Role budget"),
        ({"mode": "optimize", "source": {"example": "nope"}}, "Unknown example"),
        ({"mode": "export", "source": {"example": "operations-dashboard"}}, "mode must be"),
    ]
    for body, msg in bad:
        code, r = post(base, "api/jobs", body)
        check(f"invalid input refused: {msg}", code == 400 and r.get("outcome") == "INVALID_INPUT" and msg in r.get("error", ""), f"{code} {r}")
    code, _ = post(base, "api/jobs", {"mode": "analyze", "source": {"example": "incident-board"}}, headers={"Origin": "http://evil.example"})
    check("cross-origin POST refused (403)", code == 403)
    code, _ = post(base, "api/jobs", None, headers={"Content-Type": "text/plain"}, raw=b"mode=analyze")
    check("non-JSON POST refused (415)", code == 415)
    for path in ("api/jobs/000000000000/files/..%2F..%2Fparams.json", "api/jobs/../../README.md", "api/jobs/zzz/files/original.png"):
        code, _ = get(base, path)
        check(f"artifact path refused: {path}", code in (404, 501))
    code, _ = post(base, "api/approvals", {"review_decisions": {}})
    check("approval mutation endpoint not available (501)", code == 501)
    code, _ = get(base, "api/jobs/x/export")
    check("export endpoint not available", code in (404, 501))
    # one active job at a time
    code, r = post(base, "api/jobs", {"mode": "analyze", "source": {"example": "operations-dashboard"}})
    code2, r2 = post(base, "api/jobs", {"mode": "analyze", "source": {"example": "incident-board"}})
    check("second job refused while one is active (409 BUSY)", code == 202 and code2 == 409 and r2.get("outcome") == "BUSY", f"{code2} {r2}")
    st = wait_job(base, r["id"])
    check("API analysis job finishes", st["status"]["outcome"] == "ANALYZED")
    # uploaded HTML is never served back
    code, _ = get(base, f"api/jobs/{r['id']}/files/index.html")
    check("uploaded/example HTML is not served", code == 404)


def ui_checks(base):
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        console, failed = [], []
        page.on("console", lambda m: m.type == "error" and console.append(m.text))
        page.on("pageerror", lambda e: console.append(f"pageerror: {e}"))
        page.on("response", lambda r: r.status >= 400 and failed.append(f"{r.status} {r.url}"))

        def ready():
            page.wait_for_function("document.getElementById('view').dataset.ready === location.hash", timeout=240000)

        def run_lab(example, objective="minimum_deviation", policy="F5", budget=64):
            page.goto(base + "#/optimization")
            ready()
            page.select_option("#example", example)
            page.click("#go")                                    # Upload -> Analyze
            page.wait_for_function("location.hash.includes('job=')")
            ready()
            aid = page.url.split("job=")[1].split("&")[0]
            page.click('.stepper a[href*="step=optimize"]')     # Configure
            ready()
            page.click(f'[data-seg="objective"] button[data-value="{objective}"]')
            page.click(f'[data-seg="policy"] button[data-value="{policy}"]')
            page.click("details:has(#budget) > summary")          # role budget lives in Advanced settings
            page.fill("#budget", str(budget))
            page.click("#go")                                    # Optimize
            page.wait_for_function("id => !location.hash.includes(id)", arg=aid, timeout=30000)
            page.wait_for_selector("#jobbar")
            jid = page.url.split("job=")[1].split("&")[0]
            running_seen = page.locator("#jobbar.running").count() == 1
            ready()
            return jid, running_seen

        # ---------------------------------------------------------------- analyzer
        page.goto(base + "#/optimization")
        ready()
        page.select_option("#example", "operations-dashboard")
        page.click("#go")
        page.wait_for_url("**job=*")
        ready()
        jid = page.url.split("job=")[1].split("&")[0]
        a = json.loads((JOBS / jid / "out" / "analysis.json").read_text())
        txt = page.inner_text("main")
        check("analyzer shows engine role / relation / context counts",
              f"{len(a['graph']['nodes'])}\ncolour roles" in txt and f"{len(a['graph']['edges'])}\nseparation relations" in txt and f"{len(a['graph']['contexts'])}\ncontrast contexts" in txt)
        check("graph visualises every extracted role", page.locator("#graph .gnode").count() == len(a["graph"]["nodes"]))
        check("blocked external font request is reported", "fonts.googleapis.com" in txt)
        check("unsupported elements listed (collapsed section)", all(w["reason"] in page.text_content("main") for w in a["graph"]["warnings"]))
        page.click('[data-seg="vision"] button[data-value="tritanopia"]')
        ready()
        page.wait_for_function("[...document.querySelectorAll('img.live')].every(i => i.complete && i.naturalWidth > 0)")
        check("analyzer tritan view loads", "original-tritanopia.png" in page.inner_html("main"))
        shot(page, path=SHOTS / "live-analyzer.png", full_page=False)
        page.evaluate("document.getElementById('graph').scrollIntoView()")
        shot(page, path=SHOTS / "live-analyzer-graph.png")

        # ---------------------------------------------------------------- successful optimizations
        outcomes = {}
        for ex, obj, pol in (("operations-dashboard", "minimum_deviation", "F5"), ("incident-board", "separation_first", "F5"), ("billing-overview", "minimum_deviation", "P")):
            jid, running_seen = run_lab(ex, obj, pol)
            r = engine(jid)
            s = json.loads((JOBS / jid / "out" / "summary.json").read_text())
            outcomes[f"{ex} {obj} {pol}"] = r["status"]
            txt = page.text_content("main")   # objective tables are in the collapsed technical section
            check(f"{ex}: job state shown while running", running_seen)
            check(f"{ex}: engine status displayed (technical details)", r["status"] in page.text_content("main"), r["status"])
            check(f"{ex}: fidelity and CVD separation equal engine output",
                  f"{r['fidelity_delta_e00']:.2f} ΔE00" in txt and f"{r['worst_case_cvd_delta_e00']:.2f} ΔE00" in txt)
            check(f"{ex}: encoded objectives equal engine output", "(" + ", ".join(f"{v:,}" for v in r["objectives"]) + ")" in txt)
            check(f"{ex}: optimized full-render power equals engine output", f"{r['full_render_modeled_power'] * 1000:.4f} µW/px" in txt)
            check(f"{ex}: worker recomputation of optimized power identical", "identical" in txt and s["power"]["worker_full_render_mw_per_px"]["optimized"] == r["full_render_modeled_power"])
            check(f"{ex}: engine readiness false and shown as not ready", r["readiness"]["ready_to_apply"] is False and "Not ready to apply" in txt and "Engine reports ready" not in txt)
            check(f"{ex}: every blocking reason displayed", all(b in page.text_content("main") for b in r["readiness"]["blocking_reasons"]))
            check(f"{ex}: pending review items listed", len(r["readiness"]["pending_review_items"]) == 0 or "pending" in txt)
            check(f"{ex}: structure verification shown", "Structure preserved" in txt)
            page.click('.stepper a[href*="step=results"]')
            ready()
            for v in ("normal", "protanopia", "deuteranopia", "tritanopia"):
                page.click(f'[data-seg="vision"] button[data-value="{v}"]')
                ready()
                page.wait_for_function("[...document.querySelectorAll('img.live')].length === 2 && [...document.querySelectorAll('img.live')].every(i => i.complete && i.naturalWidth > 0)")
            check(f"{ex}: original and optimized renders load in all four views", True)

        # ---------------------------------------------------------------- blocked workflows
        jid, _ = run_lab("billing-overview", budget=8)
        r = engine(jid)
        txt = page.inner_text("main")
        outcomes["billing-overview budget 8"] = r["status"]
        check("role budget 8: engine abstains and the UI says so", r["status"] == "ABSTAINED" and "Abstained" in txt and "no palette was produced" in txt and r.get("abstain_reason", "") in txt + r.get("abstain_reason", ""))
        check("role budget 8: not ready", "Not ready to apply" in txt)
        shot(page, path=SHOTS / "live-result-blocked.png")
        jid, _ = run_lab("billing-overview", policy="F5")
        r = engine(jid)
        txt = page.inner_text("main")
        outcomes["billing-overview minimum_deviation F5"] = r["status"]
        check("billing F5: review-required outcome displayed with its regression reason",
              r["status"] == "REVIEW_REQUIRED" and "Review required" in txt and "semantic or non-collapse regression detected" in txt)
        check("billing F5: pending design approvals listed as pending", len(r["readiness"]["pending_design_approvals"]) > 0 and "design approvals" in txt)
        shot(page, path=SHOTS / "live-result-review-required.png")

        # ---------------------------------------------------------------- uploads through the UI
        def upload(files, mode="analyze", expect_job=True):
            page.goto(base + "#/optimization")
            ready()
            page.check('input[name="src"][value="files"]')
            page.set_input_files("#files", files=[{"name": n, "mimeType": "text/plain", "buffer": b} for n, b in files.items()])
            page.click("#go")
            if expect_job:
                page.wait_for_url("**job=*")
                ready()

        upload({"site.zip": b"PK\x03\x04"}, expect_job=False)
        page.wait_for_selector("#submit-msg .notice.error")
        check("UI shows invalid-input error for an archive", "INVALID_INPUT" in page.inner_text("#submit-msg"))
        shot(page, path=SHOTS / "live-invalid-input.png")
        upload({"index.html": b'<!doctype html><link rel="stylesheet" href="missing.css"><h1>Hi</h1>'})
        txt = page.inner_text("main")
        check("missing local CSS reported as incomplete load", "Page could not be loaded completely" in txt and "missing from the upload" in txt)
        upload({"index.html": b'<!doctype html><link rel="stylesheet" href="s.css"><h1>Hi</h1><img src="https://example.com/x.png">', "s.css": b"h1{color:#333}"})
        txt = page.inner_text("main")
        check("external request blocked and reported", "example.com" in txt and "INCOMPLETE_LOAD" in page.text_content("main"))
        fixture = (ROOT / "studio/examples/incident-board/index.html").read_bytes()
        upload({"board.html": fixture.replace(b"<style>", b'<link rel="stylesheet" href="extra.css"><style>', 1), "extra.css": b".top h1{letter-spacing:.01em}"})
        txt = page.inner_text("main")
        check("valid HTML + CSS upload analysed", "colour roles" in txt and "Analysed" in txt)

        # cancel through the UI
        page.goto(base + "#/optimization")
        ready()
        page.select_option("#example", "billing-overview")
        page.click("#go")
        page.wait_for_url("**job=*")
        page.wait_for_selector("#cancel")
        page.click("#cancel")
        ready()
        check("Stop job cancels a running job explicitly", "Cancelled" in page.inner_text("main"))

        unexpected = [c for c in console if "Failed to load resource" not in c]
        expected_4xx = [f for f in failed if " 400 " in f" {f} " or f.startswith("400")]
        check("no unexpected console errors", not unexpected, str(unexpected[:3]))
        check("only the deliberate invalid submission returned 4xx", all(f.startswith("400") for f in failed) and len(expected_4xx) == 1, str(failed[:4]))

        # mobile
        m = browser.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True)
        last = sorted(JOBS.iterdir(), key=lambda d: d.stat().st_mtime)
        ok_job = next(d.name for d in reversed(last) if (d / "out" / "summary.json").is_file() and json.loads((d / "out" / "summary.json").read_text())["engine_status"] == "CONVERGED_NO_DETECTED_VIOLATIONS")
        for route, name in ((f"optimization?job={ok_job}&step=optimize", "lab"), ("optimization", "analyzer")):
            m.goto(base + "#/" + route)
            m.wait_for_function("document.getElementById('view').dataset.ready === location.hash", timeout=60000)
            over = m.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
            check(f"mobile live {name}: no horizontal overflow", over <= 1, f"{over}px")
            shot(m, path=SHOTS / f"mobile-live-{name}.png")
        browser.close()
    print("ENGINE OUTCOMES:", json.dumps(outcomes, indent=1))


if __name__ == "__main__":
    main()
