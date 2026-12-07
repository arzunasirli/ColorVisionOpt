import csv
import json

import pytest

from experiments.run_phase2a import (
    best_at_budget, build, encoded_coords, fidelity_budgets, load_cases, nondominated, validate,
)


def point(cost, rank, *, certified=True, method="threshold", budget=10):
    return {
        "budget_encoded": budget, "encoded_certified": certified, "method": method,
        "palette": {"encoded_fidelity": cost, "encoded_rank": rank, "candidate_ids": {},
                    "normal_vision_weighted_fidelity_delta_e2000": cost / 1e6,
                    "worst_separation": {"normalized_delta_e": rank / 100}},
    }


def test_budget_grid_preserves_endpoints_and_deduplicates_small_ranges():
    budgets = fidelity_budgets(7001, 220_009)
    assert len(budgets) == 12
    assert budgets[0] == 7001 and budgets[-1] == 220_009
    assert max(b - a for a, b in zip(budgets, budgets[1:])) - min(b - a for a, b in zip(budgets, budgets[1:])) <= 1
    assert fidelity_budgets(5, 7) == [5, 6, 7]


def test_certified_budget_fallback_and_nondominated_pruning():
    incumbent = point(7, 8, certified=False)
    certified = point(8, 9, method="marginal")
    assert best_at_budget([incumbent, certified]) is certified
    assert best_at_budget([point(8, 9, certified=False), certified]) is certified
    with pytest.raises(ValueError, match="contradicts"):
        best_at_budget([point(6, 10, certified=False), certified])
    sample = [point(9, 8), point(10, 11), certified, point(8, 9), point(7, 7), point(10, 8)]
    assert [encoded_coords(row) for row in nondominated(sample, encoded_coords)] == [(7, 7), (8, 9), (10, 11)]


def test_independent_validation_detects_infeasible_original_flatly():
    case = next(load_cases())
    original = ("c00",) * len(case.model.roles)
    observed = validate(case, original, baseline=True)
    assert observed["failed_contrast_contexts"] == 4
    assert observed["encoded_fidelity"] == 0
    with pytest.raises(ValueError, match="Hard constraints"):
        validate(case, original)


def test_real_epsilon_subproblems_export_audited_paired_results(tmp_path):
    build(tmp_path, time_limit=2.0, budget_count=3, instance_ids={"flatly-8"})
    data = json.loads((tmp_path / "analysis.json").read_text())
    assert len(data["runs"]) == 6
    assert data["power"] == "disabled"
    assert len(data["budget_winners"]) == 3
    for index in range(3):
        pair = [row for row in data["runs"] if row["budget_index"] == index]
        assert {row["method"] for row in pair} == {"threshold", "marginal"}
        assert len({(row["budget_encoded"], row["time_limit_s"]) for row in pair}) == 1
        assert any(row["encoded_certified"] for row in pair)
        for row in pair:
            assert row["unrounded_optimality_certified"] is False
            if row["palette"] is not None:
                assert row["palette"]["encoded_conflicts_violated"] == 0
                assert not row["palette"]["failed_contrast_contexts"]
                assert row["palette"]["encoded_fidelity"] <= row["budget_encoded"]
    with (tmp_path / "sampled_front.csv").open(newline="") as file:
        front = list(csv.DictReader(file))
    assert len(front) >= 2
    assert all(row["encoded_certified"] == "True" for row in front)
