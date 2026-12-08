"""CVD model variants for Math 9 sensitivity.

Every variant has the scenarios normal, protan, deutan and tritan. Tritan is ALWAYS the accepted
Brettel dichromat projection (Machado "tritanomaly" is not treated as equivalent and not substituted).
Only the protan/deutan model changes:

  M100 (accepted primary) : Machado et al. 2009, severity 100 (the model's dichromatic limit)
  M80, M50                : Machado severity 80 / 50 -> ANOMALOUS TRICHROMACY (tabulated levels)
  BRETTEL                 : Brettel 1997 dichromacy (vendored DaltonLens, severity 1 only; its linear
                            severity blend is not used)

Pipeline as in Phase 1C: simulate (extended range), clip to [0, 1], CIELAB (D65), CIEDE2000.
"""

from __future__ import annotations

import ctypes
import subprocess
from functools import cache
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from colorspacious import cspace_convert

from colorvisionopt.brettel import brettel_tritan_srgb
from colorvisionopt.color_metrics import srgb_to_lab, srgb_to_linear

HERE = Path(__file__).resolve().parent
VENDOR = HERE.parent / "vendor" / "libDaltonLens"
VARIANTS = ("M100", "BRETTEL", "M80", "M50")
KIND = {"protan": 0, "deutan": 1, "tritan": 2}


@cache
def library():
    with TemporaryDirectory(prefix="cvo-math9-") as tmp:
        binary = Path(tmp) / "brettel_pd.so"
        subprocess.run(["clang", "-shared", "-fPIC", "-O2", "-ffp-contract=off", "-I", str(VENDOR),
                        str(HERE / "brettel_pd_adapter.c"), "-o", str(binary), "-lm"], check=True)
        lib = ctypes.CDLL(str(binary))
    pointer = np.ctypeslib.ndpointer(dtype=np.float32, flags="C_CONTIGUOUS")
    lib.cvo_brettel.argtypes = [ctypes.c_int, pointer, pointer, ctypes.c_size_t]
    lib.cvo_brettel.restype = None
    return lib


def brettel_srgb(rgb, deficiency):
    """Encoded sRGB1 -> Brettel dichromat, clipped in linear light and re-encoded."""
    linear = np.ascontiguousarray(srgb_to_linear(rgb), dtype=np.float32)
    out = np.empty_like(linear)
    library().cvo_brettel(KIND[deficiency], linear, out, linear.size // 3)
    lin = np.clip(out.astype(float), 0, 1)
    return np.where(lin <= 0.0031308, 12.92 * lin, 1.055 * lin ** (1 / 2.4) - 0.055)


def machado_srgb(rgb, deficiency, severity):
    cvd = {"protan": "protanomaly", "deutan": "deuteranomaly"}[deficiency]
    sim = cspace_convert(np.asarray(rgb, float), {"name": "sRGB1+CVD", "cvd_type": cvd, "severity": severity}, "sRGB1")
    return np.clip(sim, 0, 1)


def labs(rgb, variant):
    """{scenario: CIELAB array} for an (..., 3) encoded sRGB1 array under a variant."""
    if variant not in VARIANTS:
        raise ValueError(f"unknown variant {variant}")
    if variant == "BRETTEL":
        protan, deutan = brettel_srgb(rgb, "protan"), brettel_srgb(rgb, "deutan")
    else:
        severity = int(variant[1:])
        protan, deutan = machado_srgb(rgb, "protan", severity), machado_srgb(rgb, "deutan", severity)
    sims = {"normal": np.asarray(rgb, float), "protan": protan, "deutan": deutan,
            "tritan": np.clip(brettel_tritan_srgb(rgb, clip=False), 0, 1)}
    return {k: srgb_to_lab(v) for k, v in sims.items()}
