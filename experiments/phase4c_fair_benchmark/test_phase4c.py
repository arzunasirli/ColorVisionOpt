import numpy as np
import pytest

from experiments.phase4b_nsga2 import nsga2, quality
from experiments.phase4c_fair_benchmark import search
from experiments.phase4c_fair_benchmark.benchmark import metric_values
from verification import enumeration_oracle as oracle


def test_local_acceptance_respects_conflicts_and_strict_dominance():
    incumbent = np.array([1, 2, 3])
    assert search.improving(np.array([4, 4, 4]), 0, incumbent, 1)
    assert not search.improving(np.array([0, 0, 0]), 2, incumbent, 1)
    assert search.improving(np.array([1, 2, 2]), 0, incumbent, 0)
    assert not search.improving(np.array([1, 1, 4]), 0, incumbent, 0)
    assert not search.improving(incumbent.copy(), 0, incumbent, 0)


def test_trace_counts_duplicates_and_retains_first_feasible_witness():
    def evaluate(x):
        return np.array([[1, 1, 1]] * len(x)), x[:, 0] == 2

    evaluate.sizes = np.array([3])
    trace = search.Trace(evaluate, 6, [2, 6])
    trace(np.array([[2], [0]], dtype=np.uint8))
    trace(np.array([[1], [1], [0], [2]], dtype=np.uint8))
    trace.timestamps[6] = 1
    first, final = trace.checkpoints()
    assert first["feasible_evaluations"] == 1
    assert final["duplicate_evaluations"] == 3
    assert final["feasible_evaluations"] == 4
    assert final["witnesses"].tolist() == [[0]]


def test_empty_and_outside_hypervolume_box_are_distinguished():
    values = metric_values(np.array([[2, 0, 0]]), {(0, 0, 0)}, np.zeros((1, 3)),
                           np.zeros(3), np.ones(3), np.full(3, 1.1))
    assert values["outside_hv_box"] == 1 and values["hypervolume"] == 0
    assert values["igd_plus"] == 2
    empty = metric_values(np.empty((0, 3)), set(), np.zeros((1, 3)), np.zeros(3),
                          np.ones(3), np.full(3, 1.1))
    assert empty["igd_plus"] is None and empty["hypervolume"] == 0


@pytest.mark.parametrize("method", search.METHODS)
def test_all_methods_checkpoint_and_reproduce_with_oracle(method):
    inst = oracle.Instance(
        roles=("a", "b"), candidates=(("0", "1"), ("0", "1", "2")),
        fidelity=((0, 10), (0, 2, 1)), power=((4, 0), (1, 3, 0)), power_constant=3,
        edges=(oracle.PairTable(0, 1, ((2, 6, 7), (4, 4, 2))),), pair_power=(),
        conflicts=(((0, 1), (1, 2)),),
    )
    points, info = search.run(method, nsga2.Evaluator(inst), 6, budget=400, milestones=(100, 200, 400))
    repeats, _ = search.run(method, nsga2.Evaluator(inst), 6, budget=400, milestones=(100, 200, 400))
    assert [p["evaluations"] for p in points] == [100, 200, 400]
    assert all(p["duplicate_evaluations"] >= p["evaluations"] - 6 for p in points)
    oracle_vectors = np.array([p.objectives for p in oracle.pareto_front(inst).points])
    for cp, rerun in zip(points, repeats, strict=True):
        assert np.array_equal(cp["witnesses"], rerun["witnesses"])
        for f, x in zip(quality.minimization(cp["objectives"]), cp["witnesses"], strict=True):
            assert tuple(f) == oracle.evaluate(inst, dict(zip(inst.roles, map(str, x)))).objectives
        assert (cp["feasible_evaluations"] <= cp["evaluations"] and
                np.array_equal(quality.front(np.concatenate([quality.minimization(oracle_vectors),
                                                             cp["objectives"]])),
                               quality.front(quality.minimization(oracle_vectors))))
    if method == "local":
        assert info["restarts"] > 0
