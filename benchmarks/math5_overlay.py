"""Math 5 correction overlay (Math 6 follow-up). No solver is run.

    PYTHONPATH=src .venv/bin/python -B -m benchmarks.math5_overlay

Inputs (read-only): triobjective/results/math5_results.json (accepted Math 5),
benchmarks/results/uncertified_resolution.json (Math 6 certified re-solves) and
triobjective/results/math5_selected_palettes.json (the 24 frozen selections used by Phase 3A).

Steps
1. Rebuild every sampled point set exactly as Math 5 did (payoff endpoints + verified cell points)
   and check that m5.nondominated reproduces the committed fronts and m5.representatives the
   committed selections. Any mismatch aborts.
2. Apply the three corrections: replace each previously uncertified cell's point and status with
   the certified Math 6 result (the stored, independently verified point; re-verified here).
3. Recompute the nondominated sets and the four representatives per instance and diff them
   against the frozen selections.
Writes benchmarks/results/math5_correction_overlay.{json,md}. Original artifacts are untouched.
"""

from __future__ import annotations

import json

from benchmarks import common
from triobjective import run_math5 as m5

SELECTED = common.ROOT / "triobjective" / "results" / "math5_selected_palettes.json"


def points_for(rec, corrections):
    pts = [{**r["point"], "certified": True, "sources": [f"payoff{tuple(r['order'])}"]} for r in rec["payoff_table"]]
    for c in rec["cells"]:
        key = (rec["id"], c["eps2_index"], c["eps3_index"])
        point, certified = c["point"], c["certified"]
        if key in corrections:
            point, certified = corrections[key], True
        if point is not None:
            pts.append({**point, "certified": certified, "sources": [f"cell({c['eps2_index']},{c['eps3_index']})"]})
    return pts


def representatives(rec, front):
    reps = m5.representatives({"payoff_table": rec["payoff_table"], "front": front})
    return {k: m5.vec(v) for k, v in reps.items()}, reps


def load_corrections():
    corrections, records = {}, []
    for cell in json.loads((common.RESULTS / "uncertified_resolution.json").read_text()):
        if not cell["resolved"]:
            continue
        case, inst, alpha, held = common.instance(cell["instance"])
        attempt = next(a for a in cell["attempts"] if a["certified"])
        ids = tuple(attempt["verified_point"]["candidate_ids"][r] for r in m5.ROLES)
        point = m5.verify(case, inst, alpha, held, ids, tuple(attempt["objectives"]), cell["eps2"], cell["eps3"])
        if m5.vec(point) != tuple(attempt["objectives"]):
            raise ValueError("stored point does not re-verify")
        corrections[(cell["instance"], cell["eps2_index"], cell["eps3_index"])] = point
        records.append({"instance": cell["instance"], "cell": [cell["eps2_index"], cell["eps3_index"]],
                        "eps2": cell["eps2"], "eps3": cell["eps3"], "math5_status": cell["math5_status"],
                        "certified_value_z_G": cell["certified_value"], "certified_vector": list(m5.vec(point)),
                        "certified_by": cell["certifying_strategies"]})
    return corrections, records


