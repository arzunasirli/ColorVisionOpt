"""Deterministic data preparation for the research studio.

Reads accepted, precomputed research artifacts (read-only) and writes compact JSON under
studio/web/data/. Nothing is optimized, solved or rendered here.

Every Pareto-set point is re-evaluated from the accepted instance tables (fidelity and power
coefficients, per-edge separation ranks) and must reproduce its stored encoded vector exactly;
otherwise the script aborts.

Usage (repository root, standard library only):
    python3 -B studio/prepare_data.py
"""

import csv
import hashlib
import json
import re
import statistics as st
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "studio" / "web" / "data"
csv.field_size_limit(10**9)

INSTANCES = ["flatly-8", "flatly-16", "darkly-8", "darkly-16", "lux-8", "lux-16"]
SELECTIONS = ["original", "minimum_deviation", "maximum_separation", "minimum_power", "balanced"]
VISIONS = ["normal", "protanopia", "deuteranopia", "tritanopia"]
TOLERANCES = ["fine", "medium", "coarse"]
SOURCES = {}  # path -> sha256 of every input read


def src(path):
    p = ROOT / path
    if path not in SOURCES:
        SOURCES[path] = hashlib.sha256(p.read_bytes()).hexdigest()
    return p


def load_json(path):
    return json.loads(src(path).read_text())


def load_csv(path):
    with open(src(path), newline="") as f:
        return list(csv.DictReader(f))


def dump(name, obj):
    path = OUT / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=1, sort_keys=True, ensure_ascii=False) + "\n")


def r(x, n=6):
    return None if x is None else round(float(x), n)


# --------------------------------------------------------------------------- shared inputs
INPUTS = load_json("math13b/results/inputs.json")
LEVELS = INPUTS["levels_raw"]  # rank -> raw Delta E00 per instance
P_REF_MW, Q, FID = INPUTS["P_REF"], INPUTS["Q"], INPUTS["FID_SCALE"]
UW_PER_F3 = P_REF_MW / Q * 1000.0  # encoded power unit -> microwatt per pixel

CAND_HEX = {}
for row in load_csv("data/derived/phase1c/candidates.csv"):
    CAND_HEX[(row["theme"], int(row["candidate_count"]), row["role"], row["candidate_id"])] = row["srgb_hex"]

M5 = load_json("triobjective/results/math5_results.json")
M5I = {i["id"]: i for i in M5["instances"]}
CERT_ROWS = load_csv("paper/evidence/tables/certification_status.csv")
REP_ROWS = {(x["instance"], x["palette"]): x for x in load_csv("paper/evidence/tables/representative_palettes.csv")}
LEDGER = {x["claim_id"]: x for x in load_csv("paper/evidence/CLAIM_LEDGER.csv")}


class Instance:
    def __init__(self, name):
        self.name = name
        self.theme, k = name.split("-")
        self.k = int(k)
        d = load_json(f"triobjective/instances/{name}.json")
        self.roles = list(d["roles"])
        self.fid, self.pow, self.edges, self.const = d["fidelity"], d["power"], d["edges"], d["power_constant"]

    def evaluate(self, cands):
        a = dict(zip(self.roles, cands))
        f2 = sum(self.fid[ro][c] for ro, c in a.items())
        f3 = self.const + sum(self.pow[ro][c] for ro, c in a.items())
        f1 = min(e["separation"][a[e["roles"][0]]][a[e["roles"][1]]] for e in self.edges)
        return f1, f2, f3

    def hexes(self, cands):
        return [CAND_HEX[(self.theme, self.k, ro, c)] for ro, c in zip(self.roles, cands)]

    def physical(self, vec):
        f1, f2, f3 = vec
        return r(LEVELS[self.name][f1], 4), r(f2 / FID, 4), r(f3 * UW_PER_F3, 5)


def point_record(inst, vec, cands, checked):
    vec = tuple(int(v) for v in vec)
    got = inst.evaluate(cands)
    if got != vec:
        raise SystemExit(f"{inst.name}: stored vector {vec} != recomputed {got} for {cands}")
    checked[0] += 1
    sep, fid, pw = inst.physical(vec)
    return {"v": list(vec), "s": sep, "f": fid, "p": pw, "c": [int(c[1:]) for c in cands]}


