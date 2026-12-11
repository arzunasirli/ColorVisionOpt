"""Phase 5A4 evaluation (300 s budget). Same audits for every method, plus the semantic non-regression audit.

    OPENBLAS_NUM_THREADS=1 MPLCONFIGDIR=.cache/phase1a/matplotlib PYTHONPATH=src:experiments:. \
      .venv/bin/python -B -m experiments.phase5a4_semantic_preservation.run results [--only KEY ...]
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
from . import repair4, semantics

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
C53 = ROOT / "experiments/phase5a3_adaptive_repair/results"
BUDGET = 300.0
COVERAGE_ROOT = ROOT / ".venv/lib/python3.13/site-packages/colour/htmlcov"
NPM_ROOT = Path("/usr/local/lib/node_modules/npm/docs/output")


def external_entries():
    """Deterministic page choice, fixed before the pages were viewed: the largest coverage.py per-file report and npm's install command page."""
    pages = sorted((p for p in COVERAGE_ROOT.glob("z_*.html")), key=lambda p: (-p.stat().st_size, p.name))
    return {"external_coveragepy": (COVERAGE_ROOT, pages[0].name), "external_npm_docs": (NPM_ROOT, "commands/npm-install.html")}


BLOCKED = {}
EXTERNAL = external_entries() if COVERAGE_ROOT.exists() and NPM_ROOT.exists() else {}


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
    page.goto("https://cvo-external.test/" + entry, wait_until="networkidle", timeout=15000)
    page.evaluate("document.fonts.ready.then(() => true)")
    BLOCKED.setdefault(key, sorted(set(blocked)))
    return context, page


_open53, _reference53 = run53.open_page, run53.reference


def open_page(browser, key):
    return external_page(browser, key) if key in EXTERNAL else _open53(browser, key)


def reference(key):
    if key not in EXTERNAL:
        return _reference53(key)
    a = json.loads((HERE / "external" / key / "annotation.json").read_text())
    return {"roles": {r: design.role(s, p) for r, (s, p) in a["roles"].items()},
            "contexts": [design.context(c["id"], c["selector"], c["foreground"], c["background"], c["minimum_ratio"]) for c in a["contexts"]],
            "edges": [tuple(e) for e in a["edges"]]}


run53.open_page, run53.reference = open_page, reference        # the 5A3 evaluator then loads external pages too


def semantic_audit(browser, key, apply):
    ctx, page = open_page(browser, key)
    try:
        before = semantics.scan(page)
        if apply is not None:
            apply(page)
        after = semantics.scan(page)
    finally:
        ctx.close()
    high, unc, _ = semantics.relations(before)
    a5 = semantics.audit(high, after, "F5")
    ap = semantics.audit(high, after, "P")
    au = semantics.audit(unc, after, "F5")
    margins = [r["rendered_robust_de00"] - r["required"] for r in a5 if r["status"] != "unsupported"]
    return {"semantic_high": len(high), "semantic_uncertain": len(unc),
            "critical_regressions": sum(r["status"] == "regressed" for r in a5),
            "preservation_shortfalls": sum(r["status"] == "regressed" for r in ap),
            "uncertain_regressions": sum(r["status"] == "regressed" for r in au),
            "semantic_unsupported": sum(r["status"] == "unsupported" for r in a5 + au),
            "min_critical_margin_de00": min(margins) if margins else None}, {"high": a5, "preservation": ap, "uncertain": au}


def run_5a4(browser, key, dest, deadline, **kw):
    ctx, page = open_page(browser, key)
    t0 = perf_counter()
    try:
        res = repair4.repair_page(page, dest, None, deadline, **kw)
    finally:
        ctx.close()
    s = res["semantic"]
    prior.save(dest / "semantic.json", {k: v for k, v in s.items()})
    prior.save(dest / "evaluation_detail.json", {"review": res.get("review"), "quarantined": res["quarantined_contexts"],
                                                 "design_property_changes": res.get("design_property_changes"), "history": res["history"],
                                                 "domain_log": res.get("domain_log")})
    info = {"status": res["status"], "method_wall_s": perf_counter() - t0, "abstain_reason": res.get("abstain_reason"),
            "compiled_critical": len(s["compiled_critical"]), "not_compiled_critical": len(s["not_compiled_critical"]),
            "suggestions": len(s["suggestions_for_review"]), "infeasible_relations": len(s["individually_infeasible_relations"]),
            "own_critical_regressions": s["critical_regressions"], "own_uncertain_regressions": s["uncertain_regressions"],
            "quarantined": len(res["quarantined_contexts"]), "rgba_roles_changed": len(res.get("design_property_changes") or []),
            "preserved": res["preserved_constraints_still_present"], "iterations": res["iterations"]}
    return (dest / "override.css") if res.get("palette") else None, info


