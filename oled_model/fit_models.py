"""Fit and validate color-power models on Lee and Song (2020) Table 2 (Math 4).

Requires numpy and scipy (project lock). Deterministic. Writes
results/model_selection.json and results/model_selection.md.

Run from the repository root:
    .venv/bin/python -B oled_model/fit_models.py

Validation: leave-one-color-out (LOCO) over the 28 non-black colors. Black is
the published baseline anchor and stays in every training set, so every
model sees the same information. All metrics are in microwatts per pixel of
whole-smartphone power. This is within-device cross-validation on one
published table, not independent device validation.

Selection rule and adequacy thresholds (fixed before cross-validation was run):
  1. Among the RGB regression candidates, take the lowest LOCO RMSE.
  2. Prefer a candidate with fewer parameters if its LOCO RMSE is within 5 % of
     the best.
  3. The selected regression is ADEQUATE for optimization only if
     LOCO R^2 >= 0.90 and max |LOCO error| <= 0.02 uW/pixel
     (about 10 % of the published white-minus-black difference).
  Otherwise the published lookup table is the primary cost source, restricted
  to its 29 colors, and the regression is exploratory only.
"""

from __future__ import annotations

import itertools
import json
import math
import os
import sys

import numpy as np
from scipy.optimize import nnls

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import oled_power as op  # noqa: E402

RESULTS = os.path.join(op.HERE, "results")
RMSE_TOLERANCE = 0.05
ADEQUATE_R2 = 0.90
ADEQUATE_MAX_ERROR = 0.02
GAMMA_GRID = [round(1.0 + 0.05 * k, 2) for k in range(41)]  # 1.00 .. 3.00

# name: (kind, transform, free_intercept, n_params, description)
MODELS = {
    "black_only":   ("baseline", None, False, 0, "P = P_black (color ignored)"),
    "mean":         ("baseline", None, True, 1, "P = mean of training colors"),
    "luminance":    ("baseline", "linear", False, 1, "dP = b * Y, Y = 0.2126 R + 0.7152 G + 0.0722 B (linear RGB)"),
    "raw_sum":      ("baseline", "raw", False, 1, "dP = b * (R + G + B) / 255"),
    "raw_rgb":      ("candidate", "raw", False, 3, "dP = bR R' + bG G' + bB B', raw sRGB in [0,1], b >= 0"),
    "linear_rgb":   ("candidate", "linear", False, 3, "dP = bR R + bG G + bB B, linear RGB (sRGB EOTF), b >= 0"),
    "raw_rgb_free": ("candidate", "raw", True, 4, "P = b0 + raw_rgb terms, b0 >= 0 fitted"),
    "linear_rgb_free": ("candidate", "linear", True, 4, "P = b0 + linear_rgb terms, b0 >= 0 fitted"),
    "power_rgb":    ("candidate", "power", False, 4, "dP = sum b_k x_k^gamma, gamma fitted on a 0.05 grid in [1, 3]"),
}


def design(rgbs, transform, gamma=None):
    return np.array([op.features(c, transform, gamma) for c in rgbs], dtype=float)


def fit(name, train, p_black):
    """Return (transform, coefficients, intercept, gamma) for a model."""
    kind, transform, free, _, _ = MODELS[name]
    rgbs = [m.rgb for m in train]
    p = np.array([m.power for m in train])
    if name == "black_only":
        return None, (0.0, 0.0, 0.0), p_black, None
    if name == "mean":
        return None, (0.0, 0.0, 0.0), float(p.mean()), None
    dp = p - p_black
    if name in ("luminance", "raw_sum"):
        x = design(rgbs, transform)
        w = np.array([0.2126, 0.7152, 0.0722]) if name == "luminance" else np.ones(3)
        z = (x @ w)[:, None]
        (b,), _ = nnls(z, dp)
        return transform, tuple(float(b * wk) for wk in w), p_black, None
    if name == "power_rgb":
        best = None
        for gamma in GAMMA_GRID:
            x = design(rgbs, "power", gamma)
            b, res = nnls(x, dp)
            if best is None or res < best[0] - 1e-15:
                best = (res, gamma, b)
        _, gamma, b = best
        return "power", tuple(float(v) for v in b), p_black, gamma
    x = design(rgbs, transform)
    if free:
        coef, _ = nnls(np.hstack([np.ones((len(rgbs), 1)), x]), p)
        return transform, tuple(float(v) for v in coef[1:]), float(coef[0]), None
    b, _ = nnls(x, dp)
    return transform, tuple(float(v) for v in b), p_black, None


