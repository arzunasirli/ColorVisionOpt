"""R7A end-to-end mathematical smoke test on a reduced real instance (darkly-8, first 3 candidates per role).

    PYTHONPATH=src:. .venv/bin/python -B research_finalization/r7a_smoke.py milp     # HiGHS stage (project env)
    PYTHONPATH=.     math13/.venv/bin/python -B research_finalization/r7a_smoke.py cpsat # CP-SAT stage (CP-SAT env)

Pipeline: load the stored role/candidate/graph instance (derived from the Darkly dashboard) -> reduce -> exhaustive oracle front ->
MILP lexicographic optima + independent re-evaluation -> exact box enumeration and epsilon-cover vs the oracle (milp stage);
CP-SAT lexicographic optima, global find_uncovered (INFEASIBLE on the true front, counterexample after dropping a vector) and an
epsilon-coverage certificate (cpsat stage). No solver time limit above 20 s; the instance has 3^11 = 177,147 assignments.
"""
import itertools, json, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "research_finalization/r7a"
K = 3


def reduce(raw, k):
    keep = {r: c[:k] for r, c in raw["roles"].items()}
    return {"description": "R7A reduced", "roles": keep,
            "fidelity": {r: {c: raw["fidelity"][r][c] for c in keep[r]} for r in keep},
            "power": {r: {c: raw["power"][r][c] for c in keep[r]} for r in keep},
            "power_constant": raw.get("power_constant", 0),
            "edges": [{"roles": e["roles"], "separation": {a: {b: e["separation"][a][b] for b in keep[e["roles"][1]]} for a in keep[e["roles"][0]]}} for e in raw["edges"]],
            "conflicts": [c for c in raw.get("conflicts", []) if all(cand in keep[role] for role, cand in c)]}


def main(stage):
    t0 = time.time()
    raw = reduce(json.loads((ROOT / "triobjective/instances/darkly-8.json").read_text()), K)
    checks = []
    def ok(name, cond, detail=""):
        checks.append({"check": name, "pass": bool(cond), "detail": str(detail)})
        print(("PASS " if cond else "FAIL ") + name, detail, flush=True)
    from verification import enumeration_oracle as eo
    inst = eo.parse_instance(raw)
    n_assign = eo.count_assignments(inst)
    ok("load reduced real instance", len(inst.roles) == 11 and n_assign == K ** 11, f"roles={len(inst.roles)} assignments={n_assign} conflicts={len(inst.conflicts)} edges={len(inst.edges)}")
    ref_front = eo.pareto_front(inst)
    ref = {p.objectives for p in ref_front.points}
    ok("exhaustive oracle front", len(ref) > 0, f"{len(ref)} nondominated vectors, hard-feasible={ref_front.hard_feasible}")
    if stage == "milp":
        from solver_prototype import milp_prototype as solver
        from math7 import pareto_boxes as pb
        from math10 import eps_pareto as ep
        for order in ((1, 2, 3), (3, 1, 2), (2, 1, 3)):
            r = solver.lexicographic_optimum(inst, order)
            o = eo.lexicographic_optimum(inst, order)
            ev = eo.evaluate(inst, dict(zip(inst.roles, r.assignment))) if r.assignment else None
            ok(f"MILP lexicographic optimum order {order} certified and equals oracle", r.certified and tuple(r.objectives) == tuple(o.objectives), f"{r.status} {tuple(r.objectives)}")
            ok(f"  independent re-evaluation order {order} (feasible, same vector)", ev is not None and ev.feasible and tuple(ev.objectives) == tuple(r.objectives))
        e = pb.Enumerator(pb.milp_box_solver(solver, inst, lambda *a: None, 20))
        stop = e.run()
        ok("exact box enumeration (MILP) equals oracle front, complete", stop == "complete" and e.complete() and set(e.points) == ref, f"{len(e.points)} vectors, box solves={e.stats['box_solves']}")
        LV = [float(i) for i in range(max(v[0] for v in ref) + 2)]
        tol = ep.Tolerance("smoke", 2.0, 2 / ep.FID_SCALE * 50, 5 * ep.POWER_UNIT)
        ee = ep.EpsEnumerator(ep.milp_eps_solver(solver, inst, LV, tol.eps1, lambda *a: None, 20), tol.E2, tol.E3)
        ok("epsilon-cover enumeration completes", ee.run() == "complete", f"{len(ee.points)} representatives")
        ok("every oracle front vector epsilon-covered (coverage_report)", ep.coverage_report(set(ee.points), ref, LV, tol)["uncovered"] == 0)
        ok("representatives are exact Pareto vectors (soundness)", set(ee.points) <= ref)
    else:
        from math13 import cpsat_model as cm
        M = cm.Model(raw, workers=4)
        for order in ((1, 2, 3), (3, 1, 2), (2, 1, 3)):
            rec = M.lex_order(order)
            o = eo.lexicographic_optimum(inst, order)
            ok(f"CP-SAT lexicographic optimum order {order} equals oracle", rec.status == cm.CERTIFIED and tuple(rec.vector) == tuple(o.objectives), f"{rec.status} {tuple(rec.vector)}")
        pts = sorted(ref)
        q = M.find_uncovered(pts)
        ok("global completeness query on the true front is INFEASIBLE (complete)", q.status == cm.INFEASIBLE, q.status)
        drop = pts[len(pts) // 2]
        q2 = M.find_uncovered([p for p in pts if p != drop])
        ok("negative control: dropping one vector gives a verified counterexample", q2.status == cm.CERTIFIED and q2.vector is not None and tuple(q2.vector) not in {tuple(p) for p in pts if p != drop}, f"{q2.status} {q2.vector}")
        q3 = M.find_uncovered(pts[:-1] if len(pts) > 1 else pts)
        ok("partial set is labeled incomplete (not INFEASIBLE)", len(pts) < 2 or q3.status != cm.INFEASIBLE)
    res = {"stage": stage, "instance": "darkly-8 reduced (first 3 candidates per role)", "checks": checks, "all_pass": all(c["pass"] for c in checks), "wall_s": round(time.time() - t0, 1)}
    (OUT / f"smoke_{stage}.json").write_text(json.dumps(res, indent=1) + "\n")
    print("SMOKE", stage, "PASS" if res["all_pass"] else "FAIL", res["wall_s"], "s")
    return 0 if res["all_pass"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
