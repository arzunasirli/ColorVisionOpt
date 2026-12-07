"""Math 4C: evaluate the PowerTutor Nexus One model on the project's colors and renders.

Reads Phase 1A, 1C and 2A outputs read-only (recording their SHA-256) and writes
results/powertutor_evaluation.json and results/powertutor_evaluation.md.
Needs numpy and Pillow (project lock):

    .venv/bin/python -B oled_model/evaluate_powertutor.py

All values are MODELED content-dependent power of a historical device model
(HTC Nexus One), reported at the maximum brightness setting s = 255 in mW per
pixel unless stated otherwise. They are not measurements.
"""

from __future__ import annotations

import csv
import hashlib
import json
import os
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import powertutor_model as pt  # noqa: E402

S = pt.MAX_BRIGHTNESS
# Smallest power of ten whose rounding bound (n+1) p_ref / (2Q) is at most 1 % of the
# held-pixel bound beta * p_ref: Q >= (n+1) / (0.02 beta) = 12 / (0.02 * 0.01795) ~ 3.3e4.
Q = 100_000
INPUTS = {
    "pixel_areas": "data/derived/phase1a/pixel_areas.csv",
    "color_roles": "data/derived/phase1a/color_roles.csv",
    "candidates": "data/derived/phase1c/candidates.csv",
    "phase2a_analysis": "results/generated/phase2a/analysis.json",
    "phase2a_renders": "results/generated/phase2a/render_validation.json",
}
THEMES = ("flatly", "darkly", "lux")


def sha256(path):
    with open(os.path.join(ROOT, path), "rb") as handle:
        return hashlib.sha256(handle.read()).hexdigest()


def hex_rgb(value):
    return tuple(int(value[i:i + 2], 16) for i in (1, 3, 5))


def image_mean_unit_power(path):
    """Exact mean u over every pixel of a PNG (alpha must be opaque)."""
    img = Image.open(os.path.join(ROOT, path))
    arr = np.asarray(img.convert("RGBA"), dtype=np.float64)
    if not np.all(arr[..., 3] == 255):
        raise ValueError(f"{path} has non-opaque pixels")
    x = arr[..., :3] / 255.0
    mean = x.sum(axis=2) / 3.0
    u = pt.C_R * x[..., 0] ** 2 + pt.C_G * x[..., 1] ** 2 + pt.C_B * x[..., 2] ** 2 - pt.MODULATION * mean ** 2
    return float(u.mean()), int(u.size)