# --------------------------------------------------------------------------- Pareto explorer
def pareto():
    checked = [0]
    index = {}
    for name in INSTANCES:
        inst = Instance(name)
        sets = []
        cert = [x for x in CERT_ROWS if x["instance"] == name]

        def cert_row(kind, tol):
            for x in cert:
                if x["set_type"].startswith(kind) and x["tolerance"] == tol:
                    return x
            return None

        # sampled epsilon-constraint set
        front = M5I[name]["front"]
        pts = [point_record(inst, (p["F1_rank"], p["F2_encoded"], p["F3_encoded"]),
                            [p["candidate_ids"][ro] for ro in inst.roles], checked) for p in front]
        row = cert_row("sampled", "-")
        sets.append({"id": "sampled", "kind": "sampled", "tolerance": None, "status": "sampled",
                     "label": "Sampled ε-constraint set (5×5 grid)", "source": "triobjective/results/math5_results.json",
                     "cpsat_coverage": row["independent_cpsat_coverage_or_completeness"],
                     "cpsat_members": row["independent_cpsat_member_nondominance"],
                     "primary": row["primary_certification"], "points": pts})
        # exact enumeration
        if name == "darkly-8" or name in ("flatly-8", "lux-8"):
            path = "math7/state/darkly-8.followup.json" if name == "darkly-8" else f"math7/state/{name}.json"
            st_ = load_json(path)
            pts = [point_record(inst, v, c, checked) for v, c in st_["points"]]
            row = cert_row("exact", "0")
            complete = row["status"] == "complete"
            sets.append({"id": "exact", "kind": "exact" if complete else "partial", "tolerance": None,
                         "status": row["status"],
                         "label": "Complete exact Pareto set" if complete else "Partial certified set (exact enumeration)",
                         "source": path, "pending_boxes": len(st_["pending"]),
                         "cpsat_coverage": row["independent_cpsat_coverage_or_completeness"],
                         "cpsat_members": row["independent_cpsat_member_nondominance"],
                         "primary": row["primary_certification"], "points": pts})
        # additive epsilon covers
        for tol in TOLERANCES:
            row = cert_row("additive", tol)
            if row is None or row["status"] == "not attempted":
                continue
            path = row["checkpoint"]
            st_ = load_json(path)
            pts = [point_record(inst, v, c, checked) for v, c in st_["points"]]
            sets.append({"id": f"cover-{tol}", "kind": "cover", "tolerance": tol, "status": row["status"],
                         "label": f"Additive ε-cover, {tol} tolerance" + (" (partial)" if row["status"] != "complete" else ""),
                         "source": path, "pending_boxes": len(st_["pending"]),
                         "cpsat_coverage": row["independent_cpsat_coverage_or_completeness"],
                         "cpsat_members": row["independent_cpsat_member_nondominance"],
                         "primary": row["primary_certification"], "points": pts})
        reps = {"original": [M5I[name]["original"][k] for k in ("F1_rank", "F2_encoded", "F3_encoded")]}
        reps.update({k: v for k, v in M5I[name]["representatives"].items()})
        dump(f"pareto/{name}.json", {
            "instance": name, "theme": inst.theme, "k": inst.k, "roles": inst.roles,
            "candidates": {ro: {c: CAND_HEX[(inst.theme, inst.k, ro, c)] for c in inst.fid[ro]} for ro in inst.roles},
            "representatives": {k: list(v) for k, v in reps.items()},
            "tolerances": {t: {"separation_dE00": v["eps1"], "fidelity_dE00": v["eps2"], "power_uW": round(v["eps3"] * 1000, 4)}
                           for t, v in INPUTS["tolerances"].items()},
            "not_attempted": [x["set_type"] + (f" ({x['tolerance']})" if x["tolerance"] not in ("-", "0") else "")
                              for x in cert if x["status"] == "not attempted"],
            "sets": sets,
        })
        index[name] = {s["id"]: len(s["points"]) for s in sets}
    return index, checked[0]


