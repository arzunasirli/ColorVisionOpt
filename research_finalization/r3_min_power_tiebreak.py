"""R3: minimum-power tie-break analysis (audit item A04). No new optimization algorithm.

For each of the six core instances, take the certified minimum encoded power F3_min (Math 5 payoff row (3,1,2), stored)
and ask the existing Math 13 CP-SAT model for the minimum and maximum achievable separation F1 under
    B0: F3 <= F3_min      (equivalently F3 == F3_min, because F3_min is the global minimum)
    B6: F3 <= F3_min + 6  (6 encoded units, an arbitrary sensitivity budget, see R3_REPORT.md)
Lexicographic stage orders (all stages must be OPTIMAL for a CERTIFIED record):
    max-separation witness : max F1, then min F2, then min F3
    min-separation witness : min F1, then min F2, then min F3
The first is the same (F1, F2) priority that the accepted minimum-power selection uses after F3 (order (3,1,2)).

Two stages, two environments (as in R5):
    PYTHONPATH=. math13/.venv/bin/python -B -m research_finalization.r3_min_power_tiebreak solve --out DIR
    PYTHONPATH=src:. .venv/bin/python -B -m research_finalization.r3_min_power_tiebreak raw --in DIR/witnesses.json --out DIR/raw.json
    PYTHONPATH=. math13/.venv/bin/python -B -m research_finalization.r3_min_power_tiebreak report --out DIR
The `solve` stage calls the `raw` stage itself through a subprocess when --project-python is given.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INSTANCES = ("flatly-8", "flatly-16", "darkly-8", "darkly-16", "lux-8", "lux-16")
BUDGET_S = 540.0          # whole solve stage (limit: 600 s)
CALL_S = 30.0
SIX = 6                   # sensitivity budget in encoded power units
SEP_STAGES = {"max": [("max", lambda o: o[0]), ("min", lambda o: o[1]), ("min", lambda o: o[2])],
              "min": [("min", lambda o: o[0]), ("min", lambda o: o[1]), ("min", lambda o: o[2])]}


def constants():
    inp = json.loads((ROOT / "math13b" / "results" / "inputs.json").read_text())
    q, p_ref = inp["Q"], inp["P_REF"]
    return {"Q": q, "P_REF_mW_per_pixel": p_ref, "unit_mW_per_pixel": p_ref / q,
            "six_units_mW_per_pixel": SIX * p_ref / q, "six_units_uW_per_pixel": SIX * p_ref / q * 1000.0,
            "per_witness_rounding_bound_units": (inp["power_rounding_terms"]) / 2,
            "per_witness_rounding_bound_mW_per_pixel": inp["power_rounding_terms"] / 2 * p_ref / q}


def stored_min_power(cid):
    """Certified Math 5 payoff row (3, 1, 2): objectives and the accepted witness."""
    d = json.loads((ROOT / "triobjective" / "results" / "math5_results.json").read_text())
    rec = next(r for r in d["instances"] if r["id"] == cid)
    row = next(p for p in rec["payoff_table"] if p["order"] == [3, 1, 2])
    if not row["certified"]:
        raise ValueError(f"{cid}: stored minimum-power row is not certified")
    return tuple(row["objectives"]), tuple(row["point"]["candidate_ids"].values())


def solve_stage(out_dir: Path):
    from math13.cpsat_model import CERTIFIED, INFEASIBLE, Model
    t0 = time.perf_counter()
    deadline = t0 + BUDGET_S
    result = {"constants": constants(), "instances": {}}
    for cid in INSTANCES:
        raw = json.loads((ROOT / "triobjective" / "instances" / f"{cid}.json").read_text())
        model = Model(raw)
        (s1, s2, f3min), accepted = stored_min_power(cid)
        entry = {"stored_min_power_vector": [s1, s2, f3min], "accepted_assignment": list(accepted), "witnesses": {}}
        # F3_min lower-bound check by CP-SAT: no feasible assignment with F3 <= F3_min - 1 (dual to the stored value)
        rec = model.lexicographic([("min", lambda o: o[2])], eps3=f3min - 1, time_limit=CALL_S, deadline=deadline)
        entry["lower_bound_check"] = {"F3_le_Fmin_minus_1": rec.status, "raw_statuses": rec.raw_statuses}
        for label, extra in (("B0", 0), ("B6", SIX)):
            for kind in ("max", "min"):
                rec = model.lexicographic(SEP_STAGES[kind], eps3=f3min + extra, time_limit=CALL_S, deadline=deadline)
                entry["witnesses"][f"{label}_{kind}"] = {
                    "budget": label, "budget_F3": f3min + extra, "kind": kind, "status": rec.status,
                    "raw_statuses": rec.raw_statuses, "stage_values": rec.objective_values,
                    "assignment": list(rec.assignment) if rec.assignment else None,
                    "vector": list(rec.vector) if rec.vector else None, "runtime_s": round(rec.runtime_s, 3),
                    "note": rec.note, "certified": rec.status == CERTIFIED}
        result["instances"][cid] = entry
        print(f"[{time.perf_counter() - t0:6.1f}s] {cid} done", flush=True)
    result["solve_wall_s"] = round(time.perf_counter() - t0, 2)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "witnesses.json").write_text(json.dumps(result, indent=1) + "\n")
    return result


def raw_stage(inp: Path, out: Path):
    """Project environment: unrounded double-precision metrics via the project's own validator."""
    from benchmarks import common
    from triobjective import run_math5 as m5
    data = json.loads(inp.read_text())
    res = {}
    for cid, entry in data["instances"].items():
        case, inst, alpha, held = common.instance(cid)
        rows = {"accepted": (entry["accepted_assignment"], entry["stored_min_power_vector"])}
        rows.update({k: (w["assignment"], w["vector"]) for k, w in entry["witnesses"].items() if w["assignment"]})
        res[cid] = {}
        for k, (a, v) in rows.items():
            p = m5.verify(case, inst, alpha, held, tuple(a), tuple(v))
            if m5.vec(p) != tuple(v):
                raise ValueError(f"{cid}/{k}: project evaluator disagrees with the claimed vector")
            res[cid][k] = {"separation_delta_e2000": p["worst_separation_delta_e2000"], "worst_edge": p["worst_edge"],
                           "fidelity_delta_e2000": p["fidelity_weighted_delta_e2000"],
                           "power_mW_per_pixel": p["power_mW_per_pixel_area_weighted"], "encoded": list(m5.vec(p)),
                           "candidate_ids": p["candidate_ids"]}
    out.write_text(json.dumps(res, indent=1) + "\n")
    return res


