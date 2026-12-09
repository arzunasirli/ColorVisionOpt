"""Offline rendering and annotation-driven measurement of the upstream pages."""

from hashlib import sha256
import mimetypes
import re
from urllib.parse import urlsplit, urlunsplit
import numpy as np
from PIL import Image

from experiments.phase3a.evaluate import simulations
from experiments.pixel_areas import count_pixels, read_rgb
from experiments.render_themes import SETTINGS
from oled_model import powertutor_model as power

from .acquire import SOURCES, inventory, verify
from .design import VIEWPORT

HOST = "cvo-templates.test"
SCREENSHOT = {"animations": "disabled", "caret": "hide", "scale": "css"}


def rgba(value):
    m = re.fullmatch(r"rgba?\(\s*(\d+),\s*(\d+),\s*(\d+)(?:,\s*([.\d]+))?\s*\)", value)
    if m is None:
        raise ValueError(f"Unsupported computed color {value!r}")
    return tuple(map(int, m.groups()[:3])), float(m[4]) if m[4] is not None else 1.


def to_hex(rgb):
    return "#%02x%02x%02x" % tuple(rgb)


def extract(page, roles):
    observed = page.evaluate("""roles => Object.fromEntries(Object.entries(roles).map(
      ([name, r]) => [name, [...document.querySelectorAll(r.selector)].map(el =>
        [r.property, ...r.extra_properties].map(p => getComputedStyle(el).getPropertyValue(p))) ]))""", roles)
    result = {}
    for name, samples in observed.items():
        values = {rgba(c) for row in samples for c in row}
        if len(values) != 1 or next(iter(values))[1] != 1:
            raise ValueError(f"{name} requires uniform opaque role paints: {values}")
        (rgb, _), = values
        result[name] = rgb
    return result


def paint(page, roles, palette):
    css = "\n".join(f':root:not(#cvo-inactive) :is({spec["selector"]}) {{' + ''.join(
        f'{prop}: {to_hex(palette[role])} !important;'
        for prop in (spec["property"], *spec["extra_properties"])) + '}'
        for role, spec in roles.items())
    page.evaluate("""css => {
        let tag = document.getElementById('cvo-palette-css');
        if (!tag) {
          tag = document.createElement('style'); tag.id = 'cvo-palette-css';
          document.head.appendChild(tag);
        }
        tag.textContent = css;
    }""", css)
    page.wait_for_timeout(200)  # Bootstrap paint transitions settle before sampling.


def context_samples(page, rows):
    return page.evaluate("""rows => Object.fromEntries(rows.map(r => [r.id,
      [...document.querySelectorAll(r.selector)].map(el => {
        let bg = el;
        let fg = getComputedStyle(el).color;
        if (r.id === 'search-boundary-against-input') {
          fg = getComputedStyle(el).backgroundColor;
          bg = document.querySelector('.sb-topnav input');
        }
        const layers = [];
        for (let p = bg; p; p = p.parentElement)
          layers.unshift(getComputedStyle(p).backgroundColor);
        return {foreground: fg, layers, font_px: parseFloat(getComputedStyle(el).fontSize),
                font_weight: getComputedStyle(el).fontWeight};
      })]))""", rows)


def composite(layers):
    bg = np.ones(3)
    for value in layers:
        rgb, a = rgba(value)
        bg = a * np.asarray(rgb) / 255 + (1 - a) * bg
    return bg


def signature(page):
    """Hash the body markup, text, component geometry and canvas contents."""
    result = page.evaluate("""() => ({
      dom: document.body.outerHTML, text: document.body.innerText,
      nodes: [...document.body.querySelectorAll('*')].map(el => {
        const r = el.getBoundingClientRect();
        return [el.tagName, ...[r.x,r.y,r.width,r.height].map(v => Math.round(1000*v))];
      }), canvases: [...document.querySelectorAll('canvas')].map(a => a.toDataURL())
    })""")
    import json
    return {key: sha256(json.dumps(value, ensure_ascii=False).encode()).hexdigest()
            for key, value in result.items()}


def codes(roles, offset, step):
    return {role: ((offset + step * i) % 256, (3 * i + offset) % 256, (19 * i + step) % 256)
            for i, role in enumerate(roles)}


def measure(page, roles):
    pair = codes(roles, 31, 47), codes(roles, 227, 63)
    masks = []
    for palette in pair:
        paint(page, roles, palette)
        masks.append(read_rgb(page.screenshot(**SCREENSHOT)))
    page.evaluate("document.getElementById('cvo-palette-css').remove()")
    page.wait_for_timeout(200)
    return masks, pair


def count(image, masks, palette, markers):
    result = count_pixels(image, *masks, palette, *markers)
    if sum(result.values()) != image.shape[0] * image.shape[1]:
        raise ValueError("Role pixel accounting does not close")
    return result


def color_histogram(pixels):
    v = pixels.reshape(-1, 3).astype(np.uint32)
    packed = v[:, 0] * 65536 + v[:, 1] * 256 + v[:, 2]
    keys, inverse, totals = np.unique(packed, return_inverse=True, return_counts=True)
    rgb = np.column_stack((keys >> 16, (keys >> 8) & 255, keys & 255)).astype(np.uint8)
    return rgb, inverse, totals


def render_power(image):
    rgb, _, counts = color_histogram(image)
    return power.average_pixel_power(
        dict(zip(map(tuple, rgb.tolist()), counts.tolist(), strict=True)))


def export_simulations(path, image):
    rgb, inverse, _ = color_histogram(image)
    for scenario, mapped in simulations(rgb):
        if scenario != "normal":
            Image.fromarray(mapped[inverse].reshape(image.shape)).save(
                path.with_name(path.stem + "-" + scenario + ".png"))


def load_page(browser, key):
    manifest = inventory()
    assets = {}
    for rel, digest in manifest["templates"][key]["files"].items():
        data = (SOURCES / key / rel).read_bytes()
        verify(data, digest, rel)
        if rel.startswith("dist/"):
            assets[f"https://{HOST}/{rel[5:]}"] = (rel, data)
    for url, record in manifest["runtime_local_only"].items():
        data = (SOURCES / "runtime" / record["file"]).read_bytes()
        verify(data, record["sha256"], record["file"])
        assets[url] = (record["file"], data)
    context = browser.new_context(**{**SETTINGS, "viewport": VIEWPORT})
    missing = []
    errors = []

    def route_asset(route):
        scheme, netloc, path, _, _ = urlsplit(route.request.url)
        url = urlunsplit((scheme, netloc, path, "", ""))
        if url not in assets:
            missing.append(url)
            route.abort()
            return
        name, data = assets[url]
        route.fulfill(body=data, content_type=mimetypes.guess_type(name)[0] or "application/octet-stream",
                      headers={"access-control-allow-origin": "*"})

    context.route("**/*", route_asset)
    page = context.new_page()
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(f"https://{HOST}/index.html", wait_until="networkidle")
    page.evaluate("document.fonts.ready.then(() => true)")
    page.mouse.move(0, 0)
    if key == "admin":
        page.wait_for_timeout(1100)  # finish the upstream Chart.js startup animation
    if errors or missing:
        raise ValueError(f"{key}: JavaScript errors {errors}; unmapped requests {missing}")
    images = page.evaluate("Array.from(document.images, i => [i.complete, i.naturalWidth])")
    if any(not ready or width == 0 for ready, width in images):
        raise ValueError(f"{key}: missing upstream image")
    return context, page