# --------------------------------------------------------------------------- visual comparison
def palettes():
    recs = {(x["instance"], x["selection"]): x for x in load_json("experiments/phase3a/results.json")["records"]}
    renders = ROOT / "experiments" / "phase3a" / "renders"
    out = {}
    for name in INSTANCES:
        inst = Instance(name)
        sels = {}
        for sel in SELECTIONS:
            rec = recs.get((name, sel)) or recs[(name.split("-")[0] + "-8", sel)]  # shared original render
            m = rec["metrics"]
            stem = rec["render"][len("renders/"):-len(".png")]
            views = {}
            for v in VISIONS:
                fn = f"{stem}.png" if v == "normal" else f"{stem}-{v}.png"
                p = renders / fn
                views[v] = {"path": f"renders/{fn}", "sha256": hashlib.sha256(p.read_bytes()).hexdigest()} if p.exists() else None
            if views["normal"]["sha256"] != rec["sha256"]:
                raise SystemExit(f"render hash mismatch for {rec['render']}")
            rep = REP_ROWS[(name, sel)]
            sels[sel] = {
                "assignment": [m["assignment"][ro] for ro in inst.roles],
                "candidate_ids": [m["candidate_ids"][ro] for ro in inst.roles],
                "encoded": [int(rep["encoded_F1_rank"]), int(rep["encoded_F2_fidelity_e6"]), int(rep["encoded_F3_power_int"])],
                "separation_dE00": r(rec["separation_delta_e2000"], 4),
                "scenario_minima_dE00": {k: r(v, 4) for k, v in m["minimum_delta_e2000_by_scenario"].items()},
                "worst_edge": m["worst_separation"]["edge_id"], "worst_scenario": m["worst_separation"]["scenario"],
                "fidelity_dE00": r(rec["fidelity_weighted_delta_e2000"], 4),
                "power_area_uW": r(rec["approx_mW_per_pixel"] * 1000, 5),
                "power_full_uW": r(rec["full_mW_per_pixel"] * 1000, 5),
                "power_encoded_uW": r(int(rep["encoded_F3_power_int"]) * UW_PER_F3, 5),
                "power_change_pct": r(rec["modeled_percent_change"], 2),
                "wcag_failures": rec["wcag_failures"], "critical_failures": rec["critical_failures"],
                "contrast": [{"context": c["context_id"], "ratio": r(c["ratio"], 3), "minimum": c["minimum_ratio"],
                              "passes": c["passes"]} for c in m["contrast"]],
                "certification": rep["certification"], "basis": rep["selection_basis"],
                "views": views, "source_render": f"experiments/phase3a/{rec['render']}",
            }
        out[name] = {"theme": inst.theme, "k": inst.k, "roles": inst.roles, "selections": sels}
    dump("palettes.json", {"instances": out, "simulation_notice": "Model-based illustrations (Machado protan/deutan, Brettel tritan); not human perception."})


