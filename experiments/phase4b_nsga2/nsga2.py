"""Discrete NSGA-II for the accepted unary-cost, pair-conflict instances."""

from bisect import bisect_right
from dataclasses import dataclass
from time import perf_counter

import numpy as np

POPULATION = 100
BUDGET = 10_000
CROSSOVER = 0.9


def pareto_indices(points):
    """Unique 3-D minimization skyline, using the 2-D envelope of preceding points."""
    points = np.asarray(points)
    if not len(points):
        return np.array([], dtype=int)
    x, y, z = points.T
    order = np.lexsort((z, y, x))
    skyline_y, skyline_z, kept = [], [], []
    for i in order:
        yi, zi = y[i], z[i]
        pos = bisect_right(skyline_y, yi)
        if pos and skyline_z[pos - 1] <= zi:
            continue
        if pos and skyline_y[pos - 1] == yi:
            pos -= 1
        end = pos
        while end < len(skyline_z) and skyline_z[end] >= zi:
            end += 1
        skyline_y[pos:end] = [yi]
        skyline_z[pos:end] = [zi]
        kept.append(i)
    return np.array(kept, dtype=int)


def nondominated_ranks(points, violations):
    """Feasible-first dominance, then fewer conflicts, then Pareto for feasible ties."""
    n = len(points)
    dominates = violations[:, None] < violations[None, :]
    feasible = np.flatnonzero(violations == 0)
    if len(feasible):
        x, y, z = points[feasible].T
        # A weakly better vector dominates only if the reverse weak comparison fails.
        weak = (x[:, None] <= x) & (y[:, None] <= y) & (z[:, None] <= z)
        dominates[np.ix_(feasible, feasible)] = weak & ~weak.T
    remaining = dominates.sum(axis=0)
    ranks = np.empty(n, dtype=int)
    layer = 0
    while (front := np.flatnonzero(remaining == 0)).size:
        ranks[front] = layer
        remaining[front] = -1
        remaining -= dominates[front].sum(axis=0)
        layer += 1
    return ranks


def crowding_distance(points, ranks):
    """NSGA-II crowding within each layer, excluding constant axes."""
    crowd = np.zeros(len(points))
    for rank in np.unique(ranks):
        idx = np.flatnonzero(ranks == rank)
        if len(idx) <= 2:
            crowd[idx] = np.inf
            continue
        for axis in points.T:
            order = idx[np.argsort(axis[idx], kind="stable")]
            values = axis[order]
            span = values[-1] - values[0]
            if span:
                crowd[order[[0, -1]]] = np.inf
                crowd[order[1:-1]] += (values[2:] - values[:-2]) / span
    return crowd


class Evaluator:
    """Vectorized exact integer lookup, without reference fronts or epsilon budgets."""

    def __init__(self, inst):
        self.sizes = np.array([len(domain) for domain in inst.candidates])
        if inst.pair_power or any(len(c) != 2 for c in inst.conflicts):
            raise ValueError("Expected unary power and pairwise hard conflicts")
        self.edges = [(e.i, e.j, np.asarray(e.table, dtype=np.int64)) for e in inst.edges]
        self.fidelity = [np.asarray(row, dtype=np.int64) for row in inst.fidelity]
        self.power = [np.asarray(row, dtype=np.int64) for row in inst.power]
        self.constant = inst.power_constant
        conflicts = {}
        for (i, a), (j, b) in inst.conflicts:
            if j < i:
                i, a, j, b = j, b, i, a
            if (i, j) not in conflicts:
                conflicts[i, j] = np.zeros((self.sizes[i], self.sizes[j]), dtype=bool)
            conflicts[i, j][a, b] = True
        self.conflicts = [(i, j, tab) for (i, j), tab in conflicts.items()]

    def __call__(self, assignments):
        v = np.zeros(len(assignments), dtype=int)
        for i, j, table in self.conflicts:
            v += table[assignments[:, i], assignments[:, j]]
        sep = np.minimum.reduce([table[assignments[:, i], assignments[:, j]]
                                 for i, j, table in self.edges])
        fid = sum(table[assignments[:, i]] for i, table in enumerate(self.fidelity))
        power = self.constant + sum(table[assignments[:, i]] for i, table in enumerate(self.power))
        return np.column_stack((-sep, fid, power)), v


