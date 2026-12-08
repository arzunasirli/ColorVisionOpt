"""Math 8: deterministic nested extension of the Phase 1C candidate domains to K = 32 (and 64).

    PYTHONPATH=src .venv/bin/python -B -m math8.instances 32 [64]

Candidate rule (extends colorvisionopt.dashboard_graph.candidate_colors without changing it):
  the accepted anchor list per policy is kept as a prefix; each refinement level appends the
  endpoints 0/100 if absent and the midpoints of consecutive sorted anchors (ascending). Colors are
  produced exactly as before (HSL lightness at the original hue and saturation, byte rounding,
  stable deduplication, original first) and taken in order until K unique colors exist.
  If fewer than K unique colors exist, the role keeps its actual unique count: no duplicates are
  ever added. The first 16 colors equal the accepted K = 16 domain (checked).

Tables are computed with the project's color-science functions (run_phase1c.corrected_labs,
CIEDE2000, WCAG contrast) and the Math 5 PowerTutor encoding, per role, so domains may differ in
size. Encodings: separation = exact rank over the instance's distinct normalized values;
fidelity = round(1e6 * weighted Delta E00); power = Math 5 (Q = 1e5). Outputs: math8/instances/.
"""

from __future__ import annotations

import json
import sys
from colorsys import hls_to_rgb, rgb_to_hls
from pathlib import Path

import numpy as np

from benchmarks import common
from colorvisionopt.color_metrics import contrast_ratio, delta_e_2000, hex_to_srgb, srgb_to_hex
from colorvisionopt.dashboard_graph import ANCHORS, ROLES, candidate_colors, candidate_policy
from experiments.run_phase1c import FIDELITY_SCALE, PRIMARY, corrected_labs
from oled_model import powertutor_model as pt
from triobjective import run_math5 as m5

ROOT = common.ROOT
OUT = ROOT / "math8" / "instances"
GRAPHS = ROOT / "data" / "derived" / "phase1c" / "graphs"
THEMES = ("flatly", "darkly", "lux")
LEVELS = {32: 1, 64: 2}


def refine(anchors):
    s = sorted(set(anchors))
    new = [v for v in (0, 100) if v not in anchors] + [(a + b) / 2 for a, b in zip(s, s[1:])]
    return list(anchors) + [v for v in new if v not in anchors]


def extended_anchors(policy, k):
    a = list(ANCHORS[policy])
    for _ in range(LEVELS[k]):
        a = refine(a)
    return a


def extended_colors(role, original, k):
    hue, _, sat = rgb_to_hls(*hex_to_srgb(original))
    colors = {original.lower(): None}
    for p in extended_anchors(candidate_policy(role), k):
        colors.setdefault(srgb_to_hex(hls_to_rgb(hue, p / 100, sat)), None)
        if len(colors) == k:
            break
    out = list(colors)
    if out[:16] != candidate_colors(role, original, 16):
        raise ValueError(f"extended domain is not nested over the accepted K=16 domain for {role}")
    return out


def role_labs(hexes):
    rgb = np.array([[hex_to_srgb(h) for h in hexes]])
    labs, _ = corrected_labs(rgb)
    return rgb[0], {s: labs[s][0] for s in PRIMARY}


