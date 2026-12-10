"""Join Phase 5A outcomes with accepted maximum-separation endpoints, without solving."""
import argparse
import csv
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def summary(output):
    def read(p):
        with p.open() as s:
            return list(csv.DictReader(s))
    approved = {"dashboard": next(r for r in read(ROOT/"experiments/phase3a/results.csv")
                                  if r["instance"]=="flatly-8" and r["selection"]=="maximum_separation")}
    approved.update({r["interface"]:r for r in read(ROOT/"experiments/phase4d_real_interfaces/results/summary.csv")
                     if r["candidate_count"]=="8" and r["palette"]=="maximum_separation"})
    records=[]
    for k in ("dashboard","shop","admin"):
        r=json.loads((output/k/"evaluation.json").read_text())
        opt=r.get("optimization",{})
        manual=approved[k]
        before=r["reference_before"]
        after=opt.get("reference_after") or {}
        record={"interface":k,"nodes":r["nodes"],"fixed_nodes":r["fixed_nodes"],
                "ambiguous_edges":r["ambiguous_edges"],"ambiguous_contexts":r["ambiguous_contexts"],
                "warnings":r["warning_count"],"extraction_s":r["extract_s"],
                "automatic_solid_coverage":r["coverage"].get("solid"),
                "splits":len(r["automatic_match"]["splits"]),"merges":len(r["automatic_match"]["merges"]),
                "corrected":r["correction"],"status":opt.get("status"),"solver_s":opt.get("solve_s"),
                "optimized_scope_coverage":opt.get("coverage"),"editable_optimized_roles":opt.get("editable_roles"),
                "reference_original_worst":before.get("raw_worst"),"reference_after_worst":after.get("raw_worst"),
                "approved_manual_max_worst":float(manual.get("separation_delta_e2000",manual.get("raw_worst_delta_e00"))),
                "reference_original_contrast_failures":len(before.get("failed_wcag",[])),
                "reference_after_contrast_failures":len(after["failed_wcag"]) if "failed_wcag" in after else None,
                "reference_after_critical_failures":len(after["critical_violations"]) if "critical_violations" in after else None,
                "compiled_rendered_contrast_failures":sum(not c["passes"] for c in opt.get("observed_compiled_contexts",[])),
                "optimized_graph_worst":opt.get("point",{}).get("raw_worst_delta_e00")}
        for stage in ("automatic_match","corrected_match"):
            for metric in ("role_matching","separation","contrast"):
                for field in ("precision","recall","f1"):
                    record[f"{stage}_{metric}_{field}"]=r.get(stage,{}).get(metric,{}).get(field)
        records.append(record)
    with (output/"comparison.csv").open("w",newline="") as stream:
        writer=csv.DictWriter(stream,fieldnames=list(records[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)
    (output/"comparison.json").write_text(json.dumps(records,indent=2)+"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("output",type=Path)
    summary(p.parse_args().output)
