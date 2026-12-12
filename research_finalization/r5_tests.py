"""Focused tests for R5 (adopted K=16 medium epsilon-covers).

    PYTHONPATH=. math13/.venv/bin/python -B -m unittest research_finalization.r5_tests -v
"""
import hashlib
import json
import unittest
from pathlib import Path

from math13b import coverage as cov
from research_finalization import certify_medium_covers as cm
from research_finalization import verify_recovered as vr

ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / "research_finalization/r5/state"
CERT = json.loads((ROOT / "research_finalization/r5/certificates/certificates.json").read_text())
REFINED = json.loads((ROOT / "research_finalization/r5/certificates/lux-16_raw_refinement.json").read_text())


class AdoptedCheckpoints(unittest.TestCase):
    def test_hashes_match_recorded_r2b_hashes(self):
        for cid, exp in cm.RUNS.items():
            self.assertEqual(hashlib.sha256((STATE / f"{cid}-medium.recovery.json").read_bytes()).hexdigest(), exp["expected_sha256"])

    def test_accepted_representatives_and_boxes_preserved(self):
        for cid, exp in cm.RUNS.items():
            acc = ROOT / f"math10b/state/{cid}-medium.recovery.json"
            d = vr.vector_diff(vr.load_points(acc), vr.load_points(STATE / f"{cid}-medium.recovery.json"))
            self.assertEqual((len(d["added"]), len(d["removed"]), len(d["witness_changed"])), (exp["expected_added"], 0, 0))
            self.assertEqual(d["recovered_points"], exp["expected_final"])

    def test_complete_and_integrity_recomputed(self):
        inp = cov.load_inputs()
        for cid in cm.RUNS:
            r = cm.integrity(cid, STATE / f"{cid}-medium.recovery.json", inp)
            self.assertTrue(r["ok"], cid)
            self.assertEqual((r["pending_boxes"], r["unresolved_boxes"], r["children_missing_from_done"]), (0, 0, 0))

    def test_accepted_state_is_untouched_and_still_partial(self):
        for cid, exp in cm.RUNS.items():
            st = json.loads((ROOT / f"math10b/state/{cid}-medium.recovery.json").read_text())
            self.assertEqual((len(st["points"]), len(st["pending"])), (exp["accepted_points"], exp["accepted_pending"]))


class StoredCertificates(unittest.TestCase):
    def test_per_representative_results(self):
        for cid, exp in cm.RUNS.items():
            s = CERT["covers"][cid]["added_representatives"]["summary"]
            self.assertEqual((s["checked"], s["witness_verified"], s["attained"], s["nondominated_proven"], s["dominated"], s["unresolved"],
                              s["fully_verified"]), (exp["expected_added"],) * 4 + (0, 0, exp["expected_added"]))

    def test_flatly_standard_certificate(self):
        c = CERT["covers"]["flatly-16"]
        self.assertTrue(c["certified"])
        self.assertEqual((c["coverage"]["encoded"]["verdict"], c["coverage"]["raw_exact_eps"]["verdict"]),
                         ("CERTIFIED_COVERED", "CERTIFIED_COVERED"))

    def test_lux_standard_raw_certificate_fails_and_is_not_hidden(self):
        c = CERT["covers"]["lux-16"]
        self.assertFalse(c["certified"])                               # standard criteria are not met
        self.assertEqual(c["coverage"]["encoded"]["verdict"], "CERTIFIED_COVERED")
        self.assertEqual(c["coverage"]["raw_exact_eps"]["verdict"], "COUNTEREXAMPLE")
        self.assertFalse(c["coverage"]["raw_exact_eps"]["counterexample"]["encoded_uncovered_by_set"])

    def test_lux_refined_certificate(self):
        self.assertEqual(REFINED["verdict"], "CERTIFIED_COVERED_WITH_EXCLUSIONS")
        self.assertEqual(REFINED["exclusions"], 1)
        ex = [r for r in REFINED["iterations"] if r.get("raw_covered_strictly")]
        self.assertEqual(len(ex), 1)
        self.assertTrue(all(m < -1e-12 for m in ex[0]["margins_raw_units"]))
        self.assertEqual(REFINED["iterations"][-1]["cpsat"], ["INFEASIBLE"])

    def test_controls_pass_and_refinement_rejects_genuine_gaps(self):
        for cid in cm.RUNS:
            for name, v in CERT["covers"][cid]["controls"].items():
                self.assertTrue(v["pass"], (cid, name))
            ctl = json.loads((ROOT / f"research_finalization/r5/certificates/{cid}_raw_refinement_CONTROL_accepted_partial.json").read_text())
            self.assertEqual(ctl["verdict"], "GENUINE_RAW_COUNTEREXAMPLE")

    def test_no_unknown_counted_as_success(self):
        for cid in cm.RUNS:
            for r in CERT["covers"][cid]["added_representatives"]["records"]:
                self.assertEqual(r["unresolved"], False)
                self.assertEqual(r["dominator_raw"], ["INFEASIBLE"])
                self.assertEqual(r["attainer_raw"], ["OPTIMAL"])


if __name__ == "__main__":
    unittest.main()


# ---- targeted tests for the refined raw certificate (code review) ----
import itertools
from unittest import mock

from math13.cpsat_model import CERTIFIED as _CERT, UNCERTIFIED as _UNC, Model, SolveRecord
from research_finalization import refine_raw_coverage as refine

TIE = json.loads((ROOT / "verification/fixtures/tie_instance.json").read_text())
TOL = {"eps1": 1.0, "eps2": 0.25, "eps3": 1.1197e-4}


