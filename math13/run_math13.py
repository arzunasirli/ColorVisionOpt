"""Math 13: independent CP-SAT cross-validation of the accepted finite models.

Run from the repository root with the isolated environment:

    PYTHONPATH=. math13/.venv/bin/python -B -m math13.run_math13

Reads (never writes): verification/enumeration_oracle.py, verification/fixtures/,
triobjective/instances/*.json, triobjective/results/math5_results.json,
math7/state/*.json, math10/state/*.json. Writes only math13/results/.

Strict 300 s wall budget for the whole run (oracle time included); every CP-SAT
call is capped at min(PER_CALL, remaining).
"""

from __future__ import annotations

import hashlib
import itertools
import json
import platform
import random
import resource
import sys
import time
from pathlib import Path

import ortools

from math13.cpsat_model import CERTIFIED, INFEASIBLE, UNCERTIFIED, Model, verify_assignment, independent_evaluate
from verification import enumeration_oracle as oracle

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "math13" / "results"
BUDGET_S = 300.0
PER_CALL_S = 10.0
DARKLY8_ENUM_CAP_S = 60.0
INSTANCES = ("flatly-8", "flatly-16", "darkly-8", "darkly-16", "lux-8", "lux-16")
ALL_ORDERS = tuple(itertools.permutations((1, 2, 3)))

LOG: list = []


def log(msg):
    line = f"[{time.perf_counter() - T0:7.1f}s] {msg}"
    LOG.append(line)
    print(line, flush=True)


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def kw():
    return {"time_limit": PER_CALL_S, "deadline": DEADLINE}


def load_raw(name):
    return json.loads((ROOT / "triobjective" / "instances" / f"{name}.json").read_text())


# ---------------------------------------------------------------------------
# Small instances
# ---------------------------------------------------------------------------


def synthetic(seed):
    """Seeded random instance in the oracle contract. Small value ranges force ties;
    dense-conflict seeds give infeasible instances; some seeds add pair power."""
    rng = random.Random(seed)
    n_roles = rng.randint(3, 5)
    roles = {f"R{r}": [f"c{a}" for a in range(rng.randint(2, 4))] for r in range(n_roles)}
    names = list(roles)
    tie = seed % 3 == 0
    hi = 3 if tie else 50
    raw = {
        "description": f"Math 13 synthetic seed {seed}",
        "roles": roles,
        "fidelity": {r: {c: rng.randint(0, hi) for c in roles[r]} for r in names},
        "power": {r: {c: rng.randint(0, hi) for c in roles[r]} for r in names},
        "power_constant": rng.randint(0, 10),
        "edges": [],
        "conflicts": [],
    }
    for i, j in itertools.combinations(names, 2):
        if rng.random() < 0.6 or not raw["edges"]:
            raw["edges"].append({"roles": [i, j], "separation": {a: {b: rng.randint(0, hi) for b in roles[j]}
                                                                 for a in roles[i]}})
    if seed % 2 == 1:
        raw["pair_power"] = [{"roles": [names[1], names[0]],
                              "table": {a: {b: rng.randint(0, hi) for b in roles[names[0]]} for a in roles[names[1]]}}]
    density = 0.97 if seed % 8 == 5 else 0.25
    for i, j in itertools.combinations(names, 2):
        for a in roles[i]:
            for b in roles[j]:
                if rng.random() < density:
                    raw["conflicts"].append([[i, a], [j, b]])
    if seed % 8 == 5:   # guarantee infeasibility: forbid every pair between the first two roles
        raw["conflicts"] = [[[names[0], a], [names[1], b]] for a in roles[names[0]] for b in roles[names[1]]]
    return raw


