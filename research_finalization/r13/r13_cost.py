"""R13 M2: recover computational cost from stored checkpoints, campaign records and certificates (read-only)."""
import json
from pathlib import Path
R = Path(__file__).resolve().parents[2]; RF = R / "research_finalization"
J = lambda p: json.loads((R / p).read_text())
out = {}

# ---- K=8 fronts: cumulative checkpoint stats (solver time = sum of per-box solve times, NOT wall time)
k8 = {"darkly-8": "math7/state/darkly-8.followup.json", "flatly-8": "research_finalization/r4/state/flatly-8.r4.json",
      "lux-8": "research_finalization/r4/state/lux-8.r4.json"}
for c, p in k8.items():
    d = J(p); st = d["stats"]
    out[c] = {"final_state": p, "vectors": len(d["points"]), "processed_boxes": len(d["done"]), "box_solves": st["box_solves"],
              "milp_calls": st["solver_calls"], "inherited": st["inherited"] + st["inherited_infeasible"],
              "solver_time_s_cumulative": round(st["solve_time_s"], 1)}
# wall-clock pieces (measured)
m13 = J("math13/results/math13_results.json")["darkly8"]
out["darkly-8"]["wall"] = {"math7_enumeration": "not recorded per instance (Math 7 run pooled ~1,170 s wall for flatly-8 + darkly-8 + part of lux-8; MATH7_REPORT)",
    "fresh_rerun_upper_bound_s": {"value": round(767.13 - 237.82, 1), "derivation": "R2B row6f: fresh flatly-8 (2000-solve cap) + darkly-8 + follow-up = 767.13 s wall; minus flatly-8 solver time 237.82 s (a lower bound on its wall time)"},
    "followup_s": J("math7/results/followup_darkly8.json")["wall_s"],
    "global_query_s": round(m13["completeness_check"]["runtime_s"], 2), "global_certificate_incl_control_s": round(m13["certificate_s"], 2),
    "attainment_666_s": round(m13["attain_s"], 2), "nondominance_666_s": round(m13["soundness"]["wall_s"], 2)}
cc = {r["instance"]: r for r in J("research_finalization/results/continuation_check.json")["row6"]}
r6 = J("research_finalization/r6/completeness.json")["instances"]
for c in ("flatly-8", "lux-8"):
    rec = J(f"research_finalization/r4/{c}_recovery.json")
    out[c]["wall"] = {"math7_enumeration": "not recorded per instance; capped at 900 s per instance (2,000 solves or 900 s)",
                      "math7_solver_time_s": {"flatly-8": 250.8, "lux-8": 325.4}[c],
                      "r2b_continuation_s": cc[c]["wall_s"], "r4_recovery_s": rec["wall_s"],
                      "measured_wall_excluding_math7_s": round(cc[c]["wall_s"] + rec["wall_s"], 1),
                      "upper_bound_total_s": round(900 + cc[c]["wall_s"] + rec["wall_s"], 1),
                      "r4_certification_pooled_both_s": 29.5, "global_query_s": r6[c]["global_query"]["runtime_s"],
                      "negative_control_s": r6[c]["negative_control"]["runtime_s"]}
    out[c]["unresolved_milp_boxes"] = len(rec["unresolved_boxes"])

# ---- K=16: per-instance slot wall times per campaign
camp = {"R6B": "r6b", "R6C": "r6c", "R6F": "r6f", "R6H": "r6h"}
for c in ("darkly-16", "flatly-16", "lux-16"):
    rows, tot = [], 0.0
    for ph, d in camp.items():
        e = J(f"research_finalization/{d}/enumeration.json")
        if c not in e["instances"]: continue
        slots = e["instances"][c]["slots"]; used = sum(s["used_s"] for s in slots)
        rows.append({"campaign": ph, "campaign_budget_s": e["budget_s"], "campaign_wall_s": e["wall_s"], "slots": len(slots),
                     "instance_wall_s": round(used, 1), "box_solves": sum(s["box_solves"] for s in slots),
                     "solver_calls": sum(s["solver_calls"] for s in slots),
                     "solver_time_s": round(sum(s.get("solver_time_s", 0) for s in slots), 1) if "solver_time_s" in slots[0] else None,
                     "backend": "CP-SAT" if ph == "R6H" else "HiGHS MILP"})
        tot += used
    fin = {"darkly-16": "research_finalization/r6g/state/darkly-16.r6g.json", "flatly-16": "research_finalization/r6h/state/flatly-16.r6h.json",
           "lux-16": "research_finalization/r6h/state/lux-16.r6h.json"}[c]
    d = J(fin); st = d["stats"]
    out[c] = {"final_state": fin, "vectors": len(d["points"]), "pending": len(d["pending"]), "processed_boxes": len(d["done"]),
              "box_solves": st["box_solves"], "solver_calls_mixed_backends": st["solver_calls"],
              "solver_time_s_cumulative": round(st["solve_time_s"], 1), "campaigns": rows,
              "enumeration_wall_s_sum_of_slots": round(tot, 1)}
rec = J("research_finalization/r6g/recovery.json"); clo = J("research_finalization/r6g/closure.json")
out["darkly-16"]["recovery_wall_s"] = rec["wall_s"]
g = J("research_finalization/r6g/certificates.json")
out["darkly-16"]["global_query_s_reported"] = 46.9
out["darkly-16"]["closure_wall_s_pooled_with_flatly16"] = clo["wall_s"]
out["darkly-16"]["total_measured_enumeration_plus_recovery_s"] = round(out["darkly-16"]["enumeration_wall_s_sum_of_slots"] + rec["wall_s"], 1)

# ---- certification time from per-vector records (attainment + nondominance), by instance, all phases
import sys; sys.path.insert(0, str(R))
cert = {}
def add(c, r):
    cert.setdefault(c, [0, 0.0]); cert[c][0] += 1; cert[c][1] += (r.get("attainer_s") or 0) + (r.get("dominator_s") or 0)
for c in ("flatly-8", "lux-8"):
    for r in J("research_finalization/r4/certification.json")["instances"][c]["records"]: add(c, r)
for ph in ("r6b", "r6c", "r6f"):
    d = J(f"research_finalization/{ph}/certificates.json")["instances"]
    for c in ("darkly-16", "flatly-16", "lux-16"):
        for r in d[c]["individual_certification"]["records"]: add(c, r)
for c, v in J("research_finalization/r6g/closure.json")["instances"].items():
    for r in v["records"]: add(c, r)
for c in ("flatly-16", "lux-16"):
    for r in J("research_finalization/r6h/certificates.json")["instances"][c]["individual_certification"]["records"]: add(c, r)
for r in J("research_finalization/r6i/closure.json")["records"]: add("flatly-16", r)
out["per_vector_certification_records_time_s"] = {c: {"records": n, "attain_plus_nondom_s": round(t, 1)} for c, (n, t) in cert.items()}
(Path(__file__).with_suffix(".json")).write_text(json.dumps(out, indent=1))
print(json.dumps(out, indent=1))
