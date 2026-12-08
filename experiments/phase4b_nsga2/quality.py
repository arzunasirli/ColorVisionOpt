"""Three-objective approximation-set metrics in minimization coordinates."""

import numpy as np

from .nsga2 import pareto_indices

REFERENCE_POINT = (1.1, 1.1, 1.1)


def minimization(points):
    return np.asarray(points, dtype=np.int64).reshape(-1, 3) * (-1, 1, 1)


def front(points):
    p = np.asarray(points).reshape(-1, 3)
    return p[pareto_indices(p)]


def hypervolume(points, ref=REFERENCE_POINT):
    """Exact rectangular union by x-slabs and 2-D area sweeps."""
    ref = np.asarray(ref)
    points = np.asarray(points).reshape(-1, 3)
    points = points[np.all(points < ref, axis=1)]
    cuts = np.r_[np.unique(points[:, 0]), ref[0]]
    total = 0.0
    for lo, hi in zip(cuts[:-1], cuts[1:]):
        yz = points[points[:, 0] <= lo, 1:]
        yz = yz[np.argsort(yz[:, 0], kind="stable")]
        width = np.diff(np.r_[yz[:, 0], ref[1]])
        height = ref[2] - np.minimum.accumulate(yz[:, 1])
        total += (hi - lo) * np.dot(width, height)
    return float(total)


def igd_plus(approximation, reference):
    """Mean reference-to-set distance, counting only the approximation's shortfall."""
    approximation, reference = map(lambda p: np.asarray(p).reshape(-1, 3),
                                   (approximation, reference))
    if not len(reference) or not len(approximation):
        return None
    distances = []
    for start in range(0, len(reference), 128):
        batch = reference[start:start + 128]
        shortfall = np.maximum(approximation[None] - batch[:, None], 0)
        distances.extend(np.sqrt(np.sum(shortfall ** 2, axis=2).min(axis=1)))
    return float(np.mean(distances))
