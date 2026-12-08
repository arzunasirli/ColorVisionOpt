"""Render and evaluate the frozen Math 5 selections."""
import csv
from hashlib import sha256
from io import BytesIO
import json
import math
import os
from pathlib import Path

import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright

from audit_phase1c import DOM_PAINTS, ROLE_SELECTORS
from render_phase2a import contrast_observations, css_rgb
from render_themes import (ROOT, BROWSER_CACHE, SETTINGS, FIXTURE, CHROMIUM_ARGS, ROLES,
                           screenshot, assets_directory, load_manifest, verify_asset, count_pixels, read_rgb)
from experiments.run_phase2a import load_cases, validate
from colorvisionopt.brettel import brettel_tritan_srgb
from colorvisionopt.color_metrics import simulate_srgb, srgb_to_rgb8
from oled_model import powertutor_model as power

OUT = Path(__file__).resolve().parent
SELECTION = ROOT / "triobjective/results/math5_selected_palettes.json"
PHASE1A = ROOT / "data/derived/phase1a"
MODELED = "Historical HTC Nexus One PowerTutor content-dependent modeled mW/pixel at brightness 255"
SCENARIOS = ("normal", "protanopia", "deuteranopia", "tritanopia")


def histogram(image):
    colors, counts = np.unique(image.reshape(-1, 3), axis=0, return_counts=True)
    return dict(zip(map(tuple, colors.tolist()), counts.tolist(), strict=True))


def simulations(image):
    rgb = image.astype(float) / 255
    for scenario in SCENARIOS:
        if scenario == "normal":
            yield scenario, image
        else:
            simulated = (brettel_tritan_srgb(rgb) if scenario == "tritanopia" else simulate_srgb(rgb, scenario))
            yield scenario, srgb_to_rgb8(simulated)


