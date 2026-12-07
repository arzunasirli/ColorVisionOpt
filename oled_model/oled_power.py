"""Evidence-based OLED color-power costs for ColorVisionOpt (Math 4).

Standard library only. Two cost sources, matching
references/MATHEMATICAL_FORMULATION.md section 3.1:

* ``lut_delta_power``: the published discrete lookup table (Lee and Song 2020,
  Table 2). Defined only for the 29 published colors; never extrapolated.
* ``model_delta_power``: a fitted regression (see fit_models.py and
  results/model_selection.json), with its cross-validated error.

Units follow the source: microwatts per pixel of whole-smartphone power
(Samsung Galaxy Note Edge, full-screen colors). "Delta power" is the
color-dependent part, P(color) - P(black). It is not isolated panel power,
and it says nothing about battery life.
"""

from __future__ import annotations

import csv
import json
import math
import os
from dataclasses import dataclass
from typing import Mapping, Optional, Sequence

HERE = os.path.dirname(os.path.abspath(__file__))
DATA_CSV = os.path.join(HERE, "data", "lee_song_2020_table2.csv")
SELECTION_JSON = os.path.join(HERE, "results", "model_selection.json")

BLACK = (0, 0, 0)


# --------------------------------------------------------------------------
# Published data
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class Measurement:
    index: int
    label: str
    rgb: tuple
    power: float  # microwatts per pixel, whole smartphone, as printed


def load_measurements(path: str = DATA_CSV) -> list:
    with open(path, newline="", encoding="utf-8") as handle:
        return [
            Measurement(int(r["index"]), r["label_as_printed"],
                        (int(r["R"]), int(r["G"]), int(r["B"])), float(r["power_uW_per_pixel"]))
            for r in csv.DictReader(handle)
        ]


def black_power(measurements: Sequence[Measurement]) -> float:
    """Published full-black value: whole-phone power at a black screen, per pixel."""
    (value,) = [m.power for m in measurements if m.rgb == BLACK]
    return value


def lut_delta_power(rgb: Sequence[int], measurements: Optional[Sequence[Measurement]] = None) -> Optional[float]:
    """Published color-dependent power for an exactly listed color, else None.

    No interpolation, nearest-color mapping or extrapolation is performed.
    """
    measurements = measurements if measurements is not None else load_measurements()
    key = _check_rgb(rgb)
    base = black_power(measurements)
    for m in measurements:
        if m.rgb == key:
            return m.power - base
    return None


# --------------------------------------------------------------------------
# Color transforms
# --------------------------------------------------------------------------


def _check_rgb(rgb: Sequence[int]) -> tuple:
    if len(rgb) != 3 or not all(type(v) is int and 0 <= v <= 255 for v in rgb):
        raise ValueError(f"expected three integers in [0, 255], got {rgb!r}")
    return tuple(rgb)


def srgb_to_linear(value: int) -> float:
    """sRGB electro-optical transfer function (IEC 61966-2-1 piecewise form)."""
    c = value / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def features(rgb: Sequence[int], transform: str, gamma: Optional[float] = None) -> tuple:
    """Per-channel features in [0, 1] for a model transform."""
    r, g, b = _check_rgb(rgb)
    if transform == "raw":
        return (r / 255.0, g / 255.0, b / 255.0)
    if transform == "linear":
        return (srgb_to_linear(r), srgb_to_linear(g), srgb_to_linear(b))
    if transform == "power":
        if gamma is None or gamma <= 0:
            raise ValueError("power transform needs a positive gamma")
        return ((r / 255.0) ** gamma, (g / 255.0) ** gamma, (b / 255.0) ** gamma)
    raise ValueError(f"unknown transform {transform!r}")


# --------------------------------------------------------------------------
# Fitted model
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class ColorPowerModel:
    """P(color) = intercept + sum_k coef_k * feature_k(color); delta excludes the intercept part
    attributable to black, so delta_power(black) == 0 for every model."""

    name: str
    transform: str
    coefficients: tuple          # (b_R, b_G, b_B), microwatts per pixel, all >= 0
    intercept: float             # microwatts per pixel
    gamma: Optional[float] = None

    def power(self, rgb: Sequence[int]) -> float:
        x = features(rgb, self.transform, self.gamma)
        return self.intercept + sum(c * v for c, v in zip(self.coefficients, x))

    def delta_power(self, rgb: Sequence[int]) -> float:
        """Modeled color-dependent power, P(color) - P(black), always >= 0."""
        return self.power(rgb) - self.power(BLACK)

    def max_delta_power(self) -> float:
        """Maximum over all valid sRGB colors (attained at white for nonnegative coefficients)."""
        return self.delta_power((255, 255, 255))