def timeout(_s, _f):
    raise TimeoutError("Phase 5A4 reached its 300-second budget")


def main():
    wall = perf_counter()
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    p.add_argument("--only", nargs="*")
    args = p.parse_args()
    out = args.output.resolve()
    if out.exists() and any(out.iterdir()):
        p.error("Use an empty output path")
    os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", str(themes.BROWSER_CACHE))
    signal.signal(signal.SIGALRM, timeout)
    signal.setitimer(signal.ITIMER_REAL, BUDGET)
    keys = ["external_npm_docs", "heldout_darkly_ops", "admin", "dashboard", "shop", "heldout_lux_billing", "external_coveragepy"]
    keys = [k for k in keys if k in EXTERNAL or not k.startswith("external")]   # the very large coverage page last
    keys = [k for k in keys if not args.only or k in args.only]
    rows, details, error = [], {}, None
    deadline = wall + BUDGET - 12

    def evaluate(browser, key, label, apply, extra):
        row, a = run53.evaluate_css(browser, key, label, apply, extra)
        sem, det = semantic_audit(browser, key, apply)
        row.update(sem)
        row["full_render_modeled_power_uW_px_corrected"] = row.pop("full_render_modeled_power_uW_px") / 1000.0
        rows.append(row)
        details[f"{key}/{label}"] = {"audit": a, "semantic": det}
        print(f'{perf_counter() - wall:6.1f}s {key:22} {label:30} status={row.get("status")} corrected_failed={row["corrected_failed"]} '
              f'detected={row["render_detected_violations"]} new={row["new_render_violations"]} critical_reg={row["critical_regressions"]} '
              f'pres_short={row["preservation_shortfalls"]} unc_reg={row["uncertain_regressions"]} ref_crit={row["reference_critical_corrected"]}', flush=True)

    def method(browser, key, label, **kw):
        if perf_counter() > deadline - 20:
            rows.append({"interface": key, "condition": label, "status": "NOT_RUN_BUDGET"})
            print(key, label, "NOT_RUN_BUDGET", flush=True)
            return
        css, info = run_5a4(browser, key, out / key / label, deadline, **kw)
        if css:
            evaluate(browser, key, label, run53.css_applier(css), info)
        else:
            rows.append({"interface": key, "condition": label, **info})
            print(f"{perf_counter() - wall:6.1f}s {key:22} {label:30} status={info['status']} {info.get('abstain_reason') or ''}", flush=True)

    try:
        with sync_playwright() as pw:
            browser, info = prior.browser_session(pw)
            for key in keys:
                evaluate(browser, key, "original", None, {})
                saved = C53 / key / "E_phase5a3_min_deviation" / "override.css"
                if saved.exists():
                    evaluate(browser, key, "phase5a3_min_deviation (stored)", run53.css_applier(saved), {"status": "stored 5A3 palette"})
                else:
                    css, inf, _ = run53.run_5a3(browser, key, out / key / "phase5a3_min_deviation", deadline, order=(2, 1, 3))
                    if css:
                        evaluate(browser, key, "phase5a3_min_deviation", run53.css_applier(css), inf)
                    else:
                        rows.append({"interface": key, "condition": "phase5a3_min_deviation", **inf})
                method(browser, key, "5A4_F5_min_deviation", policy="F5", order=(2, 1, 3))
                method(browser, key, "5A4_P_min_deviation", policy="P", order=(2, 1, 3))
            for key in keys:                              # alternative order last, on the external and regression pages only
                if key in EXTERNAL or key in ("heldout_darkly_ops", "admin"):
                    method(browser, key, "5A4_F5_separation_first", policy="F5", order=(1, 2, 3))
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
        prior.save(out / "receipt.json", {"elapsed_s": perf_counter() - wall, "budget_s": BUDGET, "error": error, "rows": len(rows), "external_blocked_requests": BLOCKED,
                                          "external_entries": {k: [str(v[0]).replace(str(ROOT) + "/", ""), v[1]] for k, v in EXTERNAL.items()},
                                          "implementation_sha256": sha256(b"".join((HERE / f).read_bytes() for f in ("semantics.py", "repair4.py"))).hexdigest()})
    print("elapsed", round(perf_counter() - wall, 1), "error", error)


if __name__ == "__main__":
    main()
