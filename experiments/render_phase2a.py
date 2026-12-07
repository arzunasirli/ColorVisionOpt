"""Render the chosen Phase 2A palettes and check the actual Chromium paints."""

from hashlib import sha256
import json
import os
import re

from playwright.sync_api import sync_playwright

from audit_phase1c import DOM_PAINTS, ROLE_SELECTORS
from build_phase1b import PHASE1A, write_json
from render_themes import (
    BROWSER_CACHE, CHROMIUM_ARGS, FIXTURE, ROOT, SETTINGS, assets_directory,
    load_manifest, screenshot, verify_asset,
)
from colorvisionopt.color_metrics import contrast_ratio, rgb8_to_srgb


RESULTS = ROOT / "results/generated/phase2a"


def css_rgb(value):
    match = re.fullmatch(r"rgb\((\d+), (\d+), (\d+)\)", value or "")
    if match is None:
        raise ValueError(f"Expected an opaque CSS paint, got {value!r}")
    return tuple(map(int, match.groups()))


def contrast_observations(contexts, live, expected):
    observations = {}
    for context in contexts:
        instances = live[context["id"]]
        if not instances:
            raise ValueError(f"Missing context {context['id']}")
        ratios = []
        for item in instances:
            fg, bg = (css_rgb(item[key]) for key in ("foreground", "background"))
            if fg != expected[context["foreground"]] or bg != expected[context["background"]]:
                raise ValueError(f"Unexpected paint for {context['id']}: {item}")
            if context["font_px"] is not None and (item["font_px"], item["bold"]) != (context["font_px"], context["bold"]):
                raise ValueError(f"Unexpected font for {context['id']}: {item}")
            ratios.append(float(contrast_ratio(rgb8_to_srgb(fg), rgb8_to_srgb(bg))))
        ratio = min(ratios)
        observations[context["id"]] = {
            "elements": len(ratios), "minimum_observed_ratio": ratio,
            "required_ratio": context["minimum_ratio"], "passes": ratio >= context["minimum_ratio"],
        }
    return observations


def main():
    os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", str(BROWSER_CACHE))
    doc = json.loads((RESULTS / "analysis.json").read_text())
    phase1a = json.loads((PHASE1A / "provenance.json").read_text())
    fixture = FIXTURE.read_text()
    if sha256(FIXTURE.read_bytes()).hexdigest() != phase1a["fixture"]["sha256"]:
        raise ValueError("Dashboard differs from the accepted render fixture")
    manifest = load_manifest()
    out = RESULTS / "renders"
    images, entries = {}, []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True, args=CHROMIUM_ARGS)
        if browser.version != phase1a["browser"]["version"]:
            raise ValueError("Chromium differs from the accepted render environment")
        browser_context = browser.new_context(**SETTINGS)
        browser_context.route("**/*", lambda route: route.abort())
        page = browser_context.new_page()
        for theme, labels in doc["selected_16_candidate_palettes"].items():
            graph = json.loads((ROOT / "data/derived/phase1c/graphs" / f"{theme}.json").read_text())
            asset = manifest["themes"][theme]
            css = (assets_directory(manifest) / asset["local_path"]).read_bytes()
            verify_asset(css, asset)
            page.set_content(fixture.replace("<!-- bootswatch-css -->", f"<style>{css.decode()}</style>", 1))
            page.evaluate("mode => { document.documentElement.dataset.bsTheme = mode; }", graph["bootstrap_color_mode"])
            page.evaluate("document.fonts.ready.then(() => true)")
            contexts = [
                {**ctx, "selector": ctx["selector"] + " span"} if ctx["id"] == "chart-ticks" else ctx
                for ctx in graph["contrast_contexts"]
            ]
            for label, palette in labels.items():
                expected = {role: tuple(int(hex_value[i:i + 2], 16) for i in (1, 3, 5))
                            for role, hex_value in palette["assignment"].items()}
                png = screenshot(page, expected)
                digest = sha256(png).hexdigest()
                if label == "original" and digest != phase1a["themes"][theme]["images"]["dashboard"]["sha256"]:
                    raise ValueError(f"{theme} original does not reproduce the accepted PNG")
                live = page.evaluate(DOM_PAINTS, {"roles": ROLE_SELECTORS, "contexts": contexts})
                for role, paints in live["rolePaints"].items():
                    if not paints or any(css_rgb(paint) != expected[role] for paint in paints):
                        raise ValueError(f"Unexpected live paint for {theme} {label}: {role}")
                observations = contrast_observations(contexts, live["contextPaints"], expected)
                failed = [key for key, row in observations.items() if not row["passes"]]
                expected_failures = [row["context_id"] for row in palette["contrast"] if not row["passes"]]
                if failed != expected_failures or (label != "original" and failed):
                    raise ValueError(f"Rendered contrast differs from palette evaluation for {theme} {label}")
                name = f"{theme}-{label.replace('_', '-')}.png"
                images[name] = png
                entries.append({
                    "theme": theme, "instance": f"{theme}-16", "palette": label, "file": f"renders/{name}",
                    "sha256": digest, "failed_contexts": failed, "contrast": observations,
                })
        browser.close()
    out.mkdir(exist_ok=True)
    for name, data in images.items():
        (out / name).write_bytes(data)
    write_json(RESULTS / "render_validation.json", {
        "browser_version": phase1a["browser"]["version"], "settings": SETTINGS, "chromium_args": CHROMIUM_ARGS,
        "fixture_sha256": phase1a["fixture"]["sha256"], "renders": entries,
    })
    print(f"Rendered and checked {len(entries)} palettes")


if __name__ == "__main__":
    main()