def predict(params, rgb):
    transform, coef, intercept, gamma = params
    if transform is None:
        return intercept
    return op.ColorPowerModel("tmp", transform, coef, intercept, gamma).power(rgb)


def metrics(measured, predicted):
    measured, predicted = np.asarray(measured), np.asarray(predicted)
    err = predicted - measured
    sst = float(((measured - measured.mean()) ** 2).sum())
    return {
        "MAE": float(np.abs(err).mean()),
        "RMSE": float(math.sqrt((err ** 2).mean())),
        "R2": float(1 - (err ** 2).sum() / sst),
        "max_abs_error": float(np.abs(err).max()),
    }


def pairwise_order_agreement(measured, predicted):
    agree = total = 0
    for i, j in itertools.combinations(range(len(measured)), 2):
        if measured[i] == measured[j]:
            continue
        total += 1
        agree += (measured[i] - measured[j]) * (predicted[i] - predicted[j]) > 0
    return agree / total


def evaluate(measurements):
    p_black = op.black_power(measurements)
    colors = [m for m in measurements if m.rgb != op.BLACK]
    black = [m for m in measurements if m.rgb == op.BLACK]
    measured = [m.power for m in colors]
    out = {}
    for name, (kind, transform, free, n_params, description) in MODELS.items():
        loco = []
        for k, held in enumerate(colors):
            train = colors[:k] + colors[k + 1:] + black
            loco.append(predict(fit(name, train, p_black), held.rgb))
        full = fit(name, colors + black, p_black)
        in_sample = [predict(full, m.rgb) for m in colors]
        m_loco = metrics(measured, loco)
        m_loco["pairwise_order_agreement"] = pairwise_order_agreement(measured, loco)
        worst = int(np.argmax(np.abs(np.array(loco) - np.array(measured))))
        out[name] = {
            "kind": kind,
            "description": description,
            "n_params": n_params,
            "transform": full[0],
            "coefficients": list(full[1]),
            "intercept": full[2],
            "gamma": full[3],
            "fit_black_residual": predict(full, op.BLACK) - p_black,
            "in_sample": metrics(measured, in_sample),
            "loco": m_loco,
            "loco_worst_color": colors[worst].label,
            "loco_residuals": {m.label: loco[k] - m.power for k, m in enumerate(colors)},
        }
    return out


def select(models):
    candidates = {n: m for n, m in models.items() if m["kind"] == "candidate"}
    best_rmse = min(m["loco"]["RMSE"] for m in candidates.values())
    eligible = [n for n, m in candidates.items() if m["loco"]["RMSE"] <= best_rmse * (1 + RMSE_TOLERANCE)]
    chosen = min(eligible, key=lambda n: (candidates[n]["n_params"], candidates[n]["loco"]["RMSE"]))
    loco = candidates[chosen]["loco"]
    adequate = loco["R2"] >= ADEQUATE_R2 and loco["max_abs_error"] <= ADEQUATE_MAX_ERROR
    return chosen, adequate


def additivity(measurements):
    d = {m.rgb: m.power - op.black_power(measurements) for m in measurements}
    rows = []
    for lv in (255, 191, 127, 63):
        r, g, b = d[(lv, 0, 0)], d[(0, lv, 0)], d[(0, 0, lv)]
        for name, rgb, parts in (("cyan", (0, lv, lv), g + b), ("magenta", (lv, 0, lv), r + b),
                                 ("yellow", (lv, lv, 0), r + g), ("white", (lv, lv, lv), r + g + b)):
            rows.append({"level": lv, "mixture": name, "measured_delta": d[rgb],
                         "sum_of_channel_deltas": parts, "ratio": d[rgb] / parts})
    return rows


