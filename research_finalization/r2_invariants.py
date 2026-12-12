"""R2: recompute the headline invariants of the reproduction matrix from regenerated outputs.

    python3 research_finalization/r2_invariants.py --clone CLONE --regen REGEN --out invariants.json

Stdlib only. For each row it prefers the regenerated file (REGEN/rowN/...) and falls back to the clone's file, which at
that point is the accepted checkpoint (runner restores it); the runner already proved these equal up to timing fields.
Each entry: expected value (from REPRODUCTION_MATRIX.md / CLAIM_LEDGER.csv), actual value, pass flag.
"""

import argparse
import csv
import json
import statistics
from collections import Counter, defaultdict
from pathlib import Path

A = None


def pick(row, rel):
    p = Path(A.regen) / row / rel
    return p if p.exists() else Path(A.clone) / rel


def jl(row, rel):
    return json.loads(pick(row, rel).read_text())


def rows(row, rel):
    return list(csv.DictReader(open(pick(row, rel))))


def med(x):
    return statistics.median(x)


def main():
    global A
    ap = argparse.ArgumentParser()
    ap.add_argument("--clone", required=True)
    ap.add_argument("--regen", required=True)
    ap.add_argument("--out", required=True)
    A = ap.parse_args()
    out = {}

    def add(row, name, expected, actual, ok=None):
        out.setdefault(row, []).append({"invariant": name, "expected": expected, "actual": actual,
                                        "pass": (expected == actual) if ok is None else ok})

    # Row 3
    m = jl("row3", "triobjective/results/math5_results.json")["instances"]
    cells = [c for i in m for c in i["cells"]]
    st = Counter(c["status"] for c in cells)
    add("3", "cells total", 150, len(cells))
    add("3", "OPTIMAL cells", 105, st["OPTIMAL"])
    add("3", "INFEASIBLE cells", 42, st["INFEASIBLE"])
    add("3", "uncertified (FEASIBLE) cells", 3, len(cells) - st["OPTIMAL"] - st["INFEASIBLE"])
    add("3", "sampled nondominated points", 40, sum(len(i["front"]) for i in m))
    # Row 4
    res = {(r["instance"], r["eps2_index"], r["eps3_index"]): (r["resolved"], r["certified_value"])
           for r in jl("row4", "benchmarks/results/uncertified_resolution.json")}
    add("4", "darkly-16 (4,0)", [True, [140, 709706538164]], list(res[("darkly-16", 4, 0)]))
    add("4", "lux-16 (3,1)", [True, [1112, 3133109856526]], list(res[("lux-16", 3, 1)]))
    add("4", "lux-16 (4,1)", [True, [1112, 3133109856526]], list(res[("lux-16", 4, 1)]))
    # Row 8
    d = jl("row8", "math13/results/math13_results.json")
    add("8", "small-instance checks", 626, sum(s["checks"] for s in d["small"]))
    add("8", "small-instance mismatches", 0, sum(len(s["mismatches"]) for s in d["small"]))
    add("8", "small-instance uncertified", 0, sum(s["uncertified"] for s in d["small"]))
    pay = sum(1 for i in d["main"] for p in i["payoff"] if p["agree"])
    add("8", "payoff rows agreeing", 18, pay)
    cc = [c for i in d["main"] for c in i["cells"]]
    add("8", "certified cells equal (z*,g*)", 105, sum(1 for c in cc if c["kind"] == "certified_optimum" and c["agree"]))
    add("8", "infeasible cells infeasible", 42, sum(1 for c in cc if c["kind"] == "infeasible" and c["agree"]))
    add("8", "HiGHS-uncertified cells certified by CP-SAT", 3,
        sum(1 for c in cc if c["kind"] == "math5_uncertified" and c["cpsat_status"] == "CERTIFIED"))
    add("8", "Math 5 front vectors proven nondominated", 40,
        sum(1 for i in d["main"] for f in i["front"] if f["nondominated_proven"]))
    dk = d["darkly8"]
    add("8", "darkly-8 attained", 666, dk["attained"])
    add("8", "darkly-8 completeness INFEASIBLE", "INFEASIBLE", dk["completeness_check"]["status"])
    s = sum(x["proven_nondominated"] for x in d["stored_sets"]) + dk["soundness"]["proven_nondominated"]
    add("8", "stored vectors proven nondominated", 3289, s)
    add("8", "dominated or uncertified stored vectors", 0,
        sum(len(x["dominated"]) + x["uncertified"] for x in d["stored_sets"]))
    # Row 9
    c = jl("row9", "math13b/results/coverage_results.json")
    add("9", "encoded covers certified", 13, sum(1 for x in c["covers"] if x["encoded"]["verdict"] == "CERTIFIED_COVERED"))
    add("9", "raw exact-eps covers certified", 13,
        sum(1 for x in c["covers"] if x["raw_exact_eps"]["verdict"] == "CERTIFIED_COVERED"))
    add("9", "negative controls with counterexample", 5,
        sum(1 for x in c["negative_controls"] if x["verdict"] == "COUNTEREXAMPLE"))
    add("9", "partial covers with counterexample (encoded)", 2,
        sum(1 for x in c["partial_covers"] if x["encoded"]["verdict"] == "COUNTEREXAMPLE"))
    # Row 10
    r = rows("row10", "math8/results/benchmark_runs.csv")
    k64 = [x for x in r if x["instance"].endswith("-64")]
    cnt = Counter((x["formulation"], x["status"]) for x in k64)
    add("10", "K=64 pairwise OPTIMAL", 9, cnt[("pairwise", "OPTIMAL")])
    add("10", "K=64 marginal OPTIMAL", 3, cnt[("marginal", "OPTIMAL")])
    vals = defaultdict(set)
    for x in r:
        if x["status"] == "OPTIMAL":
            vals[(x["instance"], x["subproblem"])].add(x["milp_value"] if x["milp_value"] else x["F1_rank"])
    add("10", "formulations agree on every certified value", 0, sum(1 for v in vals.values() if len(v) > 1))
    # Row 11
    r = rows("row11", "benchmarks/results/baseline_runs.csv")
    cert = [x for x in r if x["reference_status"] in ("CERTIFIED", "CERTIFIED_MATH6")]
    ls = [x for x in cert if x["method"] == "local_search"]
    add("11", "local search optimal runs", 509, sum(x["optimal"] == "True" for x in ls))
    add("11", "local search runs", 1080, len(ls))
    best = defaultdict(bool)
    for x in ls:
        best[(x["instance"], x["eps2_index"], x["eps3_index"])] |= x["optimal"] == "True"
    add("11", "best-of-seed optimal subproblems", 86, sum(best.values()))
    add("11", "random/greedy optimal runs", 0, sum(x["optimal"] == "True" for x in cert if x["method"] != "local_search"))
    inf = [x for x in r if x["reference_status"] == "INFEASIBLE"]
    add("11", "infeasible-cell runs / false feasibility claims", [882, 0], [len(inf), sum(x["feasible"] == "True" for x in inf)])
    # Row 12 (accepted summary equals reproduction on every non-timing metric; checked separately)
    sm = rows("row12", "experiments/phase4c_fair_benchmark/results/summary.csv")
    f = [x for x in sm if x["evaluations"] == "10000"]
    wins = 0
    for inst in sorted({x["instance"] for x in f}):
        hv = {x["method"]: float(x["median"]) for x in f if x["instance"] == inst and x["metric"] == "hypervolume"}
        ig = {x["method"]: float(x["median"]) for x in f if x["instance"] == inst and x["metric"] == "igd_plus"}
        wins += max(hv, key=hv.get) == "nsga2" and min(ig, key=ig.get) == "nsga2"
    add("12", "NSGA-II best median HV and IGD+ on instances", 6, wins)
    er = [x for x in f if x["instance"] == "darkly-8" and x["method"] == "nsga2" and x["metric"] == "exact_recovered"]
    add("12", "darkly-8 median exact recovery", 198.5, float(er[0]["median"]))
    # Row 14
    a = rows("row14a", "math9b/results/a_price_of_ignoring_cvd.csv")
    by = defaultdict(dict)
    for x in a:
        by[(x["instance"], x["budget_from"])][x["config"]] = x
    for b, exp in (("balanced", 13.72), ("maximum_separation", 14.00)):
        loss = [10 * (float(v["C3_accepted"]["score_C3_accepted"]) - float(v["C1_normal"]["score_C3_accepted"]))
                for (i, bb), v in by.items() if bb == b]
        add("14", f"median loss from ignoring CVD ({b}, raw dE00)", exp, round(med(loss), 2))
    cost = [10 * (float(v["C3_accepted"]["score_C3_accepted"]) - float(v["C4_extended"]["score_C3_accepted"]))
            for v in by.values()]
    ben = [10 * (float(v["C4_extended"]["score_C4_extended"]) - float(v["C3_accepted"]["score_C4_extended"]))
           for v in by.values()]
    add("14", "10-scenario objective median cost / benefit (raw dE00)", [0.0, 0.0],
        [round(med(cost), 2) + 0.0, round(med(ben), 2) + 0.0])
    add("14", "10-scenario objective max cost / max benefit (raw dE00)", [1.26, 1.01],
        [round(max(cost), 2), round(max(ben), 2)])
    rg = rows("row14b", "math9/results/cvd_regret.csv")
    br = [float(x["regret"]) * 10 for x in rg if x["variant"] == "BRETTEL"]
    m50 = [float(x["regret"]) * 10 for x in rg if x["variant"] == "M50"]
    add("14", "max regret Brettel vs Machado-100 (raw dE00)", 1.13, round(max(br), 2))
    add("14", "max regret Machado severity 50 (raw dE00)", 4.08, round(max(m50), 2))
    rk = rows("row14b", "math9/results/oled_rankings.csv")
    pert = [x for x in rk if x["scenario"] != "nominal"]
    add("14", "perturbed power-ranking cases with tau = 1.00", 288, sum(float(x["kendall_tau_b"]) == 1.0 for x in pert))
    add("14", "perturbed cases total", 288, len(pert))
    add("14", "sign flips vs original", 0, sum(int(x["sign_flips_vs_original"]) for x in rk))
    Path(A.out).write_text(json.dumps(out, indent=1) + "\n")
    bad = 0
    for row, items in out.items():
        for i in items:
            flag = "ok " if i["pass"] else "BAD"
            bad += not i["pass"]
            print(f"row {row:>3} {flag} {i['invariant']}: expected {i['expected']} actual {i['actual']}")
    print("failed invariants:", bad)


if __name__ == "__main__":
    main()
