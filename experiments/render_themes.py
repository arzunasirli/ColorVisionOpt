"""Render the controlled dashboard and export original colors and pixel counts."""

import argparse
import csv
from hashlib import sha256
from importlib import resources
from importlib.metadata import version
import json
import os
from pathlib import Path
import platform
import re

from playwright.sync_api import sync_playwright

from acquire_themes import MANIFEST_PATH, ROOT, assets_directory, load_manifest, verify_asset
from pixel_areas import count_pixels, read_rgb


FIXTURE = ROOT / "experiments" / "dashboard.html"
BROWSER_CACHE = ROOT / ".cache" / "phase1a" / "chromium"
WIDTH, HEIGHT = 960, 540
ROLES = {
    "background": ("#probe-background", "backgroundColor"),
    "panel": ("#probe-panel", "backgroundColor"),
    "text-primary": ("#probe-text-primary", "color"),
    "text-secondary": ("#probe-text-secondary", "color"),
    "button-background": ("#probe-button", "backgroundColor"),
    "button-text": ("#probe-button", "color"),
    "success": ("#probe-success", "backgroundColor"),
    "danger": ("#probe-danger", "backgroundColor"),
    "warning": ("#probe-warning", "backgroundColor"),
    "info": ("#probe-info", "backgroundColor"),
    "chart-series": ("#probe-info", "backgroundColor"),
}
SETTINGS = {
    "viewport": {"width": WIDTH, "height": HEIGHT},
    "device_scale_factor": 1,
    "color_scheme": "light",
    "reduced_motion": "reduce",
    "locale": "en-US",
    "timezone_id": "UTC",
    "service_workers": "block",
}
CHROMIUM_ARGS = ["--disable-gpu", "--force-color-profile=srgb"]


def screenshot(page, palette):
    page.evaluate(
        """palette => {
            for (const [role, rgb] of Object.entries(palette)) {
                document.documentElement.style.setProperty(`--paint-${role}`, `rgb(${rgb.join(', ')})`);
            }
        }""",
        palette,
    )
    return page.screenshot(animations="disabled", caret="hide", scale="css")


def theme_render(page, css, fixture, theme, color_mode):
    page.set_content(fixture.replace("<!-- bootswatch-css -->", f"<style>{css}</style>", 1))
    page.evaluate("mode => { document.documentElement.dataset.bsTheme = mode; }", color_mode)
    page.evaluate("document.fonts.ready.then(() => true)")
    if page.evaluate("document.documentElement.scrollHeight > innerHeight || document.documentElement.scrollWidth > innerWidth"):
        raise ValueError("The dashboard exceeds the fixed viewport")

    css_colors = page.evaluate(
        """roles => Object.fromEntries(Object.entries(roles).map(([role, [selector, property]]) =>
            [role, getComputedStyle(document.querySelector(selector))[property]]))""",
        ROLES,
    )
    colors = {}
    for role, css_color in css_colors.items():
        components = re.fullmatch(r"rgb\((\d+), (\d+), (\d+)\)", css_color)
        if components is None:
            raise ValueError(f"{theme} role {role} requires an opaque RGB color, got {css_color}")
        colors[role] = tuple(map(int, components.groups()))

    codes_a = {role: (32, 16 + 23 * i, 48 + 13 * i) for i, role in enumerate(ROLES)}
    codes_b = {role: (224, 16 + 23 * ((i * 7) % len(ROLES)), 31 + 19 * i) for i, role in enumerate(ROLES)}
    original = screenshot(page, colors)
    mask_a = screenshot(page, codes_a)
    mask_b = screenshot(page, codes_b)

    image = read_rgb(original)
    if image.shape != (HEIGHT, WIDTH, 3):
        raise ValueError(f"Unexpected screenshot dimensions: {image.shape}")
    counts = count_pixels(image, read_rgb(mask_a), read_rgb(mask_b), colors, codes_a, codes_b)
    if any(counts[role] == 0 for role in ROLES):
        raise ValueError(f"A declared role has no solid pixels in {theme}: {counts}")

    color_rows = [
        (theme, role, *ROLES[role], css_colors[role], *rgb, "#%02x%02x%02x" % rgb)
        for role, rgb in colors.items()
    ]
    area_rows = [
        (theme, role, "role" if role in ROLES else role, count, count / (WIDTH * HEIGHT))
        for role, count in counts.items()
    ]
    return {"dashboard": original, "mask-a": mask_a, "mask-b": mask_b}, color_rows, area_rows


