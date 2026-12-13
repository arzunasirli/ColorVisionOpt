"""R13 optional: supported vs unsupported points of the four complete encoded fronts (read-only LP feasibility, no MILP).
p is supported iff some weight w with w_k >= DELTA (on range-normalized minimization coordinates), sum w = 1, has w.(y - p) >= 0
for every y in the complete front N (conv(N)+R^3_+ = conv(Y)+R^3_+, so N suffices)."""
import json
import numpy as np
from scipy.optimize import linprog
from pathlib import Path
R = str(Path(__file__).resolve().parents[2]) + "/"
EX = {"darkly-8": "math7/state/darkly-8.followup.json", "flatly-8": "research_finalization/r4/state/flatly-8.r4.json",
      "lux-8": "research_finalization/r4/state/lux-8.r4.json", "darkly-16": "research_finalization/r6g/state/darkly-16.r6g.json"}
out = {}
for DELTA in (1e-6,):
    for cid, p in EX.items():
        V = np.array([v for v, _ in json.load(open(R + p))["points"]], float) * [-1, 1, 1]
        V = (V - V.min(0)) / (V.max(0) - V.min(0))
        sup = 0
        for i in range(len(V)):
            D = V - V[i]                                   # need D @ w >= 0  ->  -D @ w <= 0
            r = linprog(np.zeros(3), A_ub=-D, b_ub=np.zeros(len(V)), A_eq=np.ones((1, 3)), b_eq=[1],
                        bounds=[(DELTA, 1)] * 3, method="highs")
            sup += r.status == 0
        out[cid] = {"front": len(V), "supported": int(sup), "unsupported": int(len(V) - sup), "share_supported": sup / len(V), "delta": DELTA}
        print(cid, out[cid], flush=True)
json.dump(out, open(__file__.replace(".py", ".json"), "w"), indent=1)
