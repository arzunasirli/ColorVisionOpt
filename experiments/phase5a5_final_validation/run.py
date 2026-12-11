"""Phase 5A5 evaluation (strict 300 s). Same audits for every method; semantic audit uses the Phase 5A5 detector for all.

    OPENBLAS_NUM_THREADS=1 MPLCONFIGDIR=.cache/phase1a/matplotlib PYTHONPATH=src:experiments:. \
      .venv/bin/python -B -m experiments.phase5a5_final_validation.run results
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
from urllib.parse import unquote, urlsplit

from playwright.sync_api import sync_playwright

from experiments import render_themes as themes
from experiments.phase4d_real_interfaces import benchmark as prior, design
from experiments.phase5a3_adaptive_repair import run as run53
from experiments.phase5a4_semantic_preservation import repair4, run as run54
from . import repair5, units

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
C54 = ROOT / "experiments/phase5a4_semantic_preservation/results"
BUDGET = 300.0
COV = ROOT / ".venv/lib/python3.13/site-packages/colour/htmlcov"
PYDOCS = Path("/Library/Frameworks/Python.framework/Versions/3.10/Resources/English.lproj/Documentation")
# Selection rule fixed before viewing: smallest coverage.py index page; smallest Python 3.10 library page with a
# warning admonition and a current-navigation marker; plus the Phase 5A4 oversized coverage page as a resource-limit check.
EXTERNAL = {"ext_coveragepy_index": (COV, "index.html"), "ext_python_docs_marshal": (PYDOCS, "library/marshal.html"),
            "ext_coveragepy_all_oversized": (COV, "z_b01e25758da00a32_all_py.html")}
BLOCKED = {}
FIVE = ("heldout_darkly_ops", "admin", "dashboard", "shop", "heldout_lux_billing")


def external_page(browser, key):
    root, entry = EXTERNAL[key]
    context = browser.new_context(**{**themes.SETTINGS, "viewport": design.VIEWPORT})
    blocked = []

    def route(r):
        url = urlsplit(r.request.url)
        path = (root / unquote(url.path.lstrip("/"))).resolve()
        if url.hostname != "cvo-external.test" or not path.is_relative_to(root) or not path.is_file():
            blocked.append(r.request.url)
            return r.abort()
        return r.fulfill(body=path.read_bytes(), content_type=mimetypes.guess_type(path.name)[0] or "application/octet-stream")

    context.route("**/*", route)
    page = context.new_page()
    page.goto("https://cvo-external.test/" + entry, wait_until="networkidle", timeout=20000)
    page.evaluate("document.fonts.ready.then(() => true)")
    BLOCKED.setdefault(key, sorted(set(blocked)))
    return context, page


_open54, _ref54 = run53.open_page, run53.reference     # already extended by Phase 5A4 for its own externals


def open_page(browser, key):
    return external_page(browser, key) if key in EXTERNAL else _open54(browser, key)


def reference(key):
    if key not in EXTERNAL:
        return _ref54(key)
    a = json.loads((HERE / "external" / key / "annotation.json").read_text())
    return {"roles": {r: design.role(s, p) for r, (s, p) in a["roles"].items()},
            "contexts": [design.context(c["id"], c["selector"], c["foreground"], c["background"], c["minimum_ratio"]) for c in a["contexts"]],
            "edges": [tuple(e) for e in a["edges"]]}


run53.open_page, run53.reference, run54.open_page = open_page, reference, open_page


def run_method(browser, key, dest, deadline, impl, **kw):
    ctx, page = open_page(browser, key)
    t0 = perf_counter()
    try:
        res = impl.repair_page(page, dest, None, deadline, **kw)
    finally:
        ctx.close()
    info = {"status": res["status"], "method_wall_s": perf_counter() - t0, "abstain_reason": res.get("abstain_reason")}
    if "semantic" in res:
        s = res["semantic"]
        info.update(compiled_critical=len(s["compiled_critical"]), not_compiled_critical=len(s["not_compiled_critical"]),
                    review_queue=len(s.get("review_queue", s["suggestions_for_review"])), own_critical_regressions=s["critical_regressions"],
                    own_uncertain_regressions=s["uncertain_regressions"], infeasible_relations=len(s["individually_infeasible_relations"]),
                    rgba_roles_changed=len(res.get("design_property_changes") or []), iterations=res.get("iterations"))
        prior.save(dest / "semantic.json", s)
    if "preflight" in res:
        info["preflight_elements"] = res["preflight"]["elements"]
    return (dest / "override.css") if res.get("palette") else None, info


def timeout(_s, _f):
    raise TimeoutError("Phase 5A5 reached its 300-second budget")


def main():
    wall = perf_counter()
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    out = p.parse_args().output.resolve()
    if out.exists() and any(out.iterdir()):
        p.error("Use an empty output path")
    os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", str(themes.BROWSER_CACHE))
    signal.signal(signal.SIGALRM, timeout)
    signal.setitimer(signal.ITIMER_REAL, BUDGET)
    rows, details, error = [], {}, None
    deadline = wall + BUDGET - 12

    def evaluate(browser, key, label, apply, extra):
        with repair5.detector():                      # identical Phase 5A5 detector for every method's semantic audit
            row, a = run53.evaluate_css(browser, key, label, apply, extra)
            sem, det = run54.semantic_audit(browser, key, apply)
        row.update(sem)
        row["full_render_modeled_power_uW_px"] = units.mw_to_uw(row.pop("full_render_modeled_power_uW_px") / 1e6)
        rows.append(row)
        details[f"{key}/{label}"] = {"audit": a, "semantic": det}
        print(f'{perf_counter() - wall:6.1f}s {key:28} {label:26} {str(row.get("status"))[:22]:22} corr={row["corrected_failed"]} '
              f'det={row["render_detected_violations"]} new={row["new_render_violations"]} crit={row["critical_regressions"]} '
              f'unc={row["uncertain_regressions"]} refcrit={row["reference_critical_corrected"]}', flush=True)

    def method(browser, key, label, impl, **kw):
        if perf_counter() > deadline - 20:
            rows.append({"interface": key, "condition": label, "status": "NOT_RUN_BUDGET"})
            print(key, label, "NOT_RUN_BUDGET", flush=True)
            return
        css, info = run_method(browser, key, out / key / label, deadline, impl, **kw)
        if css:
            evaluate(browser, key, label, run53.css_applier(css), info)
        else:
            rows.append({"interface": key, "condition": label, **info})
            print(f"{perf_counter() - wall:6.1f}s {key:28} {label:26} {info['status']} {info.get('abstain_reason') or ''}", flush=True)

    def preflight_ok(browser, key):
        ctx, page = open_page(browser, key)
        try:
            pre = repair5.preflight(page)
        finally:
            ctx.close()
        if pre["exceeded"]:
            rows.append({"interface": key, "condition": "preflight", "status": "RESOURCE_LIMIT", "preflight_elements": pre["elements"],
                         "preflight_scroll_height": pre["scroll_height"], "abstain_reason": "; ".join(pre["exceeded"])})
            print(f"{perf_counter() - wall:6.1f}s {key:28} preflight RESOURCE_LIMIT {pre['exceeded']}", flush=True)
        return not pre["exceeded"]

    try:
        with sync_playwright() as pw:
            browser, info = prior.browser_session(pw)
            for key in EXTERNAL:
                if not preflight_ok(browser, key):
                    continue
                evaluate(browser, key, "original", None, {})
                method(browser, key, "5A4_F5_min_deviation", repair4, policy="F5", order=(2, 1, 3))
                method(browser, key, "5A5_F5_min_deviation", repair5, policy="F5", order=(2, 1, 3))
            for key in FIVE:
                stored = C54 / key / "5A4_F5_min_deviation" / "override.css"
                evaluate(browser, key, "5A4_F5_min_deviation (stored)", run53.css_applier(stored), {"status": "stored 5A4 palette"})
                method(browser, key, "5A5_F5_min_deviation", repair5, policy="F5", order=(2, 1, 3))
            for key in FIVE:
                method(browser, key, "5A5_F5_separation_first", repair5, policy="F5", order=(1, 2, 3))
            method(browser, "admin", "5A5_P_min_deviation", repair5, policy="P", order=(2, 1, 3))
            browser.close()
    except Exception as exc:  # noqa: BLE001 - recorded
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
        prior.save(out / "details.json", details)
        prior.save(out / "receipt.json", {"elapsed_s": perf_counter() - wall, "budget_s": BUDGET, "error": error, "rows": len(rows),
                                          "external_blocked_requests": BLOCKED, "power_unit": "uW per pixel (mW x 1000)",
                                          "external_entries": {k: [str(v[0]).replace(str(ROOT) + "/", ""), v[1]] for k, v in EXTERNAL.items()},
                                          "implementation_sha256": sha256(b"".join((HERE / f).read_bytes() for f in ("semantics5.py", "repair5.py"))).hexdigest()})
    print("elapsed", round(perf_counter() - wall, 1), "error", error)


if __name__ == "__main__":
    main()
