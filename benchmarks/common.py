"""Shared loading for Math 6: the six Math 5 instances, their epsilon grids and references."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from experiments import run_phase2a as p2a
from triobjective import run_math5 as m5

ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT / "benchmarks"
RESULTS = BENCH / "results"
MATH5 = ROOT / "triobjective" / "results" / "math5_results.json"


@lru_cache(maxsize=1)
def math5():
    return json.loads(MATH5.read_text())


@lru_cache(maxsize=1)
def cases():
    return {c.metadata["id"]: c for c in p2a.load_cases()}


@lru_cache(maxsize=None)
def instance(cid):
    """(case, oracle Instance, alpha, held) exactly as built by Math 5."""
    case = cases()[cid]
    alpha, _, held = m5.theme_power_inputs(case.metadata["theme"])
    raw, inst = m5.build_model(case, alpha, held)
    stored = json.loads((ROOT / "triobjective" / "instances" / f"{cid}.json").read_text())
    if raw != stored:
        raise ValueError(f"rebuilt instance {cid} differs from the committed Math 5 instance")
    return case, inst, alpha, held


def math5_record(cid):
    return next(r for r in math5()["instances"] if r["id"] == cid)
