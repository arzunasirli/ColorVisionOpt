"""Focused checks of the frozen methods and saved comparison products."""
import csv
import json
from pathlib import Path

from experiments.phase4d_real_interfaces.design import context
from experiments.phase5c_practical_baselines import baselines, benchmark, certificates

HERE=Path(__file__).resolve().parent


def test_targets_preserve_unmapped_roles_and_dark_theme():
    original={"canvas":"#ffffff","success":"#1c7948","keep":"#671733"}
    assert baselines.target(original,"dark")=={**original,"canvas":"#121212"}
    assert baselines.target(original,"okabe_ito")=={**original,"success":"#009e73"}
    assert baselines.target({**original,"canvas":"#111111"},"dark")["canvas"]=="#111111"


def test_candidate_repair_respects_domain_and_is_deterministic():
    config={"contexts":[context("label","h1","ink","canvas",4.5)],"edges":[]}
    colors={"ink":"#808080","canvas":"#aaaaaa"}
    domains={"ink":["#808080","#000000"],"canvas":["#aaaaaa","#ffffff"]}
    first, info=baselines.repair(config,colors,"greedy",domains)
    assert first=={**colors,"ink":"#000000"}
    second, other=baselines.repair(config,colors,"greedy",domains)
    assert first==second and info["edits"]==other["edits"]


def test_independent_metrics_expose_floor_deficit_and_zero_fidelity():
    p={"red":"#444444","green":"#444444"}
    data=benchmark.metric(p,p,{"edges":[("red","green",True)]})
    assert data["primary_worst_delta_e00"]==0
    assert data["extended_worst_delta_e00"]==0
    assert data["fidelity_delta_e00"]==0 and data["critical_failures"]==["red/green"]


def test_reference_dominance_additive_tolerance_and_budget_use_encoded_coordinates():
    comparison=certificates.score((1,2_000_000,500),[(2,1_900_000,500),(1,2_600_000,700)],
                                   [0.,2.,4.],"fine")
    assert comparison["strictly_dominates_count"]==1 and comparison["additive_coverage_count"]==1
    assert comparison["best_at_no_more_encoded_power"]["separation_gain_delta_e00"]==2


def test_saved_rows_and_tradeoffs_filter_infeasible_or_unrestricted_baselines():
    r=HERE/"results"
    with (r/"baseline_results.csv").open() as s:
        rows=list(csv.DictReader(s))
    assert len(rows)==90
    eligible={(a["instance"],a["method"]) for a in rows
              if a["k"] and a["method"] in baselines.METHODS and a["feasible"]=="True"}
    refs=json.loads((r/"tradeoffs.json").read_text())
    assert {(a["instance"],a["method"]) for a in refs}==eligible
    assert json.loads((r/"receipt.json").read_text())["elapsed_s"]<300
