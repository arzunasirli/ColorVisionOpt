"""Regression: the Analyze step failed with "Cannot set properties of null (setting 'innerHTML')" when a job's analysis existed
while the job was still running (the analysis is written before optimization ends). Also covers direct reload and the normal flow.

    PLAYWRIGHT_BROWSERS_PATH="$PWD/.cache/phase1a/chromium" .venv/bin/python -B studio/tests/test_analyze_regression.py
"""
import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
BASE = "http://127.0.0.1:8792/"
RES = []


def check(n, c, d=""):
    RES.append(bool(c))
    print(("PASS " if c else "FAIL ") + n + (f" — {str(d)[:250]}" if d and not c else ""), flush=True)


def api(path, body=None):
    r = urllib.request.Request(BASE + path, data=None if body is None else json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(r).read())


srv = subprocess.Popen([sys.executable, "-B", "studio/server.py", "--port", "8792"], cwd=ROOT, env={**os.environ, "STUDIO_TEST_JOBS": "1"}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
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
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))

        def ready():
            page.wait_for_function("document.getElementById('view').dataset.ready === location.hash", timeout=240000)

        def shown_ok(job_id, label):
            a = json.loads((ROOT / "studio/runtime/jobs" / job_id / "out/analysis.json").read_text())["graph"]
            txt = page.inner_text("main")
            check(f"{label}: no error message", "Data unavailable" not in txt and "Cannot set properties" not in txt, txt[:200])
            check(f"{label}: all {len(a['nodes'])} extracted roles are drawn", page.locator("#graph .gnode").count() == len(a["nodes"]))
            check(f"{label}: role, relation and context counts shown", f"{len(a['nodes'])}\ncolour roles" in txt and f"{len(a['edges'])}\nseparation relations" in txt and f"{len(a['contexts'])}\ncontrast contexts" in txt)

        # 1. the exact failure: Analyze step opened by URL while the optimization job is still running
        jid = api("api/jobs", {"mode": "optimize", "source": {"example": "operations-dashboard"}})["id"]
        deadline = time.time() + 60
        while time.time() < deadline:
            j = api(f"api/jobs/{jid}")
            if j.get("analysis") and not j["status"].get("final"):
                break
            time.sleep(0.05)
        check("precondition: analysis present while the job is still running", j.get("analysis") and not j["status"].get("final"))
        page.goto(BASE + f"#/optimization?job={jid}&step=analyze")
        ready()
        shown_ok(jid, "running job, direct URL")
        while not api(f"api/jobs/{jid}")["status"].get("final"):
            time.sleep(0.3)
        # 2. reload of the finished job
        page.reload()
        ready()
        shown_ok(jid, "finished job, direct reload")
        # 3. normal Upload -> Analyze -> Configure
        page.goto(BASE + "#/optimization")
        ready()
        page.select_option("#example", "incident-board")
        page.click("#go")
        page.wait_for_function("location.hash.includes('job=')")
        ready()
        aid = page.url.split("job=")[1].split("&")[0]
        shown_ok(aid, "Upload -> Analyze")
        page.click('.stepper a[href*="step=optimize"]')
        ready()
        check("Analyze -> Configure works", page.locator("#budget").count() == 1)
        page.go_back()
        ready()
        shown_ok(aid, "Back to Analyze")
        check("no uncaught page errors", not errors, errors[:2])
        b.close()
finally:
    srv.terminate()
    srv.wait(5)
print(f"\n{sum(RES)}/{len(RES)} checks passed")
sys.exit(0 if all(RES) else 1)