def build():
    os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", str(BROWSER_CACHE))
    archive = json.loads((PHASE1A / "provenance.json").read_text())
    selected = json.loads(SELECTION.read_text())
    brightness = selected["meta"]["brightness"]
    assert brightness == 255 and sha256(FIXTURE.read_bytes()).hexdigest() == archive["fixture"]["sha256"]
    cases = {c.metadata["id"]: c for c in load_cases()}
    assert set(cases) == set(selected["palettes"])
    manifest = load_manifest()
    records, details = [], []
    renders = OUT / "renders"
    renders.mkdir(exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True, args=CHROMIUM_ARGS)
        assert browser.version == archive["browser"]["version"]
        context = browser.new_context(**SETTINGS)
        context.route("**/*", lambda route: route.abort())
        page = context.new_page()
        for theme, asset in manifest["themes"].items():
            css = (assets_directory(manifest) / asset["local_path"]).read_bytes()
            verify_asset(css, asset)
            page.set_content(FIXTURE.read_text().replace("<!-- bootswatch-css -->", f"<style>{css.decode()}</style>", 1))
            page.evaluate("mode => { document.documentElement.dataset.bsTheme = mode; }",
                          archive["themes"][theme]["bootstrap_color_mode"])
            page.evaluate("document.fonts.ready.then(() => true)")
            archived = archive["themes"][theme]["images"]
            rasters = {}
            for name, entry in archived.items():
                raw = (PHASE1A / entry["path"]).read_bytes()
                assert sha256(raw).hexdigest() == entry["sha256"]
                rasters[name] = read_rgb(raw)
            original_power = power.average_pixel_power(histogram(rasters["dashboard"]), brightness)
            graph = cases[f"{theme}-8"].graph
            fractions = {n["role"]: n["viewport_fraction"] for n in graph["nodes"]}
            original_colors = {n["role"]: tuple(bytes.fromhex(n["original_srgb_hex"][1:])) for n in graph["nodes"]}
            held = original_power - power.interface_power(fractions, original_colors, brightness=brightness)
            bound = power.held_pixel_bound((graph["blended_pixels"] + graph["unmapped_pixels"]) / graph["viewport_pixels"], brightness)
            contexts = [{**c, "selector": c["selector"] + " span"} if c["id"] == "chart-ticks" else c
                        for c in graph["contrast_contexts"]]
            jobs = [(f"{theme}-8", "original", None)]
            jobs += [(instance, category, row) for instance, palettes in selected["palettes"].items()
                     if instance.startswith(theme + "-") for category, row in palettes.items()]
            for instance, category, accepted in jobs:
                case = cases[instance]
                metrics = validate(case, tuple(accepted["candidate_ids"][r] if accepted else "c00"
                                               for r in case.model.roles), baseline=True)
                expected = {r: tuple(bytes.fromhex(v[1:])) for r, v in metrics["assignment"].items()}
                # Read graph colors independently from live Chromium paints.
                png = screenshot(page, expected)
                live = page.evaluate(DOM_PAINTS, {"roles": ROLE_SELECTORS, "contexts": contexts})
                rgb_ok = all(paints and all(css_rgb(p) == expected[r] for p in paints)
                             for r, paints in live["rolePaints"].items())
                contrast = contrast_observations(contexts, live["contextPaints"], expected)
                image = read_rgb(png)
                assert image.shape == rasters["dashboard"].shape
                codes_a = {r: (32, 16 + 23*i, 48 + 13*i) for i, r in enumerate(ROLES)}
                codes_b = {r: (224, 16 + 23*((i*7)%len(ROLES)), 31 + 19*i) for i, r in enumerate(ROLES)}
                counts = count_pixels(image, rasters["mask-a"], rasters["mask-b"], expected, codes_a, codes_b)
                mask_ok = all(counts[n["role"]] == n["solid_pixels"] for n in graph["nodes"]) and all(
                    counts[name] == graph[f"{name}_pixels"] for name in ("blended", "unmapped"))
                exact = power.average_pixel_power(histogram(image), brightness)
                approx = power.interface_power(fractions, expected, held, brightness)
                sep = metrics["worst_separation"]
                fidelity = metrics["normal_vision_weighted_fidelity_delta_e2000"]
                issues = []
                if not rgb_ok or not mask_ok:
                    issues.append("RGB or solid role coverage differs")
                if accepted:
                    for key, actual in (("assignment_hex", metrics["assignment"]),
                                        ("separation_normalized", sep["normalized_delta_e"]),
                                        ("fidelity_weighted_delta_e2000", fidelity),
                                        ("power_mW_per_pixel_area_weighted", approx)):
                        reference = accepted[key]
                        if not (math.isclose(reference, actual, rel_tol=0, abs_tol=1e-12)
                                if isinstance(reference, float) else reference == actual):
                            issues.append(f"Math 5 mismatch: {key}")
                    if any(not c["passes"] for c in contrast.values()) or metrics["status_pairs_below_floor"]:
                        issues.append("Hard constraint violated")
                elif sha256(png).hexdigest() != archived["dashboard"]["sha256"]:
                    issues.append("Original replay hash differs")
                if abs(exact - approx) > bound + 1e-12:
                    issues.append("Outside held-pixel bound")
                stem = theme + "-original" if accepted is None else f"{instance}-{category}"
                (renders / f"{stem}.png").write_bytes(png)
                for scenario, array in simulations(image):
                    if scenario != "normal":
                        Image.fromarray(array).save(renders / f"{stem}-{scenario}.png")
                row = dict(theme=theme, instance=instance, selection=category, render=f"renders/{stem}.png",
                           separation_delta_e2000=sep["delta_e2000"], separation_normalized=sep["normalized_delta_e"],
                           fidelity_weighted_delta_e2000=fidelity, full_mW_per_pixel=exact,
                           approx_mW_per_pixel=approx, full_minus_approx=exact-approx, held_bound=bound,
                           original_mW_per_pixel=original_power, full_minus_original=exact-original_power,
                           modeled_percent_change=100*(exact/original_power-1), wcag_failures=sum(not c["passes"] for c in contrast.values()),
                           critical_failures=len(metrics["status_pairs_below_floor"]), rgb_verified=rgb_ok,
                           mask_counts_match=mask_ok, blended_pixels=counts["blended"], unmapped_pixels=counts["unmapped"],
                           discrepancies="; ".join(issues))
                records.append(row)
                details.append({**row, "sha256": sha256(png).hexdigest(), "metrics": metrics,
                                "rendered_contrast": contrast, "pixel_counts": counts, "accepted": accepted})
            print(theme, "evaluated", flush=True)
        browser.close()
    assert len(records) == 27
    with (OUT / "results.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)
    (OUT / "results.json").write_text(json.dumps({"power_model": MODELED, "browser": archive["browser"],
        "math5_selection_sha256": sha256(SELECTION.read_bytes()).hexdigest(),
        "simulation_notice": "Model-based illustrations of four scenarios for the fixture.",
        "records": details}, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    build()
