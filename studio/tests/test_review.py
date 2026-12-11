"""Integration checks for semantic review, bound approvals and verified export (Studio C): real engine jobs.

Expected values come from each job's own engine output (studio/runtime/jobs/<id>/out/engine_result.json) and from the
generated CSS file, never from the Studio's summaries alone.

Usage (repository root):
    PLAYWRIGHT_BROWSERS_PATH="$PWD/.cache/phase1a/chromium" .venv/bin/python -B studio/tests/test_review.py
"""

import hashlib
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "experiments"), str(ROOT)]
os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", str(ROOT / ".cache" / "phase1a" / "chromium"))
JOBS = ROOT / "studio" / "runtime" / "jobs"
SHOTS = ROOT / "studio" / "screenshots"

def shot(pg, **kw):
    """Screenshots are opt-in (STUDIO_SHOTS=1); the default run captures none."""
    if os.environ.get("STUDIO_SHOTS"):
        pg.screenshot(**kw)

RESULTS = []
PORT = 8794
BASE = f"http://127.0.0.1:{PORT}/"


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond)))
    print(("PASS " if cond else "FAIL ") + name + (f" — {str(detail)[:300]}" if detail and not cond else ""), flush=True)


def req(path, body=None, method=None, headers=None):
    data = None if body is None else json.dumps(body).encode()
    r = urllib.request.Request(BASE + path, data=data, method=method or ("POST" if body is not None else "GET"),
                               headers={"Content-Type": "application/json", **(headers or {})})
    try:
        with urllib.request.urlopen(r) as resp:
            return resp.status, resp.read(), dict(resp.headers)
    except urllib.error.HTTPError as e:
        return e.code, e.read(), dict(e.headers)


def jreq(path, body=None, **kw):
    code, data, headers = req(path, body, **kw)
    try:
        return code, json.loads(data), headers
    except ValueError:
        return code, data, headers


def run(body, limit=240):
    code, r, _ = jreq("api/jobs", body)
    assert code == 202, (code, r)
    for _ in range(limit * 2):
        _, job, _ = jreq(f"api/jobs/{r['id']}")
        if job["status"].get("final"):
            return job
        time.sleep(0.5)
    raise TimeoutError(r["id"])


def step1(example, **opts):
    return run({"mode": "optimize", "source": {"example": example}, "options": opts})


def child(parent, review, **opts):
    return run({"mode": "optimize", "parent": parent["id"], "review": review, "options": opts})


def eng(job):
    return json.loads((JOBS / job["id"] / "out" / "engine_result.json").read_text())


def pairs(result_or_list):
    items = result_or_list if isinstance(result_or_list, list) else result_or_list["semantic"]["compiled_critical"]
    return {(frozenset((c["a"], c["b"])), c["property"]) for c in items}


def item_pair(queue, rid):
    q = next(x for x in queue if x["review_id"] == rid)
    return (frozenset(q["members"]), q["property"])


def blockers(job):
    return job["summary"]["application"]["blocking_reasons"]


