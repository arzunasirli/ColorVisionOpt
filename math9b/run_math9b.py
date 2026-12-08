"""Math 9B: price of ignoring CVD, scenario binding, graph sensitivity and discretization.

    PYTHONPATH=src .venv/bin/python -B -m math9b.run_math9b

Strict total wall budget: 180 s. Order: A (K=8) -> B -> D -> C -> A (K=16, if budget remains).
Every optimization is the certified lexicographic box solve of Math 7 (max separation, then min
fidelity, then min power) within matched representative budgets F2 <= F2(p), F3 <= F3(p), with a
deadline cap on every solver call and the exact fallback chain (presolve off, coefficient reduction,
marginal). Uncertified results are reported as such, never as infeasible.
"""

from __future__ import annotations

import copy
import csv
import json
import math
import statistics
import time
from collections import Counter
from pathlib import Path

from benchmarks import backends, common
from experiments.build_phase1b import ROLES
from math7 import pareto_boxes as pb
from math7.followup_darkly8 import DeadlineSolver
from math9b import core
from solver_prototype import milp_prototype as solver
from triobjective import run_math5 as m5

eo = solver.oracle
HERE = Path(__file__).resolve().parent
RES = HERE / "results"
ROOT = common.ROOT
BUDGET = 180.0
CALL_LIMIT = 10.0
REPS = ("minimum_deviation", "balanced", "maximum_separation")
SELECTED = ROOT / "triobjective" / "results" / "math5_selected_palettes.json"
PRIMARY = ("C1_normal", "C2_normal_redgreen", "C3_accepted", "C4_extended")
ABLATION = "A0_normal_only_realistic"
TIE = 1e-9


class Clock:
    def __init__(self):
        self.start = time.perf_counter()
        self.deadline = self.start + BUDGET

    def left(self):
        return self.deadline - time.perf_counter()

    def elapsed(self):
        return time.perf_counter() - self.start


def accepted_ids(cid, name):
    return tuple(json.loads(SELECTED.read_text())["palettes"][cid][name]["candidate_ids"][r] for r in ROLES)


def budgets_of(cid, ids):
    ev = eo.evaluate(core.solver.parse_instance(core.accepted_raw(cid)), dict(zip(ROLES, ids)))
    return ev.objectives[1], ev.objectives[2]


def lex_solve(cid, config, critical, eps2, eps3, clock, edges=None):
    if clock.left() <= 0.5:
        return {"status": "NOT_RUN"}
    scen = core.CONFIGS.get(config, ("normal",))
    inst, levels = core.build(cid, scen, critical, edges)
    names = {e["id"]: e for e in (core.graph(cid)["separation_edges"] if edges is None else edges)}

    def verify(assignment, vector, b2, b3):
        ev = eo.evaluate(inst, dict(zip(ROLES, assignment)), b2, b3)
        if not ev.admissible or tuple(ev.objectives) != tuple(vector):
            raise ValueError("returned assignment fails encoded verification")
        m = core.edge_matrix(cid, assignment, list(names.values()))
        score = min(v / names[e]["normalization_delta_e"] for (e, s), v in m.items() if s in scen)
        if not math.isclose(score, levels[vector[0]], abs_tol=1e-12):
            raise ValueError("full-precision separation disagrees with the certified rank")

    solve = pb.milp_box_solver(DeadlineSolver(clock.deadline), inst, verify, CALL_LIMIT,
                               fallback_backends=(("presolve_off", backends.make_backend(presolve=False)),))
    out = solve(eps2, eps3)
    rec = {"status": out.status, "calls": out.calls, "runtime_s": out.runtime_s, "notes": out.notes}
    if out.status == pb.CERTIFIED:
        rec.update({"ids": list(out.assignment), "vector": list(out.vector), "objective_value": float(levels[out.vector[0]])})
    return rec


# ---------------------------------------------------------------------------
# A. Price of ignoring CVD
# ---------------------------------------------------------------------------


