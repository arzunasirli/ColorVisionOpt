"""Check the live dashboard against the Phase 1C graph and stored diagnostic rasters."""

from collections import defaultdict
from hashlib import sha256
import json
import os

from playwright.sync_api import sync_playwright

from build_phase1b import PHASE1A, read_inputs, write_json
from render_themes import (
    BROWSER_CACHE, CHROMIUM_ARGS, FIXTURE, ROOT, SETTINGS, assets_directory,
    load_manifest, screenshot, theme_render, verify_asset,
)


OUTPUT = ROOT / "data/derived/phase1c"
ROLE_SELECTORS = {
    "background": ("body", "backgroundColor"),
    "panel": (".fixture-panel", "backgroundColor"),
    "text-primary": (".fixture h1, .fixture h2, .status-row strong", "color"),
    "text-secondary": (".muted", "color"),
    "button-background": (".fixture-action", "backgroundColor"),
    "button-text": (".fixture-action", "color"),
    "success": (".status-dot.status-success", "backgroundColor"),
    "danger": (".status-dot.status-danger", "backgroundColor"),
    "warning": (".status-dot.status-warning", "backgroundColor"),
    "info": (".status-dot.status-info", "backgroundColor"),
    "chart-series": (".chart-bar", "backgroundColor"),
}
DOM_PAINTS = """({roles, contexts}) => {
    const style = el => getComputedStyle(el);
    function backdrop(el) {
        for (let node = el; node; node = node.parentElement) {
            const color = style(node).backgroundColor;
            if (color !== 'rgba(0, 0, 0, 0)' && color !== 'transparent') return color;
        }
        return null;
    }
    const rolePaints = Object.fromEntries(Object.entries(roles).map(([role, [selector, property]]) =>
        [role, [...document.querySelectorAll(selector)].map(el => style(el)[property])]));
    const contextPaints = Object.fromEntries(contexts.map(context => {
        const graphic = context.criterion === '1.4.11';
        return [context.id, [...document.querySelectorAll(context.selector)].map(el => ({
            foreground: graphic ? style(el).backgroundColor : style(el).color,
            background: backdrop(graphic ? el.parentElement : el),
            font_px: parseFloat(style(el).fontSize),
            bold: Number(style(el).fontWeight) >= 700,
        }))];
    }));
    return {rolePaints, contextPaints};
}"""


def verify_theme(page, theme, css, mode, graph, phase1a, counts, fixture):
    images, _, areas = theme_render(page, css, fixture, theme, mode)
    expected_images = phase1a["themes"][theme]["images"]
    for label, content in images.items():
        expected = expected_images[label]
        stored = (PHASE1A / expected["path"]).read_bytes()
        if sha256(content).hexdigest() != expected["sha256"] or content != stored:
            raise ValueError(f"Browser replay differs from the accepted {theme} {label}")
    if {row[1]: row[3] for row in areas} != counts:
        raise ValueError(f"Pixel-role counts differ for {theme}")

    colors = {node["role"]: node["original_srgb_hex"] for node in graph["nodes"]}
    rgb = {role: [int(hex_value[i:i + 2], 16) for i in (1, 3, 5)] for role, hex_value in colors.items()}
    screenshot(page, rgb)
    expected_css = {role: f"rgb({', '.join(map(str, value))})" for role, value in rgb.items()}
    contexts = graph["contrast_contexts"]
    live = page.evaluate(DOM_PAINTS, {"roles": ROLE_SELECTORS, "contexts": contexts})
    for role, observed in live["rolePaints"].items():
        if not observed or any(paint != expected_css[role] for paint in observed):
            raise ValueError(f"{theme} role {role} has unexpected observed paints: {observed}")
    for context in contexts:
        observed = live["contextPaints"][context["id"]]
        if not observed:
            raise ValueError(f"{theme} context missing from dashboard: {context['id']}")
        expected = {key: expected_css[context[key]] for key in ("foreground", "background")}
        if context["font_px"] is not None:
            expected.update(font_px=context["font_px"], bold=context["bold"])
        if any(any(item[key] != value for key, value in expected.items()) for item in observed):
            raise ValueError(f"{theme} context {context['id']} disagrees with the DOM: {observed}")

    groups = defaultdict(list)
    for role, hex_value in colors.items():
        groups[hex_value].append(role)
    shared = {color: roles for color, roles in groups.items() if len(roles) > 1}
    return {
        "role_element_counts": {role: len(values) for role, values in live["rolePaints"].items()},
        "contrast_context_element_counts": {key: len(values) for key, values in live["contextPaints"].items()},
        "contrast_context_observations": live["contextPaints"],
        "shared_original_rgb_groups": shared,
        "solid_pixels_ambiguous_under_rgb_only": sum(counts[role] for roles in shared.values() for role in roles),
        "solid_role_pixels": sum(counts[role] for role in colors),
        "blended_pixels": counts["blended"], "unmapped_pixels": counts["unmapped"],
        "replayed_pngs_match_phase1a": True,
    }


def main():
    os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", str(BROWSER_CACHE))
    _, counts, _, phase1a = read_inputs()
    fixture = FIXTURE.read_text()
    source = load_manifest()
    report = {}
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True, args=CHROMIUM_ARGS)
        if browser.version != phase1a["browser"]["version"]:
            raise ValueError("Chromium version differs from the accepted Phase 1A environment")
        context = browser.new_context(**SETTINGS)
        context.route("**/*", lambda route: route.abort())
        page = context.new_page()
        for theme, asset in source["themes"].items():
            raw_css = (assets_directory(source) / asset["local_path"]).read_bytes()
            verify_asset(raw_css, asset)
            graph = json.loads((OUTPUT / "graphs" / f"{theme}.json").read_text())
            report[theme] = verify_theme(page, theme, raw_css.decode(), graph["bootstrap_color_mode"],
                                         graph, phase1a, counts[theme], fixture)
        browser.close()
    write_json(OUTPUT / "dashboard_audit.json", {"browser_version": phase1a["browser"]["version"], "themes": report})
    print("Audited DOM colors, contrast contexts and stored rasters for all three themes")


if __name__ == "__main__":
    main()