def write_csv(path, header, rows):
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(header)
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "data" / "derived" / "phase1a")
    args = parser.parse_args()
    output = args.output
    output.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", str(BROWSER_CACHE))

    driver = resources.files("playwright").joinpath("driver", "package")
    driver_version = json.loads(driver.joinpath("package.json").read_text())["version"]
    browsers = json.loads(driver.joinpath("browsers.json").read_text())["browsers"]
    pinned_browser = next(browser for browser in browsers if browser["name"] == "chromium-headless-shell")
    manifest = load_manifest()
    source_dir = assets_directory(manifest)
    fixture = FIXTURE.read_text(encoding="utf-8")
    license_file = manifest["license_file"]
    verify_asset((source_dir / license_file["local_path"]).read_bytes(), license_file)
    theme_metadata, images, colors, areas = {}, {}, [], []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True, args=CHROMIUM_ARGS)
        browser_version = browser.version
        if browser_version != pinned_browser["browserVersion"]:
            raise ValueError(f"Expected Chromium {pinned_browser['browserVersion']}, got {browser_version}")
        context = browser.new_context(**SETTINGS)
        context.route("**/*", lambda route: route.abort())
        page = context.new_page()
        for theme, asset in manifest["themes"].items():
            css = (source_dir / asset["local_path"]).read_bytes()
            verify_asset(css, asset)
            color_mode = "dark" if theme == "darkly" else "light"
            theme_images, theme_colors, theme_areas = theme_render(page, css.decode("utf-8"), fixture, theme, color_mode)
            files = {}
            for label, content in theme_images.items():
                name = f"{theme}-{label}.png"
                images[name] = content
                files[label] = {"path": name, "sha256": sha256(content).hexdigest()}
            theme_metadata[theme] = {"asset": asset, "bootstrap_color_mode": color_mode, "images": files}
            colors.extend(theme_colors)
            areas.extend(theme_areas)
        browser.close()

    for name, content in images.items():
        (output / name).write_bytes(content)
    write_csv(output / "color_roles.csv", ("theme", "role", "selector", "property", "css_color", "r", "g", "b", "hex"), colors)
    write_csv(output / "pixel_areas.csv", ("theme", "role", "classification", "pixels", "fraction_of_viewport"), areas)
    provenance = {
        "source": {"kind": "official Bootswatch CSS", "manifest": str(MANIFEST_PATH.relative_to(ROOT)), **manifest},
        "fixture": {"kind": "constructed static dashboard", "path": str(FIXTURE.relative_to(ROOT)), "sha256": sha256(FIXTURE.read_bytes()).hexdigest()},
        "outputs": {"kind": "computed observations", "roles": "color_roles.csv", "areas": "pixel_areas.csv"},
        "themes": theme_metadata,
        "browser": {
            "name": "Chromium headless shell", "version": browser_version, "revision": pinned_browser["revision"],
            "playwright": version("playwright"), "playwright_driver": driver_version,
            "args": CHROMIUM_ARGS, "context": SETTINGS, "external_requests": "aborted", "font": "Arial, sans-serif",
            "screenshot": {"animations": "disabled", "caret": "hide", "scale": "css"},
        },
        "environment": {"python": platform.python_version(), "platform": platform.system(), "os_release": platform.release(), "architecture": platform.machine()},
        "analysis_code": {
            path: sha256((ROOT / path).read_bytes()).hexdigest()
            for path in ("experiments/render_themes.py", "experiments/pixel_areas.py", "requirements-phase1a.lock")
        },
        "command": ".venv/bin/python experiments/render_themes.py",
    }
    (output / "provenance.json").write_text(json.dumps(provenance, indent=2) + "\n", encoding="utf-8")
    print(output)


if __name__ == "__main__":
    main()