def part_a(ids_list, clock):
    rows, checks = [], []
    for cid in ids_list:
        accepted_c3 = core.CONFIGS["C3_accepted"]
        for rep in REPS:
            eps2, eps3 = budgets_of(cid, accepted_ids(cid, rep))
            sols = {}
            for config in PRIMARY:
                sols[config] = lex_solve(cid, config, accepted_c3, eps2, eps3, clock)
            sols[ABLATION] = lex_solve(cid, ABLATION, ("normal",), eps2, eps3, clock)
            acc_eval, _ = core.evaluate(cid, accepted_ids(cid, rep))
            for config, sol in sols.items():
                row = {"instance": cid, "K": int(cid.split("-")[1]), "budget_from": rep, "eps2": eps2, "eps3": eps3,
                       "config": config, "status": sol["status"], "calls": sol.get("calls"), "runtime_s": sol.get("runtime_s")}
                if sol["status"] == pb.CERTIFIED:
                    ev, _ = core.evaluate(cid, sol["ids"])
                    accepted_inst = core.solver.parse_instance(core.accepted_raw(cid))
                    feas = eo.evaluate(accepted_inst, dict(zip(ROLES, sol["ids"])), eps2, eps3)
                    row.update({"candidate_ids": json.dumps(dict(zip(ROLES, sol["ids"]))),
                                "own_objective_value": sol["objective_value"],
                                **{f"score_{c}": ev[f"score_{c}"] for c in core.CONFIGS},
                                **{f"min_dE_{s}": v for s, v in ev["per_scenario_min_delta_e"].items()},
                                "fidelity_weighted_delta_e2000": sol["vector"][1] / 1e6,
                                "power_mW_per_pixel_encoded": sol["vector"][2] * m5.P_REF / m5.Q,
                                "critical_violations_C3": len(ev["critical_violations_C3"]),
                                "critical_violations_C4": len(ev["critical_violations_C4"]),
                                "critical_violation_detail_C4": ";".join(ev["critical_violations_C4"]),
                                "feasible_under_accepted_constraints": feas.admissible,
                                "accepted_palette_score_C3": acc_eval["score_C3_accepted"]})
                rows.append(row)
            # Independent optimality cross-check among primary configurations (shared constraints/budgets).
            done = {c: s for c, s in sols.items() if c in PRIMARY and s["status"] == pb.CERTIFIED}
            for c, s in done.items():
                for d, t in done.items():
                    other = core.evaluate(cid, t["ids"])[0][f"score_{c}"]
                    ok = other <= s["objective_value"] + 1e-12
                    checks.append({"instance": cid, "budget_from": rep, "optimum_of": c, "palette_of": d,
                                   "palette_score": other, "optimum": s["objective_value"], "ok": ok})
                    if not ok:
                        raise ValueError(f"{d} palette beats the certified {c} optimum on {cid}/{rep}")
        print(f"[{clock.elapsed():6.1f}s] A {cid} done", flush=True)
    return rows, checks


# ---------------------------------------------------------------------------
# B. Scenario binding
# ---------------------------------------------------------------------------


def palette_sets():
    out = []
    sel = json.loads(SELECTED.read_text())["palettes"]
    for cid, reps in sel.items():
        out.append((cid, "original", tuple("c00" for _ in ROLES)))
        out += [(cid, name, tuple(p["candidate_ids"][r] for r in ROLES)) for name, p in reps.items()]
    for rec in common.math5()["instances"]:
        out += [(rec["id"], "math5_front_witness", tuple(p["candidate_ids"][r] for r in ROLES))
                for p in rec["front"] if p["certified"]]
    state = json.loads((ROOT / "math7" / "state" / "darkly-8.followup.json").read_text())
    out += [("darkly-8", "math7_complete_front_witness", tuple(a)) for _, a in state["points"]]
    return out


