"""Certified additive epsilon-Pareto sets by box enumeration (Math 10). See math10/PROOFS.md.

Reuses the Math 7 enumerator (resumable, inheritance, deduplication); only the child rule
and the box representative change. Tolerances are in original units and converted to
conservative integer tolerances E2 = floor(1e6 eps2), E3 = floor(eps3 Q / p_ref).
"""

from __future__ import annotations

import bisect
import itertools
import math
import time
from dataclasses import dataclass

from math7 import pareto_boxes as pb
from oled_model import powertutor_model as pt
from triobjective import run_math5 as m5

GUARD = 1e-9                         # Delta E00; tightens the separation tolerance only
FID_SCALE = 1_000_000                # encoded fidelity units per weighted Delta E00
POWER_UNIT = m5.P_REF / m5.Q         # mW per pixel per encoded power unit
DELTA2 = 11 / (2 * FID_SCALE)        # fidelity encoding error bound (11 roles)
DELTA3 = (11 + 1) * m5.P_REF / (2 * m5.Q)   # power encoding error bound (Math 4C)

# Predeclared tolerances (fixed before any experiment; see MATH10_REPORT.md section 2).
HELD_BOUND = pt.held_pixel_bound(0.01794945987654321)      # Math 4C held-pixel bound, mW/pixel
RESOLUTION = 2 * (HELD_BOUND + DELTA3)                      # Math 4C/5 unrendered ordering resolution
TOLERANCES = {
    "fine": (0.5, 0.10, HELD_BOUND),
    "medium": (1.0, 0.25, RESOLUTION),
    "coarse": (2.0, 0.50, 2 * RESOLUTION),
}


@dataclass(frozen=True)
class Tolerance:
    name: str
    eps1: float      # raw CIEDE2000 (separation)
    eps2: float      # weighted CIEDE2000 (fidelity)
    eps3: float      # mW per pixel (modeled power)

    @property
    def E2(self):
        return math.floor(self.eps2 * FID_SCALE + 1e-9)

    @property
    def E3(self):
        return math.floor(self.eps3 / POWER_UNIT + 1e-9)


def tolerance(name):
    return Tolerance(name, *TOLERANCES[name])


class EpsEnumerator(pb.Enumerator):
    """Math 7 enumerator with children (r2 - E2 - 1, b3) and (b2, r3 - E3 - 1)."""

    def __init__(self, solve_box, E2, E3, state=None):
        self.E2, self.E3 = E2, E3
        super().__init__(solve_box, state)

    def _children(self, box, z):
        b2, b3 = box
        self._push((z[1] - self.E2 - 1, b3))
        self._push((b2, z[2] - self.E3 - 1))


def threshold_rank(levels_raw, z1, eps1):
    """Smallest rank whose full-precision separation is >= S(z1) - eps1 + GUARD (never above z1)."""
    return min(z1, bisect.bisect_left(levels_raw, levels_raw[z1] - eps1 + GUARD))


def milp_eps_solver(slv, inst, levels_raw, eps1, verify, time_limit, fallbacks=()):
    """Four certified stages (PROOFS.md section 3); uncertified -> UNRESOLVED, never infeasible."""
    def staged(variants, notes, calls):
        r = None
        for name, fn in variants:
            r = fn()
            calls[0] += len(r.solves)
            if r.status in (slv.OPTIMAL, slv.INFEASIBLE):
                if name != "default":
                    notes.append(f"certified by fallback {name}")
                return r
            notes.append(f"{r.status} with {name}")
        return r

    def sep_variants(b2, b3):
        out = [("default", lambda: slv.METHODS["threshold"](inst, b2, b3, time_limit, None))]
        out += [(n, lambda be=be: slv.METHODS["threshold"](inst, b2, b3, time_limit, be)) for n, be in fallbacks]
        out += [("marginal", lambda: slv.METHODS["marginal"](inst, b2, b3, time_limit, None))]
        return out

    def cost_variants(w2, w3, e2, e3, f1):
        out = [("default", lambda: slv.minimize_cost(inst, w2, w3, e2, e3, f1, time_limit, None))]
        return out + [(n, lambda be=be: slv.minimize_cost(inst, w2, w3, e2, e3, f1, time_limit, be)) for n, be in fallbacks]

    def solve(b2, b3):
        t0 = time.perf_counter()
        notes, calls = [], [0]
        fail = lambda why: pb.BoxOutcome(pb.UNRESOLVED, calls=calls[0], runtime_s=time.perf_counter() - t0, notes=notes + [why])
        s1 = staged(sep_variants(b2, b3), notes, calls)
        if s1.status == slv.INFEASIBLE:
            return pb.BoxOutcome(pb.INFEASIBLE, calls=calls[0], runtime_s=time.perf_counter() - t0, notes=notes)
        if s1.status != slv.OPTIMAL:
            return fail(f"stage 1 {s1.status}")
        tau = threshold_rank(levels_raw, s1.incumbent, eps1)
        s2 = staged(cost_variants(1, 0, b2, b3, tau), notes, calls)
        if s2.status != slv.OPTIMAL:
            return fail(f"stage 2 {s2.status}")
        s3 = staged(cost_variants(0, 1, s2.incumbent, b3, tau), notes, calls)
        if s3.status != slv.OPTIMAL:
            return fail(f"stage 3 {s3.status}")
        r2, r3 = s2.incumbent, s3.incumbent
        s4 = staged(sep_variants(r2, r3), notes, calls)
        if s4.status != slv.OPTIMAL:
            return fail(f"stage 4 {s4.status}")
        vector = tuple(s4.objectives)
        if vector[1:] != (r2, r3) or vector[0] < tau:
            return fail(f"stage 4 vector {vector} contradicts Lemma A ({r2}, {r3}, tau={tau})")
        verify(tuple(s4.assignment), vector, b2, b3)
        return pb.BoxOutcome(pb.CERTIFIED, vector, tuple(s4.assignment), calls[0], time.perf_counter() - t0, notes)
    return solve


