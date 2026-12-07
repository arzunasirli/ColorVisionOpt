from collections import Counter
import csv
import json

import pytest

from colorvisionopt.dashboard_graph import candidate_colors, contrast_contexts, separation_edges
from experiments.build_phase1b import build


@pytest.mark.parametrize(("role", "original"), [
    ("text-primary", "#FFFFFF"), ("background", "#000000"), ("danger", "#E74C3C"),
])
def test_candidates_are_distinct_nested_and_reproduce_original(role, original):
    small = candidate_colors(role, original, 8)
    large = candidate_colors(role, original, 16)
    assert len(set(small)) == 8 and len(set(large)) == 16
    assert small == large[:8]
    assert small[0] == original.lower()


def test_separation_edges_and_actual_text_contexts_have_distinct_criteria():
    contexts = {context["id"]: context for context in contrast_contexts()}
    edges = separation_edges()
    assert len(edges) == 11 and len({edge["id"] for edge in edges}) == 11
    assert sum(edge["critical_floor_delta_e"] is not None for edge in edges) == 6
    assert len(contexts) == 8
    assert contexts["page-heading"]["minimum_ratio"] == 3
    assert contexts["panel-headings"]["minimum_ratio"] == 3
    assert contexts["service-names"]["minimum_ratio"] == 4.5
    assert contexts["button-labels"]["background"] == "button-background"
    assert contexts["chart-bars"]["criterion"] == "1.4.11"
    assert contexts["chart-bars"]["minimum_ratio"] == 3


def test_all_instance_exports(tmp_path):
    def records(filename):
        with (tmp_path / filename).open(newline="") as stream:
            return list(csv.DictReader(stream))

    build(tmp_path)
    instances = json.loads((tmp_path / "instances.json").read_text())
    assert len(instances["instances"]) == 6
    assert instances["power_costs"]["status"] == "unavailable"
    originals = json.loads((tmp_path / "original_metrics.json").read_text())
    assert set(originals) == {"flatly", "darkly", "lux"}
    candidates = records("candidates.csv")
    candidate_counts = Counter((row["theme"], row["candidate_count"], row["role"]) for row in candidates)
    assert len(candidate_counts) == 66
    assert all(count == int(key[1]) for key, count in candidate_counts.items())
    assert sum(row["is_original"] == "1" for row in candidates) == 66
    assert len(records("fidelity.csv")) == len(candidates) == 792
    pairs = records("pairwise_distances.csv")
    assert len(pairs) == 42_240
    assert {row["scenario"] for row in pairs} == set(instances["scenarios"])
    baseline_distances = {
        (row["theme"], row["edge_id"], row["scenario"]): float(row["delta_e2000"])
        for row in pairs if row["candidate_count"] == "16" and row["left_candidate"] == row["right_candidate"] == "c00"
    }
    conflicts = records("contrast_incompatibilities.csv")
    assert all(float(row["ratio"]) < float(row["minimum_ratio"]) for row in conflicts)
    for theme, metrics in originals.items():
        graph = json.loads((tmp_path / f"graphs/{theme}.json").read_text())
        assert len(graph["nodes"]) == 11
        assert sum(node["fidelity_weight"] for node in graph["nodes"]) == pytest.approx(1)
        assert metrics["normal_vision_weighted_fidelity_delta_e2000"] == 0
        for row in metrics["separation"]:
            key = (theme, row["edge_id"], row["scenario"])
            assert row["delta_e2000"] == pytest.approx(baseline_distances[key], abs=1e-12)
