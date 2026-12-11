"""Focused checks for user-confirmed categorical colour groups (separate from the frozen research experiments).

    PLAYWRIGHT_BROWSERS_PATH="$PWD/.cache/phase1a/chromium" .venv/bin/python -B studio/tests/test_categorical.py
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
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "experiments"), str(ROOT)]
JOBS = ROOT / "studio" / "runtime" / "jobs"
BASE = "http://127.0.0.1:8788/"
ROUTES = ["#c8102e", "#3c8d2f", "#8a6d3b", "#d88c1a", "#7a9a2e", "#2b6cb0"]
RES = []


def check(n, c, d=""):
    RES.append(bool(c))
    print(("PASS " if c else "FAIL ") + n + (f" — {str(d)[:250]}" if d and not c else ""), flush=True)


def api(path, body=None):
    r = urllib.request.Request(BASE + path, data=None if body is None else json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(r) as x:
            return x.status, json.loads(x.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


def wait(jid):
    for _ in range(400):
        _, j = api(f"api/jobs/{jid}")
        if j["status"].get("final"):
            return j
        time.sleep(0.5)


srv = subprocess.Popen([sys.executable, "-B", "studio/server.py", "--port", "8788"], cwd=ROOT, env={**os.environ, "STUDIO_TEST_JOBS": "1"}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
try:
    for _ in range(50):
        try:
            urllib.request.urlopen(BASE + "api/examples", timeout=1)
            break
        except OSError:
            time.sleep(0.1)
    g = lambda cols, name="Routes": {"mode": "optimize", "source": {"example": "metro-route-planner"}, "options": {"categorical_groups": [{"name": name, "property": "background-color", "colors": cols}]}}
    for body, msg in ((g(["#c8102e"]), "2 to 12"), (g(["#c8102e", "red"]), "#rrggbb"), (g(ROUTES[:2], ""), "short name"),
                      ({"mode": "optimize", "source": {"example": "metro-route-planner"}, "options": {"categorical_groups": [{"name": "A", "colors": ROUTES[:2]}, {"name": "B", "colors": ROUTES[1:3]}]}}, "more than one group")):
        code, r = api("api/jobs", body)
        check(f"invalid colour group refused: {msg}", code == 400 and msg in r.get("error", ""), r)
    j = wait(api("api/jobs", g(["#c8102e", "#123456"]))[1]["id"])
    check("a colour that is not on the page fails explicitly, nothing is skipped", j["status"]["outcome"] == "INVALID_CORRECTION" and "#123456" in j["status"]["detail"] and "summary" not in j, j["status"])

    j = wait(api("api/jobs", g(ROUTES))[1]["id"])
    r = json.loads((JOBS / j["id"] / "out" / "engine_result.json").read_text())
    s = j["summary"]
    cat = s["categorical"][0]
    reps = {v["role"] for v in cat["colors"].values()}
    user_edges = [e for e in r["final_graph"]["edges"] if e.get("kind") == "user_confirmed_categorical"]
    check("every confirmed pair is compiled as a critical edge in the engine's graph, including below-floor pairs",
          len(user_edges) == 15 and all(e["critical"] for e in user_edges) and {frozenset((e["left"], e["right"])) for e in user_edges} == {frozenset((a, b)) for a in reps for b in reps if a != b}
          and sum(p["before_de00"] < 5 for p in cat["pairs"]) == 4)
    merged = sum(v["merged_roles"] - 1 for v in cat["colors"].values())
    check("roles sharing a confirmed colour are merged so legend keys and lines stay one colour", merged > 0 and all(v["role"] in r["palette"] for v in cat["colors"].values()) and len(r["final_graph"]["nodes"]) == len(r["initial_graph"]["nodes"]) - merged + len([k for k in r["final_graph"]["nodes"] if k not in r["initial_graph"]["nodes"]]))
    from experiments.phase5a4_semantic_preservation.semantics import robust, hex_to_srgb
    worst = min(robust(hex_to_srgb(r["palette"][cat["colors"][a]["role"]]["hex"]), hex_to_srgb(r["palette"][cat["colors"][b]["role"]]["hex"])) for i, a in enumerate(ROUTES) for b in ROUTES[i + 1:])
    check("certified solve and every confirmed pair at least 5 ΔE00 (recomputed independently from the palette)", r["solver"]["certified"] and r["status"] == "CONVERGED_NO_DETECTED_VIOLATIONS" and worst >= 5 - 1e-6, worst)
    check("worst confirmed pair improved from 1.82 ΔE00", round(min(p["before_de00"] for p in cat["pairs"]), 2) == 1.82 and worst > 1.82)
    check("confirmed groups bind the configuration", j["params"]["config_sha256"] != wait(api("api/jobs", {"mode": "optimize", "source": {"example": "metro-route-planner"}})[1]["id"])["params"]["config_sha256"])
    child = wait(api("api/jobs", {"mode": "optimize", "parent": j["id"], "review": {}})[1]["id"])
    check("review and approval jobs inherit the confirmed groups unchanged", child["params"]["options"]["categorical_groups"] == j["params"]["options"]["categorical_groups"] and child["params"]["config_sha256"] == j["params"]["config_sha256"])
    check("readiness is still decided by the engine (pending review items keep it blocked)", s["application"]["ready"] is False and any("review items pending" in b for b in s["application"]["blocking_reasons"]))

    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(viewport={"width": 1440, "height": 900})
        errs = []
        page.on("pageerror", lambda e: errs.append(str(e)))
        ready = lambda: page.wait_for_function("document.getElementById('view').dataset.ready === location.hash", timeout=240000)
        page.goto(BASE + "#/optimization")
        ready()
        page.select_option("#example", "metro-route-planner")
        page.click("#go")
        page.wait_for_function("location.hash.includes('job=')")
        ready()
        aid = page.url.split("job=")[1].split("&")[0]
        page.click('.stepper a[href*="step=optimize"]')
        ready()
        check("colour picker lists the page's colours with nothing selected", page.locator(".colour-opt").count() >= 6 and page.locator(".colour-opt input:checked").count() == 0)
        page.click("#add-group")
        check("confirming without a selection is refused", "at least two colours" in page.inner_text("#group-msg"))
        for c in ROUTES:
            page.check(f'.colour-opt input[data-colour="{c}"]')
        page.fill("#group-name", "Route lines")
        page.click("#add-group")
        check("confirmed group is listed", "Route lines" in page.inner_text("#groups") and "15 pairs" in page.inner_text("#groups"))
        page.click("#go")
        page.wait_for_function("id => !location.hash.includes(id)", arg=aid, timeout=30000)
        ready()
        oid = page.url.split("job=")[1].split("&")[0]
        txt = page.inner_text("main")
        check("result shows the group's worst pair before and after and that every pair meets the floor", "Route lines: worst pair 1.82 →" in txt and "every pair at least 5 ΔE00" in txt, txt[:300])
        _, oj = api(f"api/jobs/{oid}")
        check("the UI submitted exactly the confirmed colours", oj["params"]["options"]["categorical_groups"] == [{"name": "Route lines", "property": "background-color", "colors": sorted(ROUTES)}])
        check("no page errors", not errs, errs)
        b.close()
finally:
    srv.terminate()
    srv.wait(5)
print(f"\n{sum(RES)}/{len(RES)} checks passed")
sys.exit(0 if all(RES) else 1)
