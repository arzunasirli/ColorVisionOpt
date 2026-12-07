"""PowerTutor Nexus One OLED model, independently reimplemented (Math 4C).

Standard library only. Constants are taken from the pinned PowerTutor source
(commit 6ba2d63f, PassionConstants.java; GPL-3.0, University of Michigan) and
the model form from L. Zhang's 2013 dissertation, Section 2.2.4. No source code
is reproduced; see data/powertutor_source.json for provenance and checksums.

Model (8-bit framebuffer codes r, g, b; brightness setting s in 0..255):

    u(r, g, b) = C_R (r/255)^2 + C_G (g/255)^2 + C_B (b/255)^2 - M ((r+g+b)/765)^2
    P_screen   = 365 mW + s * sum over pixels of u

u is in mW per pixel per brightness step. It is a historical model for one
device (HTC Nexus One), calibrated from whole-phone Monsoon measurements with
black-screen power subtracted. It is not a measurement and not a model of any
modern panel.
"""

from __future__ import annotations

from typing import Iterable, Mapping, Sequence, Tuple

C_R = 3.0647e-6
C_G = 4.4799e-6
C_B = 6.4045e-6
MODULATION = 1.7582e-6
BASE_POWER_MW = 365.0
MAX_BRIGHTNESS = 255
NEXUS_ONE_PIXELS = 480 * 800
SOURCE_COMMIT = "6ba2d63f97bfdc9abf4b9ff54d6ae3fea7f6ef68"


def _check_rgb(rgb: Sequence[int]) -> Tuple[int, int, int]:
    if len(rgb) != 3 or not all(type(v) is int and 0 <= v <= 255 for v in rgb):
        raise ValueError(f"expected three integers in [0, 255], got {rgb!r}")
    return tuple(rgb)


def _check_brightness(brightness: int) -> int:
    if type(brightness) is not int or not 0 <= brightness <= MAX_BRIGHTNESS:
        raise ValueError("brightness must be an integer in [0, 255]")
    return brightness


def unit_power(rgb: Sequence[int]) -> float:
    """Content-dependent power of one pixel per brightness step (mW)."""
    r, g, b = _check_rgb(rgb)
    x_r, x_g, x_b, mean = r / 255, g / 255, b / 255, (r + g + b) / 765
    return C_R * x_r * x_r + C_G * x_g * x_g + C_B * x_b * x_b - MODULATION * mean * mean


WHITE_UNIT_POWER = unit_power((255, 255, 255))  # = C_R + C_G + C_B - M, the maximum over sRGB


def pixel_power(rgb: Sequence[int], brightness: int = MAX_BRIGHTNESS) -> float:
    """Content-dependent power of one pixel at a brightness setting (mW)."""
    return _check_brightness(brightness) * unit_power(rgb)


def average_pixel_power(histogram: Mapping[Sequence[int], int], brightness: int = MAX_BRIGHTNESS) -> float:
    """Mean content-dependent power per pixel of a full frame (mW per pixel)."""
    total = sum(histogram.values())
    if total <= 0:
        raise ValueError("histogram must contain pixels")
    return _check_brightness(brightness) * sum(n * unit_power(c) for c, n in histogram.items()) / total


def screen_power(histogram: Mapping[Sequence[int], int], brightness: int = MAX_BRIGHTNESS,
                 n_pixels: int = NEXUS_ONE_PIXELS) -> float:
    """Modeled Nexus One display power (mW), assuming the histogram's color
    distribution fills the whole 480 x 800 screen. Exact, unlike PowerTutor's
    500-pixel sampling estimate."""
    return BASE_POWER_MW + n_pixels * average_pixel_power(histogram, brightness)


def interface_power(role_fractions: Mapping[str, float], assignment: Mapping[str, Sequence[int]],
                    held_term: float = 0.0, brightness: int = MAX_BRIGHTNESS) -> float:
    """Area-weighted f3 (mW per pixel): s * sum_i alpha_i u(c_i) + held_term.

    held_term is the precomputed mean content power of blended or unmapped pixels
    held at their observed colors, already multiplied by the brightness."""
    s = _check_brightness(brightness)
    total = held_term
    for role, alpha in role_fractions.items():
        if alpha < 0:
            raise ValueError(f"negative area fraction for {role!r}")
        total += alpha * s * unit_power(assignment[role])
    return total


def held_pixel_bound(fraction: float, brightness: int = MAX_BRIGHTNESS) -> float:
    """Bound on the modeled f3 error from holding a pixel fraction at observed colors.

    Valid for every 8-bit color: u is >= 0 and convex, so on the RGB cube it
    lies in [u(black), u(white)] = [0, WHITE_UNIT_POWER]. Bounds the modeled
    value only, not the device's true power."""
    if not 0 <= fraction <= 1:
        raise ValueError("fraction must be in [0, 1]")
    return fraction * _check_brightness(brightness) * WHITE_UNIT_POWER


def rounding_bound(n_terms: int, q: int, p_ref: float) -> float:
    """Worst-case error of p_ref/q * sum of n_terms rounded integer terms."""
    return n_terms * p_ref / (2 * q)


def iter_rgb_cube(step: int = 1) -> Iterable[Tuple[int, int, int]]:
    levels = list(range(0, 256, step))
    if levels[-1] != 255:
        levels.append(255)
    for r in levels:
        for g in levels:
            for b in levels:
                yield (r, g, b)
