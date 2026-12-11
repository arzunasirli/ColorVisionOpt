"""Adaptive candidate domains with optional RGBA candidates, compiled to the accepted integer MILP contract.

A candidate is (hex, alpha). Alpha is 1 except for explicitly authorised RGBA roles. The *displayed* colour of an RGBA
candidate (used for separation, fidelity and modeled power) is its composite over the role's reference backing colour.
Contrast is exact per candidate pair: the composite over the candidate backing.
"""
import colour
import numpy as np
from colour.utilities import domain_range_scale

from colorvisionopt.color_metrics import contrast_ratio, delta_e_2000, hex_to_srgb, srgb_to_lab
from colorvisionopt.dashboard_graph import candidate_colors
from experiments.phase4d_real_interfaces import render
from experiments.phase4d_real_interfaces.design import CRITICAL_FLOOR, SCALE
from experiments.run_phase1c import FIDELITY_SCALE
from math9b.core import CONFIGS, scenario_labs
from oled_model import powertutor_model as power
from triobjective.run_math5 import P_REF, Q, S
from verification import enumeration_oracle as oracle

PRIMARY = CONFIGS["C3_accepted"]
BASE_K = 8
LADDER_L = tuple(range(0, 101, 10))            # CIELAB L* steps for RGB expansion
ALPHAS = (0.5, 0.6, 0.7, 0.8, 0.9, 1.0)         # RGBA expansion grid (only values above the original alpha)
MAX_DOMAIN = BASE_K + len(LADDER_L) + 2        # explicit cap per role
TOL = 1e-9


# ---------------------------------------------------------------- domains
def base_domain(policy, hexcolor):
    return [(c, 1.0) for c in candidate_colors(policy, hexcolor, BASE_K)]


def lab_to_hex(lab):
    with domain_range_scale("reference"):
        rgb = colour.XYZ_to_sRGB(colour.Lab_to_XYZ(np.asarray(lab, float)), apply_cctf_encoding=True)
    return rgb


def ladder(hexcolor):
    """Deterministic lightness ladder at the original hue; chroma reduced (bisection) until in sRGB gamut."""
    L, a, b = srgb_to_lab(hex_to_srgb(hexcolor))
    out = []
    for target in LADDER_L:
        lo, hi = 0.0, 1.0
        for _ in range(30):
            mid = (lo + hi) / 2
            rgb = lab_to_hex((target, a * mid, b * mid))
            if np.all(rgb >= -1e-6) and np.all(rgb <= 1 + 1e-6):
                lo = mid
            else:
                hi = mid
        rgb = np.clip(lab_to_hex((target, a * lo, b * lo)), 0, 1)
        out.append(render.to_hex((rgb * 255).round().astype(int)))
    return out + ["#000000", "#ffffff"]


def expand_rgb(domain):
    """Preserve the existing candidates and their order; append unseen ladder colours (alpha 1)."""
    seen = {c for c, _ in domain}
    extra = [(c, 1.0) for c in dict.fromkeys(ladder(domain[0][0])) if c not in seen]
    return (domain + extra)[:MAX_DOMAIN]


def rgba_domain(hexcolor, alpha0):
    return [(hexcolor, alpha0)] + [(hexcolor, a) for a in ALPHAS if a > alpha0 + TOL]


# ---------------------------------------------------------------- contrast
def pair_ratios(context, fg, bg, fg_is_rgba):
    """Ratio table |fg| x |bg| for lists of (srgb, alpha)."""
    fgrgb = np.stack([c for c, _ in fg])[:, None, :]
    bgrgb = np.stack([c for c, _ in bg])[None, :, :] * (1 - context["black_overlay_alpha"])
    alpha = np.array([a for _, a in fg])[:, None, None] if fg_is_rgba else context["foreground_alpha"]
    shown = fgrgb * alpha + bgrgb * (1 - alpha)
    return contrast_ratio(shown, np.broadcast_to(bgrgb, shown.shape))


def choices(ref, domains):
    if ref in domains:
        return [(hex_to_srgb(c), a) for c, a in domains[ref]]
    return [(hex_to_srgb(ref), 1.0)]


def best_ratio(context, domains, rgba_roles):
    return float(np.max(pair_ratios(context, choices(context["foreground"], domains), choices(context["background"], domains),
                                    context["foreground"] in rgba_roles)))


