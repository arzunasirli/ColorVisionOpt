"""Assemble research_finalization/r7a/acceptance.json from the R7A logs (no solver, standard library only).

    python3 research_finalization/r7a_collect.py

Reads the per-group JSON written by r7a_run_tests.py, the smoke-test JSON, the Studio test logs and summary, and the stored
check outputs, and recomputes totals so that no test suite is counted twice.
"""
import json
import re
from pathlib import Path

R = Path(__file__).resolve().parent / "r7a"


def load(n):
    p = R / n
    return json.loads(p.read_text()) if p.exists() else None


def studio():
    out = []
    summ = (R / "studio.summary").read_text().splitlines() if (R / "studio.summary").exists() else []
    seen = {}
    for l in summ:
        m = re.match(r"(\S+) rc=(\d+) (\d+)s", l)
        if m:
            seen[m.group(1)] = (int(m.group(2)), int(m.group(3)))
    for name in ("test_studio", "test_live", "test_review", "test_final", "test_analyze_regression", "test_categorical", "test_categorical_ui"):
        log = R / f"studio.{name}.log"
        txt = log.read_text() if log.exists() else ""
        npass = len(re.findall(r"^PASS", txt, re.M))
        nfail = len(re.findall(r"^FAIL", txt, re.M))
        m = re.search(r"(\d+) maximum resident set size", txt)
        out.append({"suite": name, "status": ("NOT_RUN" if name not in seen else ("TIMEOUT_PARTIAL" if seen[name][0] == 124 else ("PASS" if seen[name][0] == 0 and nfail == 0 else "FAIL"))),
                    "returncode": seen.get(name, (None,))[0], "wall_s": seen.get(name, (None, None))[1], "checks_passed": npass, "checks_failed": nfail,
                    "peak_rss_mb": round(int(m.group(1)) / 1e6, 1) if m else None})
    return out


def main():
    groups = {g: load(f"{g}.json") for g in ("unit_project", "unit_cpsat", "pytest_project")}
    totals = {"suites": 0, "tests": 0, "passed": 0, "failed": 0, "errors": 0, "skipped": 0, "not_run_suites": 0}
    for g in groups.values():
        for s in (g or {}).get("suites", []):
            if s.get("status") == "NOT_RUN":
                totals["not_run_suites"] += 1
                continue
            totals["suites"] += 1
            for k, kk in (("tests", "tests"), ("passed", "passed"), ("failed", "failed"), ("errors", "errors"), ("skipped", "skipped")):
                totals[k] += s.get(kk) or 0
    st = studio()
    res = {"phase": "R7A", "unit_and_pytest_groups": groups, "totals_unittest_and_pytest": totals,
           "smoke": {k: load(f"smoke_{k}.json") for k in ("milp", "cpsat")}, "studio_browser_suites": st,
           "studio_checks_total": {"passed": sum(s["checks_passed"] for s in st), "failed": sum(s["checks_failed"] for s in st)}}
    (R / "acceptance_parts.json").write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps({"totals": totals, "studio": st}, indent=1))


if __name__ == "__main__":
    main()