def build(theme, k):
    graph = json.loads((GRAPHS / f"{theme}.json").read_text())
    nodes = {n["role"]: n for n in graph["nodes"]}
    domains = {r: extended_colors(r, nodes[r]["original_srgb_hex"], k) for r in ROLES}
    ids = {r: [f"c{i:02d}" for i in range(len(domains[r]))] for r in ROLES}
    rgb, lab = {}, {}
    for r in ROLES:
        rgb[r], lab[r] = role_labs(domains[r])
    fidelity = {}
    for r in ROLES:
        dev = delta_e_2000(lab[r]["normal"], lab[r]["normal"][0])
        fidelity[r] = {c: round(float(d) * nodes[r]["fidelity_weight"] * FIDELITY_SCALE) for c, d in zip(ids[r], dev)}
    normalized, conflicts = [], set()
    for e in graph["separation_edges"]:
        a, b = e["left"], e["right"]
        worst = np.min([delta_e_2000(lab[a][s][:, None], lab[b][s][None, :]) for s in PRIMARY], axis=0)
        normalized.append(worst / e["normalization_delta_e"])
        if e["critical_floor_delta_e"] is not None:
            for i, j in np.argwhere(worst < e["critical_floor_delta_e"]):
                conflicts.add(tuple(sorted(((a, ids[a][i]), (b, ids[b][j])))))
    for c in graph["contrast_contexts"]:
        f, g = c["foreground"], c["background"]
        ratios = contrast_ratio(rgb[f][:, None], rgb[g][None, :])
        for i, j in np.argwhere(ratios < c["minimum_ratio"]):
            conflicts.add(tuple(sorted(((f, ids[f][i]), (g, ids[g][j])))))
    levels = np.unique(np.concatenate([t.ravel() for t in normalized]))
    edges = []
    for e, t in zip(graph["separation_edges"], normalized):
        ranks = np.searchsorted(levels, t)
        edges.append({"roles": [e["left"], e["right"]],
                      "separation": {a: {b: int(ranks[i, j]) for j, b in enumerate(ids[e["right"]])}
                                     for i, a in enumerate(ids[e["left"]])}})
    alpha, beta, held = m5.theme_power_inputs(theme)
    power = {r: {c: round(m5.Q * alpha[r] * m5.S * pt.unit_power(m5.hex_rgb(h)) / m5.P_REF)
                 for c, h in zip(ids[r], domains[r])} for r in ROLES}
    raw = {"description": f"Math 8 K={k} extension of Phase 1C ({theme}); encodings as Math 5.",
           "roles": ids, "fidelity": fidelity, "power": power, "power_constant": round(m5.Q * held / m5.P_REF),
           "edges": edges, "conflicts": [list(map(list, c)) for c in sorted(conflicts)]}
    return raw, levels.tolist(), domains


def check_against_accepted(theme, raw, levels, domains):
    """First 16 candidates must reproduce the accepted K=16 instance exactly (rank values via levels)."""
    acc = json.loads((ROOT / "triobjective" / "instances" / f"{theme}-16.json").read_text())
    acc_levels = common.cases()[f"{theme}-16"].levels
    keep = {r: acc["roles"][r] for r in ROLES}
    for r in ROLES:
        if raw["roles"][r][:16] != keep[r]:
            raise ValueError("candidate ids differ")
        for c in keep[r]:
            if raw["fidelity"][r][c] != acc["fidelity"][r][c] or raw["power"][r][c] != acc["power"][r][c]:
                raise ValueError(f"fidelity/power mismatch {theme} {r} {c}")
    if raw["power_constant"] != acc["power_constant"]:
        raise ValueError("power constant mismatch")
    for e_new, e_acc in zip(raw["edges"], acc["edges"]):
        a, b = e_acc["roles"]
        for x in keep[a]:
            for y in keep[b]:
                if not np.isclose(levels[e_new["separation"][x][y]], acc_levels[e_acc["separation"][x][y]], rtol=0, atol=1e-12):
                    raise ValueError(f"separation mismatch {theme} {a}-{b} {x},{y}")
    allowed = {(r, c) for r in ROLES for c in keep[r]}
    sub = {tuple(map(tuple, c)) for c in raw["conflicts"] if all(tuple(m) in allowed for m in c)}
    if sub != {tuple(sorted(map(tuple, c))) for c in acc["conflicts"]}:
        raise ValueError(f"conflict set mismatch on the accepted K=16 subdomain for {theme}")
    return True


def generate(k):
    OUT.mkdir(parents=True, exist_ok=True)
    report = {}
    for theme in THEMES:
        raw, levels, domains = build(theme, k)
        check_against_accepted(theme, raw, levels, domains)
        inst = m5.solver.parse_instance(raw)
        feasible = m5.solver.oracle.evaluate(inst, {r: "c00" for r in ROLES})   # original (may violate contrast)
        (OUT / f"{theme}-{k}.json").write_text(json.dumps({**raw, "levels": levels, "domains_hex": domains}) + "\n")
        report[f"{theme}-{k}"] = {"unique_candidates_per_role": {r: len(domains[r]) for r in ROLES},
                                  "assignment_space": int(np.prod([len(domains[r]) for r in ROLES], dtype=object)),
                                  "conflicts": len(raw["conflicts"]), "distinct_levels": len(levels),
                                  "nested_over_accepted_k16": True,
                                  "original_violations": len(feasible.violations)}
        print(f"{theme}-{k}: {report[f'{theme}-{k}']['unique_candidates_per_role']} conflicts={len(raw['conflicts'])}", flush=True)
    path = ROOT / "math8" / "results" / "instances_report.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    prev = json.loads(path.read_text()) if path.exists() else {}
    prev.update(report)
    path.write_text(json.dumps(prev, indent=1) + "\n")
    return report


if __name__ == "__main__":
    for k in map(int, sys.argv[1:] or ["32"]):
        generate(k)