def run():
    selected = json.loads(SELECTED.read_text())["palettes"]
    corrections, records = load_corrections()
    for r in records:
        rec = common.math5_record(r["instance"])
        old = next(c for c in rec["cells"] if [c["eps2_index"], c["eps3_index"]] == r["cell"])
        r["math5_vector"] = None if old["point"] is None else list(m5.vec(old["point"]))
        r["math5_stage1"] = {k: old["stage1"][k] for k in ("status", "incumbent", "bound")}
    out = {"inputs_sha256": {p: m5.sha256(common.ROOT / p) for p in (
               "triobjective/results/math5_results.json", "triobjective/results/math5_selected_palettes.json",
               "benchmarks/results/uncertified_resolution.json")},
           "corrections": records, "instances": []}
    for rec in common.math5()["instances"]:
        base_front = m5.nondominated(points_for(rec, {}))
        if [m5.vec(p) for p in base_front] != [m5.vec(p) for p in rec["front"]]:
            raise ValueError(f"reconstruction does not reproduce the committed front for {rec['id']}")
        base_reps, _ = representatives(rec, base_front)
        frozen = {k: tuple(v["encoded"]) for k, v in selected[rec["id"]].items()}
        if base_reps != frozen or base_reps != {k: tuple(v) for k, v in rec["representatives"].items()}:
            raise ValueError(f"reconstruction does not reproduce the frozen selections for {rec['id']}")

        front = m5.nondominated(points_for(rec, corrections))
        reps, rep_points = representatives(rec, front)
        old_v = {m5.vec(p) for p in base_front}
        new_v = {m5.vec(p) for p in front}
        changed = {k: {"frozen": list(frozen[k]), "corrected": list(reps[k])} for k in reps if reps[k] != frozen[k]}
        out["instances"].append({
            "id": rec["id"],
            "affected": any(k[0] == rec["id"] for k in corrections),
            "front_size": {"math5": len(base_front), "corrected": len(front)},
            "added_points": sorted(map(list, new_v - old_v)), "removed_points": sorted(map(list, old_v - new_v)),
            "uncertified_points_in_corrected_front": sum(not p["certified"] for p in front),
            "corrected_front": [{"vector": list(m5.vec(p)), "certified": p["certified"], "sources": p["sources"],
                                 "separation_normalized": p["separation_normalized"],
                                 "fidelity_weighted_delta_e2000": p["fidelity_weighted_delta_e2000"],
                                 "power_mW_per_pixel_area_weighted": p["power_mW_per_pixel_area_weighted"],
                                 "candidate_ids": p["candidate_ids"]} for p in front],
            "representatives": {k: list(v) for k, v in reps.items()},
            "selection_changes": changed,
            "changed_selection_palettes": {k: {"candidate_ids": rep_points[k]["candidate_ids"],
                                               "assignment_hex": rep_points[k]["assignment_hex"]} for k in changed},
        })
    out["summary"] = {
        "selections_checked": sum(len(i["representatives"]) for i in out["instances"]),
        "selections_changed": sum(len(i["selection_changes"]) for i in out["instances"]),
        "instances_with_front_changes": [i["id"] for i in out["instances"] if i["added_points"] or i["removed_points"]],
    }
    (common.RESULTS / "math5_correction_overlay.json").write_text(json.dumps(out, indent=1) + "\n")
    write_md(out)
    return out


def write_md(out):
    s = out["summary"]
    lines = ["# Math 5 correction overlay (generated by math5_overlay.py)", "",
             "Accepted Math 5 artifacts are unchanged; this overlay records the effect of the three cells certified in Math 6. "
             "Power values are modeled historical Nexus One (PowerTutor) values, not measurements.", "",
             "## Corrected cells", "", "| Instance | Cell (eps2, eps3 index) | Math 5 status | Math 5 vector | Certified vector | Certified by |",
             "| --- | --- | --- | --- | --- | --- |"]
    for r in out["corrections"]:
        lines.append(f"| {r['instance']} | ({r['cell'][0]},{r['cell'][1]}) | {r['math5_status']} (stage 1 {r['math5_stage1']['incumbent']} ≤ z ≤ "
                     f"{r['math5_stage1']['bound']}) | {tuple(r['math5_vector'])} | {tuple(r['certified_vector'])} | "
                     f"{'; '.join(r['certified_by'])} |")
    lines += ["", "## Sampled nondominated sets", "", "| Instance | Math 5 points | Corrected points | Added | Removed |",
              "| --- | --- | --- | --- | --- |"]
    for i in out["instances"]:
        lines.append(f"| {i['id']} | {i['front_size']['math5']} | {i['front_size']['corrected']} | "
                     f"{', '.join(str(tuple(v)) for v in i['added_points']) or '—'} | "
                     f"{', '.join(str(tuple(v)) for v in i['removed_points']) or '—'} |")
    lines += ["", f"## Representative selections: {s['selections_changed']} of {s['selections_checked']} change", ""]
    for i in out["instances"]:
        for k, v in i["selection_changes"].items():
            lines.append(f"- {i['id']} {k}: {tuple(v['frozen'])} → {tuple(v['corrected'])}")
    if not s["selections_changed"]:
        lines.append("- None.")
    (common.RESULTS / "math5_correction_overlay.md").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    result = run()
    print(json.dumps(result["summary"], indent=1))
    for i in result["instances"]:
        if i["affected"]:
            print(i["id"], i["front_size"], "added", i["added_points"], "removed", i["removed_points"], "changes", i["selection_changes"])