def binding(cid, ids):
    ev, m = core.evaluate(cid, ids)
    norm = {e["id"]: e["normalization_delta_e"] for e in core.graph(cid)["separation_edges"]}
    c3 = {k: v / norm[k[0]] for k, v in m.items() if k[1] in core.CONFIGS["C3_accepted"]}
    low = min(c3.values())
    tied = sorted(k for k, v in c3.items() if v <= low + TIE)
    rg = min(v for k, v in c3.items() if k[1] in core.REDGREEN_DICHROMAT)
    crit = [v - 5.0 for (e, s), v in m.items() if e.startswith("status-") and s in core.CONFIGS["C3_accepted"]]
    cslack, cctx = core.contrast_slack(cid, ids)
    return {"score_C3": low, "binding_terms": ";".join(f"{e}@{s}" for e, s in tied), "n_binding_terms": len(tied),
            "binding_edges": ";".join(sorted({e for e, _ in tied})), "binding_scenarios": ";".join(sorted({s for _, s in tied})),
            "tritan_binding": any(s == "tritan_BRETTEL" for _, s in tied),
            "tritan_only_binding": all(s == "tritan_BRETTEL" for _, s in tied),
            "score_redgreen_only": rg, "tritan_lowers_score_by": rg - low,
            "critical_floor_min_slack_delta_e": min(crit), "contrast_min_relative_slack": cslack,
            "contrast_tightest_context": cctx,
            "critical_floor_tight": min(crit) < 0.5, "contrast_tight": cslack < 0.05}


def part_b(clock):
    rows = []
    for cid, kind, ids in palette_sets():
        rows.append({"instance": cid, "theme": cid.split("-")[0], "K": int(cid.split("-")[1]), "palette_type": kind,
                     "candidate_ids": json.dumps(dict(zip(ROLES, ids))), **binding(cid, ids)})
    print(f"[{clock.elapsed():6.1f}s] B done ({len(rows)} palettes)", flush=True)
    return rows


# ---------------------------------------------------------------------------
# C. Graph sensitivity (predeclared deliberate perturbations)
# ---------------------------------------------------------------------------


def perturbations(cid):
    edges = core.graph(cid)["separation_edges"]
    out = [(f"remove:{e['id']}", [x for x in edges if x["id"] != e["id"]]) for e in edges]
    all_crit = copy.deepcopy(edges)
    for e in all_crit:
        e["critical_floor_delta_e"] = 5.0
    none_crit = copy.deepcopy(edges)
    for e in none_crit:
        e["critical_floor_delta_e"] = None
    return out + [("all_edges_critical", all_crit), ("no_edges_critical", none_crit)]


def part_c(clock):
    evals, reopt = [], []
    sel = json.loads(SELECTED.read_text())["palettes"]
    for cid in sel:
        reps = {"original": tuple("c00" for _ in ROLES), **{n: accepted_ids(cid, n) for n in sel[cid]}}
        base = {n: core.evaluate(cid, ids)[0]["score_C3_accepted"] for n, ids in reps.items()}
        for name, edges in perturbations(cid):
            for n, ids in reps.items():
                ev, m = core.evaluate(cid, ids, edges)
                inst, _ = core.build(cid, core.CONFIGS["C3_accepted"], core.CONFIGS["C3_accepted"], edges)
                evals.append({"instance": cid, "perturbation": name, "palette": n, "score_C3": ev["score_C3_accepted"],
                              "baseline_score_C3": base[n], "change": ev["score_C3_accepted"] - base[n],
                              "hard_feasible_under_perturbation": not eo.evaluate(inst, dict(zip(ROLES, ids))).violations})
    # Limited reoptimization (K = 8): binding-edge removal, all-critical and no-critical for two representatives.
    for cid in ("flatly-8", "darkly-8", "lux-8"):
        for rep in ("balanced", "maximum_separation"):
            ids = accepted_ids(cid, rep)
            eps2, eps3 = budgets_of(cid, ids)
            bind = binding(cid, ids)["binding_edges"].split(";")
            for name, edges in perturbations(cid):
                if not (name in ("all_edges_critical", "no_edges_critical") or name.split(":")[1] in bind):
                    continue
                sol = lex_solve(cid, "C3_accepted", core.CONFIGS["C3_accepted"], eps2, eps3, clock, edges)
                rec = {"instance": cid, "representative": rep, "perturbation": name, "status": sol["status"]}
                if sol["status"] == pb.CERTIFIED:
                    rec.update({"palette_changed": tuple(sol["ids"]) != ids,
                                "new_objective": sol["objective_value"],
                                "accepted_score_under_perturbation": core.evaluate(cid, ids, edges)[0]["score_C3_accepted"],
                                "new_palette_score_unperturbed": core.evaluate(cid, sol["ids"])[0]["score_C3_accepted"],
                                "accepted_score_unperturbed": core.evaluate(cid, ids)[0]["score_C3_accepted"]})
                reopt.append(rec)
    print(f"[{clock.elapsed():6.1f}s] C done", flush=True)
    return evals, reopt


