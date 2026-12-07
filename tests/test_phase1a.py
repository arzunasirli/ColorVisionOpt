import csv
from importlib import import_module
from io import BytesIO
from itertools import product
from pathlib import Path
import subprocess
import sys

from PIL import Image
import pytest
from scipy.optimize import Bounds, LinearConstraint, milp

from experiments.pixel_areas import count_pixels, read_rgb


@pytest.mark.parametrize("module", [
    "numpy", "scipy", "pandas", "colorspacious", "colour", "networkx", "matplotlib",
    "playwright.sync_api", "PIL", "pytest",
])
def test_required_package_imports(module):
    import_module(module)


def test_milp_matches_binary_enumeration():
    # Select items worth 4, 7 and 5. The middle item conflicts with both others.
    feasible = [x for x in product(range(2), repeat=3) if x[0] + x[1] <= 1 and x[1] + x[2] <= 1]
    best = max((4 * x[0] + 7 * x[1] + 5 * x[2], x) for x in feasible)
    assert best == (9, (1, 0, 1))

    result = milp(
        c=[-4, -7, -5],
        integrality=[1, 1, 1],
        bounds=Bounds(0, 1),
        constraints=LinearConstraint([[1, 1, 0], [0, 1, 1]], ub=[1, 1]),
    )

    assert result.success and result.status == 0
    assert tuple(result.x) == pytest.approx(best[1])
    assert -result.fun == pytest.approx(best[0])
    assert result.mip_gap == 0


def test_reference_png_counts_shared_rgb_blended_and_unmapped():
    def reference_png(pixels):
        image = Image.new("RGB", (4, 2))
        image.putdata(pixels)
        png = BytesIO()
        image.save(png, format="PNG")
        return read_rgb(png.getvalue())

    shared = (10, 20, 30)
    unpainted = (7, 8, 9)
    original = reference_png([shared] * 7 + [unpainted])
    a1, a2 = (32, 20, 40), (32, 60, 80)
    b1, b2 = (224, 40, 80), (224, 80, 40)
    first = reference_png([a1, a1, a1, a2, a2, (32, 40, 60), (32, 40, 60), unpainted])
    second = reference_png([b1, b1, b1, b2, b2, (224, 60, 60), (224, 60, 60), unpainted])

    counts = count_pixels(
        original, first, second, {"one": shared, "two": shared},
        {"one": a1, "two": a2}, {"one": b1, "two": b2},
    )

    assert counts == {"one": 3, "two": 2, "blended": 2, "unmapped": 1}


def test_renderer_produces_all_theme_screenshots_and_complete_counts(tmp_path):
    root = Path(__file__).resolve().parents[1]
    subprocess.run(
        [sys.executable, "experiments/render_themes.py", "--output", str(tmp_path)],
        cwd=root, check=True, timeout=60,
    )
    with (tmp_path / "pixel_areas.csv").open(newline="") as table:
        rows = list(csv.DictReader(table))
    assert {row["theme"] for row in rows} == {"flatly", "darkly", "lux"}
    for theme in ("flatly", "darkly", "lux"):
        with Image.open(tmp_path / f"{theme}-dashboard.png") as screenshot:
            assert screenshot.size == (960, 540)
        theme_rows = [row for row in rows if row["theme"] == theme]
        assert len(theme_rows) == 13
        assert {row["classification"] for row in theme_rows} == {"role", "blended", "unmapped"}
        assert sum(int(row["pixels"]) for row in theme_rows) == 960 * 540
