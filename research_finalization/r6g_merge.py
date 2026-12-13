"""R6G: merged per-instance status from the stored R6F, closure and recovery records (no solver call).

    PYTHONPATH=. math13/.venv/bin/python -B -m research_finalization.r6g_merge
Historical MILP checkpoint labels (`milp_checkpoint`) are kept separate from the independent certificate labels.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
R6F, R6G = ROOT / "research_finalization" / "r6f", ROOT / "research_finalization" / "r6g"
f = json.loads((R6F / "certificates.json").read_text())["instances"]
fe = json.loads((R6F / "enumeration.json").read_text())["instances"]
cl = json.loads((R6G / "closure.json").read_text())["instances"]
rec = json.loads((R6G / "recovery.json").read_text())
lux = json.loads((ROOT / fe["lux-16"]["state"]).read_text())
lux_box = [(bx, r) for bx, r in lux["done"] if r["status"] == "UNRESOLVED"]
out = {"phase": "R6G", "instances": {}}
for cid in ("darkly-16", "flatly-16", "lux-16"):
    x = f[cid]["individual_certification"]
    row = {"r6f_label": f[cid]["label"], "r6f_state_sha256": f[cid]["state_sha256"],
           "milp_checkpoint": {"complete": fe[cid]["complete"], "pending": fe[cid]["after"]["pending"], "unresolved": fe[cid]["after"]["unresolved"]}}
    if cid == "darkly-16":
        ic = rec["individual_certification"]
        row.update(vectors=ic["vectors"], verified=ic["verified_total"], unchecked=ic["unchecked"], r6g_state=rec["state"], r6g_state_sha256=rec["state_sha256"],
                   closure_verified=cl[cid]["summary"]["verified"], recovery_new_vectors=rec["new_vectors"], global_query=rec["global_query"]["status"],
                   leave_one_out_pass=rec["leave_one_out"]["pass"], label=rec["label"],
                   milp_checkpoint={"complete": rec["complete_milp_checkpoint_flag"], "pending": rec["after"]["pending"], "unresolved": rec["after"]["unresolved"]})
    elif cid == "flatly-16":
        s = cl[cid]["summary"]
        row.update(vectors=x["vectors"], verified=x["verified_total"] + s["verified"], unchecked=s["unchecked"], closure_verified=s["verified"],
                   global_query=f[cid]["global_query"]["status"],
                   label="certified partial front (a verified feasible counterexample shows it is incomplete)" if s["unchecked"] == 0 and not s["dominated"] and not s["unresolved"] else "partial front; individual checks incomplete")
    else:
        row.update(vectors=x["vectors"], verified=x["verified_total"], unchecked=x["unchecked"], global_query=f[cid]["global_query"]["status"], label=f[cid]["label"],
                   unresolved_box_inspection={"box": list(lux_box[0][0]), "record": lux_box[0][1],
                                              "cause": "stage 1 NUMERICAL_FAILURE: default, aggregated, aggregated-presolve-off and presolve-off MILP only reached FEASIBLE within the 20 s stage limit; "
                                                       "the marginal formulations returned NUMERICAL_FAILURE; the box took 73.4 s over 31 solver calls; not re-solved in R6G"})
    out["instances"][cid] = row
(R6G / "certificates.json").write_text(json.dumps(out, indent=1, default=str) + "\n")
for c, r in out["instances"].items():
    print(c, r["vectors"], r["verified"], r["unchecked"], r["label"])