def offspring(pop, ranks, crowd, sizes, count, rng):
    """Binary tournaments, uniform paired crossover and reset mutation."""
    pairs = (count + 1) // 2
    a, b = rng.integers(len(pop), size=(2, pairs, 2))
    # Random tournament ties are independent of the order of the population.
    take_a = ((ranks[a] < ranks[b]) |
              ((ranks[a] == ranks[b]) & ((crowd[a] > crowd[b]) |
               ((crowd[a] == crowd[b]) & (rng.random(a.shape) < 0.5)))))
    parents = pop[np.where(take_a, a, b)]
    mask = ((rng.random((pairs, len(sizes))) < 0.5) &
            (rng.random((pairs, 1)) < CROSSOVER))
    children = np.stack((np.where(mask, parents[:, 1], parents[:, 0]),
                         np.where(mask, parents[:, 0], parents[:, 1])), axis=1)
    children = children.reshape(-1, len(sizes))[:count]
    change = (rng.random(children.shape) < 1 / len(sizes)) & (sizes > 1)
    offset = rng.integers(1, np.maximum(2, sizes), size=children.shape)
    return np.where(change, (children + offset) % sizes, children).astype(np.uint8)


@dataclass
class SearchResult:
    points: np.ndarray
    witnesses: np.ndarray
    evaluations: int
    feasible_evaluations: int
    duplicate_evaluations: int
    first_feasible_evaluation: int | None
    runtime_s: float


def search(evaluate, seed, *, population=POPULATION, budget=BUDGET):
    rng = np.random.default_rng(seed)
    started = perf_counter()
    if not 2 <= population <= budget or np.any(evaluate.sizes > 256):
        raise ValueError("Invalid population, budget or byte genotype domain")
    new = rng.integers(evaluate.sizes, size=(population, len(evaluate.sizes))).astype(np.uint8)
    archive_f = np.empty((0, 3), dtype=np.int64)
    archive_x = np.empty((0, len(evaluate.sizes)), dtype=np.uint8)
    seen = set()
    calls, feasible_calls = 0, 0
    first_feasible = None
    while True:
        f, v = evaluate(new)
        feasible = v == 0
        if feasible.any() and first_feasible is None:
            first_feasible = calls + int(np.argmax(feasible)) + 1
        calls += len(new)
        feasible_calls += int(feasible.sum())
        seen.update(map(bytes, new))
        if feasible.any():
            archive_f = np.concatenate((archive_f, f[feasible]))
            archive_x = np.concatenate((archive_x, new[feasible]))
            keep = pareto_indices(archive_f)
            archive_f, archive_x = archive_f[keep], archive_x[keep]
        if calls == budget:
            break
        if calls == population:
            joined_x, joined_f, joined_v = new, f, v
        else:
            joined_x = np.concatenate((pop, new))
            joined_f = np.concatenate((pop_f, f))
            joined_v = np.concatenate((pop_v, v))
        ranks = nondominated_ranks(joined_f, joined_v)
        crowd = crowding_distance(joined_f, ranks)
        keep = np.lexsort((rng.random(len(ranks)), -crowd, ranks))[:population]
        pop, pop_f, pop_v = joined_x[keep], joined_f[keep], joined_v[keep]
        # Use the combined-population ranks and crowding retained by environmental selection.
        new = offspring(pop, ranks[keep], crowd[keep], evaluate.sizes,
                        min(population, budget - calls), rng)
    return SearchResult(archive_f, archive_x, calls, feasible_calls, calls - len(seen),
                        first_feasible, perf_counter() - started)
