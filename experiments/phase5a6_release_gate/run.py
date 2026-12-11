"""Phase 5A6 evaluation (strict 300 s). Shared audits; the semantic audit uses the Phase 5A6 detector for every condition.

    OPENBLAS_NUM_THREADS=1 MPLCONFIGDIR=.cache/phase1a/matplotlib PYTHONPATH=src:experiments:. \
      .venv/bin/python -B -m experiments.phase5a6_release_gate.run results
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
from . import repair6, semantics6

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BUDGET = 300.0
NEW = {"ext_doxygen_theoraenc": (Path("/opt/homebrew/Cellar/theora/1.1.1/share/doc/libtheora-1.1.1/html"), "theoraenc_8h.html"),
       "ext_python_docs_pyporting": (run55.PYDOCS, "howto/pyporting.html")}
run55.EXTERNAL.update(NEW)                     # the Phase 5A5 loader serves these from their own directories
_ref55 = run55.reference


def reference(key):
    if key not in NEW:
        return _ref55(key)
    a = json.loads((HERE / "external" / key / "annotation.json").read_text())
    return {"roles": {r: design.role(s, p) for r, (s, p) in a["roles"].items()},
            "contexts": [design.context(c["id"], c["selector"], c["foreground"], c["background"], c["minimum_ratio"]) for c in a["contexts"]],
            "edges": [tuple(e) for e in a["edges"]]}


run53.reference = reference


@contextmanager
def detector6():
    saved = s4.scan, s4.relations
    s4.scan, s4.relations = semantics6.scan, semantics6.make_relations({})[0]
    try:
        yield
    finally:
        s4.scan, s4.relations = saved


def run_method(browser, key, dest, deadline, impl, patch=None, **kw):
    ctx, page = run55.open_page(browser, key)
    t0 = perf_counter()
    try:
        res = impl.repair_page(page, dest, patch, deadline, **kw)
    finally:
        ctx.close()
    info = {"status": res["status"], "method_wall_s": perf_counter() - t0, "abstain_reason": res.get("abstain_reason"),
            "editable_roles": (res.get("solver") or {}).get("editable_roles"), "solve_s": (res.get("solver") or {}).get("solve_s")}
    if "semantic" in res:
        s = res["semantic"]
        info.update(compiled_critical=len(s["compiled_critical"]), review_queue=len(s.get("review_queue", [])),
                    own_critical_regressions=s["critical_regressions"], own_uncertain_regressions=s["uncertain_regressions"],
                    review_decisions=s.get("review_decisions"), role_groups=len(res.get("role_groups") or []),
                    guards=(res.get("non_collapse_guard") or {}).get("guards"),
                    guard_violations=sum(g["status"] == "violated" for g in (res.get("non_collapse_guard") or {}).get("audit", [])))
        prior.save(dest / "semantic.json", {**s, "non_collapse_guard": res.get("non_collapse_guard"), "role_budget": res.get("role_budget")})
    return (dest / "override.css") if res.get("palette") else None, info, res


def timeout(_s, _f):
    raise TimeoutError("Phase 5A6 reached its 300-second budget")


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
        with detector6():
            row, a = run53.evaluate_css(browser, key, label, apply, extra)
            sem, det = run54.semantic_audit(browser, key, apply)
        row.update(sem)
        row["full_render_modeled_power_uW_px"] = units.mw_to_uw(row.pop("full_render_modeled_power_uW_px") / 1e6)
        rows.append(row)
        details[f"{key}/{label}"] = {"audit": a, "semantic": det}
        print(f'{perf_counter() - wall:6.1f}s {key:26} {label:34} {str(row.get("status"))[:20]:20} corr={row["corrected_failed"]} '
              f'det={row["render_detected_violations"]} new={row["new_render_violations"]} crit={row["critical_regressions"]} '
              f'unc={row["uncertain_regressions"]} refcrit={row["reference_critical_corrected"]} queue={row.get("review_queue")}', flush=True)

    def method(browser, key, label, impl, patch=None, **kw):
        if perf_counter() > deadline - 20:
            rows.append({"interface": key, "condition": label, "status": "NOT_RUN_BUDGET"})
            print(key, label, "NOT_RUN_BUDGET", flush=True)
            return None
        css, info, res = run_method(browser, key, out / key / label, deadline, impl, patch, **kw)
        if css:
            evaluate(browser, key, label, run53.css_applier(css), info)
        else:
            rows.append({"interface": key, "condition": label, **info})
            print(f"{perf_counter() - wall:6.1f}s {key:26} {label:34} {info['status']} {info.get('abstain_reason') or ''}", flush=True)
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
            for key in NEW:                                   # held-out pages first
                if not preflight_ok(browser, key):
                    continue
                evaluate(browser, key, "original", None, {})
                method(browser, key, "5A5_F5_min_deviation", repair5)
                method(browser, key, "5A6_F5_min_deviation", repair6)
            method(browser, "admin", "5A6_F5_min_deviation", repair6)
            method(browser, "admin", "5A6_F5_min_deviation_guard", repair6, guard=True)
            method(browser, "heldout_darkly_ops", "5A6_F5_min_deviation", repair6)
            method(browser, "heldout_darkly_ops", "5A6_F5_separation_first", repair6, order=(1, 2, 3))
            method(browser, "heldout_darkly_ops", "5A6_F5_separation_first_guard", repair6, order=(1, 2, 3), guard=True)
            res = method(browser, "ext_coveragepy_index", "5A6_F5_min_deviation", repair6)
            queue = (res or {}).get("semantic", {}).get("review_queue", [])
            if queue:
                method(browser, "ext_coveragepy_index", "5A6_F5_review_accept_first", repair6,
                       patch={"review_decisions": {queue[0]["review_id"]: "accept"}})
            method(browser, "ext_python_docs_marshal", "5A6_F5_budget48", repair6)
            method(browser, "ext_python_docs_marshal", "5A6_F5_budget48_grouped", repair6, group_roles=True)
            method(browser, "ext_python_docs_marshal", "5A6_F5_budget64", repair6, role_budget=64)
            method(browser, "ext_python_docs_marshal", "5A6_F5_budget96", repair6, role_budget=96)
            method(browser, "admin", "5A6_P_min_deviation", repair6, policy="P")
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
                                          "new_external_entries": {k: [str(v[0]), v[1]] for k, v in NEW.items()},
                                          "implementation_sha256": sha256(b"".join((HERE / f).read_bytes() for f in ("semantics6.py", "repair6.py"))).hexdigest()})
    print("elapsed", round(perf_counter() - wall, 1), "error", error)


if __name__ == "__main__":
    main()
