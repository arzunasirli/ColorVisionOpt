"""Read accepted certificates and score domain-matched feasible baseline vectors."""
import json
from hashlib import sha256

import numpy as np

from benchmarks import common
from math10.eps_pareto import tolerance, covers, physical
from math7.pareto_boxes import UNRESOLVED
from triobjective.run_math5 import vec
from verification.enumeration_oracle import dominates

ROOT=common.ROOT


def read(path):
    return json.loads(path.read_text())


def sets(cid):
    if cid.split("-")[0] in {"shop","admin"}:
        path=ROOT/"experiments/phase4d_real_interfaces/results/solves"/f"{cid}.json"
        d=read(path)
        vectors={tuple(r["point"]["objectives"])
                 for r in list(d["endpoint_calls"].values())+d["epsilon_calls"] if r["certified"]}
        return [("phase4d_certified_samples","sampled",None,sorted(vectors),path)]
    result=[]
    for t in ("coarse","medium","fine"):
        recovered=ROOT/"math10b/state"/f"{cid}-{t}.recovery.json"
        path=recovered if recovered.exists() else ROOT/"math10/state"/f"{cid}-{t}.json"
        if path.exists():
            state=read(path)
            complete=not state["pending"] and not any(r["status"]==UNRESOLVED for _,r in state["done"])
            result.append(("math10b_"+t if recovered.exists() else "math10_"+t,
                           "complete_additive_cover" if complete else "partial_additive_cover",
                           t,[tuple(v) for v,_ in state["points"]],path))
    path=ROOT/"math7/state"/(f"{cid}.followup.json" if cid=="darkly-8" else f"{cid}.json")
    if path.exists():
        state=read(path)
        vectors=[tuple(v) for v,_ in state["points"]]
        if cid=="darkly-8" and (len(vectors)!=666 or state["pending"] or
                              any(r["status"]==UNRESOLVED for _,r in state["done"])):
            raise ValueError("The accepted complete Darkly-8 front did not validate")
        result.append(("math7","exact_encoded_front" if cid=="darkly-8" else "partial_certified_front",
                       None,vectors,path))
    samples=common.math5_record(cid)["front"]
    if not all(p["certified"] for p in samples):
        raise ValueError("Reference must contain only certified Math 5 points")
    result.append(("math5","sampled",None,[vec(p) for p in samples],common.MATH5))
    return result


def score(vector, reps, levels, tolerance_name=None):
    """Only call for verified domain-feasible palettes."""
    tol=tolerance(tolerance_name or "medium")
    distance_tol=tolerance("medium")
    scale=np.asarray([distance_tol.eps1,distance_tol.eps2,distance_tol.eps3])
    native=np.asarray(physical(reps,levels))
    delta=native-np.asarray(physical([vector],levels)[0])
    distances=np.max(np.abs(delta)/scale,axis=1)
    i=int(np.argmin(distances))
    def under(axis):
        usable=[r for r in reps if r[axis]<=vector[axis]]
        if not usable:
            return None
        best=min(usable,key=lambda p:(-p[0],p[1],p[2]))
        return {"witness":best,"separation_gain_delta_e00":levels[best[0]]-levels[vector[0]],
                "encoded_fidelity_and_power_deltas":list((np.asarray(physical([best],levels)[0][1:])
                                                         - np.asarray(physical([vector],levels)[0][1:])).tolist())}
    return {"strictly_dominates_count":sum(dominates(r,vector) for r in reps),
            "exact_vector_match":vector in reps,
            "additive_coverage_count":sum(covers(r,vector,levels,tol) for r in reps),
            "coverage_tolerance":tol.name,"coverage_tolerance_raw":[tol.eps1,tol.eps2,tol.eps3],
            "nearest_Linf_medium_units":float(distances[i]),"nearest_witness":reps[i],
            "nearest_separation_delta_e00_delta":-float(delta[i,0]),
            "nearest_weighted_delta_e00_delta":float(delta[i,1]),
            "nearest_encoded_modeled_mW_per_pixel_delta":float(delta[i,2]),
            "best_at_no_more_fidelity":under(1),"best_at_no_more_encoded_power":under(2)}


def compare(rows, instances):
    out=[]
    cached={cid:sets(cid) for cid in instances}
    for row in rows:
        cid=row["instance"]
        if row["method"]=="saved" or not row["feasible"] or cid not in cached or row["encoded"] is None:
            continue
        for name,kind,tname,points,path in cached[cid]:
            data=score(tuple(row["encoded"]),points,instances[cid]["levels"],tname)
            if kind=="complete_additive_cover" and not data["additive_coverage_count"]:
                raise ValueError(f"{cid}: contradiction with accepted coverage certificate")
            if kind=="exact_encoded_front" and not (data["exact_vector_match"] or data["strictly_dominates_count"]):
                raise ValueError("Contradiction with the complete Darkly-8 front")
            out.append({"interface":row["interface"],"instance":cid,"method":row["method"],
                        "set":name,"kind":kind,"references":len(points),"path":str(path.relative_to(ROOT)),
                        "sha256":sha256(path.read_bytes()).hexdigest(),**data})
    return out
