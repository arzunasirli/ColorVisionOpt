"""Math 4B: how well dimensionless proxies rank the 29 published colors.

Standard library only. Writes results/math4b_proxy_check.json.

    python3 -B oled_model/evidence_4b.py

Proxies without fitted parameters (uniform linear RGB, raw channel sum,
relative luminance Y) are compared with the published color-dependent power
of Lee and Song (2020) Table 2. This is a parameter-free consistency check on
one phone's published values, not a validation of any panel model. The
"lut_anchored" weights come from the Math 4 fit on these same 29 values, so
their agreement is in-sample.
"""

from __future__ import annotations

import itertools
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import oled_power as op  # noqa: E402

UNIFORM = (1 / 3, 1 / 3, 1 / 3)


def anchored_weights():
    with open(op.SELECTION_JSON, encoding="utf-8") as handle:
        coef = json.load(handle)["models"]["linear_rgb"]["coefficients"]
    total = sum(coef)
    return tuple(c / total for c in coef)


PROXIES = {
    "uniform_linear_rgb": ("parameter-free", lambda rgb: op.emission_proxy(rgb, UNIFORM)),
    "raw_channel_sum": ("parameter-free", lambda rgb: sum(rgb) / 765),
    "relative_luminance_Y": ("parameter-free", lambda rgb: op.emission_proxy(rgb, (0.2126, 0.7152, 0.0722))),
    "lut_anchored_linear_rgb": ("in-sample (weights from the Math 4 linear_rgb fit)",
                                lambda rgb: op.emission_proxy(rgb, anchored_weights())),
}


def order_agreement(measured, predicted):
    agree = total = 0
    for i, j in itertools.combinations(range(len(measured)), 2):
        if measured[i] == measured[j]:
            continue
        total += 1
        agree += (measured[i] - measured[j]) * (predicted[i] - predicted[j]) > 0
    return agree / total


def run():
    ms = op.load_measurements()
    base = op.black_power(ms)
    colors = [m for m in ms if m.rgb != op.BLACK]
    measured = [m.power - base for m in colors]
    result = {"source": "Lee and Song 2020, Table 2 (whole-phone, Samsung Galaxy Note Edge)",
              "metric": "fraction of the 378 color pairs (28 non-black colors) ranked as in the published values",
              "proxies": {}}
    for name, (status, fn) in PROXIES.items():
        values = [fn(m.rgb) for m in colors]
        result["proxies"][name] = {"status": status,
                                   "pairwise_order_agreement": order_agreement(measured, values)}
    result["anchored_weights"] = anchored_weights()
    os.makedirs(os.path.join(op.HERE, "results"), exist_ok=True)
    with open(os.path.join(op.HERE, "results", "math4b_proxy_check.json"), "w", encoding="utf-8") as handle:
        json.dump(result, handle, indent=2)
        handle.write("\n")
    return result


if __name__ == "__main__":
    r = run()
    for name, v in r["proxies"].items():
        print(f"{name:26s} {v['status']:52s} order agreement {v['pairwise_order_agreement']:.3f}")
    print("anchored weights:", [round(w, 4) for w in r["anchored_weights"]])