# --------------------------------------------------------------------------- research results
def results():
    res = {}
    # exact MILP versus heuristics on certified subproblems
    runs = [x for x in load_csv("benchmarks/results/baseline_runs.csv") if x["reference_status"].startswith("CERTIFIED")]
    best = {x["method"]: x for x in load_csv("benchmarks/results/summary_best_of_seeds.csv")}
    cells = {(x["instance"], x["eps2_index"], x["eps3_index"]): float(x["exact_runtime_s"]) for x in runs}
    h = []
    for m in ("local_search", "random_search", "greedy"):
        rr = [x for x in runs if x["method"] == m]
        feas = [x for x in rr if x["feasible"] == "True"]
        gaps = [float(x["separation_gap"]) * 10 for x in feas]
        nsub = len({(x["instance"], x["eps2_index"], x["eps3_index"]) for x in rr})
        h.append({"method": m, "runs": len(rr), "subproblems": nsub,
                  "feasible_pct": r(100 * len(feas) / len(rr), 1),
                  "optimal_pct_runs": r(100 * sum(x["optimal"] == "True" for x in rr) / len(rr), 1),
                  "optimal_best_of_seeds": int(best[m]["cells_with_optimal_best"]) if m in best else None,
                  "median_gap_dE00": r(st.median(gaps), 3) if gaps else None,
                  "max_gap_dE00": r(max(gaps), 3) if gaps else None,
                  "mean_runtime_s": r(st.mean(float(x["runtime_s"]) for x in rr), 4)})
    res["heuristics"] = {"exact": {"subproblems": len(cells), "optimal": len(cells), "mean_runtime_s": r(st.mean(cells.values()), 4)},
                         "methods": h, "infeasible_runs": sum(1 for x in load_csv("benchmarks/results/baseline_runs.csv") if x["reference_status"] == "INFEASIBLE"),
                         "source": "benchmarks/results/baseline_runs.csv; benchmarks/results/summary_best_of_seeds.csv"}
    # scalability
    rows = load_csv("math8/results/benchmark_runs.csv")
    g = defaultdict(list)
    for x in rows:
        g[(int(x["K"]), x["formulation"])].append(x)
    sc = []
    for (k, f), xs in sorted(g.items()):
        cert = [x for x in xs if x["status"] == "OPTIMAL" and x["verified"] == "True"]
        sc.append({"k": k, "formulation": f, "runs": len(xs), "certified": len(cert),
                   "median_milp_s": r(st.median(float(x["milp_s"]) for x in xs), 4),
                   "max_milp_s": r(max(float(x["milp_s"]) for x in xs), 4),
                   "log10_space": r(st.median(float(x["assignment_space_log10"]) for x in xs), 2)})
    res["scalability"] = {"rows": sc, "source": "math8/results/benchmark_runs.csv",
                          "note": "Median wall time of the MILP solve per formulation; 9 subproblems per K (3 themes × 3); 10 s limit per call."}
    # matched-budget multiobjective search
    nsg = defaultdict(dict)
    for x in load_csv("experiments/phase4c_fair_benchmark/results/summary.csv"):
        if x["evaluations"] == "10000" and x["metric"] in ("hypervolume", "igd_plus"):
            nsg[x["instance"]].setdefault(x["method"], {})[x["metric"]] = r(x["median"], 4)
    res["evolutionary"] = {"rows": nsg, "source": "experiments/phase4c_fair_benchmark/results/summary.csv",
                           "note": "Median over 10 seeds at 10,000 evaluations; hypervolume normalized per instance (reference 1.1 per axis)."}
    # practical recoloring baselines
    pr = load_csv("experiments/phase5c_practical_baselines/results/baseline_results.csv")
    base = {x["interface"]: float(x["full_modeled_mW_per_pixel"]) for x in pr if x["method"] == "original"}
    keep = []
    for x in pr:
        rgb = x["comparison_setting"] == "practical_rgb"
        sav = x["method"] == "saved" and x["category"] == "balanced" and x["k"] == "8"
        if not (rgb or sav):
            continue
        keep.append({"interface": x["interface"], "method": "balanced_k8" if sav else x["method"],
                     "separation_dE00": r(x["primary_worst_delta_e00"], 2), "fidelity_dE00": r(x["fidelity_delta_e00"], 2),
                     "power_full_uW": r(float(x["full_modeled_mW_per_pixel"]) * 1000, 4),
                     "power_change_pct": r(100 * (float(x["full_modeled_mW_per_pixel"]) / base[x["interface"]] - 1), 2),
                     "wcag_failures": int(x["wcag_failure_count"] or 0), "critical_failures": int(x["critical_failure_count"] or 0),
                     "feasible": x["feasible"] == "True"})
    res["practical"] = {"rows": keep, "source": "experiments/phase5c_practical_baselines/results/baseline_results.csv"}
    # price of ignoring CVD
    g = defaultdict(dict)
    for x in load_csv("math9b/results/a_price_of_ignoring_cvd.csv"):
        g[(x["instance"], x["budget_from"])][x["config"]] = x
    price = []
    for (i, b), d in sorted(g.items()):
        c1, c3 = float(d["C1_normal"]["score_C3_accepted"]) * 10, float(d["C3_accepted"]["score_C3_accepted"]) * 10
        price.append({"instance": i, "budget": b, "normal_only_dE00": r(c1, 3), "cvd_aware_dE00": r(c3, 3), "loss_dE00": r(c3 - c1, 3)})
    res["price_of_ignoring_cvd"] = {"rows": price, "source": "math9b/results/a_price_of_ignoring_cvd.csv (stored as ΔE00/10)"}
    # model sensitivity (regret)
    reg = defaultdict(list)
    for x in load_csv("math9/results/cvd_regret.csv"):
        reg[(x["variant"], x["palette"])].append(x)
    res["regret"] = {"rows": [{"variant": v, "palette": p, "max_regret_dE00": r(max(float(x["regret"]) for x in xs) * 10, 3),
                               "max_relative_pct": r(max(float(x["regret"]) / float(x["best_separation"]) * 100 if float(x["best_separation"]) else 0 for x in xs), 1)}
                              for (v, p), xs in sorted(reg.items())], "source": "math9/results/cvd_regret.csv"}
    # external evidence
    res["human"] = {"rows": [{k: (r(v, 4) if re.match(r"^-?\d", v or "") and k not in ("participants",) else v) for k, v in x.items()}
                             for x in load_csv("external_validation/phase4a/human_summary.csv")],
                    "source": "external_validation/phase4a/human_summary.csv"}
    res["oled_external"] = {"rows": [{k: (r(v, 4) if k in ("rho", "ci_low", "ci_high") else v) for k, v in x.items()}
                                     for x in load_csv("external_validation/phase4a/oled_pooled_summary.csv")],
                            "source": "external_validation/phase4a/oled_pooled_summary.csv"}
    # negative findings
    neg = []
    for line in src("paper/evidence/NEGATIVE_RESULTS.md").read_text().splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if line.startswith("|") and len(cells) == 4 and cells[0] not in ("Area",) and not set(cells[0]) <= set("- "):
            neg.append({"area": cells[0], "finding": cells[1], "measurement": cells[2], "claim": cells[3]})
    res["negative"] = {"rows": neg, "source": "paper/evidence/NEGATIVE_RESULTS.md"}
    dump("results.json", res)


