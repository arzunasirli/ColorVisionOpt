"""R7A acceptance-test driver: run each existing test suite once, in its own environment, sequentially.

    python3 research_finalization/r7a_run_tests.py GROUP [--budget SECONDS] [--out research_finalization/r7a]

GROUP is one of: unit_project, unit_cpsat, pytest_project, studio. Each suite runs as a subprocess with a per-suite timeout; the
driver stops starting new suites when the group budget is exhausted and records the rest as NOT_RUN. Results (passed, failed,
errors, skipped, wall time, peak RSS) are written to <out>/<group>.json and a per-suite log. No test is run twice.
"""

import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = ".venv/bin/python"
CP = "math13/.venv/bin/python"
PROJ_ENV = {"PYTHONPATH": "src:experiments:."}
CP_ENV = {"PYTHONPATH": "."}


def ut(name, mod, py=PY, env=None, timeout=120):
    return dict(name=name, kind="unittest", cmd=[py, "-B", "-m", "unittest", mod], env=env or PROJ_ENV, timeout=timeout)


def utd(name, d, pat, py=PY, env=None, timeout=120):
    return dict(name=name, kind="unittest", cmd=[py, "-B", "-m", "unittest", "discover", "-s", d, "-p", pat], env=env or PROJ_ENV, timeout=timeout)


GROUPS = {
    "unit_project": [
        utd("verification (exhaustive oracle)", "verification", "oracle_tests.py"),
        utd("solver_prototype (MILP, evaluator)", "solver_prototype", "prototype_tests.py"),
        utd("oled_model (power model)", "oled_model", "oled_tests.py"),
        utd("oled_model (PowerTutor)", "oled_model", "powertutor_tests.py"),
        ut("triobjective (epsilon-constraint)", "triobjective.math5_tests"),
        ut("benchmarks", "benchmarks.benchmark_tests"),
        ut("math7 (exact box enumeration)", "math7.math7_tests"),
        ut("math8 (formulations)", "math8.math8_tests"),
        ut("math9 (robustness)", "math9.math9_tests"),
        ut("math9b (robustness)", "math9b.math9b_tests"),
        ut("math10 (epsilon-cover)", "math10.math10_tests"),
        ut("math10b (recovery)", "math10b.math10b_tests"),
        ut("math11 (hybrid)", "math11.math11_tests"),
        ut("math12 (constraint generation)", "math12.math12_tests"),
        ut("r6e (indexed inheritance)", "research_finalization.r6e_tests"),
    ],
    "unit_cpsat": [
        ut("math13 (CP-SAT certification)", "math13.math13_tests", CP, CP_ENV),
        ut("math13b (coverage certification)", "math13b.math13b_tests", CP, CP_ENV),
        ut("finalization", "research_finalization.finalization_tests", CP, CP_ENV),
        ut("r3", "research_finalization.r3_tests", CP, CP_ENV),
        ut("r4", "research_finalization.r4_tests", CP, CP_ENV),
        ut("r5", "research_finalization.r5_tests", CP, CP_ENV),
        ut("r6", "research_finalization.r6_tests", CP, CP_ENV),
        ut("r6a", "research_finalization.r6a_tests", CP, CP_ENV),
        ut("r6b", "research_finalization.r6b_tests", CP, CP_ENV),
        ut("r6c", "research_finalization.r6c_tests", CP, CP_ENV),
        ut("r6f", "research_finalization.r6f_tests", CP, CP_ENV),
        ut("r6g", "research_finalization.r6g_tests", CP, CP_ENV),
        ut("r6h", "research_finalization.r6h_tests", CP, CP_ENV),
        ut("r6i", "research_finalization.r6i_tests", CP, CP_ENV),
    ],
    "pytest_project": [
        dict(name="tests/ (formulation, color, CVD, CIEDE2000, phases 1A-2B)", kind="pytest", cmd=[PY, "-B", "-m", "pytest", "-q", "tests", "-p", "no:cacheprovider"],
             env={"PYTHONPATH": "src", "MPLCONFIGDIR": ".cache/phase1a/matplotlib"}, timeout=240),
    ],
}


def parse(kind, text):
    r = dict(tests=None, passed=None, failed=0, errors=0, skipped=0)
    if kind == "unittest":
        m = re.search(r"Ran (\d+) tests? in", text)
        if m:
            r["tests"] = int(m.group(1))
        m = re.search(r"FAILED \((.*?)\)", text)
        if m:
            for k, v in re.findall(r"(failures|errors|skipped)=(\d+)", m.group(1)):
                r[{"failures": "failed"}.get(k, k)] = int(v)
        m = re.search(r"OK \(skipped=(\d+)\)", text)
        if m:
            r["skipped"] = int(m.group(1))
        if r["tests"] is not None:
            r["passed"] = r["tests"] - r["failed"] - r["errors"] - r["skipped"]
    else:
        line = [l for l in text.splitlines() if re.search(r"\d+ (passed|failed|error|skipped)", l)]
        line = line[-1] if line else ""
        for n, k in re.findall(r"(\d+) (passed|failed|errors?|skipped|xfailed|deselected)", line):
            k = {"error": "errors"}.get(k, k)
            if k == "passed":
                r["passed"] = int(n)
            elif k in r:
                r[k] = int(n)
        if r["passed"] is not None:
            r["tests"] = r["passed"] + r["failed"] + r["errors"] + r["skipped"]
    return r


def run(group, budget, out):
    start = time.time()
    res = []
    for s in GROUPS[group]:
        if time.time() - start > budget:
            res.append(dict(name=s["name"], status="NOT_RUN", reason="group budget exhausted"))
            continue
        env = os.environ | s["env"] | {"PYTHONDONTWRITEBYTECODE": "1"}
        cmd = ["/usr/bin/time", "-l"] + s["cmd"]
        t0 = time.time()
        try:
            p = subprocess.run(cmd, cwd=ROOT, env=env, capture_output=True, text=True, timeout=s["timeout"])
            text, rc, to = p.stdout + "\n" + p.stderr, p.returncode, False
        except subprocess.TimeoutExpired as e:
            text, rc, to = ((e.stdout or b"").decode() if isinstance(e.stdout, bytes) else (e.stdout or "")) + "\nTIMEOUT", -9, True
        wall = round(time.time() - t0, 1)
        m = re.search(r"(\d+)\s+maximum resident set size", text)
        rss = round(int(m.group(1)) / 1e6, 1) if m else None
        r = parse(s["kind"], text)
        status = "TIMEOUT" if to else ("PASS" if rc == 0 else "FAIL")
        slug = re.sub(r"[^a-z0-9]+", "_", s["name"].lower()).strip("_")
        (out / f"{group}.{slug}.log").write_text(text[-20000:])
        res.append(dict(name=s["name"], command=" ".join((f"{k}={v}" for k, v in s["env"].items())) + " " + " ".join(s["cmd"]), status=status,
                        returncode=rc, wall_s=wall, peak_rss_mb=rss, **r))
        print(f"{status:7} {s['name']:55} tests={r['tests']} passed={r['passed']} failed={r['failed']} err={r['errors']} skip={r['skipped']} {wall}s", flush=True)
    (out / f"{group}.json").write_text(json.dumps(dict(group=group, wall_s=round(time.time() - start, 1), suites=res), indent=1) + "\n")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("group", choices=sorted(GROUPS))
    ap.add_argument("--budget", type=float, default=400)
    ap.add_argument("--out", default=str(ROOT / "research_finalization/r7a"))
    a = ap.parse_args()
    run(a.group, a.budget, Path(a.out))
