import json
from pathlib import Path

import pytest

from experiments.phase5a_graph_extraction import benchmark, extract


def sample(path, classes, prop_color="rgb(0, 128, 0)"):
    return {"path":path,"parent":"body","tag":"span","aria":"","label":"","classes":classes,
            "parent_classes":["cluster"],"parent_tag":"div","graphic_context":False,"direct":False,
            "control":False,"image":False,"svg":False,"covered":False,"box":[0,0,10,10],
            "fg":"rgb(0, 0, 0)","bg":prop_color,"font":16,"bold":False,"fg_rules":[],"bg_rules":[],
            "chain":[{"path":path,"color":prop_color,"image":"none","effect":False}]}


def test_same_rgb_keeps_unrelated_components_separate():
    g=extract.graph({"rows":[sample("a",["dot","status-success"]),sample("b",["badge","bg-success"])],
                     "inaccessible_stylesheets":0})
    assert len(g["nodes"])==2 and all(e["confidence"]=="ambiguous" for e in g["edges"])


def test_explicit_status_variants_create_a_supported_floor():
    g=extract.graph({"rows":[sample("a",["dot","status-success"]),sample("b",["dot","status-danger"])],
                     "inaccessible_stylesheets":0})
    assert g["edges"][0]["critical"] and g["edges"][0]["confidence"]=="supported"
    assert len(benchmark.compile_graph(g)["roles"])==2


def test_fixed_unsupported_color_abstains():
    row=sample("a",["panel"],"oklch(0.5 0.2 40)")
    g=extract.graph({"rows":[row],"inaccessible_stylesheets":0})
    assert not g["nodes"]["r000"]["editable"]
    with pytest.raises(ValueError,match="No supported separation"):
        benchmark.compile_graph(g)


def test_manual_edge_is_provenanced_and_keeps_original_immutable():
    raw={"nodes":{},"edges":[],"contexts":[]}
    edit={"add_edges":[{"left":"a","right":"b","critical":False,"confidence":"supported"}]}
    assert extract.correct(raw, edit)["edges"][0]["correction"]=="manual"
    assert raw["edges"]==[]


def test_saved_report_contains_all_three_graphs_and_reference_audits():
    p=Path(__file__).parent/"results"
    r=json.loads((p/"receipt.json").read_text())
    assert r["elapsed_s"]<300 and set(r["interfaces"])=={"dashboard","shop","admin"}
    for key, data in r["interfaces"].items():
        assert data["automatic_match"]["role_matching"]["tp"]>0
        assert data["reference_before"]["status"]=="evaluated"
        if data["optimization"].get("point"):
            assert data["optimization"]["structure_preserved"]
            assert data["optimization"]["reference_after"]["status"]=="evaluated"
            assert (p/key/"override.css").exists()