# ---------------------------------------------------------------------------
# D. Discretization (Math 8 post-processing, no solver)
# ---------------------------------------------------------------------------


def part_d():
    rows = [json.loads(line) for line in (ROOT / "math8" / "results" / "benchmark_runs.jsonl").read_text().splitlines()]
    best = {}
    for r in rows:
        if r["status"] == "OPTIMAL" and r["formulation"] in ("pairwise", "aggregated"):
            best.setdefault((r["theme"], r["subproblem"], r["K"]), r["milp_value"])
    out = []
    for (theme, sub, k), v in sorted(best.items()):
        base = best[(theme, sub, 8)]
        prev = best.get((theme, sub, k // 2))
        out.append({"theme": theme, "subproblem": sub, "K": k, "min_fidelity_encoded": v,
                    "min_fidelity_weighted_delta_e2000": v / 1e6,
                    "improvement_vs_K8": (base - v) / base if base else 0.0,
                    "improvement_vs_previous_K": None if prev is None else (prev - v) / prev if prev else 0.0,
                    "monotone_nonincreasing": prev is None or v <= prev})
    return out


# ---------------------------------------------------------------------------


def write_csv(name, rows):
    with (RES / name).open("w", newline="") as handle:
        w = csv.DictWriter(handle, fieldnames=list(dict.fromkeys(k for r in rows for k in r)))
        w.writeheader()
        w.writerows(rows)


def run():
    RES.mkdir(parents=True, exist_ok=True)
    clock = Clock()
    stages = {}
    a_rows, a_checks = part_a(("flatly-8", "darkly-8", "lux-8"), clock)
    write_csv("a_price_of_ignoring_cvd.csv", a_rows)
    write_csv("a_optimality_crosschecks.csv", a_checks)
    stages["A_K8"] = clock.elapsed()
    b_rows = part_b(clock)
    write_csv("b_scenario_binding.csv", b_rows)
    stages["B"] = clock.elapsed()
    d_rows = part_d()
    write_csv("d_discretization.csv", d_rows)
    stages["D"] = clock.elapsed()
    c_evals, c_reopt = part_c(clock)
    write_csv("c_graph_perturbation_evaluation.csv", c_evals)
    write_csv("c_graph_perturbation_reoptimization.csv", c_reopt)
    stages["C"] = clock.elapsed()
    k16_done = False
    if clock.left() > 60:
        a16, c16 = part_a(("flatly-16", "darkly-16", "lux-16"), clock)
        a_rows += a16
        a_checks += c16
        write_csv("a_price_of_ignoring_cvd.csv", a_rows)
        write_csv("a_optimality_crosschecks.csv", a_checks)
        k16_done = not any(r["status"] == "NOT_RUN" for r in a16)
    stages["A_K16"] = clock.elapsed()
    meta = {"budget_s": BUDGET, "wall_s": clock.elapsed(), "stage_finish_s": stages, "k16_attempted": k16_done or clock.left() <= 60,
            "k16_complete": k16_done, "inputs_sha256": {p: m5.sha256(ROOT / p) for p in (
                "triobjective/results/math5_selected_palettes.json", "triobjective/results/math5_results.json",
                "math7/state/darkly-8.followup.json", "math8/results/benchmark_runs.jsonl")}}
    (RES / "meta.json").write_text(json.dumps(meta, indent=1) + "\n")
    print(f"total {meta['wall_s']:.1f}s of {BUDGET}s; K=16 complete: {k16_done}", flush=True)


if __name__ == "__main__":
    run()
