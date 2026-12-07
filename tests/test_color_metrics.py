from hashlib import sha256
import json
from pathlib import Path

from colorspacious.cvd import machado_et_al_2009_matrix
import numpy as np
import pytest

from colorvisionopt.color_metrics import (
    SCENARIOS, contrast_ratio, delta_e_2000, gamut_statistics, hex_to_srgb,
    linear_to_srgb, relative_luminance, rgb8_to_srgb, simulate_srgb, srgb_to_hex,
    srgb_to_lab, srgb_to_linear, srgb_to_rgb8,
)


def test_srgb_round_trip_and_breakpoint():
    ramp = np.repeat(np.arange(256)[:, None], 3, axis=1)
    np.testing.assert_array_equal(srgb_to_rgb8(linear_to_srgb(srgb_to_linear(rgb8_to_srgb(ramp)))), ramp)
    assert srgb_to_hex(hex_to_srgb("#Aa00Ff")) == "#aa00ff"
    assert srgb_to_linear([0.04045, 0.5, 1])[0] == pytest.approx(0.04045 / 12.92, abs=1e-15)


@pytest.mark.parametrize("bad", [[256, 0, 0], [0, 0.5, 0], [0, np.nan, 0], [0, 0], ["0", "0", "0"]])
def test_invalid_byte_colors(bad):
    with pytest.raises(ValueError):
        rgb8_to_srgb(bad)


def test_rejects_transparency_and_out_of_range_srgb():
    with pytest.raises(ValueError):
        hex_to_srgb("#11223344")
    with pytest.raises(ValueError):
        simulate_srgb([0, 1.01, 0], "normal")
    with pytest.raises(ValueError):
        simulate_srgb([0, 1, 0], "unknown")


@pytest.mark.parametrize(("scenario", "red_column"), [
    ("protanopia", [0.152286, 0.114503, -0.003882]),
    ("deuteranopia", [0.367322, 0.280085, -0.011820]),
    ("tritanopia", [1.255528, -0.078411, 0.004733]),
])
def test_cvd_forward_matrix_acts_in_linear_light_then_encodes_and_clips(scenario, red_column):
    rgb = rgb8_to_srgb([[255, 0, 0], [128, 79, 215], [255, 255, 255]])
    matrix = machado_et_al_2009_matrix(SCENARIOS[scenario], 100)
    np.testing.assert_allclose(matrix[:, 0], red_column, atol=1e-12, rtol=0)
    linear = srgb_to_linear(rgb) @ matrix.T
    # The sRGB linear segment also handles negative simulation outputs.
    expected = linear * 12.92
    high = linear > 0.0031308
    expected[high] = 1.055 * linear[high] ** (1 / 2.4) - 0.055
    raw = simulate_srgb(rgb, scenario, clip=False)
    np.testing.assert_allclose(raw, expected, atol=1e-12, rtol=0)
    np.testing.assert_allclose(simulate_srgb(rgb, scenario), np.clip(expected, 0, 1), atol=1e-12, rtol=0)
    assert np.any((raw[0] < 0) | (raw[0] > 1))


def test_normal_vision_identity_and_gamut_accounting():
    rgb = rgb8_to_srgb([[46, 88, 130], [255, 255, 255]])
    np.testing.assert_array_equal(simulate_srgb(rgb, "normal"), rgb)
    assert gamut_statistics(rgb)["colors_clipped"] == 0
    stats = gamut_statistics([[-0.1, 0.5, 1.1], [-5e-7, 0.5, 1]])
    assert stats["colors_clipped"] == 2
    assert stats["channels_below_zero"] == 2
    assert stats["channels_above_one"] == 1
    assert stats["colors_clipped_beyond_tolerance"] == 1


def test_lab_d65_reference_coordinates():
    colors = [[0, 0, 0], [1, 1, 1], [1, 0, 0]]
    expected = [[0, 0, 0], [100, 0, 0], [53.24, 80.09, 67.20]]
    # Allow for the rounded XYZ matrix implemented by colour-science.
    np.testing.assert_allclose(srgb_to_lab(colors), expected, atol=0.035, rtol=0)


def test_every_published_sharma_reference_case():
    root = Path(__file__).resolve().parents[1]
    source = json.loads((root / "data/phase1b-sources.json").read_text())["sharma_2005"]
    raw = root / source["local_path"]
    assert raw.is_file(), "Acquire the Sharma reference data using the Phase 1B README commands"
    assert sha256(raw.read_bytes()).hexdigest() == source["sha256"]
    data = np.loadtxt(raw)
    assert data.shape == (source["cases"], 7)
    measured = delta_e_2000(data[:, :3], data[:, 3:6])
    np.testing.assert_allclose(measured, data[:, 6], atol=5e-5, rtol=0)


def test_wcag_luminance_and_reference_contrast():
    black, white = hex_to_srgb("#000000"), hex_to_srgb("#ffffff")
    assert relative_luminance([1, 0, 0]) == pytest.approx(0.2126)
    assert relative_luminance([0, 1, 0]) == pytest.approx(0.7152)
    assert relative_luminance([0, 0, 1]) == pytest.approx(0.0722)
    assert contrast_ratio(black, white) == pytest.approx(21)
    assert contrast_ratio(white, white) == pytest.approx(1)
    assert contrast_ratio(white, hex_to_srgb("#808080")) == pytest.approx(3.94943964805)


@pytest.mark.parametrize(("passing", "failing", "threshold"), [
    ("#767676", "#777777", 4.5),
    ("#949494", "#959595", 3.0),
])
def test_wcag_thresholds_compare_unrounded(passing, failing, threshold):
    white = hex_to_srgb("#ffffff")
    assert contrast_ratio(hex_to_srgb(passing), white) >= threshold
    assert contrast_ratio(white, hex_to_srgb(failing)) < threshold