class ExclusionClause(unittest.TestCase):
    def test_removes_exactly_one_assignment(self):
        M = Model(TIE, workers=1)
        names = M.inst.candidates
        every = list(itertools.product(*names))
        feasible = []
        for asg in every:
            def force(m, x, o, asg=asg):
                for r, c in enumerate(asg):
                    m.Add(x[r][names[r].index(c)] == 1)
            if M._feasibility(force).status == _CERT:
                feasible.append(asg)
        self.assertGreaterEqual(len(feasible), 3)
        victim = feasible[0]
        for asg in every:
            def force_and_exclude(m, x, o, asg=asg):
                for r, c in enumerate(asg):
                    m.Add(x[r][names[r].index(c)] == 1)
                refine.exclusion_clause(m, x, names, victim)
            st = M._feasibility(force_and_exclude).status
            self.assertEqual(st == _CERT, asg in feasible and asg != victim, asg)


class FloatPolicy(unittest.TestCase):
    Y = [24.574449044569313, 23.42137781859528, 9.599893323167581e-05]

    def test_recorded_margins_pass_with_orders_of_magnitude_to_spare(self):
        self.assertTrue(refine.float_safe_covered(self.Y, [-1.9516987113671114, -3.8235306330273637, -3.0544683686457895e-07], TOL | {"eps3": 0.00011197127744856484}))

    def test_tiny_or_scale_relative_margins_are_rejected(self):
        t = TOL | {"eps3": 0.00011197127744856484}
        self.assertFalse(refine.float_safe_covered(self.Y, [-1e-13, -3.8, -3e-7], t))            # below the absolute floor
        self.assertFalse(refine.float_safe_covered(self.Y, [-1.9, -2e-8, -3e-7], t))             # beats 1e-12 but not 1e-9 * 23
        self.assertFalse(refine.float_safe_covered(self.Y, [-1.9, -3.8, 1e-9], t))               # not covered at all


class Termination(unittest.TestCase):
    """UNKNOWN, timeouts and the iteration cap must never produce a certified verdict."""

    def run_main(self, feasibility, server_reply, extra_args=()):
        import io
        import tempfile
        state = ROOT / "research_finalization/r5/state/lux-16-medium.recovery.json"
        pts = json.loads(state.read_text())["points"]
        witness_vec, witness = tuple(pts[0][0]), tuple(pts[0][1])
        replies = [json.dumps({"ready": True, "representatives": len(pts)}) + "\n"]
        server = mock.MagicMock()
        server.stdout.readline.side_effect = lambda: replies.pop(0) if replies else json.dumps(server_reply) + "\n"
        server.stdin = io.StringIO()
        out = Path(tempfile.mkdtemp()) / "o.json"
        with mock.patch.object(refine.subprocess, "Popen", return_value=server), \
                mock.patch.object(Model, "_feasibility", side_effect=lambda *a, **k: feasibility(witness, witness_vec)):
            rc = refine.main(["--instance", "lux-16", "--state", str(state), "--project-python", "x", "--out", str(out), *extra_args])
        return rc, json.loads(out.read_text())

    COVERED = {"raw": [24.5, 23.4, 1e-4], "best_margin": -1.0, "best_representative": [1, 2, 3], "margins": [-1.0, -1.0, -1e-6]}

    def test_unknown_is_not_certified(self):
        rc, d = self.run_main(lambda w, v: SolveRecord(_UNC, raw_statuses=["UNKNOWN"]), self.COVERED)
        self.assertEqual((rc, d["verdict"]), (1, "UNRESOLVED"))

    def test_budget_exhausted_is_not_certified(self):
        rc, d = self.run_main(lambda w, v: SolveRecord(_UNC, note="budget exhausted"), self.COVERED)
        self.assertEqual((rc, d["verdict"]), (1, "UNRESOLVED"))

    def test_iteration_cap_is_not_certified(self):
        rc, d = self.run_main(lambda w, v: SolveRecord(_CERT, raw_statuses=["OPTIMAL"], assignment=w, vector=v), self.COVERED, ("--max-iter", "2"))
        self.assertEqual((rc, d["verdict"], d["exclusions"]), (1, "ITERATION_CAP_REACHED", 3))
        self.assertEqual(len(d["excluded_assignments"]), 3)

    def test_uncovered_assignment_is_a_genuine_counterexample(self):
        bad = dict(self.COVERED, best_margin=0.5, margins=[0.5, -1.0, -1e-6])
        rc, d = self.run_main(lambda w, v: SolveRecord(_CERT, raw_statuses=["OPTIMAL"], assignment=w, vector=v), bad)
        self.assertEqual((rc, d["verdict"], d["exclusions"]), (1, "GENUINE_RAW_COUNTEREXAMPLE", 0))

    def test_only_infeasible_certifies_and_records_each_exclusion(self):
        calls = []

        def feas(w, v):
            calls.append(1)
            return SolveRecord(_CERT, raw_statuses=["OPTIMAL"], assignment=w, vector=v) if len(calls) == 1 else SolveRecord("INFEASIBLE", raw_statuses=["INFEASIBLE"])
        rc, d = self.run_main(feas, self.COVERED)
        self.assertEqual((rc, d["verdict"], d["exclusions"]), (0, "CERTIFIED_COVERED_WITH_EXCLUSIONS", 1))
        e = d["excluded_assignments"][0]
        self.assertEqual(set(e), {"assignment", "vector", "covering_representative", "margins_raw_units", "raw_values"})
        self.assertIn("double", d["arithmetic"])
