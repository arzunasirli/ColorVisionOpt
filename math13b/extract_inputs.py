"""Math 13B step 1: export accepted raw separation levels and Math 10 tolerances (read only).

Runs with the PROJECT environment because it reuses the accepted loaders unchanged:

    PYTHONPATH=src .venv/bin/python -B -m math13b.extract_inputs

* math10.run_math10.levels_raw(cid): raw CIEDE2000 separation per rank (10 * normalized level),
  loaded by experiments.run_phase2a.load_cases, which re-verifies every stored rank against
  the published pairwise distances.
* math10.eps_pareto: TOLERANCES, E2/E3, DELTA2/DELTA3 and the power unit p_ref/Q.

Writes only math13b/results/inputs.json. JSON floats round-trip exactly (repr).
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from math10 import eps_pareto as ep
from math10 import run_math10 as r10
from triobjective import run_math5 as m5

ROOT = Path(__file__).resolve().parents[1]
INSTANCES = ("darkly-8", "flatly-8", "lux-8", "darkly-16", "flatly-16", "lux-16")


def sha(p):
    return hashlib.sha256((ROOT / p).read_bytes()).hexdigest()


def main():
    levels = {cid: r10.levels_raw(cid) for cid in INSTANCES}
    for cid, lv in levels.items():
        if any(b <= a for a, b in zip(lv, lv[1:])):
            raise ValueError(f"{cid}: levels not strictly increasing")
    tol = {}
    for name in ep.TOLERANCES:
        t = ep.tolerance(name)
        tol[name] = {"eps1": t.eps1, "eps2": t.eps2, "eps3": t.eps3, "E2": t.E2, "E3": t.E3}
    doc = {
        "levels_raw": levels,
        "tolerances": tol,
        "FID_SCALE": ep.FID_SCALE, "Q": m5.Q, "P_REF": m5.P_REF, "POWER_UNIT": ep.POWER_UNIT,
        "DELTA2": ep.DELTA2, "DELTA3": ep.DELTA3, "GUARD": ep.GUARD,
        "fidelity_rounding_terms": 11, "power_rounding_terms": 12,
        "sources_sha256": {p: sha(p) for p in (
            "math10/eps_pareto.py", "math10/run_math10.py", "experiments/run_phase2a.py",
            "data/derived/phase1c/instances.json", "data/derived/phase1c/pairwise_distances.csv")},
    }
    out = ROOT / "math13b" / "results"
    out.mkdir(parents=True, exist_ok=True)
    (out / "inputs.json").write_text(json.dumps(doc, indent=1) + "\n")
    print({cid: len(lv) for cid, lv in levels.items()}, tol)


if __name__ == "__main__":
    main()
