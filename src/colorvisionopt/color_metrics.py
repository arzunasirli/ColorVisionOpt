"""Opaque sRGB conversions, simulated vision, and color metrics."""

import re

import colour
from colour.utilities import domain_range_scale
from colorspacious import cspace_convert
import numpy as np


SCENARIOS = {
    "normal": None,
    "protanopia": "protanomaly",
    "deuteranopia": "deuteranomaly",
    "tritanopia": "tritanomaly",
}
CVD_SEVERITY = 100
GAMUT_TOLERANCE = 1e-6
D65 = colour.CCS_ILLUMINANTS["CIE 1931 2 Degree Standard Observer"]["D65"]


def _triplets(values):
    array = np.asarray(values)
    if array.ndim == 0 or array.shape[-1] != 3 or array.dtype.kind not in "iuf":
        raise ValueError("Expected numeric color triplets on the last axis")
    if not np.isfinite(array).all():
        raise ValueError("Color coordinates must be finite")
    return array.astype(float)


def _unit_rgb(values):
    rgb = _triplets(values)
    if np.any((rgb < 0) | (rgb > 1)):
        raise ValueError("Expected sRGB channels in [0, 1]")
    return rgb


def rgb8_to_srgb(values):
    """Normalize integral RGB triplets in [0, 255]."""
    rgb = _triplets(values)
    if np.any((rgb < 0) | (rgb > 255) | (rgb != np.rint(rgb))):
        raise ValueError("Expected integer RGB channels in [0, 255]")
    return rgb / 255


def srgb_to_rgb8(values):
    """Quantize normalized encoded sRGB to bytes, rounding ties to even."""
    return np.rint(_unit_rgb(values) * 255).astype(np.uint8)


def hex_to_srgb(value):
    if not isinstance(value, str) or re.fullmatch(r"#[0-9a-fA-F]{6}", value) is None:
        raise ValueError("Expected an opaque #RRGGBB color")
    return rgb8_to_srgb([int(value[i:i + 2], 16) for i in (1, 3, 5)])


def srgb_to_hex(values):
    rgb = srgb_to_rgb8(values)
    if rgb.shape != (3,):
        raise ValueError("Expected one color to format as hex")
    return "#%02x%02x%02x" % tuple(rgb)


def srgb_to_linear(values):
    rgb = _unit_rgb(values)
    return np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)


def linear_to_srgb(values):
    rgb = _unit_rgb(values)
    return np.where(rgb <= 0.0031308, 12.92 * rgb, 1.055 * rgb ** (1 / 2.4) - 0.055)


def simulate_srgb(values, scenario, *, clip=True):
    """Simulate from encoded sRGB1, optionally retaining extended-range output."""
    rgb = _unit_rgb(values)
    if scenario not in SCENARIOS:
        raise ValueError(f"Unknown vision scenario: {scenario}")
    cvd_type = SCENARIOS[scenario]
    if cvd_type is None:
        return rgb
    source = {"name": "sRGB1+CVD", "cvd_type": cvd_type, "severity": CVD_SEVERITY}
    simulated = cspace_convert(rgb, source, "sRGB1")
    return np.clip(simulated, 0, 1) if clip else simulated


def gamut_statistics(values):
    """Describe raw encoded channel excursions before clipping."""
    rgb = _triplets(values)
    low = rgb < 0
    high = rgb > 1
    material = (rgb < -GAMUT_TOLERANCE) | (rgb > 1 + GAMUT_TOLERANCE)
    return {
        "color_entries": rgb.size // 3,
        "colors_clipped": int(np.count_nonzero(np.any(low | high, axis=-1))),
        "channels_below_zero": int(np.count_nonzero(low)),
        "channels_above_one": int(np.count_nonzero(high)),
        "colors_clipped_beyond_tolerance": int(np.count_nonzero(np.any(material, axis=-1))),
        "max_below_zero": float(np.max(-rgb, initial=0)),
        "max_above_one": float(np.max(rgb - 1, initial=0)),
    }


def srgb_to_lab(values):
    """Convert encoded sRGB to reference-scale CIELAB under D65 (2°)."""
    rgb = _unit_rgb(values)
    with domain_range_scale("reference"):
        xyz = colour.sRGB_to_XYZ(rgb, illuminant=D65, apply_cctf_decoding=True)
        return colour.XYZ_to_Lab(xyz, illuminant=D65)


def delta_e_2000(first_lab, second_lab):
    """Evaluate CIEDE2000 with unit parametric factors and NumPy broadcasting."""
    first, second = _triplets(first_lab), _triplets(second_lab)
    with domain_range_scale("reference"):
        return colour.difference.delta_E_CIE2000(first, second, textiles=False)


def relative_luminance(values):
    return srgb_to_linear(values) @ np.array([0.2126, 0.7152, 0.0722])


def contrast_ratio(first_srgb, second_srgb):
    first, second = relative_luminance(first_srgb), relative_luminance(second_srgb)
    return (np.maximum(first, second) + 0.05) / (np.minimum(first, second) + 0.05)