def write_markdown(result, path):
    lines = ["# Model selection results (generated by fit_models.py)", "",
             "Units: microwatts per pixel of whole-smartphone power (Lee and Song 2020, Table 2).",
             "LOCO = leave-one-color-out over the 28 non-black colors; black stays in every training set.", "",
             "| Model | Kind | Params | LOCO MAE | LOCO RMSE | LOCO R² | LOCO max err | Order agreement | In-sample R² |",
             "| --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for name, m in result["models"].items():
        lo, ins = m["loco"], m["in_sample"]
        lines.append(f"| {name} | {m['kind']} | {m['n_params']} | {lo['MAE']:.5f} | {lo['RMSE']:.5f} | "
                     f"{lo['R2']:.3f} | {lo['max_abs_error']:.5f} | {lo['pairwise_order_agreement']:.3f} | "
                     f"{ins['R2']:.3f} |")
    sel = result["models"][result["selected_model"]]
    lines += ["", f"Selected regression: `{result['selected_model']}`; adequate: **{result['regression_adequate']}**.",
              f"Primary cost source: **{result['primary_cost_source']}**.", "",
              f"Coefficients (b_R, b_G, b_B): {sel['coefficients']}; intercept: {sel['intercept']}; gamma: {sel['gamma']}.",
              "", f"## LOCO residuals of `{result['selected_model']}` (predicted - measured)", "",
              "| Color | Residual |", "| --- | --- |"]
    lines += [f"| {k} | {v:+.5f} |" for k, v in sel["loco_residuals"].items()]
    lines += ["", "## Additivity diagnostic (published values)", "",
              "| Level | Mixture | Measured dP | Sum of channel dP | Ratio |", "| --- | --- | --- | --- | --- |"]
    lines += [f"| {r['level']} | {r['mixture']} | {r['measured_delta']:.6f} | {r['sum_of_channel_deltas']:.6f} | "
              f"{r['ratio']:.2f} |" for r in result["additivity"]]
    with open(path, "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines) + "\n")


def run():
    measurements = op.load_measurements()
    models = evaluate(measurements)
    chosen, adequate = select(models)
    result = {
        "source": "Lee and Song 2020, Energies 13(10):2425, Table 2 (doi:10.3390/en13102425)",
        "units": "microwatts per pixel, whole smartphone (Samsung Galaxy Note Edge)",
        "black_power_published": op.black_power(measurements),
        "selection_rule": {"rmse_tolerance": RMSE_TOLERANCE, "adequate_R2": ADEQUATE_R2,
                           "adequate_max_abs_error": ADEQUATE_MAX_ERROR},
        "selected_model": chosen,
        "regression_adequate": adequate,
        "primary_cost_source": "regression" if adequate else "lookup_table_restricted_to_29_published_colors",
        "models": models,
        "additivity": additivity(measurements),
    }
    os.makedirs(RESULTS, exist_ok=True)
    with open(os.path.join(RESULTS, "model_selection.json"), "w", encoding="utf-8") as handle:
        json.dump(result, handle, indent=2)
        handle.write("\n")
    write_markdown(result, os.path.join(RESULTS, "model_selection.md"))
    return result


if __name__ == "__main__":
    r = run()
    for name, m in r["models"].items():
        lo = m["loco"]
        print(f"{name:16s} {m['kind']:9s} p={m['n_params']} LOCO MAE={lo['MAE']:.5f} RMSE={lo['RMSE']:.5f} "
              f"R2={lo['R2']:.3f} max={lo['max_abs_error']:.5f} order={lo['pairwise_order_agreement']:.3f} "
              f"| in-sample R2={m['in_sample']['R2']:.3f} coef={[round(c, 6) for c in m['coefficients']]} "
              f"b0={m['intercept']:.6f} gamma={m['gamma']}")
    print("selected:", r["selected_model"], "adequate:", r["regression_adequate"], "->", r["primary_cost_source"])