# --------------------------------------------------------------------------- certificates
def certificates():
    m13 = load_json("math13/results/math13_results.json")
    cov = load_json("math13b/results/coverage_results.json")
    small = m13["small"]
    d8 = m13["darkly8"]
    out = {
        "solver": m13["meta"]["solver"],
        "rule": "Only OPTIMAL, or INFEASIBLE for a feasibility verdict, counts as certified; FEASIBLE, UNKNOWN and timeouts are uncertified.",
        "small": {"instances": len(small), "checks": sum(x["checks"] for x in small),
                  "mismatches": sum(len(x["mismatches"]) if isinstance(x["mismatches"], list) else x["mismatches"] for x in small),
                  "uncertified": sum(len(x["uncertified"]) if isinstance(x["uncertified"], list) else x["uncertified"] for x in small),
                  "max_assignments": max(x["assignments"] for x in small)},
        "main": [{"instance": x["instance"], "wall_s": r(x["wall_s"], 2)} for x in m13["main"]],
        "main_summary": [x for x in load_csv("math13/results/comparison_summary.csv") if x["group"] != "small_vs_oracle"],
        "darkly8": {"points": d8["math7_points"], "attained": d8["attained"],
                    "nondominated": d8["soundness"]["proven_nondominated"], "complete_certified": d8["complete_certified"],
                    "completeness_status": d8["completeness_check"].get("status") or d8["completeness_check"].get("cpsat"),
                    "completeness_s": r(d8["completeness_check"].get("runtime_s"), 3),
                    "negative_control": d8["negative_control_drop_first"],
                    "self_enumeration": {k: v for k, v in d8["self_enumeration"].items() if not isinstance(v, (list, dict))}},
        "stored_sets": [{"instance": x["instance"], "source": x["source"], "points": x["points"],
                         "proven_nondominated": x["proven_nondominated"], "dominated": len(x["dominated"])} for x in m13["stored_sets"]],
        "covers": [{"instance": c["instance"], "tolerance": c["tolerance"], "source": c["source"], "representatives": c["representatives"],
                    "pending_boxes": c["pending_boxes"], "encoded": c["encoded"]["verdict"], "raw": c["raw_exact_eps"]["verdict"],
                    "encoded_s": r(c["encoded"]["runtime_s"], 3), "raw_s": r(c["raw_exact_eps"]["runtime_s"], 3),
                    "partial": c in cov["partial_covers"]} for c in cov["covers"] + cov["partial_covers"]],
        "negative_controls": [{"instance": n["instance"], "tolerance": n["tolerance"], "verdict": n["verdict"]} for n in cov["negative_controls"]],
        "status_table": CERT_ROWS,
        "runs": {"exact_wall_s": r(m13["meta"]["total_wall_s"], 1), "exact_rss_mb": r(m13["meta"]["peak_rss_mb"], 0),
                 "coverage_wall_s": r(cov["meta"]["total_wall_s"], 1), "coverage_rss_mb": r(cov["meta"]["peak_rss_mb"], 0)},
    }
    dump("certificates.json", out)


def overview():
    ids = ["T03", "C03", "E02", "E01", "R01", "S01", "B01", "B04", "C04", "V01", "V02", "I04"]
    dump("overview.json", {"claims": [{k: LEDGER[i][k] for k in ("claim_id", "academic_claim", "exact_numerical_result", "unit",
                                                                   "certification_status", "scientific_limitation", "source_artifact_and_field")}
                                      for i in ids]})


if __name__ == "__main__":
    index, n = pareto()
    palettes()
    results()
    certificates()
    overview()
    dump("manifest.json", {"note": "Precomputed data derived from accepted artifacts; regenerate with python3 -B studio/prepare_data.py",
                           "pareto_sets": index, "pareto_points_verified": n,
                           "sources_sha256": dict(sorted(SOURCES.items()))})
    print(f"Pareto points re-evaluated and matched: {n}")
    for k, v in index.items():
        print(" ", k, v)
