"""Count solid role pixels and classify the residual in aligned RGB renders."""

from io import BytesIO

import numpy as np
from PIL import Image


def read_rgb(png):
    with Image.open(BytesIO(png)) as image:
        return np.array(image.convert("RGB"))


def count_pixels(original, mask_a, mask_b, colors, codes_a, codes_b):
    if original.shape != mask_a.shape or original.shape != mask_b.shape:
        raise ValueError("The screenshot and diagnostic masks must have identical dimensions")
    if original.ndim != 3 or original.shape[2] != 3:
        raise ValueError("Expected RGB images")

    matched_codes = np.zeros(original.shape[:2], dtype=bool)
    counts = {}
    for role, rgb in colors.items():
        both = np.all(mask_a == codes_a[role], axis=2) & np.all(mask_b == codes_b[role], axis=2)
        matched_codes |= both
        counts[role] = int(np.count_nonzero(both & np.all(original == rgb, axis=2)))

    changed = np.any(mask_a != mask_b, axis=2)
    counts["blended"] = int(np.count_nonzero(changed & ~matched_codes))
    counts["unmapped"] = matched_codes.size - sum(counts.values())
    return counts
