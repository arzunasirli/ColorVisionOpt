"""Focused tests for the Phase 5A7 release patch."""
import inspect
import json
import re
from pathlib import Path

import pytest

from experiments.phase5a6_release_gate import semantics6
from experiments.phase5a7_release_patch import repair8, review8, semantics8

HERE = Path(__file__).resolve().parent


def item(rid, roles, reason="variant within a base component; state word on one member only", prop="background-color", o=12.0,
         ev=(("class:x",), ("class:y",)), fam="div|card"):
    return {"review_id": rid, "members": [rid + "a", rid + "b"], "property": prop, "states": ["warning", None], "evidence": [list(e) for e in ev],
            "family": fam, "reason": reason, "original_robust_de00": o, "roles": roles}


def test_grouping_merges_same_role_pair_and_preserves_every_id():
    items = [item("i1", ["r1", "r2"]), item("i2", ["r2", "r1"]), item("i3", ["r1", "r3"]),
             item("i4", None, reason="repeated component with different paints, no state evidence"), item("i5", None, prop="mixed", o=None)]
    groups = review8.group_items(items)
    ids = sorted(i for g in groups for i in g["member_ids"])
    assert ids == ["i1", "i2", "i3", "i4", "i5"] and len(groups) == 4
    assert next(g for g in groups if "i1" in g["member_ids"])["member_ids"] == ["i1", "i2"]
    assert [g["priority"] for g in groups] == sorted(g["priority"] for g in groups)            # deterministic priority order
    assert review8.group_items(list(reversed(items))) == groups                               # order independent
    mixed = next(g for g in groups if g["category"] == "P3_MIXED_PAINT_SELECTION")
    assert mixed["proposed_constraint"]["enforceable"] is False


def test_different_evidence_or_constraint_is_not_merged():
    a, b = item("i1", ["r1", "r2"]), item("i2", ["r1", "r2"], ev=(("aria",), ("class:y",)))
    assert len(review8.group_items([a, b])) == 2


def test_decision_precedence_conflicts_and_no_implicit_decisions():
    groups = review8.group_items([item("i1", ["r1", "r2"]), item("i2", ["r1", "r2"]), item("i3", ["r4", "r5"]),
                                  item("i4", None, reason="repeated component with different paints, no state evidence")])
    g12 = next(g["group_id"] for g in groups if "i1" in g["member_ids"])
    dec, log = review8.expand({"review_decisions": {"i2": "reject"}, "review_group_decisions": {g12: "accept"},
                               "review_category_decisions": {"P2_STATE_VARIANT": "reject"}}, groups)
    assert dec == {"i1": "accept", "i2": "reject", "i3": "reject"}       # id > group > category; i4 untouched (pending)
    assert any(c["review_id"] == "i2" for c in log["conflicts"]) and any(c["review_id"] == "i1" for c in log["conflicts"])


def test_stale_and_invalid_approvals_are_reported_not_applied():
    groups = review8.group_items([item("i1", ["r1", "r2"]), item("i2", ["r1", "r2"])])
    gid = groups[0]["group_id"]
    dec, log = review8.expand({"review_decisions": {"gone": "accept", "i1": "maybe"}, "review_group_decisions": {gid: "accept", "zzz": "accept"},
                               "groups": {gid: {"member_ids": ["i1"]}}}, groups)
    kinds = {(s["kind"], s["key"]) for s in log["stale"]}
    assert ("review_id", "gone") in kinds and ("group", "zzz") in kinds and ("group", gid) in kinds    # membership changed
    assert dec == {} and log["invalid"]                                                                # nothing applied implicitly


def test_fingerprints_bind_to_selected_values():
    res = {"status": "CONVERGED_NO_DETECTED_VIOLATIONS", "palette": {"g1": {"hex": "#ffffff", "alpha": 0.5}},
           "design_property_changes": [{"role": "g1", "original_alpha": 0.25, "selected_alpha": 0.5}],
           "final_graph": {"nodes": {"g1": {"property": "fill", "occurrences": [{"path": "p"}]}}}, "unsupported_contexts": [{"reason": "x", "count": 1}]}
    fp = review8.design_change_fingerprints(res)["g1"]
    changed = json.loads(json.dumps(res))
    changed["design_property_changes"][0]["selected_alpha"] = 0.6
    changed["palette"]["g1"]["alpha"] = 0.6
    assert review8.design_change_fingerprints(changed)["g1"] != fp
    assert review8.result_fingerprint(changed) != review8.result_fingerprint(res)
    assert review8.unsupported_fingerprint(res) != review8.unsupported_fingerprint({"unsupported_contexts": []})


def test_vocabulary_and_utility_normalisation():
    assert {"positive", "negative"} <= set(semantics8.WORDS8)
    util = re.compile(semantics8.UTIL.strip("/").rstrip("$/") + "$")
    for c in ("mr-1", "mb-2", "px-3", "ms-auto", "-mt-2", "p-0"):
        assert util.match(c), c
    for c in ("label-error", "mark", "text-bold", "p", "m2", "page-item"):
        assert not util.match(c), c
    assert "UTIL.test(c)" in semantics8.SCAN8_JS and semantics8.SCAN8_JS != semantics6.SCAN6_JS


def test_mixed_paint_selection_is_review_only():
    a = {"path": "A", "key": "k", "selection": {"state": "selected", "evidence": "class:active"}, "evidence": [], "opaque_bg": True,
         "bg": "rgb(87, 85, 217)", "text": True, "color": "rgb(255, 255, 255)"}
    b = {"path": "B", "key": "k", "selection": None, "evidence": [], "opaque_bg": False, "bg": "rgba(0, 0, 0, 0)", "text": True, "color": "rgb(102, 117, 140)"}
    out = semantics8.mixed_selection_reviews([a, b], [])
    assert len(out) == 1 and out[0]["property"] == "mixed" and out[0]["original_robust_de00"] is None


def test_hooks_restore_and_legacy_keys_are_unbound():
    saved = (semantics6.SCAN6_JS, semantics6.WORDS6, semantics6.make_relations, semantics6.BASE_JS)
    with pytest.raises(RuntimeError):
        with repair8.hooks8():
            raise RuntimeError
    assert (semantics6.SCAN6_JS, semantics6.WORDS6, semantics6.make_relations, semantics6.BASE_JS) == saved
    src = inspect.getsource(repair8.repair_page)
    assert "unbound Phase 5A7 approval keys used" in src and "independent fresh-page verification not run" in src
    assert src.count("repair7.repair_page(") == 2                                # one per path (resource limit / normal), no policy retry


def test_stored_results():
    r = json.loads((HERE / "results/results.json").read_text())
    assert r["receipt"]["error"] is None and r["receipt"]["elapsed_s"] <= r["receipt"]["budget_s"] + 1
    assert any(f["run3_bound_approvals"]["ready_to_apply"] for f in r["flows"].values())
    for f in r["flows"].values():
        assert not f["run1_review"]["ready_to_apply"]
        if f["run3_bound_approvals"]["ready_to_apply"]:
            assert f["run3_bound_approvals"]["verification"]["passed"]
    assert all(not s["ready_to_apply"] and s["stale"] for s in r["stale"].values())
    for q in r["queue"]:
        assert q["conflicting_pairs_in_high_and_queue"] == 0 and not q["lost_high_relations"]