def reduce_instance(raw, k):
    """Keep the first k candidates of every role; tables and conflicts restricted accordingly."""
    keep = {r: cands[:k] for r, cands in raw["roles"].items()}
    out = {"description": f"reduced to first {k} candidates per role", "roles": keep,
           "fidelity": {r: {c: raw["fidelity"][r][c] for c in keep[r]} for r in keep},
           "power": {r: {c: raw["power"][r][c] for c in keep[r]} for r in keep},
           "power_constant": raw.get("power_constant", 0),
           "edges": [{"roles": e["roles"], "separation": {a: {b: e["separation"][a][b] for b in keep[e["roles"][1]]}
                                                          for a in keep[e["roles"][0]]}} for e in raw["edges"]],
           "conflicts": [c for c in raw.get("conflicts", []) if all(cand in keep[role] for role, cand in c)]}
    if raw.get("pair_power"):
        out["pair_power"] = [{"roles": t["roles"], "table": {a: {b: t["table"][a][b] for b in keep[t["roles"][1]]}
                                                             for a in keep[t["roles"][0]]}} for t in raw["pair_power"]]
    return out


def compare_small(name, raw):
    """Full comparison against exhaustive enumeration."""
    M = Model(raw)
    inst = M.inst
    row = {"instance": name, "assignments": oracle.count_assignments(inst), "checks": 0, "mismatches": [],
           "uncertified": 0, "lex_ties": 0, "eps_vector_ties": 0}
    t0 = time.perf_counter()
    full = oracle.pareto_front(inst)
    row["hard_feasible"] = full.hard_feasible
    row["feasible"] = full.hard_feasible > 0
    # lexicographic optima in all six orders
    for order in ALL_ORDERS:
        ref = oracle.lexicographic_optimum(inst, order)
        rec = M.lex_order(order, **kw())
        row["checks"] += 1
        if rec.status == UNCERTIFIED:
            row["uncertified"] += 1
            continue
        if ref is None:
            if rec.status != INFEASIBLE:
                row["mismatches"].append(f"lex{order}: oracle infeasible, cp-sat {rec.status}")
        else:
            row["lex_ties"] += len(ref.assignments) > 1
            if rec.status != CERTIFIED or rec.vector != ref.objectives:
                row["mismatches"].append(f"lex{order}: oracle {ref.objectives}, cp-sat {rec.status} {rec.vector}")
            elif rec.assignment not in ref.assignments:
                row["mismatches"].append(f"lex{order}: cp-sat assignment not among oracle witnesses")
    # epsilon-constraint on a budget grid (includes an infeasible budget pair when feasible)
    table = oracle.payoff_table(inst)
    w2, w3 = oracle.range_weights(table) if table else (1, 1)
    if table:
        f2s = sorted({p.objectives[1] for p in full.points})
        f3s = sorted({p.objectives[2] for p in full.points})
        e2 = sorted({f2s[0] - 1, f2s[0], f2s[len(f2s) // 2], f2s[-1], None}, key=lambda v: (v is None, v))
        e3 = sorted({f3s[0], f3s[len(f3s) // 2], None}, key=lambda v: (v is None, v))
    else:
        e2, e3 = [None, 0], [None]
    for eps2 in e2:
        for eps3 in e3:
            ref = oracle.epsilon_constraint(inst, eps2, eps3, w2, w3)
            rec = M.epsilon_constraint(eps2, eps3, w2, w3, **kw())
            row["checks"] += 1
            if rec.status == UNCERTIFIED:
                row["uncertified"] += 1
                continue
            if ref.status == oracle.INFEASIBLE:
                if rec.status != INFEASIBLE:
                    row["mismatches"].append(f"eps({eps2},{eps3}): oracle infeasible, cp-sat {rec.status}")
                continue
            row["eps_vector_ties"] += len(ref.points) > 1
            vecs = {p.objectives for p in ref.points}
            if rec.status != CERTIFIED or rec.objective_values != [ref.z_star, ref.g_star] or rec.vector not in vecs:
                row["mismatches"].append(f"eps({eps2},{eps3}): oracle z*={ref.z_star} g*={ref.g_star} {sorted(vecs)}, "
                                         f"cp-sat {rec.status} {rec.objective_values} {rec.vector}")
    # complete Pareto set (independent CP-SAT enumeration) vs oracle
    status, front, solves = M.pareto_front(**kw())
    row["checks"] += 1
    ref_front = [p.objectives for p in full.points]
    row["front_size"] = len(ref_front)
    row["front_solves"] = solves
    if status != CERTIFIED:
        row["uncertified"] += 1
    elif front != ref_front:
        row["mismatches"].append(f"front: oracle {len(ref_front)} vectors, cp-sat {len(front)}")
    # completeness certificate: oracle front leaves nothing uncovered; dropping a point is detected
    if ref_front:
        u = M.find_uncovered(ref_front, **kw())
        row["checks"] += 1
        if u.status != INFEASIBLE:
            row["mismatches"].append(f"uncovered check on oracle front: {u.status}")
        u = M.find_uncovered(ref_front[1:], **kw())
        row["checks"] += 1
        if u.status != CERTIFIED:
            row["mismatches"].append(f"dropped-point detection failed: {u.status}")
    row["wall_s"] = time.perf_counter() - t0
    return row


# ---------------------------------------------------------------------------
# Main benchmark instances
# ---------------------------------------------------------------------------


def main_instance(m5, name):
    raw = load_raw(name)
    M = Model(raw)
    out = {"instance": name, "payoff": [], "cells": [], "front": []}
    for r in m5["payoff_table"]:
        rec = M.lex_order(tuple(r["order"]), **kw())
        ref = tuple(r["objectives"]) if r["objectives"] else None
        same_assign = rec.assignment is not None and r["point"] and \
            tuple(r["point"]["candidate_ids"][role] for role in raw["roles"]) == rec.assignment
        out["payoff"].append({"order": r["order"], "math5_status": r["status"], "math5_certified": r["certified"],
                              "math5_vector": ref, "cpsat_status": rec.status, "cpsat_raw": rec.raw_statuses,
                              "cpsat_vector": rec.vector, "agree": rec.status == CERTIFIED and rec.vector == ref,
                              "same_assignment": bool(same_assign), "runtime_s": rec.runtime_s})
    w2, w3 = m5["weights"]
    for c in m5["cells"]:
        rec = M.epsilon_constraint(c["eps2"], c["eps3"], w2, w3, **kw())
        m5z = c["stage1"]["incumbent"] if c["stage1"] else None
        m5g = c["stage2"]["incumbent"] if c["stage2"] else None
        m5v = (c["point"]["F1_rank"], c["point"]["F2_encoded"], c["point"]["F3_encoded"]) if c["point"] else None
        if c["certified"]:
            agree = rec.status == CERTIFIED and rec.objective_values == [m5z, m5g]
            kind = "certified_optimum"
        elif c["status"] == "INFEASIBLE":
            agree = rec.status == INFEASIBLE
            kind = "infeasible"
        else:
            agree = None      # Math 5 did not certify; CP-SAT outcome reported separately
            kind = "math5_uncertified"
        out["cells"].append({"eps2": c["eps2"], "eps3": c["eps3"], "kind": kind, "math5_status": c["status"],
                             "math5_z": m5z, "math5_g": m5g, "math5_vector": m5v,
                             "cpsat_status": rec.status, "cpsat_raw": rec.raw_statuses,
                             "cpsat_z_g": rec.objective_values or None, "cpsat_vector": rec.vector,
                             "same_vector": m5v is not None and rec.vector == m5v,
                             "agree": agree, "runtime_s": rec.runtime_s})
    for p in m5["front"]:
        v = (p["F1_rank"], p["F2_encoded"], p["F3_encoded"])
        ids = tuple(p["candidate_ids"][role] for role in raw["roles"])
        verify_assignment(raw, M.inst, ids, claimed=v)
        dom = M.find_dominator(v, **kw())
        out["front"].append({"vector": v, "math5_certified": p["certified"], "dominator_search": dom.status,
                             "nondominated_proven": dom.status == INFEASIBLE, "runtime_s": dom.runtime_s})
    return out


def stored_point_soundness(name, points, source):
    """Re-verify stored witnesses, then prove each stored vector nondominated with CP-SAT."""
    raw = load_raw(name)
    M = Model(raw)
    res = {"instance": name, "source": source, "points": len(points), "witness_verified": 0,
           "proven_nondominated": 0, "dominated": [], "uncertified": 0, "mutually_nondominated": None}
    vecs = []
    t0 = time.perf_counter()
    for vec, names in points:
        vec = tuple(vec)
        verify_assignment(raw, M.inst, names, claimed=vec)
        res["witness_verified"] += 1
        vecs.append(vec)
        rec = M.find_dominator(vec, **kw())
        if rec.status == INFEASIBLE:
            res["proven_nondominated"] += 1
        elif rec.status == CERTIFIED:
            res["dominated"].append([vec, rec.vector])
        else:
            res["uncertified"] += 1
    res["mutually_nondominated"] = not any(oracle.dominates(u, v) for u in vecs for v in vecs)
    res["wall_s"] = time.perf_counter() - t0
    return res


def darkly8_complete():
    raw = load_raw("darkly-8")
    M = Model(raw)
    state = json.loads((ROOT / "math7/state/darkly-8.followup.json").read_text())
    pts = [tuple(p[0]) for p in state["points"]]
    res = {"math7_points": len(pts), "distinct": len(set(pts)),
           "math7_pending": len(state["pending"])}
    t0 = time.perf_counter()
    att = [M.find_attainer(p, **kw()) for p in pts]
    res["attained"] = sum(r.status == CERTIFIED for r in att)
    res["attain_s"] = time.perf_counter() - t0
    soundness = stored_point_soundness("darkly-8", state["points"], "math7 darkly-8 complete front")
    res["soundness"] = soundness
    t1 = time.perf_counter()
    unc = M.find_uncovered(pts, **kw())
    res["completeness_check"] = {"status": unc.status, "raw": unc.raw_statuses, "runtime_s": unc.runtime_s,
                                 "interpretation": "INFEASIBLE proves every feasible vector is weakly dominated "
                                                   "by one of the 666 vectors"}
    neg = M.find_uncovered(pts[1:], **kw())
    res["negative_control_drop_first"] = {"status": neg.status, "found": neg.vector, "dropped": pts[0]}
    res["complete_certified"] = (res["attained"] == len(pts) and soundness["proven_nondominated"] == len(pts)
                                 and unc.status == INFEASIBLE)
    res["certificate_s"] = time.perf_counter() - t1
    # independent self-enumeration (different algorithm from Math 7 boxes), time-capped
    cap = min(DARKLY8_ENUM_CAP_S, DEADLINE - time.perf_counter() - 5)
    if cap > 1:
        t2 = time.perf_counter()
        status, front, solves = M.pareto_front(time_limit=PER_CALL_S, deadline=time.perf_counter() + cap)
        res["self_enumeration"] = {"status": status, "found": len(front), "solves": solves,
                                   "all_in_math7_front": set(front) <= set(pts),
                                   "equals_math7_front": status == CERTIFIED and set(front) == set(pts),
                                   "wall_s": time.perf_counter() - t2, "cap_s": cap}
    else:
        res["self_enumeration"] = {"status": "NOT_RUN", "reason": "budget"}
    return res


# ---------------------------------------------------------------------------


def main():
    global T0, DEADLINE
    T0 = time.perf_counter()
    DEADLINE = T0 + BUDGET_S
    OUT.mkdir(parents=True, exist_ok=True)
    doc = {"meta": {"solver": f"OR-Tools CP-SAT {ortools.__version__}", "python": platform.python_version(),
                    "machine": platform.machine(), "budget_s": BUDGET_S, "per_call_s": PER_CALL_S,
                    "workers": 8, "certification_rule": "only CP-SAT OPTIMAL / INFEASIBLE count; FEASIBLE or "
                    "UNKNOWN are UNCERTIFIED and never counted as agreement",
                    "inputs_sha256": {p: sha256(ROOT / p) for p in (
                        "verification/enumeration_oracle.py", "verification/fixtures/tie_instance.json",
                        "triobjective/results/math5_results.json", "math7/state/darkly-8.followup.json",
                        "math7/state/flatly-8.json", "math7/state/lux-8.json",
                        *[f"triobjective/instances/{n}.json" for n in INSTANCES])}}}

    # A. small instances against exhaustive enumeration
    small = []
    cases = [("tie_fixture", json.loads((ROOT / "verification/fixtures/tie_instance.json").read_text()))]
    cases += [(f"synthetic-{s}", synthetic(s)) for s in range(24)]
    for theme in ("darkly", "flatly", "lux"):
        cases.append((f"{theme}-8-reduced-k2", reduce_instance(load_raw(f"{theme}-8"), 2)))
    cases.append(("darkly-8-reduced-k3", reduce_instance(load_raw("darkly-8"), 3)))
    for name, raw in cases:
        row = compare_small(name, raw)
        small.append(row)
        log(f"small {name}: {row['assignments']} assignments, front {row['front_size']}, "
            f"{row['checks']} checks, {len(row['mismatches'])} mismatches, {row['uncertified']} uncertified, "
            f"{row['wall_s']:.2f}s")
    doc["small"] = small

    # B. six main benchmark instances vs Math 5
    m5 = {i["id"]: i for i in json.loads((ROOT / "triobjective/results/math5_results.json").read_text())["instances"]}
    main_rows = []
    for name in INSTANCES:
        t = time.perf_counter()
        r = main_instance(m5[name], name)
        r["wall_s"] = time.perf_counter() - t
        main_rows.append(r)
        log(f"main {name}: payoff agree {sum(p['agree'] for p in r['payoff'])}/3, "
            f"cells agree {sum(c['agree'] is True for c in r['cells'])}/"
            f"{sum(c['agree'] is not None for c in r['cells'])}, front nondominated "
            f"{sum(f['nondominated_proven'] for f in r['front'])}/{len(r['front'])}, {r['wall_s']:.1f}s")
    doc["main"] = main_rows

    # C. darkly-8 complete front
    doc["darkly8"] = darkly8_complete()
    d = doc["darkly8"]
    log(f"darkly-8: attained {d['attained']}/{d['math7_points']}, nondominated "
        f"{d['soundness']['proven_nondominated']}, completeness {d['completeness_check']['status']}, "
        f"self-enumeration {d['self_enumeration'].get('status')} {d['self_enumeration'].get('found')}")

    # D. soundness of other stored certified sets (Math 7 partial, Math 10 representatives)
    stored = []
    for name in ("flatly-8", "lux-8"):
        st = json.loads((ROOT / f"math7/state/{name}.json").read_text())
        stored.append(stored_point_soundness(name, st["points"], "math7 partial certified set"))
        log(f"math7 {name}: {stored[-1]['proven_nondominated']}/{stored[-1]['points']} proven nondominated")
    for path in sorted((ROOT / "math10/state").glob("*.json")):
        name = "-".join(path.stem.split("-")[:2])
        st = json.loads(path.read_text())
        r = stored_point_soundness(name, st["points"], f"math10 {path.stem}")
        r["math10_run"] = path.stem
        r["math10_complete"] = not st["pending"] and not any(v.get("status") == "UNRESOLVED" for _, v in st["done"])
        stored.append(r)
        log(f"math10 {path.stem}: {r['proven_nondominated']}/{r['points']} proven nondominated")
    doc["stored_sets"] = stored

    doc["meta"]["total_wall_s"] = time.perf_counter() - T0
    doc["meta"]["within_budget"] = doc["meta"]["total_wall_s"] <= BUDGET_S
    # macOS reports ru_maxrss in bytes
    doc["meta"]["peak_rss_mb"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2**20
    (OUT / "math13_results.json").write_text(json.dumps(doc, indent=1, default=list) + "\n")
    (OUT / "run_log.txt").write_text("\n".join(LOG) + f"\ntotal {doc['meta']['total_wall_s']:.1f}s, "
                                            f"peak RSS {doc['meta']['peak_rss_mb']:.0f} MB\n")
    log(f"total {doc['meta']['total_wall_s']:.1f}s, peak RSS {doc['meta']['peak_rss_mb']:.0f} MB")
    return doc


if __name__ == "__main__":
    main()
    sys.exit(0)