# ---------------------------------------------------------------- compile
def displayed(domains, backing):
    """Displayed sRGB per candidate: RGBA composited over the role's reference backing colour."""
    out = {}
    for r, dom in domains.items():
        back = hex_to_srgb(backing.get(r, "#ffffff"))
        out[r] = np.stack([hex_to_srgb(c) * a + back * (1 - a) for c, a in dom])
    return out


def build(config, original, areas, full_power, domains, backing, rgba_roles):
    roles = list(config["roles"])
    names = {r: [f"c{i:02}" for i in range(len(domains[r]))] for r in roles}
    shown = displayed(domains, backing)
    labs = {r: scenario_labs(v) for r, v in shown.items()}
    weight = 1 / len(roles)
    n = sum(areas.values())
    fractions = {r: areas[r] / n for r in roles}
    held = full_power - S * sum(fractions[r] * power.unit_power(original[r]) for r in roles)
    residual = (areas["blended"] + areas["unmapped"]) / n
    if not -1e-15 <= held <= power.held_pixel_bound(residual, S) + 1e-15:
        raise ValueError("Held pixel term violates the PowerTutor bounds")
    conflicts = set()

    def forbid(*pairs):
        active = [(r, names[r][i]) for r, i in pairs if r in names]
        if len(active) == 1:
            other = next(r for r in roles if r != active[0][0])
            conflicts.update(tuple(sorted([*active, (other, c)])) for c in names[other])
        elif len(active) == 2:
            conflicts.add(tuple(sorted(active)))
        else:
            raise ValueError("Unsatisfiable context with two fixed colors")

    for context in config["contexts"]:
        f, b = context["foreground"], context["background"]
        ratios = pair_ratios(context, choices(f, domains), choices(b, domains), f in rgba_roles)
        for i, j in np.argwhere(ratios < context["minimum_ratio"]):
            forbid((f, i), (b, j))
    tables = []
    for a, b, hard in config["edges"]:
        robust = np.min([delta_e_2000(labs[a][s][:, None], labs[b][s][None, :]) for s in PRIMARY], axis=0)
        if hard:
            for i, j in np.argwhere(robust < CRITICAL_FLOOR):
                forbid((a, i), (b, j))
        tables.append(robust / SCALE)
    levels = np.unique(np.concatenate([t.ravel() for t in tables]))
    edges = [{"roles": [a, b], "separation": {x: dict(zip(names[b], row, strict=True))
                                              for x, row in zip(names[a], np.searchsorted(levels, t).tolist(), strict=True)}}
             for (a, b, _), t in zip(config["edges"], tables, strict=True)]
    unit = {r: [power.unit_power(tuple(int(v) for v in (shown[r][i] * 255).round())) for i in range(len(domains[r]))] for r in roles}
    fid = {r: delta_e_2000(labs[r]["normal"], labs[r]["normal"][0]) for r in roles}
    raw = {"description": "Phase 5A3: adaptive domains, ordinal separation, weighted delta E00, historical Nexus One power",
           "roles": names, "edges": edges, "conflicts": sorted(conflicts),
           "fidelity": {r: dict(zip(names[r], [round(float(v) * weight * FIDELITY_SCALE) for v in fid[r]], strict=True)) for r in roles},
           "power": {r: dict(zip(names[r], [round(Q * S * fractions[r] * u / P_REF) for u in unit[r]], strict=True)) for r in roles},
           "power_constant": round(Q * held / P_REF)}
    info = {"domains": {r: [list(c) for c in domains[r]] for r in roles}, "levels": levels.tolist(), "area_weights": fractions,
            "held_mW_per_pixel": max(0., held), "fidelity_weight": weight, "rgba_roles": sorted(rgba_roles),
            "domain_sizes": {r: len(domains[r]) for r in roles}, "backing": backing}
    return raw, info, shown, labs


