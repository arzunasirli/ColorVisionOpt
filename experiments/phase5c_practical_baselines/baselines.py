"""Deterministic practical transformations. No solver or reference archive calls."""
from colorsys import hls_to_rgb, rgb_to_hls
from dataclasses import dataclass
from time import perf_counter

import numpy as np

from colorvisionopt.color_metrics import delta_e_2000, hex_to_srgb, srgb_to_hex, relative_luminance
from experiments.phase4d_real_interfaces.model import design_contrast
from math9b.core import scenario_labs, CONFIGS

PRIMARY = CONFIGS["C3_accepted"]
OKABE = ("#e69f00", "#56b4e9", "#009e73", "#f0e442", "#0072b2", "#d55e00", "#cc79a7", "#000000")
SEMANTIC = {
    "success": OKABE[2], "danger": OKABE[5], "warning": OKABE[0], "info": OKABE[1],
    "primary": OKABE[4], "chart-series": OKABE[6], "sale_surface": OKABE[4], "review_mark": OKABE[0],
}
DARK_TOKENS = {
    "canvas": "#121212", "background": "#121212", "panel": "#242424",
    "product_surface": "#242424", "hero_surface": "#161616", "sale_surface": "#363636",
    "text-primary": "#e6e6e6", "product_ink": "#e6e6e6", "title": "#e6e6e6",
    "hero_ink": "#e6e6e6", "sale_ink": "#e6e6e6", "text-secondary": "#b0b0b0",
    "old_price": "#b0b0b0", "breadcrumb": "#b0b0b0", "action_ink": "#dadada",
}
METHODS = ("dark", "okabe_ito", "greedy")


def target(original, method):
    result = dict(original)
    if method == "okabe_ito":
        result.update({r: SEMANTIC[r] for r in result if r in SEMANTIC})
    elif method == "dark":
        canvas = original["canvas"] if "canvas" in original else original["background"]
        if relative_luminance(hex_to_srgb(canvas)) > .10:
            result.update({r: DARK_TOKENS[r] for r in result if r in DARK_TOKENS})
    elif method != "greedy":
        raise ValueError(f"Unknown baseline {method}")
    return result


def ladder(color):
    h, _, s = rgb_to_hls(*hex_to_srgb(color))
    return list(dict.fromkeys([color] + [srgb_to_hex(hls_to_rgb(h, step / 100, s)) for step in range(0,101,5)]))


@dataclass
class Check:
    id: str
    roles: tuple
    deficit: np.ndarray
    contrast: bool


def make_checks(config, options, labs, rgb, method):
    def colors(role):
        return rgb[role] if role in rgb else hex_to_srgb(role)[None, :]
    checks = []
    for c in config["contexts"]:
        a,b=c["foreground"],c["background"]
        ratios = design_contrast(c,colors(a)[:,None],colors(b)[None,:])
        t=c["minimum_ratio"]
        checks.append(Check(c["id"],(a,b),np.maximum(0.,(t-ratios)/t),True))
    if method == "greedy":
        for a,b,hard in config["edges"]:
            if hard:
                table=np.min([delta_e_2000(labs[a][s][:,None],labs[b][s][None,:]) for s in PRIMARY],axis=0)
                checks.append(Check(f"{a}/{b}",(a,b),np.maximum(0.,(5-table)/5),False))
    return checks


def repair(config, original, method, domains=None):
    start=perf_counter()
    targets=target(original,method)
    options={}
    critical=set(r for a,b,h in config["edges"] if h for r in (a,b))
    for r,c in targets.items():
        options[r]=(domains[r] if domains else list(dict.fromkeys(
            ladder(c)+ (list(OKABE[:-1]) if method=="greedy" and r in critical else []))))
    rgb={r:np.stack([hex_to_srgb(c) for c in v]) for r,v in options.items()}
    labs={r:scenario_labs(v) for r,v in rgb.items()}
    initial=scenario_labs(np.stack([hex_to_srgb(c) for c in targets.values()]))["normal"]
    choice={r:int(np.argmin(delta_e_2000(labs[r]["normal"],lab))) for r,lab in zip(targets,initial,strict=True)}
    checks=make_checks(config,options,labs,rgb,method)
    edits=[]

    def deficits(r=None, i=None):
        return [float(c.deficit[tuple(i if x==r else choice.get(x,0) for x in c.roles)]) for c in checks]

    def score(values):
        return (sum(v>0 for v,c in zip(values,checks) if c.contrast),
                sum(v>0 for v,c in zip(values,checks) if not c.contrast),
                round(sum(values),12))

    for _ in range(32):
        state=deficits()
        initial_score=score(state)
        winner=None
        for failed,c in zip(state,checks,strict=True):
            if failed<=0:
                continue
            for side,r in enumerate(c.roles):
                if r not in options:
                    continue
                current=options[r][choice[r]]
                steps=set(ladder(targets[r]))
                costs=delta_e_2000(labs[r]["normal"],labs[r]["normal"][choice[r]])
                for i,color in enumerate(options[r]):
                    if i == choice[r]:
                        continue
                    new=score(deficits(r,i))
                    if new>=initial_score:
                        continue
                    if method=="greedy":
                        key=(new,r in SEMANTIC,color not in steps and domains is None,
                             float(costs[i]),side,color)
                    else:
                        key=(new,side,float(costs[i]),color)
                    if winner is None or key<winner[0]:
                        winner=(key,c.id,r,i,current)
            if winner is not None:
                break
        if winner is None:
            break
        _,check,r,i,old=winner
        choice[r]=i
        edits.append({"check":check,"role":r,"from":old,"to":options[r][i]})
    return {r:options[r][i] for r,i in choice.items()}, {"runtime_s":perf_counter()-start,"edits":edits,
                                                        "target":targets,"remaining_repair_score":score(deficits())}
