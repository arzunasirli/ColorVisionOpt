import itertools

import numpy as np
import pytest

from verification import enumeration_oracle as oracle

from experiments.phase4b_nsga2 import nsga2, quality


def test_constrained_sort_with_duplicates_and_incomparable_points():
    points = np.array([(0, 2, 1), (0, 2, 1), (1, 1, 1), (2, 2, 2),
                       (-9, -9, -9), (-10, -10, -10), (8, 9, 10)])
    v = np.array([0, 0, 0, 0, 1, 2, 1])
    assert nsga2.nondominated_ranks(points, v).tolist() == [0, 0, 0, 1, 2, 3, 2]


def test_crowding_and_constant_objectives():
    points = np.array([(0, 2, 0), (1, 1, 0), (2, 0, 0)])
    assert nsga2.crowding_distance(points, np.zeros(3)).tolist() == [np.inf, 2.0, np.inf]
    assert nsga2.crowding_distance(np.zeros((4, 3)), np.zeros(4)).tolist() == [0.0] * 4


def test_skyline_matches_brute_force_with_ties():
    rng = np.random.default_rng(4)
    for size in (1, 10, 50, 200):
        x = rng.integers(0, 8, size=(size, 3))
        expected = {tuple(p) for p in x if not any(
            np.all(q <= p) and np.any(q < p) for q in x)}
        actual = x[nsga2.pareto_indices(x)]
        assert len(actual) == len(expected)
        assert set(map(tuple, actual)) == expected


def test_hv_known_volumes_and_igd_plus_direction():
    p = [(0., 0.5, 0.), (0.5, 0., 0.), (0.75, 0.75, 0.5)]
    assert quality.hypervolume(p, (1, 1, 1)) == pytest.approx(.75)
    assert quality.hypervolume([(0.5, 0.5, 0.5), (2, 0, 0)], (1, 1, 1)) == pytest.approx(.125)
    assert quality.hypervolume([], (1, 1, 1)) == 0
    assert quality.igd_plus([(0, 1, 1)], [(1, 0, 0), (1, 1, 1)]) == pytest.approx(np.sqrt(2)/2)
    assert quality.igd_plus([(0, 0, 0)], [(1, 1, 1)]) == 0
    assert quality.igd_plus([], [(0, 0, 0)]) is None


def test_integer_lookup_archive_and_count_against_oracle():
    inst = oracle.Instance(
        roles=("a", "b", "c"), candidates=(("0", "1"), ("0", "1"), ("0",)),
        fidelity=((0, 2), (0, 1), (0,)), power=((5, 0), (2, 0), (0,)), power_constant=3,
        edges=(oracle.PairTable(0, 1, ((1, 2), (3, 4))),), pair_power=(),
        conflicts=(((0, 1), (1, 1)),),
    )
    evaluator = nsga2.Evaluator(inst)
    sampled = []

    def logged(x):
        sampled.extend(map(tuple, x))
        return evaluator(x)

    logged.sizes = evaluator.sizes
    result = nsga2.search(logged, 3, population=8, budget=67)
    assert len(sampled) == result.evaluations == 67
    assert result.duplicate_evaluations == 67 - len(set(sampled))
    assert all(x in set(itertools.product(range(2), range(2), range(1))) for x in sampled)
    independent = [oracle.evaluate(inst, dict(zip(inst.roles, map(str, x)))) for x in sampled]
    observed = [r.objectives for r in independent if r.feasible]
    assert len(observed) == result.feasible_evaluations
    evaluated, v = evaluator(np.asarray(sampled))
    assert np.array_equal(evaluated, quality.minimization([r.objectives for r in independent]))
    assert np.array_equal(v == 0, [r.feasible for r in independent])
    expected = {p for p in observed if not any(oracle.dominates(q, p) for q in observed)}
    assert set(map(tuple, quality.minimization(result.points))) == expected
    assert np.array_equal(result.witnesses, nsga2.search(evaluator, 3, population=8, budget=67).witnesses)


def test_figures_accept_singleton_exact_recovery_series(tmp_path):
    from experiments.phase4b_nsga2.figures import make_figures

    methods = ("nsga2", "math5_sampled", "math6_local_search", "math6_random_search", "math6_greedy")
    rows = [{"instance": "darkly-8", "method": method, "exact_vectors_recovered": index}
            for index, method in enumerate(methods)]
    stat = {"instance": "darkly-8", "method": "nsga2", "metric": "normalized_hypervolume",
            "median": .6, "q1": .5, "q3": .7}
    make_figures(tmp_path, rows, [stat], {"darkly-8": {}})
    for name in ("approximation_quality", "darkly8_recovery"):
        assert (tmp_path / f"{name}.pdf").read_bytes().startswith(b"%PDF")
        assert "<svg" in (tmp_path / f"{name}.svg").read_text()
