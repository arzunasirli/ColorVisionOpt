"""Focused tests for the R6A drivers (CP-SAT environment). Reads the stored R6A results; no solver call."""
import hashlib
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
R6A = ROOT / "research_finalization" / "r6a"
ENUM = json.loads((R6A / "enumeration.json").read_text())
CERT = json.loads((R6A / "certificates.json").read_text())
INSTANCES = ("darkly-16", "flatly-16", "lux-16")


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


class Enumeration(unittest.TestCase):
    def test_fine_tolerance_is_the_accepted_definition(self):
        t = ENUM["fine_tolerance"]
        self.assertEqual((t["eps1"], t["eps2"], t["E2"], t["E3"]), (0.5, 0.10, 100000, 1794))
        self.assertAlmostEqual(t["eps3_uW_per_pixel"], 0.0558, places=4)
        inp = json.loads((ROOT / "math13b/results/inputs.json").read_text())["tolerances"]["fine"]
        self.assertEqual((inp["eps1"], inp["eps2"], inp["E2"], inp["E3"]), (0.5, 0.10, 100000, 1794))

    def test_budget_isolation_and_state(self):
        self.assertLessEqual(ENUM["wall_s"], ENUM["budget_s"])
        self.assertEqual(ENUM["budget_s"], 900.0)
        for cid in INSTANCES:
            x = ENUM["instances"][cid]
            self.assertTrue(x["state"].startswith("research_finalization/r6a/state/"))
            st = json.loads((ROOT / x["state"]).read_text())
            self.assertEqual(len(st["points"]), x["summary"]["points"])
            self.assertEqual(len(st["pending"]), len(x["pending_boxes"]))
            self.assertEqual(x["complete"], not st["pending"] and not x["unresolved_boxes"])
            self.assertEqual(x["stop"], "complete")
            self.assertLessEqual(sum(s["used_s"] for s in x["slots"]), ENUM["budget_s"])
        self.assertLessEqual(sum(s["used_s"] for x in ENUM["instances"].values() for s in x["slots"]), ENUM["budget_s"])

    def test_darkly_ran_first(self):
        starts = [(x["slots"][0]["used_s"], c) for c, x in ENUM["instances"].items()]
        self.assertEqual([c for _, c in starts], list(INSTANCES))


class Certification(unittest.TestCase):
    def test_every_complete_cover_has_encoded_and_raw_certificates(self):
        self.assertEqual(set(CERT["covers"]), set(INSTANCES))
        for cid, w in CERT["covers"].items():
            self.assertTrue(w["integrity"]["ok"], cid)
            self.assertEqual(w["integrity"]["sha256"], sha(ROOT / w["integrity"]["state"]))
            self.assertEqual(w["coverage"]["encoded"]["verdict"], "CERTIFIED_COVERED")
            self.assertEqual(w["coverage"]["encoded"]["cpsat"], ["INFEASIBLE"])
            # standard and refined raw certificates are recorded separately
            self.assertEqual(w["coverage"]["raw_exact_eps"]["verdict"], "COUNTEREXAMPLE")
            ref = w["raw_refinement"]
            self.assertEqual(ref["verdict"], "CERTIFIED_COVERED_WITH_EXCLUSIONS")
            self.assertEqual(w["raw_certificate_kind"], "refined (separate certificate)")
            self.assertEqual(ref["exclusions"], len(ref["excluded_assignments"]))
            for ex in ref["excluded_assignments"]:
                self.assertTrue(all(m < 0 for m in ex["margins_raw_units"]), "excluded assignment must be strictly raw-covered")

    def test_representative_counts_add_up_and_nothing_unchecked_is_verified(self):
        for cid, w in CERT["covers"].items():
            r = w["representative_checks"]
            self.assertEqual(r["checked"] + r["not_checked"], r["representatives"])
            self.assertEqual(r["representatives"], ENUM["instances"][cid]["summary"]["points"])
            self.assertEqual(r["verified"], sum(bool(x["verified"]) for x in r["records"]))
            self.assertEqual(r["dominated"], 0)
            self.assertEqual(r["all_verified"], r["not_checked"] == 0 and r["verified"] == r["representatives"])
            for x in r["records"]:
                if x["verified"]:
                    self.assertTrue(x["witness_verified"] and x["attained"] and x["nondominated_proven"])

    def test_control_rule_is_not_relaxed(self):
        for cid, w in CERT["covers"].items():
            lo = w["controls"]["leave_one_out"]
            self.assertEqual(lo["pass"], lo["unresolved"] == 0 and lo["counterexamples"] >= 1 and all(r["verified"] for r in lo["rows"]))
            self.assertEqual(w["coverage_certified"], bool(w["integrity"]["ok"] and lo["pass"] and w["controls"]["corrupted_witness_rejected"]["pass"]))

    def test_budget(self):
        self.assertLessEqual(CERT["wall_s"], CERT["environment"]["budget_s"] + 2)


