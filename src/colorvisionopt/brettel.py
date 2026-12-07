"""Brettel tritanopia through a float-output adapter to pinned DaltonLens."""

import ctypes
from functools import cache
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import numpy as np

from colorvisionopt.color_metrics import linear_to_srgb, srgb_to_linear


@cache
def native_library():
    adapter = Path(__file__).with_name("brettel_adapter.c")
    vendor = adapter.parents[2] / "vendor" / "libDaltonLens"
    with TemporaryDirectory(prefix="colorvisionopt-brettel-") as temp:
        binary = Path(temp) / "brettel.so"
        subprocess.run([
            "clang", "-shared", "-fPIC", "-O2", "-ffp-contract=off", "-I", str(vendor),
            str(adapter), "-o", str(binary), "-lm",
        ], check=True)
        library = ctypes.CDLL(str(binary))
    pointer = np.ctypeslib.ndpointer(dtype=np.float32, flags="C_CONTIGUOUS")
    library.cvo_brettel_tritan.argtypes = [pointer, pointer, ctypes.c_size_t]
    library.cvo_brettel_tritan.restype = None
    return library


def brettel_tritan_srgb(values, *, clip=True):
    """Accept encoded sRGB1 and return encoded floating-point sRGB."""
    linear = np.ascontiguousarray(srgb_to_linear(values), dtype=np.float32)
    projected = np.empty_like(linear)
    native_library().cvo_brettel_tritan(linear, projected, linear.size // 3)
    if clip:
        return linear_to_srgb(np.clip(projected, 0, 1))
    extended = projected.astype(float)
    encoded = extended * 12.92
    nonlinear = extended > 0.0031308
    encoded[nonlinear] = 1.055 * extended[nonlinear] ** (1 / 2.4) - 0.055
    return encoded
