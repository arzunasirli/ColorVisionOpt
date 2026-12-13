"""R13 M1: offline recomputation of HV and IGD+ against the four complete exact fronts (read-only; nothing is rerun).

Inputs (all stored):  exact fronts (math7 / r4 / r6g states), Phase 4C NSGA-II final archives (seeds 0-9, 10,000 evals),
epsilon-cover states (math10, r6a), Math 5 epsilon-constraint grid sample. Every vector is decoded from its stored witness
assignment into UNROUNDED objective units:
    f1 = Lambda[F1]  (worst-case simulated-CVD CIEDE2000; the rank decodes exactly, no rounding)
    f2 = sum_i w_i dE00(c_i, o_i)        (weighted dE00, from data/derived/phase1c/fidelity.csv, unrounded)
    f3 = H + sum_i alpha_i s u(c_i)      (MODELED area-weighted content power, uW/pixel; not a measurement)
and its encoded vector is re-evaluated from the instance tables and must equal the stored vector.

Scheme H  (historical, reproduced as a pipeline check): -F1 rank, F2, F3 encoded; stored Phase 4B offset/scale; r = 1.1.
Scheme X  (recomputed): minimization coordinates (-f1, f2, f3) in unrounded units, normalized by the IDEAL and NADIR of the
complete exact front, (y - ideal) / (nadir - ideal); common reference point r = (1.1, 1.1, 1.1); IGD+ reference = the complete
exact front in the same coordinates. Degenerate ranges (nadir == ideal) use denominator 1 and are flagged. Points with any
normalized coordinate >= r are counted as outside the reference box (they add zero HV; they still enter IGD+).
"""
import csv
import json
import sys
from pathlib import Path
from statistics import median

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "src")]
from benchmarks import common                                  # noqa: E402
from experiments.build_phase1b import ROLES                    # noqa: E402
from experiments.phase4b_nsga2 import quality                  # noqa: E402
from math10 import run_math10 as r10                           # noqa: E402
from oled_model import powertutor_model as pt                  # noqa: E402
from triobjective import run_math5 as m5                       # noqa: E402

OUT = Path(__file__).with_suffix(".json")
P4C = ROOT / "experiments/phase4c_fair_benchmark/results"
EXACT = {"darkly-8": "math7/state/darkly-8.followup.json", "flatly-8": "research_finalization/r4/state/flatly-8.r4.json",
         "lux-8": "research_finalization/r4/state/lux-8.r4.json", "darkly-16": "research_finalization/r6g/state/darkly-16.r6g.json"}
COVERS = {c: {t: f"math10/state/{c}-{t}.json" for t in ("coarse", "medium", "fine")} for c in ("darkly-8", "flatly-8", "lux-8")}
COVERS["darkly-16"] = {"coarse": "math10/state/darkly-16-coarse.json", "medium": "math10/state/darkly-16-medium.json",
                       "fine": "research_finalization/r6a/state/darkly-16-fine.json"}
REFS = (1.01, 1.1, 1.5)          # primary 1.1; the others are a reference-point sensitivity check only
PRIMARY = 1.1