def load_selected_model(path: str = SELECTION_JSON) -> ColorPowerModel:
    with open(path, encoding="utf-8") as handle:
        data = json.load(handle)
    sel = data["models"][data["selected_model"]]
    return ColorPowerModel(data["selected_model"], sel["transform"], tuple(sel["coefficients"]),
                           sel["intercept"], sel.get("gamma"))


def model_delta_power(rgb: Sequence[int], model: Optional[ColorPowerModel] = None) -> float:
    return (model or load_selected_model()).delta_power(rgb)


# --------------------------------------------------------------------------
# Interface objective, blended-pixel bound and integer scaling
# --------------------------------------------------------------------------


def interface_power(role_fractions: Mapping[str, float], assignment: Mapping[str, Sequence[int]],
                    delta_power, fixed_term: float = 0.0, held_term: float = 0.0) -> float:
    """Average color-dependent power per pixel of a render (microwatts per pixel).

    f3(x) = sum_i alpha_i * dP(c_i) + fixed_term + held_term, where alpha_i is the
    fraction of all render pixels painted solidly by role i, fixed_term is the
    precomputed sum over assignment-independent pixels (fraction times dP), and
    held_term covers blended or unmapped pixels held at their observed color.
    """
    total = fixed_term + held_term
    for role, alpha in role_fractions.items():
        if alpha < 0:
            raise ValueError(f"negative area fraction for {role!r}")
        value = delta_power(assignment[role])
        if value is None:
            raise ValueError(f"no cost available for color {assignment[role]!r} of role {role!r}")
        total += alpha * value
    return total


def held_pixel_error_bound(fraction: float, delta_range: float) -> float:
    """Conservative bound on the f3 error from pixels held at their observed color.

    Every pixel's modeled color-dependent power lies in [dP_min, dP_max], so
    replacing the unknown recolored value by the observed one changes f3 by at
    most fraction * (dP_max - dP_min). The bound covers the modeled value only;
    model error is reported separately.
    """
    if not 0 <= fraction <= 1 or delta_range < 0:
        raise ValueError("fraction must be in [0, 1] and delta_range >= 0")
    return fraction * delta_range


def held_pixel_bound(source: str, fraction: float, model: Optional[ColorPowerModel] = None,
                     assume_lut_bounded_by_white: bool = False) -> Optional[float]:
    """Held-pixel bound with its validity made explicit (Math 4B correction).

    * "regression": valid for every 8-bit sRGB color, because the model's
      nonnegative coefficients put every modeled dP in [0, dP(white)]. It bounds
      the modeled value only, not the true device power.
    * "lut": the table defines dP only for its 29 colors, and blended pixels
      usually take colors outside it, so no bound follows from the data. Returns
      None unless the caller explicitly assumes every color's dP lies in
      [0, max published dP]; that assumption is not established by the source.
    """
    if source == "regression":
        return held_pixel_error_bound(fraction, (model or load_selected_model()).max_delta_power())
    if source == "lut":
        if not assume_lut_bounded_by_white:
            return None
        ms = load_measurements()
        base = black_power(ms)
        return held_pixel_error_bound(fraction, max(m.power - base for m in ms))
    raise ValueError(f"unknown source {source!r}")


def lut_colors(measurements: Optional[Sequence[Measurement]] = None) -> list:
    """The 29 published colors: the only admissible candidates in a restricted-LUT experiment."""
    return [m.rgb for m in (measurements if measurements is not None else load_measurements())]


def emission_proxy(rgb: Sequence[int], weights: Sequence[float]) -> float:
    """Dimensionless relative-emission proxy in [0, 1]: sum_k w_k * linear_k(rgb).

    Not power and not in watts. Weights are declared scenario inputs
    (nonnegative, summing to 1). Linearity in linear RGB follows Dong (2009,
    2013) for other OLED devices; it is not established for any specific panel.
    """
    if len(weights) != 3 or any(not math.isfinite(w) or w < 0 for w in weights) \
            or abs(sum(weights) - 1.0) > 1e-12:
        raise ValueError("weights must be three nonnegative numbers summing to 1")
    return sum(w * v for w, v in zip(weights, features(rgb, "linear")))


def integer_cost(value: float, q: int, p_ref: float) -> int:
    """Integer optimization coefficient round(q * value / p_ref) (Math 1, section 5)."""
    if type(q) is not int or q <= 0 or not p_ref > 0 or not math.isfinite(value):
        raise ValueError("q must be a positive integer, p_ref positive and value finite")
    return round(q * value / p_ref)


def rounding_error_bound(n_terms: int, q: int, p_ref: float) -> float:
    """Worst-case |p_ref/q * F3_int - f3| when F3_int sums n_terms rounded terms."""
    return n_terms * p_ref / (2 * q)
