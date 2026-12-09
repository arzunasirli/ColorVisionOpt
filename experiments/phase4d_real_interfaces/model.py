"""Compile arbitrary annotated role graphs to the accepted integer MILP contract."""


import numpy as np

from colorvisionopt.color_metrics import contrast_ratio, delta_e_2000, hex_to_srgb
from colorvisionopt.dashboard_graph import candidate_colors
from experiments.run_phase1c import FIDELITY_SCALE
from math9b.core import CONFIGS, scenario_labs
from oled_model import powertutor_model as power
from triobjective.run_math5 import P_REF, Q, S
from verification import enumeration_oracle as oracle

from .design import CRITICAL_FLOOR, SCALE
from .render import composite, rgba, to_hex

PRIMARY = CONFIGS["C3_accepted"]


def design_contrast(context, foreground, background):
    bg = background * (1 - context["black_overlay_alpha"])
    alpha = context["foreground_alpha"]
    fg = foreground * alpha + bg * (1 - alpha)
    return contrast_ratio(fg, bg)


def evaluate_dom(contexts, observations, colors):
    """Check WCAG contexts against actual computed paint and ancestor compositing."""
    results = {}
    for context in contexts:
        name = context["id"]
        ratio = float(design_contrast(context, *[
            hex_to_srgb(colors.get(context[key], context[key])) for key in ("foreground", "background")
        ]))
        ratios = []
        for sample in observations[name]:
            raw, opacity = rgba(sample["foreground"])
            bg = composite(sample["layers"])
            fg = np.asarray(raw) / 255 * opacity + bg * (1 - opacity)
            computed = float(contrast_ratio(fg, bg))
            if abs(computed - ratio) > 1e-10:
                raise ValueError(f"Rendered context {name}: analytical {ratio}, DOM {computed}")
            ratios.append(computed)
        if not ratios:
            raise ValueError(f"Empty DOM context {name}")
        results[name] = {"minimum_observed": min(ratios), "required": context["minimum_ratio"],
                         "samples": len(ratios), "passes": min(ratios) >= context["minimum_ratio"]}
    return results


def build(config, original, areas, full_power, k):
    domains = {r: candidate_colors(spec["policy_proxy"], to_hex(original[r]), k)
               for r, spec in config["roles"].items()}
    names = [f"c{i:02}" for i in range(k)]
    rgb = {r: np.stack([hex_to_srgb(c) for c in colors]) for r, colors in domains.items()}
    labs = {r: scenario_labs(colors) for r, colors in rgb.items()}
    roles = list(rgb)
    weight = 1 / len(roles)
    n = sum(areas.values())
    fractions = {r: areas[r] / n for r in roles}
    held = full_power - S * sum(fractions[r] * power.unit_power(original[r]) for r in roles)
    residual = (areas["blended"] + areas["unmapped"]) / n
    if not -1e-15 <= held <= power.held_pixel_bound(residual, S) + 1e-15:
        raise ValueError("Held pixel term violates the PowerTutor bounds")
    conflicts = {"wcag": set(), "critical": set()}

    def forbid(family, *pairs):
        active = [(r, names[i]) for r, i in pairs if r in roles]
        if len(active) == 1:
            # Encode a forbidden unary choice across the full domain of another role.
            other = next(r for r in roles if r != active[0][0])
            conflicts[family].update(tuple(sorted([*active, (other, c)])) for c in names)
        elif len(active) == 2:
            conflicts[family].add(tuple(sorted(active)))
        else:
            raise ValueError("Unsatisfiable context with two fixed colors")

    def choices(role):
        return rgb[role] if role in rgb else hex_to_srgb(role)[None, :]

    for context in config["contexts"]:
        f, b = context["foreground"], context["background"]
        ratios = design_contrast(context, choices(f)[:, None], choices(b)[None, :])
        for i, j in np.argwhere(ratios < context["minimum_ratio"]):
            forbid("wcag", (f, i), (b, j))
    edge_tables = []
    for a, b, hard in config["edges"]:
        robust = np.min([delta_e_2000(labs[a][s][:, None], labs[b][s][None, :]) for s in PRIMARY], axis=0)
        if hard:
            for i, j in np.argwhere(robust < CRITICAL_FLOOR):
                forbid("critical", (a, i), (b, j))
        edge_tables.append(robust / SCALE)
    levels = np.unique(np.concatenate([v.ravel() for v in edge_tables]))
    edges = []
    for (a, b, _), table in zip(config["edges"], edge_tables, strict=True):
        ranks = np.searchsorted(levels, table).tolist()
        edges.append({"roles": [a, b], "separation": {
            x: dict(zip(names, row, strict=True)) for x, row in zip(names, ranks, strict=True)}})
    coefficients = {r: [S * fractions[r] * power.unit_power(tuple(bytes.fromhex(c[1:]))) for c in colors]
                    for r, colors in domains.items()}
    raw = {
        "description": "Phase 4D: ordinal separation, weighted delta E00 and historical Nexus One power",
        "roles": {r: names for r in roles},
        "edges": edges,
        "conflicts": sorted(conflicts["wcag"] | conflicts["critical"]),
        "fidelity": {r: dict(zip(names, [round(float(v) * weight * FIDELITY_SCALE)
                          for v in delta_e_2000(labs[r]["normal"], labs[r]["normal"][0])], strict=True))
                     for r in roles},
        "power": {r: dict(zip(names, [round(Q * v / P_REF) for v in coefficients[r]], strict=True))
                  for r in roles},
        "power_constant": round(Q * held / P_REF),
    }
    return raw, {"domains": domains, "levels": levels.tolist(), "area_weights": fractions,
                 "held_mW_per_pixel": max(0., held), "fidelity_weight": weight,
                 "conflict_families": {k: len(v) for k, v in conflicts.items()},
                 "critical_floor_delta_e00": CRITICAL_FLOOR, "separation_scale": SCALE}


