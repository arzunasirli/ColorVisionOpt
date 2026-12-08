"""Focused correctness checks for metrics and generated aggregate counts."""

import json

import numpy as np
import pytest
from scipy.stats import spearmanr

from analyze import atypical_score, concordance, parse_matrix, raw_hex, spearman
from common import HERE
from confusion import axial_error, predict_axis


def test_matrix_treats_zero_as_observed_and_drops_mirrors_and_self_pairs():
    palette = ["#000000", "#010203", "#FFFFFF"]
    rows = [
        ["", *palette],
        [palette[0], "0", "0", "NA"],
        [palette[1], "0", "NA", "7"],
        [palette[2], "NA", "7", "1"],
    ]
    i, j, y, self_pairs = parse_matrix(rows, palette)
    assert list(zip(i, j, y)) == [(0, 1, 0), (1, 2, 7)]
    assert self_pairs == 2
    rows[2][1] = "NA"
    with pytest.raises(ValueError, match="mirrored"):
        parse_matrix(rows, palette)


def test_rating_orientation_and_signed_color_crosswalk():
    assert [atypical_score(v) for v in ("-4", "-3", "-2", "-1", "1", "2", "3", "4")] == list(range(8))
    with pytest.raises(ValueError):
        atypical_score("0")
    assert raw_hex("[0.796,0.2156,-0.27859999999999996]") == "#E49A5B"


def test_rank_ties_undefined_baseline_and_concordance():
    x = np.array([0, 2, 2, 1])
    y = np.array([3, 1, 4, 2])
    assert spearman(x, y) == pytest.approx(spearmanr(x, y).statistic)
    assert np.isnan(spearman(np.ones_like(x), y))
    assert concordance(np.ones_like(x), y) == 0.5
    assert concordance(y, y) == 1.0
    assert concordance(-y, y) == 0.0


def test_direction_is_axial_and_locally_stable():
    assert axial_error(1, 179) == 2
    assert axial_error(33, 213) == 0
    center = [.219, .480]
    axis = predict_axis(center, "protanopia")
    finer = predict_axis(center, "protanopia", step=5e-5)
    assert 0 <= axis < 180
    assert axial_error(axis, finer) < 0.05


def test_aggregate_receipt_and_anomaly_exclusion():
    result = json.loads((HERE / "empirical_results.json").read_text())
    data = result["human"]
    assert data["audit"]["anomaly"]["unique_nonself_pairs"] == 158
    lookup = {(r["cohort"], r["analysis"], r["scenario"]): r for r in data["summary"]}
    primary = lookup["atypical", "primary", "normal"]
    sensitivity = lookup["atypical", "include_anomaly", "normal"]
    assert primary["participants"] + 1 == sensitivity["participants"]
    assert primary["nonself_participant_pairs"] + 158 == sensitivity["nonself_participant_pairs"]
    assert primary["median_paired_delta"] == 0
    oled = result["oled"]
    assert oled["sensitivity_include_zero"]["scenarios_pooled"] == 1000
    assert oled["primary_1_to_100"]["brightness_only_within_stratum_rho"] is None
    tritan = next(r for r in result["confusion"]["groups"] if r["scenario"] == "tritanopia")
    assert tritan["participants"] == 1
