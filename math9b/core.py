"""Math 9B shared definitions: scenarios, configurations, instance building and evaluation.

Scenarios (all from the accepted Math 9 models in math9/cvd_models.py):
  normal; protan/deutan under Machado severity 100 (accepted), 80 and 50 (anomalous trichromacy);
  protan/deutan under Brettel 1997 dichromacy; tritan under the accepted Brettel projection.

Objective configurations (worst-case normalized CIEDE2000 over separation edges x scenarios):
  C1_normal          : normal only
  C2_normal_redgreen : normal + accepted red-green dichromacy (Machado 100 protan/deutan)
  C3_accepted        : C2 + accepted Brettel tritan (= the accepted Math 5 objective)
  C4_extended        : all ten scenarios
Hard constraints: WCAG contrast conflicts (CVD independent, recomputed here) and critical-floor
conflicts (status pairs, floor 5 Delta E00) evaluated under a chosen scenario set.
"""

from __future__ import annotations

import json
import math
from functools import lru_cache

import numpy as np

from benchmarks import common
from colorvisionopt.color_metrics import contrast_ratio, delta_e_2000, hex_to_srgb
from experiments.build_phase1b import ROLES
from math9 import cvd_models as cvd
from solver_prototype import milp_prototype as solver

ROOT = common.ROOT
SCENARIOS = ("normal", "protan_M100", "deutan_M100", "tritan_BRETTEL", "protan_M80", "deutan_M80",
             "protan_M50", "deutan_M50", "protan_BRETTEL", "deutan_BRETTEL")
CONFIGS = {
    "C1_normal": ("normal",),
    "C2_normal_redgreen": ("normal", "protan_M100", "deutan_M100"),
    "C3_accepted": ("normal", "protan_M100", "deutan_M100", "tritan_BRETTEL"),
    "C4_extended": SCENARIOS,
}
REDGREEN_DICHROMAT = ("normal", "protan_M100", "deutan_M100")


def scenario_labs(rgb):
    """{scenario: CIELAB} for an (..., 3) encoded sRGB1 array."""
    out = {}
    for variant in ("M100", "M80", "M50", "BRETTEL"):
        labs = cvd.labs(rgb, variant)
        out[f"protan_{variant}"], out[f"deutan_{variant}"] = labs["protan"], labs["deutan"]
        if variant == "M100":
            out["normal"], out["tritan_BRETTEL"] = labs["normal"], labs["tritan"]
    return out


@lru_cache(maxsize=None)
def role_data(cid):
    """Per role: candidate ids, hex, sRGB array and scenario labs (cached)."""
    case = common.cases()[cid]
    raw = json.loads((ROOT / "triobjective" / "instances" / f"{cid}.json").read_text())
    data = {}
    for r in ROLES:
        ids = raw["roles"][r]
        hexes = [case.domains[r][c] for c in ids]
        rgb = np.array([hex_to_srgb(h) for h in hexes])
        data[r] = {"ids": ids, "hex": hexes, "rgb": rgb, "lab": scenario_labs(rgb)}
    return data


def accepted_raw(cid):
    return json.loads((ROOT / "triobjective" / "instances" / f"{cid}.json").read_text())


def graph(cid):
    return common.cases()[cid].graph


def wcag_conflicts(cid):
    rd = role_data(cid)
    out = set()
    for c in graph(cid)["contrast_contexts"]:
        f, g = c["foreground"], c["background"]
        ratios = contrast_ratio(rd[f]["rgb"][:, None], rd[g]["rgb"][None, :])
        for i, j in np.argwhere(ratios < c["minimum_ratio"]):
            out.add(tuple(sorted(((f, rd[f]["ids"][i]), (g, rd[g]["ids"][j])))))
    return out


def build(cid, objective, critical, edges=None):
    """Accepted instance with separation ranks over `objective` scenarios and critical-floor
    conflicts under `critical` scenarios. `edges` (graph edge dicts) defaults to the accepted graph."""
    rd = role_data(cid)
    edges = graph(cid)["separation_edges"] if edges is None else edges
    tables, floor = [], set()
    for e in edges:
        a, b = e["left"], e["right"]
        raw_de = {s: delta_e_2000(rd[a]["lab"][s][:, None], rd[b]["lab"][s][None, :]) for s in set(objective) | set(critical)}
        tables.append(np.min([raw_de[s] for s in objective], axis=0) / e["normalization_delta_e"])
        if e.get("critical_floor_delta_e") is not None:
            worst = np.min([raw_de[s] for s in critical], axis=0)
            for i, j in np.argwhere(worst < e["critical_floor_delta_e"]):
                floor.add(tuple(sorted(((a, rd[a]["ids"][i]), (b, rd[b]["ids"][j])))))
    levels = np.unique(np.concatenate([t.ravel() for t in tables]))
    raw = accepted_raw(cid)
    raw["edges"] = [{"roles": [e["left"], e["right"]], "separation": {
        x: {y: int(np.searchsorted(levels, t[i, j])) for j, y in enumerate(rd[e["right"]]["ids"])}
        for i, x in enumerate(rd[e["left"]]["ids"])}} for e, t in zip(edges, tables)]
    raw["conflicts"] = [list(map(list, c)) for c in sorted(wcag_conflicts(cid) | floor)]
    return solver.parse_instance(raw), levels


def edge_matrix(cid, ids, edges=None):
    """Raw CIEDE2000 per (edge, scenario) for an assignment given as candidate ids in ROLES order."""
    rd = role_data(cid)
    edges = graph(cid)["separation_edges"] if edges is None else edges
    pick = {r: rd[r]["ids"].index(c) for r, c in zip(ROLES, ids)}
    return {(e["id"], s): float(delta_e_2000(rd[e["left"]]["lab"][s][pick[e["left"]]], rd[e["right"]]["lab"][s][pick[e["right"]]]))
            for e in edges for s in SCENARIOS}


def evaluate(cid, ids, edges=None):
    """Full-precision summary of one palette under every scenario and configuration."""
    edges = graph(cid)["separation_edges"] if edges is None else edges
    norm = {e["id"]: e["normalization_delta_e"] for e in edges}
    floors = {e["id"]: e.get("critical_floor_delta_e") for e in edges}
    m = edge_matrix(cid, ids, edges)
    out = {"per_scenario_min_delta_e": {s: min(v for (e, t), v in m.items() if t == s) for s in SCENARIOS}}
    for name, scen in CONFIGS.items():
        out[f"score_{name}"] = min(v / norm[e] for (e, s), v in m.items() if s in scen)
    out["critical_violations_C3"] = sorted(f"{e}@{s}" for (e, s), v in m.items()
                                           if floors[e] is not None and s in CONFIGS["C3_accepted"] and v < floors[e])
    out["critical_violations_C4"] = sorted(f"{e}@{s}" for (e, s), v in m.items() if floors[e] is not None and v < floors[e])
    return out, m


def contrast_slack(cid, ids):
    """Minimum relative contrast slack (ratio / required - 1) over WCAG contexts and its context id."""
    rd = role_data(cid)
    pick = {r: rd[r]["ids"].index(c) for r, c in zip(ROLES, ids)}
    best = (math.inf, None)
    for c in graph(cid)["contrast_contexts"]:
        f, g = c["foreground"], c["background"]
        ratio = float(contrast_ratio(rd[f]["rgb"][pick[f]], rd[g]["rgb"][pick[g]]))
        best = min(best, (ratio / c["minimum_ratio"] - 1, c["id"]))
    return best
