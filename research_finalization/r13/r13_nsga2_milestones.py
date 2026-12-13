"""R13 m9: NSGA-II exact recovery at the stored evaluation milestones (read-only; NSGA-II is not rerun).

    PYTHONPATH=src:. .venv/bin/python -B research_finalization/r13/r13_nsga2_milestones.py
"""
import json
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[2]
EXACT = {"darkly-8": "math7/state/darkly-8.followup.json", "flatly-8": "research_finalization/r4/state/flatly-8.r4.json",
         "lux-8": "research_finalization/r4/state/lux-8.r4.json", "darkly-16": "research_finalization/r6g/state/darkly-16.r6g.json"}


def main():
    out = {}
    for cid, p in EXACT.items():
        ex = {tuple(v) for v, _ in json.loads((ROOT / p).read_text())["points"]}
        by = {}
        path = ROOT / f"experiments/phase4c_fair_benchmark/results/{cid}_checkpoints.jsonl"
        for line in path.read_text().splitlines():
            r = json.loads(line)
            if r["method"] != "nsga2":
                continue
            for m in r["milestones"]:
                enc = {(-o[0], o[1], o[2]) for o in m["objectives"]}
                by.setdefault(m["evaluations"], []).append(100 * len(enc & ex) / len(ex))
        out[cid] = {str(e): {"median_pct": median(v), "min_pct": min(v), "max_pct": max(v), "runs": len(v)} for e, v in sorted(by.items())}
        print(cid, {e: round(d["median_pct"], 2) for e, d in out[cid].items()})
    Path(__file__).with_name("r13_nsga2_milestones.json").write_text(json.dumps(out, indent=1) + "\n")


if __name__ == "__main__":
    main()