def evaluate(config, inst, info, selection, *, objectives=None):
    assignment = dict(zip(inst.roles, selection, strict=True))
    checked = oracle.evaluate(inst, assignment)
    if checked.objectives is None or (objectives is not None and (
            not checked.feasible or checked.objectives != tuple(objectives))):
        raise ValueError("Independent encoded palette verification failed")
    palette = {r: info["domains"][r][inst.candidates[i].index(assignment[r])]
               for i, r in enumerate(inst.roles)}
    rgb = {r: hex_to_srgb(c) for r, c in palette.items()}
    labs = {r: scenario_labs(sample) for r, sample in rgb.items()}
    by_scenario = {}
    violations = {}
    for s in CONFIGS["C4_extended"]:
        pairs = [(f"{a}/{b}", float(delta_e_2000(labs[a][s], labs[b][s])), hard)
                 for a, b, hard in config["edges"]]
        by_scenario[s] = min(d for _, d, _ in pairs)
        violations[s] = [name for name, d, hard in pairs if hard and d < CRITICAL_FLOOR]
    robust = min(by_scenario[s] for s in PRIMARY)
    contexts = {c["id"]: float(design_contrast(c, *[
        rgb[x] if x in rgb else hex_to_srgb(x) for x in (c["foreground"], c["background"])
    ])) for c in config["contexts"]}
    failed = [c["id"] for c in config["contexts"] if contexts[c["id"]] < c["minimum_ratio"]]
    fidelity = info["fidelity_weight"] * sum(float(delta_e_2000(
        labs[r]["normal"], scenario_labs(hex_to_srgb(info["domains"][r][0]))["normal"]
    )) for r in inst.roles)
    modeled = power.interface_power(info["area_weights"], {r: tuple(bytes.fromhex(c[1:]))
                                   for r, c in palette.items()}, info["held_mW_per_pixel"])
    rank, fid, pow_ = checked.objectives
    if not np.isclose(info["levels"][rank], robust / SCALE, atol=1e-12, rtol=0):
        raise ValueError("Encoded separation rank disagrees with recomputation")
    if abs(fid / FIDELITY_SCALE - fidelity) > len(inst.roles) / (2 * FIDELITY_SCALE) + 1e-12:
        raise ValueError("Encoded fidelity beyond rounding bound")
    if abs(pow_ * P_REF / Q - modeled) > (len(inst.roles) + 1) * P_REF / (2 * Q) + 1e-12:
        raise ValueError("Encoded modeled power beyond rounding bound")
    if checked.feasible != (not failed and not any(violations[s] for s in PRIMARY)):
        raise ValueError("Encoded and independently evaluated feasibility disagree")
    return {
        "assignment": assignment, "hex": palette, "objectives": checked.objectives,
        "feasible": checked.feasible, "raw_worst_delta_e00": robust,
        "scenario_worst_delta_e00": by_scenario,
        "extended_worst_delta_e00": min(by_scenario.values()),
        "scenario_floor_violations": violations, "contrast_ratios": contexts,
        "failed_wcag_contexts": failed, "fidelity_delta_e00": fidelity,
        "approximated_power_mW_per_pixel": modeled,
    }