class Closure(unittest.TestCase):
    """Merged records after the closure run (certificates_final.json); historical certificates.json must be unchanged."""

    @classmethod
    def setUpClass(cls):
        cls.final = json.loads((R6A / "certificates_final.json").read_text())
        cls.clo = json.loads((R6A / "closure.json").read_text())

    def test_historical_receipt_preserved(self):
        self.assertEqual(self.clo["environment"]["historical_certificates_sha256"], sha(R6A / "certificates.json"))
        self.assertEqual(CERT["covers"]["flatly-16"]["representative_checks"]["checked"], 190)
        self.assertEqual(CERT["covers"]["lux-16"]["representative_checks"]["checked"], 181)

    def test_identity_not_position(self):
        for cid in ("flatly-16", "lux-16"):
            st = json.loads((ROOT / ENUM["instances"][cid]["state"]).read_text())
            vecs = sorted(tuple(v) for v, _ in st["points"])
            recs = self.final["covers"][cid]["representative_checks"]["records"]
            self.assertEqual(sorted(tuple(r["vector"]) for r in recs if r["verified"]) if self.final["covers"][cid]["representative_checks"]["all_verified"] else None,
                             vecs if self.final["covers"][cid]["representative_checks"]["all_verified"] else None)
            old = {tuple(r["vector"]) for r in CERT["covers"][cid]["representative_checks"]["records"]}
            new = {tuple(r["vector"]) for r in self.clo["covers"][cid]["new_records"]}
            self.assertFalse(old & new, "a historical record was rerun")

    def test_loo_sample_unchanged_and_resolved_only_by_verified_results(self):
        for cid in ("flatly-16", "lux-16"):
            before = [r["removed"] for r in CERT["covers"][cid]["controls"]["leave_one_out"]["rows"]]
            after = self.final["covers"][cid]["controls"]["leave_one_out"]["rows"]
            self.assertEqual(before, [r["removed"] for r in after])
            for r in after:
                if r["verdict"] in ("COUNTEREXAMPLE", "REDUNDANT_REPRESENTATIVE"):
                    self.assertTrue(r["verified"])
                else:
                    self.assertFalse(r["verified"])

    def test_full_certification_label_only_when_everything_holds(self):
        for cid, w in self.final["covers"].items():
            rc, lo = w["representative_checks"], w["controls"]["leave_one_out"]
            expect = bool(w["integrity"]["ok"] and rc["all_verified"] and rc["dominated"] == 0 and rc["unresolved"] == 0 and lo["pass"]
                          and w["controls"]["corrupted_witness_rejected"]["pass"] and w["raw_refinement"]["verdict"] == "CERTIFIED_COVERED_WITH_EXCLUSIONS")
            self.assertEqual(w["fully_certified"], expect, cid)
            self.assertEqual(rc["checked"] + rc["not_checked"], rc["representatives"])

    def test_closure_budget(self):
        self.assertLessEqual(self.clo["wall_s"], self.clo["budget_s"] + 2)


if __name__ == "__main__":
    unittest.main()
