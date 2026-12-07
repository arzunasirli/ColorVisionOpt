"""Semantic graph and discrete candidate policy for the Phase 1A fixture."""

from colorsys import hls_to_rgb, rgb_to_hls
from itertools import combinations

from colorvisionopt.color_metrics import hex_to_srgb, srgb_to_hex


FIXTURE_SHA256 = "287f06e2ac699ba735dad7ae9d6bd0e87324d0709b1d3734ca8a4dba8f0153ab"
STATUS_ROLES = ("success", "danger", "warning", "info")
ACCENT_ROLES = (*STATUS_ROLES, "chart-series")
ROLES = (
    "background", "panel", "text-primary", "text-secondary", "button-background",
    "button-text", *ACCENT_ROLES,
)
CANDIDATE_COUNTS = (8, 16)
ANCHORS = {
    "surface_or_text": (0, 15, 30, 45, 60, 75, 100, 8, 23, 38, 53, 68, 83, 90, 95, 4),
    "accent": (12, 24, 36, 48, 60, 72, 84, 6, 18, 30, 42, 54, 66, 78, 90, 96),
}
NORMALIZATION_DELTA_E = 10.0
STATUS_FLOOR_DELTA_E = 5.0


def candidate_policy(role):
    if role not in ROLES:
        raise ValueError(f"Unknown dashboard role: {role}")
    return "accent" if role in ACCENT_ROLES else "surface_or_text"


def candidate_colors(role, original, count):
    """Return a nested set of distinct #RRGGBB colors with the original first."""
    if count not in CANDIDATE_COUNTS:
        raise ValueError(f"Unsupported candidate count: {count}")
    hue, _, saturation = rgb_to_hls(*hex_to_srgb(original))
    colors = {original.lower(): None}
    for percentage in ANCHORS[candidate_policy(role)]:
        rgb = hls_to_rgb(hue, percentage / 100, saturation)
        colors.setdefault(srgb_to_hex(rgb), None)
        if len(colors) == count:
            return list(colors)
    raise ValueError(f"Candidate anchors gave fewer than {count} colors for {role}")


def separation_edges():
    """Compare status categories and compare visual marks with their panel."""
    edges = []
    for left, right in combinations(STATUS_ROLES, 2):
        edges.append({
            "id": f"status-{left}-{right}", "left": left, "right": right,
            "selectors": [f".status-dot.status-{left}", f".status-dot.status-{right}"],
            "normalization_delta_e": NORMALIZATION_DELTA_E,
            "critical_floor_delta_e": STATUS_FLOOR_DELTA_E,
        })
    for role in ACCENT_ROLES:
        selector = ".chart-bar" if role == "chart-series" else f".status-dot.status-{role}"
        edges.append({
            "id": f"{role}-on-panel", "left": role, "right": "panel",
            "selectors": [selector, ".fixture-panel"],
            "normalization_delta_e": NORMALIZATION_DELTA_E, "critical_floor_delta_e": None,
        })
    return edges


def contrast_contexts():
    """Map the fixture's visible foreground elements to their opaque backdrops."""
    rows = (
        ("page-heading", "text-primary", "background", ".fixture-header h1", 30, True),
        ("page-subtitle", "text-secondary", "background", ".fixture-header .muted", 16, False),
        ("panel-headings", "text-primary", "panel", ".fixture-panel h2", 20, True),
        ("service-names", "text-primary", "panel", ".status-row strong", 16, True),
        ("status-labels", "text-secondary", "panel", ".status-row .muted", 16, False),
        ("chart-ticks", "text-secondary", "panel", ".chart-labels", 16, False),
        ("button-labels", "button-text", "button-background", ".fixture-action", 15, True),
        ("chart-bars", "chart-series", "panel", ".chart-bar", None, None),
    )
    contexts = []
    for name, foreground, background, selector, font_px, bold in rows:
        graphical = font_px is None
        large = not graphical and (font_px >= 24 or (bold and font_px >= 14 * 4 / 3))
        contexts.append({
            "id": name, "foreground": foreground, "background": background, "selector": selector,
            "font_px": font_px, "bold": bold, "large_text": None if graphical else large,
            "criterion": "1.4.11" if graphical else "1.4.3",
            "minimum_ratio": 3.0 if graphical or large else 4.5,
        })
    return contexts