class Decoder:
    def __init__(self, cid):
        self.cid = cid
        case, inst, alpha, held = common.instance(cid)
        self.inst, self.case = inst, case
        self.levels = r10.levels_raw(cid)
        theme, K = case.metadata["theme"], str(case.metadata["candidate_count"])
        fid = {}
        with (ROOT / "data/derived/phase1c/fidelity.csv").open(newline="") as h:
            for r in csv.DictReader(h):
                if r["theme"] == theme and r["candidate_count"] == K:
                    fid[(r["role"], r["candidate_id"])] = float(r["weighted_delta_e2000"])
        self.fid = [[fid[(role, c)] for c in inst.candidates[i]] for i, role in enumerate(ROLES)]
        S = m5.S
        self.pow = [[alpha[role] * S * pt.unit_power(m5.hex_rgb(case.domains[role][c])) for c in inst.candidates[i]]
                    for i, role in enumerate(ROLES)]
        self.held = held
        self.unit = m5.P_REF / m5.Q                                     # mW/pixel per encoded unit
        self.d2, self.d3 = 11 / 2e6, (11 + 1) * m5.P_REF / (2 * m5.Q)

    def idx(self, assignment):
        return tuple(a if isinstance(a, int) else self.inst.candidates[i].index(a) for i, a in enumerate(assignment))

    def encoded(self, ix):
        inst = self.inst
        if any(all(ix[i] == a for i, a in row) for row in inst.conflicts):
            raise ValueError("infeasible witness")
        f1 = min(e.table[ix[e.i]][ix[e.j]] for e in inst.edges)
        return (f1, sum(inst.fidelity[i][a] for i, a in enumerate(ix)), inst.power_constant + sum(inst.power[i][a] for i, a in enumerate(ix)))

    def raw(self, assignment, claimed):
        ix = self.idx(assignment)
        F = self.encoded(ix)
        if tuple(claimed) != F:
            raise ValueError(f"{self.cid}: stored vector {claimed} != re-evaluated {F}")
        f1 = self.levels[F[0]]
        f2 = sum(self.fid[i][a] for i, a in enumerate(ix))
        f3 = self.held + sum(self.pow[i][a] for i, a in enumerate(ix))
        if abs(f2 - F[1] / 1e6) > self.d2 + 1e-12 or abs(f3 - F[2] * self.unit) > self.d3 + 1e-15:
            raise ValueError("unrounded value outside the encoding bound")
        return (-f1, f2, f3 * 1000.0)                                   # minimization coords; power in uW/pixel


def state_set(dec, path):
    pts = json.loads((ROOT / path).read_text())["points"]
    return [tuple(v) for v, _ in pts], np.array([dec.raw(a, v) for v, a in pts])


def nd_mask(P):
    keep = np.ones(len(P), bool)
    for i in range(len(P)):
        d = np.all(P <= P[i], axis=1) & np.any(P < P[i], axis=1)
        keep[i] = not d.any()
    return keep


def summarize(vals):
    vals = [v for v in vals if v is not None]
    return {"median": median(vals), "min": min(vals), "max": max(vals)}