def main():
    SHOTS.mkdir(exist_ok=True)
    srv = subprocess.Popen([sys.executable, "-B", "studio/server.py", "--port", str(PORT)], cwd=ROOT, env={**os.environ, "STUDIO_TEST_JOBS": "1"}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(50):
            try:
                urllib.request.urlopen(BASE + "api/examples", timeout=1)
                break
            except OSError:
                time.sleep(0.1)
        workflow_api()
        billing_api()
        infeasible_api()
        ui_flow()
        hygiene()
    finally:
        srv.terminate()
        srv.wait(5)
    failed = [r for r in RESULTS if not r[1]]
    print(f"\n{len(RESULTS) - len(failed)}/{len(RESULTS)} checks passed")
    sys.exit(1 if failed else 0)


# --------------------------------------------------------------------------------------------------------------------
def workflow_api():
    j1 = step1("operations-dashboard")
    r1, s1 = eng(j1), j1["summary"]
    check("step 1 blocked: engine not ready, application not ready", r1["readiness"]["ready_to_apply"] is False and s1["application"]["ready"] is False)
    groups = s1["review"]["groups"]
    check("review groups with evidence, constraints and roles come from the engine",
          [g["group_id"] for g in groups] == [g["group_id"] for g in r1["review"]["groups"]] and all(g["evidence"] and g["roles"] and "enforceable" in g["proposed_constraint"] for g in groups))

    # ---- export cannot be bypassed on a blocked result
    code, body, _ = jreq(f"api/jobs/{j1['id']}/export/css")
    check("CSS export refused (409) for a blocked result, with reasons", code == 409 and body["outcome"] == "NOT_READY" and body["reasons"], body)
    for path in (f"api/jobs/{j1['id']}/export/css?ready_to_apply=true&force=1", f"api/jobs/{j1['id']}/export/CSS", f"api/jobs/{j1['id']}/export/css/",
                 f"api/jobs/{j1['id']}/files/override.css", f"api/jobs/{j1['id']}/files/..%2Fout%2Fengine%2Foverride.css", "api/jobs/zzzzzzzzzzzz/export/css", "api/jobs/../export/css"):
        code, body, _ = req(path)
        check(f"direct request cannot bypass readiness: {path.split('/', 3)[-1][:60]}", code in (404, 409, 501), code)
    code, rep, hd = jreq(f"api/jobs/{j1['id']}/export/report")
    need = {"label", "application_ready", "blocking_reasons", "configuration", "solver", "objectives", "verification", "review", "fingerprints", "limitations"}
    check("diagnostic report available for a blocked result, labelled not application-ready",
          code == 200 and need <= set(rep) and rep["application_ready"] is False and "NOT APPLICATION-READY" in rep["label"] and "attachment" in hd.get("Content-Disposition", ""))
    check("report carries objectives, configuration, solver status and verification scope",
          rep["objectives"]["encoded_vector"] == r1["objectives"] and rep["configuration"]["semantic_policy"] == "F5" and rep["solver"]["certified"] is True and len(rep["verification"]["scope"]) >= 3 and len(rep["limitations"]) >= 4)

    # ---- request validation
    for body, msg, want in (({"mode": "optimize", "parent": "000000000000"}, "Unknown parent", 404),
                            ({"mode": "optimize", "parent": j1["id"], "review": {"approve_design": ["r999"]}}, "Design approvals refer", 400),
                            ({"mode": "optimize", "parent": j1["id"], "review": {"bogus": 1}}, "Unknown review fields", 400),
                            ({"mode": "optimize", "parent": j1["id"], "review": {"decisions": []}}, "must be an object", 400),
                            ({"mode": "optimize", "parent": j1["id"], "review": {"acknowledge_unsupported": "yes"}}, "true or false", 400),
                            ({"mode": "analyze", "parent": j1["id"]}, "mode 'optimize'", 400)):
        code, r, _ = jreq("api/jobs", body)
        check(f"review request refused: {msg}", code == want and msg in r.get("error", ""), (code, r))

    # ---- precedence, conflicts, reject and defer (id > group > category)
    gi = [g["member_ids"][0] for g in groups]
    review = {"category_decisions": {"P2_STATE_VARIANT": "accept"}, "group_decisions": {groups[0]["group_id"]: "reject"}, "decisions": {gi[1]: "defer"}}
    j2 = child(j1, review)
    r2, s2 = eng(j2), j2["summary"]
    da = r2["review"]["decisions_applied"]
    check("accept / reject / defer resolved by precedence (group beats category, item beats category)",
          sorted(da["accepted"]) == sorted(gi[2:]) and da["rejected"] == [gi[0]] and s2["review"]["deferred_ids"] == [gi[1]]
          and s2["review"]["effective_decisions"] == {gi[0]: "reject", gi[1]: "defer", gi[2]: "accept", gi[3]: "accept"}, (da, s2["review"].get("effective_decisions")))
    conf = {c["review_id"]: c for c in r2["approval_binding"]["conflicts"]}
    check("decision conflicts are reported with the winning level",
          conf.get(gi[0], {}).get("winner") == "review_group_decisions" and conf.get(gi[1], {}).get("winner") == "review_decisions" and len(conf) == 2, conf)
    q1 = r1["semantic"]["review_queue"]
    before, after = pairs(r1), pairs(r2)
    check("accepted enforceable decisions become actual optimization constraints",
          all(item_pair(q1, i) in after and item_pair(q1, i) not in before for i in gi[2:]) and len(after) == len(before) + 2, (len(before), len(after)))
    check("rejected and deferred items add no constraint", item_pair(q1, gi[0]) not in after and item_pair(q1, gi[1]) not in after)
    check("deferred item stays pending and blocks readiness", r2["readiness"]["pending_review_items"] == [gi[1]] and any("review items pending" in b for b in blockers(j2)))
    check("decisions-only job is bound to source and groups, not to a result", s2["approval_binding"]["bound"] is True and s2["studio_binding"]["bound_to"]["result_fingerprint"] is None and not s2["approval_binding"]["stale"])
    check("the re-optimized solve is certified", s2["solver"]["certified"] is True and s2["solver"]["status"] == "OPTIMAL")

    # ---- stale and invalid approvals
    j = child(j1, {"decisions": {"deadbeef0000": "accept"}})
    b = eng(j)["approval_binding"]
    check("unknown review id rejected as stale and blocks readiness", any(x["kind"] == "review_id" for x in b["stale"]) and j["summary"]["application"]["ready"] is False and any("stale" in x for x in blockers(j)), b)
    j = child(j1, {"decisions": {gi[0]: "maybe"}})
    b = eng(j)["approval_binding"]
    check("invalid decision value rejected and blocks readiness", b["invalid"] and b["invalid"][0]["value"] == "maybe" and any("invalid" in x for x in blockers(j)), b)

    # ---- full workflow to readiness
    j2b = child(j1, {"category_decisions": {"P2_STATE_VARIANT": "accept"}})
    check("accepting every item re-optimizes with all constraints enforced and no pending items",
          eng(j2b)["review"]["decisions_applied"]["accepted"] and not eng(j2b)["readiness"]["pending_review_items"] and len(pairs(eng(j2b))) == len(before) + 4)
    check("before approvals the result still needs the unsupported-context acknowledgement", blockers(j2b) == ["2 unsupported contexts not acknowledged for this result"], blockers(j2b))
    j3n = child(j2b, {})
    check("no acknowledgement submitted -> still blocked", j3n["summary"]["application"]["ready"] is False and any("not acknowledged" in x for x in blockers(j3n)))
    j3 = child(j2b, {"acknowledge_unsupported": True})
    r3, s3 = eng(j3), j3["summary"]
    check("approvals bound to the reviewed result: engine reports ready_to_apply with independent verification",
          r3["readiness"]["ready_to_apply"] is True and r3["readiness"]["independent_verification"]["passed"] is True and r3["approval_binding"]["bound"] is True and not r3["approval_binding"]["stale"])
    check("decisions were inherited unchanged and result fingerprint is reproducible", j3["params"]["review_inherited"] and s3["fingerprints"]["result"] == j2b["summary"]["fingerprints"]["result"])
    check("application-ready recorded (engine + verification + CSS hash + configuration binding)", s3["application"]["ready"] is True and s3["application"]["css_sha256"] and s3["studio_binding"]["config_match"] is True)
    ready_ops = j3

    code, body, hd = req(f"api/jobs/{j3['id']}/export/css")
    css_file = Path(r3["css_override_path"])
    check("verified CSS exported (200) as an attachment", code == 200 and "attachment" in hd.get("Content-Disposition", "") and hd.get("Content-Type", "").startswith("text/css"))
    check("exported CSS is byte-identical to the engine's verified file and its recorded hash",
          body == css_file.read_bytes() and hashlib.sha256(body).hexdigest() == hd["X-CVO-CSS-SHA256"] == s3["application"]["css_sha256"] and hd["X-CVO-Result-Fingerprint"] == s3["fingerprints"]["result"])
    text = body.decode().lower()
    changed = [v["hex"].lower() for k, v in r3["palette"].items() if r3["final_graph"]["nodes"][k]["hex"].lower() != v["hex"].lower()]
    check("every changed palette colour of the approved result appears in the exported CSS", changed and all(h in text for h in changed), (len(changed)))
    verify_css_in_browser(ready_ops, body)
    # tamper: a modified CSS file is refused even though the job record says ready
    orig = css_file.read_bytes()
    try:
        css_file.write_bytes(orig + b"\n/* tampered */\n")
        code, body2, _ = jreq(f"api/jobs/{j3['id']}/export/css")
        check("tampered CSS is refused (hash no longer matches the verified result)", code == 409 and any("no longer matches" in x for x in body2["reasons"]), body2)
    finally:
        css_file.write_bytes(orig)
    # tamper with the engine's readiness file: the server re-reads the engine's own result
    ep = JOBS / j3["id"] / "out" / "engine_result.json"
    saved = ep.read_text()
    try:
        d = json.loads(saved)
        d["readiness"]["ready_to_apply"] = False
        ep.write_text(json.dumps(d))
        code, body2, _ = jreq(f"api/jobs/{j3['id']}/export/css")
        check("server enforces the engine's readiness, not the stored UI flag", code == 409 and any("ready_to_apply" in x for x in body2["reasons"]), body2)
    finally:
        ep.write_text(saved)
    code, _, _ = req(f"api/jobs/{j3['id']}/export/css")
    check("export works again after restoring the verified files", code == 200)

    # export while a job runs is refused
    code, r, _ = jreq("api/jobs", {"mode": "optimize", "source": {"example": "incident-board"}})
    code2, body2, _ = jreq(f"api/jobs/{r['id']}/export/css")
    check("export of a running job is refused", code2 == 409 and any("still running" in x for x in body2["reasons"]), body2)
    wait_final(r["id"])

    # ---- changed configuration after approvals
    jc = child(j2b, {"acknowledge_unsupported": True}, objective="separation_first")
    check("approvals made under another configuration are not application-ready",
          jc["summary"]["studio_binding"]["config_match"] is False and jc["summary"]["application"]["ready"] is False and any("different configuration" in x for x in blockers(jc)), blockers(jc))
    code, body2, _ = jreq(f"api/jobs/{jc['id']}/export/css")
    check("CSS export refused for the configuration mismatch", code == 409 and any("different configuration" in x for x in body2["reasons"]), body2)
    jp = child(j2b, {"acknowledge_unsupported": True}, policy="P")
    check("changed policy is also detected and blocked", jp["summary"]["studio_binding"]["config_match"] is False and jp["summary"]["application"]["ready"] is False)
    return ready_ops


def wait_final(jid):
    for _ in range(300):
        _, job, _ = jreq(f"api/jobs/{jid}")
        if job["status"].get("final"):
            return job
        time.sleep(0.5)


def verify_css_in_browser(job, css):
    """Apply the exported CSS to the original page in a fresh engine-style context and compare with the engine's optimized render."""
    from PIL import Image
    import numpy as np
    from playwright.sync_api import sync_playwright
    from experiments.phase4d_real_interfaces import benchmark as prior, render
    from experiments.phase5a_graph_extraction import benchmark as b5
    from experiments.phase5a3_adaptive_repair import model3
    entry = JOBS / job["id"] / "input" / "index.html"
    with sync_playwright() as pw:
        browser, _ = prior.browser_session(pw)
        ctx, page, blocked, errors = b5.local_page(browser, entry)
        try:
            model3.apply_css(page, css.decode())
            fresh = render.read_rgb(page.screenshot(**render.SCREENSHOT))
        finally:
            ctx.close()
            browser.close()
    engine_after = np.asarray(Image.open(JOBS / job["id"] / "out" / "optimized-render.png").convert("RGB"))
    same = fresh.shape == engine_after.shape and int((fresh != engine_after).any(axis=2).sum()) == 0
    check("exported CSS reproduces the engine's approved optimized render pixel for pixel", same,
          None if fresh.shape != engine_after.shape else int((fresh != engine_after).any(axis=2).sum()))


# --------------------------------------------------------------------------------------------------------------------
def billing_api():
    j1 = step1("billing-overview", policy="P")
    r1 = eng(j1)
    roles = [c["role"] for c in j1["summary"]["design_property_changes"]]
    check("billing: opacity changes need approval and block readiness", len(roles) == 3 and r1["readiness"]["pending_design_approvals"] and len(r1["fingerprints"]["design_changes"]) == 3)
    cats = {g["category"] for g in j1["summary"]["review"]["groups"]}
    j2 = child(j1, {"category_decisions": {c: ("reject" if c in ("P4_UNLABELLED_REPEAT", "P5_UNMEASURABLE") else "accept") for c in cats}})
    da = eng(j2)["review"]["decisions_applied"]
    check("billing: accepted items enforced, rejected item removed", da["accepted"] and da["rejected"] and not eng(j2)["readiness"]["pending_review_items"], da)
    j3a = child(j2, {"approve_design": roles[:1], "acknowledge_unsupported": True})
    check("partial design approval leaves the remaining changes pending", eng(j3a)["readiness"]["ready_to_apply"] is False and any("2 opacity changes need a bound approval" in x for x in blockers(j3a)), blockers(j3a))
    code, _, _ = req(f"api/jobs/{j3a['id']}/export/css")
    check("partial approval: CSS export refused", code == 409)
    j3b = child(j2, {"approve_design": roles, "acknowledge_unsupported": False})
    check("design approvals without the unsupported-context acknowledgement stay blocked", any("not acknowledged" in x for x in blockers(j3b)) and not any("opacity" in x for x in blockers(j3b)), blockers(j3b))
    j3 = child(j2, {"approve_design": roles, "acknowledge_unsupported": True})
    r3 = eng(j3)
    check("billing: all approvals bound -> ready_to_apply with passed verification",
          r3["readiness"]["ready_to_apply"] is True and r3["readiness"]["independent_verification"]["passed"] and r3["readiness"]["pending_design_approvals"] == [] and j3["summary"]["application"]["ready"])
    code, body, hd = req(f"api/jobs/{j3['id']}/export/css")
    check("billing: exported CSS equals the approved result's file", code == 200 and body == Path(r3["css_override_path"]).read_bytes())
    check("billing: CSS carries the approved opacity changes", b"opacity" in body.lower() or b"rgba" in body.lower())
    code, rep, _ = jreq(f"api/jobs/{j3['id']}/export/report")
    check("report of a ready result is labelled application-ready and lists approvals",
          rep["application_ready"] is True and "APPLICATION-READY" in rep["label"] and rep["review"]["pending_design_approvals"] == [] and rep["fingerprints"]["result"] == r3["fingerprints"]["result"])


def infeasible_api():
    j1 = step1("crowded-status-board")
    r1 = eng(j1)
    n = len(j1["summary"]["review"]["groups"])
    check("crowded fixture: solvable and flagged for review before any decision", r1["status"] == "REVIEW_REQUIRED" and n == 66 and r1["palette"], (r1["status"], n))
    j2 = child(j1, {"category_decisions": {"P1_STATE_BELOW_FLOOR": "accept"}})
    r2, s2 = eng(j2), j2["summary"]
    check("accepting every below-floor pair is genuinely INFEASIBLE (66 hard relations, nothing relaxed)",
          r2["status"] == "INFEASIBLE" and len(r2["semantic"]["compiled_critical"]) == 66 and len(r2["review"]["decisions_applied"]["accepted"]) == 66, (r2["status"], len(r2["semantic"]["compiled_critical"])))
    check("infeasible result has no palette, no CSS and is never ready", not r2.get("palette") and s2["application"]["ready"] is False and not s2["application"]["css_sha256"] and r2["readiness"]["ready_to_apply"] is False)
    code, body, _ = jreq(f"api/jobs/{j2['id']}/export/css")
    check("CSS export refused for the infeasible result", code == 409, body)
    code, rep, _ = jreq(f"api/jobs/{j2['id']}/export/report")
    check("diagnostic report explains the infeasible result", code == 200 and rep["solver"]["engine_status"] == "INFEASIBLE" and rep["application_ready"] is False)
    ids = [g["member_ids"][0] for g in j1["summary"]["review"]["groups"][:2]]
    j3 = child(j1, {"category_decisions": {"P1_STATE_BELOW_FLOOR": "reject"}, "decisions": {i: "accept" for i in ids}})
    r3 = eng(j3)
    check("relaxing by rejecting most items (explicit user decision) restores feasibility with only the accepted constraints",
          r3["status"] != "INFEASIBLE" and len(r3["semantic"]["compiled_critical"]) == 2 and sorted(r3["review"]["decisions_applied"]["accepted"]) == sorted(ids) and len(r3["review"]["decisions_applied"]["rejected"]) == 64, r3["status"])


# --------------------------------------------------------------------------------------------------------------------
def ui_flow():
    from playwright.sync_api import sync_playwright
    j1 = step1("operations-dashboard")
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 900}, accept_downloads=True)
        console = []
        page.on("console", lambda m: m.type == "error" and "Failed to load resource" not in m.text and console.append(m.text))
        page.on("pageerror", lambda e: console.append(str(e)))

        def ready():
            page.wait_for_function("document.getElementById('view').dataset.ready === location.hash", timeout=240000)

        def new_job(old):
            page.wait_for_function("old => !location.hash.includes(old)", arg=old, timeout=30000)
            ready()
            return page.url.split("job=")[1].split("&")[0]

        def open_step(job, step):
            page.goto(BASE + f"#/optimization?job={job}&step={step}")
            ready()

        open_step(j1["id"], "review")
        txt = page.inner_text("main")
        check("UI lists review groups with category, evidence, roles and proposed constraint",
              page.locator('select[data-level="group"]').count() == 4 and "State variant within a component" in txt and "Hard relation" in txt and "class:text-bg" in txt)
        check("UI review: nothing is pre-selected", all(v == "" for v in page.eval_on_selector_all("select[data-level]", "els => els.map(e => e.value)")))
        open_step(j1["id"], "verify")
        check("UI approvals: acknowledgement unchecked by default", page.locator("#ack:checked").count() == 0)
        open_step(j1["id"], "export")
        check("UI export disabled with reasons while blocked", page.is_disabled("#dl-css") and "Not application-ready" in page.inner_text("main"))

        open_step(j1["id"], "review")
        page.select_option('select[data-level="category"][data-key="P2_STATE_VARIANT"]', "accept")
        page.click("#reoptimize")
        jid2 = new_job(j1["id"])
        row = page.locator("tr", has_text="Accepted and enforced").inner_text()
        check("UI re-optimization shows the accepted decisions as enforced", row.split()[-1] != "0" and "4" in row and "Compiled as hard relations" in row, row)
        check("UI-submitted decisions reached the engine", len(eng({"id": jid2})["review"]["decisions_applied"]["accepted"]) == 4)
        open_step(jid2, "export")
        check("UI: CSS still disabled before approvals", page.is_disabled("#dl-css"))
        open_step(jid2, "verify")
        page.click("#approve")
        jid3 = new_job(jid2)
        check("UI: approvals without acknowledgement remain blocked", "not acknowledged" in page.inner_text("#readiness"))
        page.check("#ack")
        page.click("#approve")
        job_id = new_job(jid3)
        check("UI: explicit acknowledgement reaches application readiness", "Engine reports ready to apply" in page.inner_text("#readiness"))
        open_step(job_id, "export")
        check("UI: export link points at the server-gated endpoint", page.locator("#dl-css").get_attribute("href") == f"api/jobs/{job_id}/export/css")
        with page.expect_download() as dl:
            page.click("#dl-css")
        r = eng({"id": job_id})
        check("UI download equals the verified CSS file", Path(dl.value.path()).read_bytes() == Path(r["css_override_path"]).read_bytes() and dl.value.suggested_filename == f"colorvisionopt-{job_id}.css")
        with page.expect_download() as dl2:
            page.click("#dl-report")
        rep = json.loads(Path(dl2.value.path()).read_text())
        check("UI report download is the ready report", rep["application_ready"] is True and "APPLICATION-READY" in rep["label"])

        # infeasible through the UI
        c1 = step1("crowded-status-board")
        open_step(c1["id"], "review")
        page.select_option('select[data-level="category"][data-key="P1_STATE_BELOW_FLOOR"]', "accept")
        page.click("#reoptimize")
        cid = new_job(c1["id"])
        page.click('.stepper a[href*="step=results"]')
        ready()
        txt = page.inner_text("main")
        check("UI shows the infeasible outcome explicitly, with no relaxation", "Infeasible" in txt and "did not relax" in txt)
        page.click('.stepper a[href*="step=results"]')
        ready()
        check("UI states that no optimized palette or render exists for the infeasible result", "No optimized palette was produced" in page.inner_text("main"))
        open_step(cid, "export")
        check("UI export stays disabled for the infeasible result", page.is_disabled("#dl-css"))
        check("no unexpected console errors in the review workflow", not console, console[:3])

        m = browser.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True)
        m.goto(BASE + f"#/optimization?job={job_id}&step=review")
        m.wait_for_function("document.getElementById('view').dataset.ready === location.hash", timeout=60000)
        over = m.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
        check("mobile review step: no horizontal page overflow", over <= 1, over)
        browser.close()


def hygiene():
    out = subprocess.run(["git", "check-ignore", "-v", "studio/runtime/jobs/abc/input/index.html", "studio/runtime/jobs/abc/out/engine/override.css"],
                         cwd=ROOT, capture_output=True, text=True).stdout
    check("job folders (uploads, generated CSS, renders) are git-ignored", out.count("studio/.gitignore") == 2, out)
    st = subprocess.run(["git", "status", "--porcelain", "--untracked-files=all"], cwd=ROOT, capture_output=True, text=True).stdout
    check("no job artefacts appear as untracked files", "studio/runtime" not in st)


if __name__ == "__main__":
    main()