def oracle_eps_solver(eo, inst, levels_raw, eps1):
    """Exhaustive four-stage representative (validation only)."""
    feasible = []
    for idx in itertools.product(*(range(len(c)) for c in inst.candidates)):
        names = {r: inst.candidates[i][a] for i, (r, a) in enumerate(zip(inst.roles, idx))}
        ev = eo.evaluate(inst, names)
        if ev.feasible:
            feasible.append((ev.objectives, tuple(names[r] for r in inst.roles)))

    def solve(b2, b3):
        box = [(v, a) for v, a in feasible if (b2 is None or v[1] <= b2) and (b3 is None or v[2] <= b3)]
        if not box:
            return pb.BoxOutcome(pb.INFEASIBLE, calls=1)
        tau = threshold_rank(levels_raw, max(v[0] for v, _ in box), eps1)
        r2 = min(v[1] for v, _ in box if v[0] >= tau)
        r3 = min(v[2] for v, _ in box if v[0] >= tau and v[1] <= r2)
        best = max((v for v in feasible if v[0][1] <= r2 and v[0][2] <= r3), key=lambda t: (t[0][0], t[1]))
        return pb.BoxOutcome(pb.CERTIFIED, best[0], best[1], calls=1)
    return solve


# ---------------------------------------------------------------------------
# Verification and metrics
# ---------------------------------------------------------------------------


def covers(r, n, levels_raw, tol):
    """r eps-covers n (encoded vectors; separation via full-precision levels)."""
    return (levels_raw[r[0]] >= levels_raw[n[0]] - tol.eps1
            and r[1] <= n[1] + tol.E2 and r[2] <= n[2] + tol.E3)


def coverage_report(reps, reference, levels_raw, tol):
    """Independent check: every reference vector covered? plus maximum normalized observed error."""
    uncovered, worst, worst_err = [], 0.0, (0.0, 0.0, 0.0)
    for n in reference:
        best = None
        for r in reps:
            errs = (max(0.0, levels_raw[n[0]] - levels_raw[r[0]]), max(0.0, (r[1] - n[1]) / FID_SCALE),
                    max(0.0, (r[2] - n[2]) * POWER_UNIT))
            ratio = lambda err, eps: err / eps if eps > 0 else (math.inf if err > 0 else 0.0)
            score = max(ratio(errs[0], tol.eps1), ratio(errs[1], tol.eps2), ratio(errs[2], tol.eps3))
            if best is None or score < best[0]:
                best = (score, errs)
        if best is None or not any(covers(r, n, levels_raw, tol) for r in reps):
            uncovered.append(n)
        if best is not None and best[0] > worst:
            worst, worst_err = best
    return {"reference_size": len(reference), "uncovered": len(uncovered), "uncovered_examples": [list(u) for u in uncovered[:5]],
            "max_normalized_error": worst, "max_error_at_worst": list(worst_err)}


def physical(vectors, levels_raw):
    """Encoded (rank, F2, F3) -> minimization coordinates (-S raw dE00, D weighted dE00, P mW/pixel)."""
    return [(-levels_raw[v[0]], v[1] / FID_SCALE, v[2] * POWER_UNIT) for v in vectors]


def envelope(reference_json, levels_raw):
    """Phase 4B/4C per-instance envelope mapped to physical units (offset, scale) in minimization coords."""
    off, scale = reference_json["offset"], reference_json["scale"]
    best_rank, worst_rank = -off[0], -off[0] - scale[0]
    o = (-levels_raw[best_rank], off[1] / FID_SCALE, off[2] * POWER_UNIT)
    s = (levels_raw[best_rank] - levels_raw[worst_rank], scale[1] / FID_SCALE, scale[2] * POWER_UNIT)
    return o, s


def normalize(points, env):
    o, s = env
    return [tuple((p[k] - o[k]) / s[k] for k in range(3)) for p in points]


def igd_plus(approx, reference):
    if not approx:
        return None
    return sum(min(math.sqrt(sum(max(a[k] - z[k], 0.0) ** 2 for k in range(3))) for a in approx)
               for z in reference) / len(reference)


def hypervolume(points):
    return pb.hypervolume(points, (1.1, 1.1, 1.1))
