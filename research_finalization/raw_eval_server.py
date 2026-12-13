"""R5 helper (PROJECT env): unrounded double-precision raw evaluation of assignments (floating point, not exact arithmetic), served over stdin/stdout JSON lines.

    PYTHONPATH=src:. .venv/bin/python -B -m research_finalization.raw_eval_server INSTANCE STATE.json TOLERANCE

At start it evaluates every representative of STATE.json with the project's own evaluator (triobjective.run_math5.verify):
S = worst-case separation (raw dE00), D = weighted fidelity (raw dE00), P = area-weighted modeled power (mW/pixel), all
unrounded. For each request line {"assignment": [...], "vector": [F1, F2, F3]} it replies with the same raw values and the
representatives that cover it in raw units:  S(r) >= S(y) - eps1,  D(r) <= D(y) + eps2,  P(r) <= P(y) + eps3.
It reports the best (most negative) worst margin, so the caller can demand a strict margin. Read-only.
"""
import json
import sys

from benchmarks import common
from triobjective import run_math5 as m5


def main():
    cid, state, tname = sys.argv[1:4]
    case, inst, alpha, held = common.instance(cid)
    inp = json.load(open("math13b/results/inputs.json"))
    tol = inp["tolerances"][tname]

    def raw(a, v):
        p = m5.verify(case, inst, alpha, held, tuple(a), tuple(v))
        assert m5.vec(p) == tuple(v), "evaluator disagrees with the claimed vector"
        return (p["worst_separation_delta_e2000"], p["fidelity_weighted_delta_e2000"], p["power_mW_per_pixel_area_weighted"])

    reps = [(tuple(v), raw(a, v)) for v, a in json.load(open(state))["points"]]
    print(json.dumps({"ready": True, "representatives": len(reps), "tolerance": tol}), flush=True)
    for line in sys.stdin:
        q = json.loads(line)
        y = raw(q["assignment"], q["vector"])
        best = None
        for v, r in reps:
            margin = max(y[0] - tol["eps1"] - r[0], r[1] - (y[1] + tol["eps2"]), r[2] - (y[2] + tol["eps3"]))
            if best is None or margin < best[0]:
                best = (margin, list(v), [y[0] - tol["eps1"] - r[0], r[1] - (y[1] + tol["eps2"]), r[2] - (y[2] + tol["eps3"])])
        print(json.dumps({"raw": list(y), "best_margin": best[0], "best_representative": best[1], "margins": best[2]}), flush=True)


if __name__ == "__main__":
    main()
