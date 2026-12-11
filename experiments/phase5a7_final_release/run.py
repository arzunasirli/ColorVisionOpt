"""Phase 5A7 evaluation (strict 300 s): upstream external pages first, then regression cases.

    OPENBLAS_NUM_THREADS=1 MPLCONFIGDIR=.cache/phase1a/matplotlib PYTHONPATH=src:experiments:. \
      .venv/bin/python -B -m experiments.phase5a7_final_release.run results
"""
import argparse
import csv
import json
import os
import signal
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
from time import perf_counter

from playwright.sync_api import sync_playwright

from experiments import render_themes as themes
from experiments.phase4d_real_interfaces import benchmark as prior, design
from experiments.phase5a3_adaptive_repair import run as run53
from experiments.phase5a4_semantic_preservation import run as run54, semantics as s4
from experiments.phase5a5_final_validation import repair5, run as run55, units
from experiments.phase5a6_release_gate import repair6, run as run56, semantics6
from . import repair7

HERE = Path(__file__).resolve().parent
BUDGET = 300.0
SOURCES = json.loads((HERE / "external" / "SOURCES.json").read_text())["pages"]
UP = {f"up_{k}": (HERE / "external_sources" / v["repository"].split("github.com/")[1].replace("/", "__") / v["commit"], v["page"])
      for k, v in SOURCES.items()}
run55.EXTERNAL.update(UP)
_ref56 = run53.reference


def reference(key):
    if key not in UP:
        return _ref56(key)
    a = json.loads((HERE / "external" / key / "annotation.json").read_text())
    return {"roles": {r: design.role(s, p) for r, (s, p) in a["roles"].items()},
            "contexts": [design.context(c["id"], c["selector"], c["foreground"], c["background"], c["minimum_ratio"]) for c in a["contexts"]],
            "edges": [tuple(e) for e in a["edges"]]}


run53.reference = reference


@contextmanager
def detector7():
    saved = s4.scan, s4.relations, semantics6.BASE_JS
    s4.scan, s4.relations, semantics6.BASE_JS = semantics6.scan, semantics6.make_relations({})[0], repair7.BASE7_JS
    try:
        yield
    finally:
        s4.scan, s4.relations, semantics6.BASE_JS = saved


def timeout(_s, _f):
    raise TimeoutError("Phase 5A7 reached its 300-second budget")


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
        with detector7():
            row, a = run53.evaluate_css(browser, key, label, apply, extra)
            sem, det = run54.semantic_audit(browser, key, apply)
        row.update(sem)
        row["full_render_modeled_power_uW_px"] = units.mw_to_uw(row.pop("full_render_modeled_power_uW_px") / 1e6)
        rows.append(row)
        details[f"{key}/{label}"] = {"audit": a, "semantic": det}
        print(f'{perf_counter() - wall:6.1f}s {key:26} {label:30} {str(row.get("status"))[:16]:16} corr={row["corrected_failed"]} '
              f'det={row["render_detected_violations"]} new={row["new_render_violations"]} crit={row["critical_regressions"]} '
              f'unc={row["uncertain_regressions"]} refcrit={row["reference_critical_corrected"]} ready={row.get("ready_to_apply")}', flush=True)

    def method(browser, key, label, impl, patch=None, **kw):
        if perf_counter() > deadline - 20:
            rows.append({"interface": key, "condition": label, "status": "NOT_RUN_BUDGET"})
            return None
        css, info, res = run56.run_method(browser, key, out / key / label, deadline, impl, patch, **kw)
        s = res.get("semantic", {})
        info.update(review_reasons=sorted({q["reason"][:60] for q in s.get("review_queue", [])}),
                    review_ids=[q["review_id"] for q in s.get("review_queue", [])],
                    n2=(res.get("non_collapse_guard") or {}).get("n2"), ready_to_apply=(res.get("readiness") or {}).get("ready_to_apply"),
                    blocking=(res.get("readiness") or {}).get("blocking_reasons"))
        if css:
            evaluate(browser, key, label, run53.css_applier(css), info)
        else:
            rows.append({"interface": key, "condition": label, **info})
            print(f"{perf_counter() - wall:6.1f}s {key:26} {label:30} {info['status']} {info.get('abstain_reason') or ''}", flush=True)
        return res

    def preflight_ok(browser, key):
        ctx, page = run55.open_page(browser, key)
        try:
            pre = repair5.preflight(page)
        finally:
            ctx.close()
        if pre["exceeded"]:
            rows.append({"interface": key, "condition": "preflight", "status": "RESOURCE_LIMIT", "abstain_reason": "; ".join(pre["exceeded"])})
        return not pre["exceeded"]

    try:
        with sync_playwright() as pw:
            browser, info = prior.browser_session(pw)
            for key in UP:
                if not preflight_ok(browser, key):
                    continue
                evaluate(browser, key, "original", None, {})
                method(browser, key, "5A6_default", repair6)
                method(browser, key, "5A7_default", repair7)
            method(browser, "heldout_darkly_ops", "5A7_default", repair7)
            method(browser, "heldout_darkly_ops", "5A6_separation_first", repair6, order=(1, 2, 3))
            method(browser, "heldout_darkly_ops", "5A7_separation_first", repair7, order=(1, 2, 3))
            method(browser, "ext_python_docs_marshal", "5A7_default", repair7)
            method(browser, "admin", "5A7_default", repair7)
            res = method(browser, "ext_coveragepy_index", "5A7_default", repair7)
            ids = [q["review_id"] for q in (res or {}).get("semantic", {}).get("review_queue", [])]
            if ids:
                method(browser, "ext_coveragepy_index", "5A7_review_accept", repair7, patch={"review_decisions": {ids[0]: "accept"}})
                method(browser, "ext_coveragepy_index", "5A7_review_reject", repair7, patch={"review_decisions": {ids[0]: "reject"}})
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
                                          "power_unit": "uW per pixel (mW x 1000)", "external_blocked_requests": run55.BLOCKED,
                                          "implementation_sha256": sha256((HERE / "repair7.py").read_bytes()).hexdigest()})
    print("elapsed", round(perf_counter() - wall, 1), "error", error)


if __name__ == "__main__":
    main()