def main():
    res = {"description": __doc__, "instances": {}}
    for cid, path in EXACT.items():
        dec = Decoder(cid)
        ev, E = state_set(dec, path)
        ideal, nadir = E.min(axis=0), E.max(axis=0)
        rng = nadir - ideal
        degenerate = [k for k in range(3) if rng[k] <= 0]
        rng = np.where(rng > 0, rng, 1.0)
        nz = lambda P: (P - ideal) / rng
        En = nz(E)
        exact_set = set(ev)
        raw_dominated_exact = int((~nd_mask(E)).sum())
        ehv = {r: quality.hypervolume(En, (r, r, r)) for r in REFS}
        # historical scheme H (reproduce the stored numbers)
        ref = json.loads((P4C / f"{cid}_reference.json").read_text())
        off, sc = np.array(ref["offset"]), np.array(ref["scale"])
        Eh = (quality.minimization(ev) - off) / sc
        ehv_h = quality.hypervolume(Eh, quality.REFERENCE_POINT)
        inst = {"exact_vectors": len(ev), "exact_source": path,
                "ideal_min_coords": ideal.tolist(), "nadir_min_coords": nadir.tolist(),
                "ideal_physical": {"separation_dE": -ideal[0], "deviation_weighted_dE": ideal[1], "power_uW_per_pixel": ideal[2]},
                "nadir_physical": {"separation_dE": -nadir[0], "deviation_weighted_dE": nadir[1], "power_uW_per_pixel": nadir[2]},
                "degenerate_ranges": degenerate,
                "exact_vectors_dominated_in_unrounded_units": raw_dominated_exact,
                "exact_hv": {str(r): ehv[r] for r in REFS}, "exact_hv_historical": ehv_h,
                "exact_outside_box_historical": int(np.count_nonzero(np.any(Eh >= 1.1, axis=1))),
                "exact_outside_box_recomputed": int(np.count_nonzero(np.any(En >= PRIMARY, axis=1)))}
        # NSGA-II archives
        recs = [json.loads(l) for l in (P4C / f"{cid}_checkpoints.jsonl").read_text().splitlines()]
        runs = []
        for r in recs:
            if r["method"] != "nsga2":
                continue
            m = r["milestones"][-1]
            objs = np.asarray(m["objectives"], dtype=np.int64).reshape(-1, 3)
            enc = [(-int(o[0]), int(o[1]), int(o[2])) for o in objs]
            A = np.array([dec.raw(w, v) for w, v in zip(m["witnesses"], enc)])
            An = nz(A)
            Ah = (objs - off) / sc
            row = {"seed": r["seed"], "archive": len(enc), "recovered": len(set(enc) & exact_set),
                   "hist_hv": quality.hypervolume(Ah, quality.REFERENCE_POINT),
                   "hist_igd_plus": quality.igd_plus(Ah, Eh),
                   "outside_box": int(np.count_nonzero(np.any(An >= PRIMARY, axis=1))),
                   "igd_plus": quality.igd_plus(An, En)}
            for rr in REFS:
                row[f"hv_{rr}"] = quality.hypervolume(An, (rr, rr, rr))
                row[f"hv_ratio_{rr}"] = row[f"hv_{rr}"] / ehv[rr]
            row["hist_hv_ratio"] = row["hist_hv"] / ehv_h
            runs.append(row)
        inst["nsga2"] = {"runs": runs, **{k: summarize([x[k] for x in runs]) for k in
                         ("archive", "recovered", "hist_hv", "hist_hv_ratio", "hist_igd_plus", "outside_box", "igd_plus",
                          *[f"hv_ratio_{r}" for r in REFS])}}
        # epsilon covers
        cov = {}
        for t, p in COVERS[cid].items():
            cv, C = state_set(dec, p)
            Cn = nz(C)
            cov[t] = {"representatives": len(cv), "in_exact_front": len(set(cv) & exact_set),
                      "hv_ratio": quality.hypervolume(Cn, (PRIMARY,) * 3) / ehv[PRIMARY], "igd_plus": quality.igd_plus(Cn, En),
                      "outside_box": int(np.count_nonzero(np.any(Cn >= PRIMARY, axis=1)))}
        inst["covers"] = cov
        # epsilon-constraint grid sample (Math 5)
        front = common.math5_record(cid)["front"]
        gv = [m5.vec(p) for p in front]
        G = np.array([dec.raw([p["candidate_ids"][r] for r in ROLES], m5.vec(p)) for p in front])
        Gn = nz(G)
        inst["grid_sample"] = {"points": len(gv), "certified_flag": sum(bool(p["certified"]) for p in front),
                               "in_exact_front": len(set(gv) & exact_set),
                               "hv_ratio": quality.hypervolume(Gn, (PRIMARY,) * 3) / ehv[PRIMARY], "igd_plus": quality.igd_plus(Gn, En),
                               "hist_hv_ratio": quality.hypervolume((quality.minimization(gv) - off) / sc, quality.REFERENCE_POINT) / ehv_h}
        res["instances"][cid] = inst
        n = inst["nsga2"]
        print(cid, "| exact", len(ev), "raw-dominated", raw_dominated_exact, "| hist HV ratio", round(n["hist_hv_ratio"]["median"], 4),
              "IGD+", round(n["hist_igd_plus"]["median"], 4), "| NEW HV ratio", round(n[f"hv_ratio_{PRIMARY}"]["median"], 4),
              [round(n[f"hv_ratio_{PRIMARY}"][k], 4) for k in ("min", "max")], "IGD+", round(n["igd_plus"]["median"], 4),
              "out", n["outside_box"]["median"], "| covers", {t: (round(v["hv_ratio"], 3), round(v["igd_plus"], 4)) for t, v in cov.items()},
              "| grid", inst["grid_sample"]["in_exact_front"], "/", len(gv), round(inst["grid_sample"]["hv_ratio"], 4))
    OUT.write_text(json.dumps(res, indent=1, default=float) + "\n")


if __name__ == "__main__":
    main()