def evaluate(config, inst, info, shown, labs, selection, rgba_roles, domains, objectives):
    """Independent recomputation of the selected palette's metrics and feasibility."""
    assignment = dict(zip(inst.roles, selection, strict=True))
    checked = oracle.evaluate(inst, assignment)
    if checked.objectives is None or not checked.feasible or tuple(checked.objectives) != tuple(objectives):
        raise ValueError("Independent encoded palette verification failed")
    idx = {r: inst.candidates[i].index(assignment[r]) for i, r in enumerate(inst.roles)}
    chosen = {r: domains[r][idx[r]] for r in inst.roles}
    by_scenario, crit = {}, {}
    for s in CONFIGS["C4_extended"]:
        pairs = [(f"{a}/{b}", float(delta_e_2000(labs[a][s][idx[a]], labs[b][s][idx[b]])), hard) for a, b, hard in config["edges"]]
        by_scenario[s] = min(d for _, d, _ in pairs)
        crit[s] = [nm for nm, d, hard in pairs if hard and d < CRITICAL_FLOOR]
    robust = min(by_scenario[s] for s in PRIMARY)
    single = {r: [domains[r][idx[r]]] for r in inst.roles}
    ratios = {c["id"]: float(pair_ratios(c, choices(c["foreground"], single), choices(c["background"], single),
                                         c["foreground"] in rgba_roles)[0, 0]) for c in config["contexts"]}
    failed = [c["id"] for c in config["contexts"] if ratios[c["id"]] < c["minimum_ratio"] - TOL]
    fidelity = info["fidelity_weight"] * sum(float(delta_e_2000(labs[r]["normal"][idx[r]], labs[r]["normal"][0])) for r in inst.roles)
    modeled = power.interface_power(info["area_weights"], {r: tuple(int(v) for v in (shown[r][idx[r]] * 255).round()) for r in inst.roles},
                                    info["held_mW_per_pixel"])
    rank, fid, pw = checked.objectives
    if not np.isclose(info["levels"][rank], robust / SCALE, atol=1e-12, rtol=0):
        raise ValueError("Encoded separation rank disagrees with recomputation")
    if abs(fid / FIDELITY_SCALE - fidelity) > len(inst.roles) / (2 * FIDELITY_SCALE) + 1e-12:
        raise ValueError("Encoded fidelity beyond rounding bound")
    if abs(pw * P_REF / Q - modeled) > (len(inst.roles) + 1) * P_REF / (2 * Q) + 1e-12:
        raise ValueError("Encoded modeled power beyond rounding bound")
    if failed or any(crit[s] for s in PRIMARY):
        raise ValueError(f"Independent recomputation finds violated compiled constraints: {failed}")
    return {"assignment": assignment, "palette": {r: {"hex": c, "alpha": a} for r, (c, a) in chosen.items()},
            "objectives": list(checked.objectives), "raw_worst_delta_e00": robust, "extended_worst_delta_e00": min(by_scenario.values()),
            "scenario_worst_delta_e00": by_scenario, "contrast_ratios": ratios, "fidelity_delta_e00": fidelity,
            "approximated_power_mW_per_pixel": modeled,
            "expanded_choice": {r: idx[r] >= BASE_K or (r in rgba_roles and idx[r] > 0) for r in inst.roles}}


# ---------------------------------------------------------------- page I/O
def css(roles, palette):
    def value(entry):
        rgb = tuple(bytes.fromhex(entry["hex"][1:]))
        return render.to_hex(rgb) if entry["alpha"] >= 1 else f"rgba({rgb[0]}, {rgb[1]}, {rgb[2]}, {entry['alpha']:g})"
    return "\n".join(f':root:not(#cvo-inactive) :is({spec["selector"]}) {{{spec["property"]}: {value(palette[r])} !important;}}'
                     for r, spec in roles.items())


def apply_css(page, text):
    page.evaluate("""css => { let t = document.getElementById('cvo-palette-css');
        if (!t) { t = document.createElement('style'); t.id = 'cvo-palette-css'; document.head.appendChild(t); }
        t.textContent = css; }""", text)
    page.wait_for_timeout(200)


def reset(page):
    page.evaluate("document.getElementById('cvo-palette-css')?.remove()")
    page.wait_for_timeout(200)


def extract(page, roles):
    """Uniform (rgb, alpha) per role; translucent paints allowed (unlike Phase 4D extract)."""
    observed = page.evaluate("""roles => Object.fromEntries(Object.entries(roles).map(([n, r]) =>
        [n, [...document.querySelectorAll(r.selector)].map(el => getComputedStyle(el).getPropertyValue(r.property))]))""", roles)
    out = {}
    for name, values in observed.items():
        parsed = {render.rgba(v) for v in values}
        if len(parsed) != 1:
            raise ValueError(f"{name} requires uniform role paints: {parsed}")
        out[name] = next(iter(parsed))
    return out
