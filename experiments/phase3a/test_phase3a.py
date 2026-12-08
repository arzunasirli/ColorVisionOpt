import json
from hashlib import sha256
from pathlib import Path

import numpy as np
from PIL import Image

from evaluate import histogram, simulations, power

ROOT = Path(__file__).resolve().parent


def test_histogram_weights_every_pixel():
    pixels = np.array([[[0, 0, 0], [255, 255, 255], [255, 255, 255]]], dtype=np.uint8)
    assert power.average_pixel_power(histogram(pixels)) == 2 * power.pixel_power((255, 255, 255)) / 3


def test_vision_exports_keep_geometry_and_normal_identity():
    image = np.array([[[255, 0, 0], [0, 0, 255]]], dtype=np.uint8)
    results = dict(simulations(image))
    assert len(results) == 4 and np.array_equal(results["normal"], image)
    assert all(r.shape == image.shape and r.dtype == np.uint8 for r in results.values())


def test_frozen_selection_coverage_and_render_receipts():
    data = json.loads((ROOT / "results.json").read_text())
    rows = data["records"]
    selection_file = ROOT.parents[1] / "triobjective/results/math5_selected_palettes.json"
    assert data["math5_selection_sha256"] == sha256(selection_file.read_bytes()).hexdigest()
    expected = json.loads(selection_file.read_text())["palettes"]
    selected = [r for r in rows if r["accepted"] is not None]
    assert len(rows) == 27 and len(selected) == 24
    assert {(r["instance"], r["selection"]) for r in selected} == {(key, category) for key in expected for category in expected[key]}
    for row in rows:
        file = ROOT / row["render"]
        assert sha256(file.read_bytes()).hexdigest() == row["sha256"]
        assert len(row["rendered_contrast"]) == 8
        assert sum(row["pixel_counts"].values()) == 960 * 540
        with Image.open(file) as im:
            assert im.size == (960, 540)
