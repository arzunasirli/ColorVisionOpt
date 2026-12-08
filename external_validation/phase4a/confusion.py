"""Idealized chromaticity-plane comparison with published ellipse orientations."""

from collections import defaultdict
import csv
from io import TextIOWrapper
from zipfile import ZipFile

import colour
import numpy as np

from common import RAW, write_csv
from colorvisionopt.brettel import brettel_tritan_srgb
from colorvisionopt.color_metrics import D65, simulate_srgb

COLOR_LUMINANCE = 0.123  # 12.3 cd/m² relative to a nominal 100 cd/m² white
UV_STEP = 1e-4
GROUPS = {
    "P": ("Protanopia", "protanopia"), "PA": ("Protanomaly", "protanopia"),
    "EPA": ("Protanomaly", "protanopia"), "D": ("Deuteranopia", "deuteranopia"),
    "DA": ("Deuteranomaly", "deuteranopia"), "EDA": ("Deuteranomaly", "deuteranopia"),
    "T": ("Acquired tritanopia", "tritanopia"),
}


def axial_error(predicted, observed):
    return abs((predicted - observed + 90) % 180 - 90)


def predict_axis(center, scenario, *, luminance=COLOR_LUMINANCE, step=UV_STEP):
    offsets = step * np.array([[1, 0], [-1, 0], [0, 1], [0, -1]])
    xy = colour.Luv_uv_to_xy(np.asarray(center) + offsets)
    rgb = colour.XYZ_to_sRGB(colour.xyY_to_XYZ(np.column_stack((xy, np.full(4, luminance)))),
                             illuminant=D65)
    if np.any((rgb < 0) | (rgb > 1)):
        return None
    projected = (brettel_tritan_srgb(rgb, clip=False) if scenario == "tritanopia"
                 else simulate_srgb(rgb, scenario, clip=False))
    if np.any((projected < 0) | (projected > 1)):
        return None
    uv = colour.xy_to_Luv_uv(colour.XYZ_to_xy(colour.sRGB_to_XYZ(projected, illuminant=D65)))
    jacobian = np.column_stack((uv[0] - uv[1], uv[2] - uv[3])) / (2 * step)
    _, singular, directions = np.linalg.svd(jacobian)
    if singular[0] <= 1e-12 or singular[1] / singular[0] >= 0.99:
        return None
    return np.degrees(np.arctan2(*directions[-1, ::-1])) % 180


def evaluate():
    aggregations = defaultdict(lambda: defaultdict(list))
    excluded = defaultdict(int)
    drift = defaultdict(list)
    scenarios = {}
    with ZipFile(RAW / "regan.zip") as archive:
        name = next(n for n in archive.namelist() if n.endswith("/canonical.csv"))
        with archive.open(name) as payload:
            records = list(csv.DictReader(TextIOWrapper(payload)))
    for row in records:
        if row["classification"] == "N":
            continue  # No simulated dichromat phenotype assigned to normal observers.
        group, scenario = GROUPS[row["classification"]]
        scenarios[group] = scenario
        center = tuple(float(row[c]) for c in ("center_u", "center_v"))
        angle = predict_axis(center, scenario)
        if angle is None:
            excluded[group] += 1
            continue
        observer = row["observer"].removesuffix("_L").removesuffix("_R")
        aggregations[group][observer].append(axial_error(angle, float(row["angle_deg"])))
        alternate_angles = [predict_axis(center, scenario, luminance=y) for y in (.076, .17)]
        half_step = predict_axis(center, scenario, step=UV_STEP / 2)
        if any(v is None for v in (*alternate_angles, half_step)):
            raise ValueError("Sensitivity direction became out of gamut or indeterminate")
        drift[group].append([max(axial_error(angle, v) for v in alternate_angles),
                             axial_error(angle, half_step)])
    summary = []
    for group, scenario in scenarios.items():
        people = aggregations[group]
        errors = [np.median(v) for v in people.values()]
        summary.append({
            "group": group, "scenario": scenario, "participants": len(people),
            "ellipses_evaluated": sum(map(len, people.values())), "ellipses_excluded": excluded[group],
            "median_participant_error_deg": float(np.median(errors)) if errors else None,
            "min_participant_error_deg": float(np.min(errors)) if errors else None,
            "max_participant_error_deg": float(np.max(errors)) if errors else None,
            "max_axis_shift_luminance_sensitivity_deg": float(np.max(np.asarray(drift[group])[:, 0])) if errors else None,
            "max_axis_shift_half_step_deg": float(np.max(np.asarray(drift[group])[:, 1])) if errors else None,
        })
    write_csv("confusion_summary.csv", summary)
    return {"relative_y": COLOR_LUMINANCE, "uv_step": UV_STEP, "normal_ellipses_excluded": 15,
            "nominal_white_cd_m2": 100, "illuminant": "D65",
            "inference": "Per-person median axial error, descriptive only. One acquired tritanopia participant.",
            "groups": summary}


def plot(result):
    from figures import plt, save

    rows = [r for r in result["groups"] if r["participants"]]
    fig, ax = plt.subplots(figsize=(5.9, 2.5), layout="constrained")
    for i, row in enumerate(rows):
        low = row["min_participant_error_deg"]
        high = row["max_participant_error_deg"]
        mid = row["median_participant_error_deg"]
        ax.hlines(i, low, high, color="#277a8c", linewidth=1.5)
        ax.plot(mid, i, "o", color="#142d40", markersize=4.7)
    ax.set_yticks(range(len(rows)), [f"{r['group']} ({r['participants']})" for r in rows])
    ax.invert_yaxis()
    ax.set(xlim=(0, 90), xlabel="Participant median axial error (°)")
    ax.set_xticks(np.arange(0, 91, 15))
    ax.grid(axis="x", alpha=.22)
    save(fig, "confusion_directions")