def build_report(w, raw):
    """Merge solver witnesses with raw metrics; classify each instance. Pure function (unit tested)."""
    c = w["constants"]
    unit = c["unit_mW_per_pixel"]
    rows = []
    for cid, e in w["instances"].items():
        f3min = e["stored_min_power_vector"][2]
        ws = e["witnesses"]
        acc = raw[cid]["accepted"]
        row = {"instance": cid, "F3_min": f3min, "lower_bound_check": e["lower_bound_check"]["F3_le_Fmin_minus_1"],
               "accepted_separation_dE00": acc["separation_delta_e2000"], "accepted_F1": e["stored_min_power_vector"][0]}
        for k, wi in ws.items():
            r = raw[cid].get(k)
            row[k] = {"certified": wi["certified"], "status": wi["status"], "raw_statuses": wi["raw_statuses"],
                      "F1": wi["vector"][0] if wi["vector"] else None, "F2": wi["vector"][1] if wi["vector"] else None,
                      "F3": wi["vector"][2] if wi["vector"] else None,
                      "separation_dE00": r["separation_delta_e2000"] if r else None,
                      "fidelity_dE00": r["fidelity_delta_e2000"] if r else None,
                      "power_mW_per_pixel": r["power_mW_per_pixel"] if r else None,
                      "power_uW_per_pixel": r["power_mW_per_pixel"] * 1000 if r else None,
                      "unrounded_minus_encoded_units": (r["power_mW_per_pixel"] / unit - wi["vector"][2]) if r else None}
        allc = all(ws[k]["certified"] for k in ws) and row["lower_bound_check"] == "INFEASIBLE"
        b0max, b0min, b6max, b6min = (row[k]["F1"] for k in ("B0_max", "B0_min", "B6_max", "B6_min"))
        row["all_certified"] = allc
        row["accepted_equals_B0_max"] = row["accepted_F1"] == b0max
        row["tie_spread_B0_units"] = b0max - b0min
        row["gain_B6_over_B0_max_units"] = b6max - b0max
        row["gain_B6_dE00"] = row["B6_max"]["separation_dE00"] - row["B0_max"]["separation_dE00"]
        row["classification"] = ("separation_gain_with_6_units" if b6max > b0max else "no_gain_with_6_units")
        row["tie_break_dependence_at_B0"] = ("lexicographic_order_irrelevant_already_max" if row["accepted_equals_B0_max"]
                                             else "accepted_selection_below_B0_max")
        rows.append(row)
    return rows


def report_stage(out_dir: Path):
    w = json.loads((out_dir / "witnesses.json").read_text())
    raw = json.loads((out_dir / "raw.json").read_text())
    rows = build_report(w, raw)
    (out_dir / "results.json").write_text(json.dumps({"constants": w["constants"], "solve_wall_s": w["solve_wall_s"], "rows": rows}, indent=1) + "\n")
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=("solve", "raw", "report"))
    ap.add_argument("--out", type=Path, default=ROOT / "research_finalization" / "r3")
    ap.add_argument("--in", dest="inp", type=Path)
    ap.add_argument("--project-python")
    a = ap.parse_args()
    if a.stage == "solve":
        solve_stage(a.out)
        if a.project_python:
            subprocess.run([a.project_python, "-B", "-m", "research_finalization.r3_min_power_tiebreak", "raw",
                            "--in", str(a.out / "witnesses.json"), "--out", str(a.out / "raw.json")],
                           check=True, cwd=ROOT, env={"PYTHONPATH": "src:.", "PATH": "/usr/bin:/bin"})
            report_stage(a.out)
    elif a.stage == "raw":
        raw_stage(a.inp, a.out if a.out.suffix == ".json" else a.out / "raw.json")
    else:
        report_stage(a.out)


if __name__ == "__main__":
    main()
