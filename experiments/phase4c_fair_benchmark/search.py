"""Matched-budget search and common checkpoint accounting."""

from time import perf_counter

import numpy as np

from experiments.phase4b_nsga2 import nsga2

BUDGET = 10_000
MILESTONES = (100, 500, 1000, 2500, 5000, BUDGET)
METHODS = ("nsga2", "random", "local")


class Trace:
    """Counts complete assignments, including repeated and infeasible ones."""

    def __init__(self, evaluator, budget, milestones):
        self.evaluator = evaluator
        self.sizes = evaluator.sizes
        self.budget = budget
        self.milestones = frozenset(milestones)
        self.assignments = np.empty((budget, len(self.sizes)), dtype=np.uint8)
        self.objectives = np.empty((budget, 3), dtype=np.int64)
        self.violations = np.empty(budget, dtype=int)
        self.calls = 0
        self.timestamps = {}
        self.started = perf_counter()

    def __call__(self, candidates):
        if self.calls in self.milestones:
            self.timestamps[self.calls] = perf_counter() - self.started
        end = self.calls + len(candidates)
        if end > self.budget or any(self.calls < m < end for m in self.milestones):
            raise ValueError("Evaluator batch exceeds the budget or crosses a checkpoint")
        objectives, violations = self.evaluator(candidates)
        bounds = slice(self.calls, end)
        self.assignments[bounds] = candidates
        self.objectives[bounds] = objectives
        self.violations[bounds] = violations
        self.calls = end
        return objectives, violations

    def checkpoints(self):
        if self.calls != self.budget or set(self.timestamps) != self.milestones:
            raise ValueError("Incomplete evaluation trace")
        seen = set()
        feasible = 0
        before = 0
        for count in sorted(self.milestones):
            seen.update(map(bytes, self.assignments[before:count]))
            feasible += int(np.count_nonzero(self.violations[before:count] == 0))
            before = count
            indices = np.flatnonzero(self.violations[:count] == 0)
            keep = indices[nsga2.pareto_indices(self.objectives[indices])]
            yield {
                "evaluations": count,
                "feasible_evaluations": feasible,
                "feasible_rate": feasible / count,
                "duplicate_evaluations": count - len(seen),
                "archive_size": len(keep),
                "search_s": self.timestamps[count],
                "objectives": self.objectives[keep],
                "witnesses": self.assignments[keep],
            }


def improving(candidate, cv, incumbent, iv):
    return cv < iv or (cv == iv and (candidate <= incumbent).all()
                                     and (candidate < incumbent).any())


def random_search(trace, rng):
    for stop in sorted(trace.milestones):
        while trace.calls < stop:
            n = min(100, stop - trace.calls)
            trace(rng.integers(trace.sizes, size=(n, len(trace.sizes)), dtype=np.uint8))


def local_search(trace, rng):
    # Offsets 1..K-1 enumerate alternative values once using modular addition.
    moves = [(r, offset) for r, size in enumerate(trace.sizes) for offset in range(1, size)]
    restarts = 0
    accepted = 0
    while trace.calls < trace.budget:
        if trace.calls:
            restarts += 1
        current = rng.integers(trace.sizes, size=len(trace.sizes), dtype=np.uint8)
        objectives, violations = trace(current[None])
        while trace.calls < trace.budget:
            neighbors = iter(rng.permutation(len(moves)))
            for move in neighbors:
                role, offset = moves[move]
                candidate = current.copy()
                candidate[role] = (int(current[role]) + offset) % trace.sizes[role]
                new_obj, new_v = trace(candidate[None])
                if improving(new_obj[0], new_v[0], objectives[0], violations[0]):
                    current, objectives, violations = candidate, new_obj, new_v
                    accepted += 1
                    break
                if trace.calls == trace.budget:
                    return restarts, accepted
            else:
                break
    return restarts, accepted


def run(method, evaluator, seed, *, budget=BUDGET, milestones=MILESTONES):
    trace = Trace(evaluator, budget, milestones)
    info = {}
    if method == "nsga2":
        result = nsga2.search(trace, seed, budget=budget)
    elif method == "random":
        random_search(trace, np.random.default_rng(seed))
    elif method == "local":
        restarts, accepted = local_search(trace, np.random.default_rng(seed))
        info.update(restarts=restarts, accepted_moves=accepted)
    else:
        raise ValueError(f"Unknown search method: {method}")
    trace.timestamps[budget] = perf_counter() - trace.started
    started = perf_counter()
    checkpoints = list(trace.checkpoints())
    if method == "nsga2":
        last = checkpoints[-1]
        if not (np.array_equal(last["objectives"], result.points) and
                np.array_equal(last["witnesses"], result.witnesses) and
                last["feasible_evaluations"] == result.feasible_evaluations and
                last["duplicate_evaluations"] == result.duplicate_evaluations):
            raise ValueError("Common archive or accounting disagrees with accepted NSGA-II")
    info["archive_processing_s"] = perf_counter() - started
    return checkpoints, info
