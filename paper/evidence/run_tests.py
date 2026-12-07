"""Run the existing independent test suites and save a Phase 2C receipt."""

import json
import os
from pathlib import Path
import re
import subprocess
import sys
from time import perf_counter


ROOT = Path(__file__).resolve().parents[2]
SUITES = {
    "project": ["-m", "pytest", "-q", "tests"],
    "enumeration_oracle": ["-m", "unittest", "discover", "-s", "verification", "-p", "oracle_tests.py", "-v"],
    "milp_prototype": ["-m", "unittest", "discover", "-s", "solver_prototype", "-p", "prototype_tests.py", "-v"],
    "oled_evidence": ["-m", "unittest", "discover", "-s", "oled_model", "-p", "oled_tests.py", "-v"],
    "powertutor": ["-m", "unittest", "discover", "-s", "oled_model", "-p", "powertutor_tests.py", "-v"],
}


def main():
    env = os.environ | {"PYTHONPATH": "src", "PYTHONDONTWRITEBYTECODE": "1"}
    env.setdefault("MPLCONFIGDIR", str(ROOT / ".cache/phase1a/matplotlib"))
    results = []
    for name, args in SUITES.items():
        start = perf_counter()
        command = [sys.executable, "-B", *args]
        run = subprocess.run(command, cwd=ROOT, env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        count = re.search(r"(\d+) passed" if name == "project" else r"Ran (\d+) tests?", run.stdout)
        skipped = re.search(r"(\d+) skipped" if name == "project" else r"skipped=(\d+)", run.stdout)
        results.append({
            "suite": name, "command": [".venv/bin/python", "-B", *args],
            "exit_code": run.returncode, "reported_count": int(count[1]) if count else None,
            "skipped": int(skipped[1]) if skipped else 0, "elapsed_s": perf_counter() - start, "output": run.stdout,
        })
        print(f"{name}: exit {run.returncode}, count {results[-1]['reported_count']}", flush=True)
    Path(__file__).with_name("test_receipt.json").write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    return int(any(row["exit_code"] for row in results))


if __name__ == "__main__":
    raise SystemExit(main())
