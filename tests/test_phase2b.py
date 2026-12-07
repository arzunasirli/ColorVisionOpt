import csv
import json

import pytest

from experiments.diagnose_phase2b import build as diagnose
from experiments.run_phase2b import VARIANTS, build, graph_for, inputs_for, load_cases, make_case


def test_prespecified_variants_change_one_experimental_factor():
    baseline = VARIANTS["baseline"]
    assert all(sum(old != new for old, new in zip(baseline, params, strict=True)) == 1
               for name, params in VARIANTS.items() if name != "baseline")
    case = next(load_cases())
    for name in VARIANTS:
        graph, _ = graph_for(case, name)
        assert graph["contrast_contexts"] == case.graph["contrast_contexts"]
        assert sum(node["fidelity_weight"] for node in graph["nodes"]) == pytest.approx(1)
        assert sorted(edge["critical_floor_delta_e"] for edge in graph["separation_edges"]
                      if edge["critical_floor_delta_e"] is not None) == [VARIANTS[name][0]] * 6
    weighted, _ = graph_for(case, "pixel_weights")
    background = next(node for node in weighted["nodes"] if node["role"] == "background")
    assert background["fidelity_weight"] == pytest.approx(background["solid_pixels"] / sum(node["solid_pixels"] for node in weighted["nodes"]))


def test_weight_variant_preserves_hard_conflicts_and_separation():
    base = next(load_cases())
    weighted, _, _ = make_case(base, "pixel_weights", inputs_for(base))
    assert weighted.model.conflicts == base.model.conflicts
    assert weighted.model.edges == base.model.edges
    assert weighted.model.fidelity != base.model.fidelity


def test_replays_reject_invalid_vectors_and_confirm_infeasibility(tmp_path):
    diagnose(tmp_path)
    data = json.loads((tmp_path / "threshold_diagnostics.json").read_text())
    assert len(data["cases"]) == 6
    for case in data["cases"]:
        bad, clean = case["presolve_on"], case["presolve_off"]
        assert bad["scipy_status"] == 0 and bad["prototype_status"] == "NUMERICAL_FAILURE"
        assert bad["vector_audit"]["max_row_violation"] == 1
        assert bad["vector_audit"]["max_distance_to_integer"] == 0
        assert {row["family"] for row in bad["vector_audit"]["violated_rows"]} == {"one_color_per_role"}
        assert clean["scipy_status"] == 2 and clean["prototype_status"] == "INFEASIBLE"
        assert clean["vector_audit"] is None
        assert case["accepted_marginal"]["proves_target_infeasible"]
        assert case["full_budget_presolve_off"]["matches_accepted_marginal_objectives"]


def test_one_real_instance_exports_feasible_cross_scored_sensitivity_points(tmp_path):
    build(tmp_path, case_ids={"flatly-8"})
    with (tmp_path / "sensitivity.csv").open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 15
    assert {row["variant"] for row in rows} == set(VARIANTS)
    assert all(row["feasibility"] == "FEASIBLE" for row in rows)
    assert all(row["encoded_certified"] == "True" for row in rows)
    assert all(row["contrast_failures"] == row["active_critical_failures"] == "0" for row in rows)
    assert all(row["brettel_separation_delta_e2000"] and row["machado_proxy_separation_delta_e2000"] for row in rows)