def read_csv(path):
    with open(os.path.join(ROOT, path), newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def run():
    hashes = {k: sha256(v) for k, v in INPUTS.items()}
    areas = read_csv(INPUTS["pixel_areas"])
    roles = read_csv(INPUTS["color_roles"])
    with open(os.path.join(ROOT, INPUTS["phase2a_analysis"]), encoding="utf-8") as handle:
        palettes = json.load(handle)["selected_16_candidate_palettes"]
    with open(os.path.join(ROOT, INPUTS["phase2a_renders"]), encoding="utf-8") as handle:
        renders = json.load(handle)["renders"]

    u_white = pt.WHITE_UNIT_POWER
    out = {
        "model": "PowerTutor Nexus One (commit 6ba2d63f), reimplemented",
        "brightness": S,
        "units": "modeled content-dependent power, mW per pixel at brightness setting 255",
        "input_sha256": hashes,
        "white_mW_per_pixel": S * u_white,
        "themes": {},
    }

    for theme in THEMES:
        alpha = {r["role"]: float(r["fraction_of_viewport"]) for r in areas
                 if r["theme"] == theme and r["classification"] == "role"}
        blended = sum(float(r["fraction_of_viewport"]) for r in areas
                      if r["theme"] == theme and r["classification"] in ("blended", "unmapped"))
        original = {r["role"]: (int(r["r"]), int(r["g"]), int(r["b"])) for r in roles if r["theme"] == theme}
        role_term = S * sum(a * pt.unit_power(original[k]) for k, a in alpha.items())
        dash = f"data/derived/phase1a/{theme}-dashboard.png"
        full_mean, n = image_mean_unit_power(dash)
        full = S * full_mean
        held = full - role_term  # mean content power of blended pixels, as rendered
        bound = pt.held_pixel_bound(blended, S)

        # Phase 2A rendered palettes: area-weighted approximation versus exact render.
        render_rows = []
        for rec in (r for r in renders if r["theme"] == theme):
            if sha256(os.path.join("results/generated/phase2a", rec["file"])) != rec["sha256"]:
                raise ValueError(f"checksum mismatch for {rec['file']}")
            assignment = {k: hex_rgb(v) for k, v in palettes[theme][rec["palette"]]["assignment"].items()}
            exact = S * image_mean_unit_power(os.path.join("results/generated/phase2a", rec["file"]))[0]
            approx = pt.interface_power(alpha, assignment, held_term=held, brightness=S)
            render_rows.append({"palette": rec["palette"], "exact_full_render": exact,
                                "area_weighted_approximation": approx, "error": approx - exact,
                                "within_bound": abs(approx - exact) <= bound,
                                "nexus_one_screen_mW": pt.BASE_POWER_MW + pt.NEXUS_ONE_PIXELS * exact,
                                "integer_cost": sum(round(Q * a * S * pt.unit_power(assignment[k]) / (S * u_white))
                                                    for k, a in alpha.items()) + round(Q * held / (S * u_white))})

        # Phase 1C candidates.
        cands = [r for r in read_csv(INPUTS["candidates"]) if r["theme"] == theme]
        per_role = {}
        for r in cands:
            key = f"{r['candidate_count']}:{r['role']}"
            u = S * pt.unit_power(hex_rgb(r["srgb_hex"]))
            entry = per_role.setdefault(key, {"min": u, "max": u, "original": None, "n": 0})
            entry["min"], entry["max"], entry["n"] = min(entry["min"], u), max(entry["max"], u), entry["n"] + 1
            if r["is_original"] == "1":
                entry["original"] = u

        n_terms = len(alpha) + 1
        out["themes"][theme] = {
            "render_pixels": n,
            "held_fraction": blended,
            "original_colors_mW_per_pixel": {k: S * pt.unit_power(c) for k, c in original.items()},
            "original_role_term": role_term,
            "original_full_render": full,
            "held_term_observed": held,
            "held_term_bound": bound,
            "held_term_within_model_range": 0.0 <= held <= bound + 1e-15,
            "phase2a_renders": render_rows,
            "candidates": {"rows": len(cands), "per_count_role": per_role},
            "integer_scaling": {"Q": Q, "p_ref_mW_per_pixel": S * u_white, "terms": n_terms,
                                "rounding_bound_mW_per_pixel": pt.rounding_bound(n_terms, Q, S * u_white)},
        }
    path = os.path.join(HERE, "results", "powertutor_evaluation.json")
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(out, handle, indent=2)
        handle.write("\n")
    write_markdown(out, os.path.join(HERE, "results", "powertutor_evaluation.md"))
    return out


def write_markdown(out, path):
    lines = ["# PowerTutor Nexus One model: modeled costs (generated by evaluate_powertutor.py)", "",
             "Modeled content-dependent power at brightness setting 255, mW per pixel. Historical device model; not measured.", "",
             f"White: {out['white_mW_per_pixel']:.6e} mW per pixel.", ""]
    for theme, t in out["themes"].items():
        lines += [f"## {theme}", "",
                  f"- Full original render (all {t['render_pixels']} pixels): {t['original_full_render']:.6e}",
                  f"- Role term: {t['original_role_term']:.6e}; held (blended) term as rendered: {t['held_term_observed']:.6e}",
                  f"- Held fraction {t['held_fraction']:.5f}; bound {t['held_term_bound']:.6e}; held term within [0, bound]: {t['held_term_within_model_range']}",
                  f"- Integer scaling: Q = {t['integer_scaling']['Q']}, p_ref = {t['integer_scaling']['p_ref_mW_per_pixel']:.6e}, "
                  f"{t['integer_scaling']['terms']} terms, rounding bound {t['integer_scaling']['rounding_bound_mW_per_pixel']:.3e}", "",
                  "| Palette | Exact full render | Area-weighted approx. | Error | Within held bound | Nexus One screen (mW) | Integer cost |",
                  "| --- | --- | --- | --- | --- | --- | --- |"]
        for r in t["phase2a_renders"]:
            lines.append(f"| {r['palette']} | {r['exact_full_render']:.6e} | {r['area_weighted_approximation']:.6e} | "
                         f"{r['error']:+.2e} | {r['within_bound']} | {r['nexus_one_screen_mW']:.1f} | {r['integer_cost']} |")
        lines += ["", "| Candidates (count:role) | n | min | max | original |", "| --- | --- | --- | --- | --- |"]
        for k, e in sorted(t["candidates"]["per_count_role"].items()):
            orig = "—" if e["original"] is None else f"{e['original']:.3e}"
            lines.append(f"| {k} | {e['n']} | {e['min']:.3e} | {e['max']:.3e} | {orig} |")
        lines.append("")
    with open(path, "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    o = run()
    print(f"white = {o['white_mW_per_pixel']:.6e} mW/pixel at s=255")
    for theme, t in o["themes"].items():
        print(f"{theme}: full={t['original_full_render']:.5e} role={t['original_role_term']:.5e} "
              f"held={t['held_term_observed']:.3e} bound={t['held_term_bound']:.3e} ok={t['held_term_within_model_range']} "
              f"cands={t['candidates']['rows']}")
        for r in t["phase2a_renders"]:
            print(f"   {r['palette']:20s} exact={r['exact_full_render']:.5e} approx={r['area_weighted_approximation']:.5e} "
                  f"err={r['error']:+.2e} within={r['within_bound']} N1={r['nexus_one_screen_mW']:.1f} mW int={r['integer_cost']}")
