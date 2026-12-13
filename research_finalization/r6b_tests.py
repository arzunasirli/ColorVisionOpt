"""Focused tests for the R6B drivers (CP-SAT environment). Reads stored R6B results; no solver call."""
import hashlib
import json
import unittest
from pathlib import Path

from research_finalization import r6b_certify as c6

ROOT = Path(__file__).resolve().parents[1]
R6B = ROOT / "research_finalization" / "r6b"
ENUM = json.loads((R6B / "enumeration.json").read_text())
CERT = json.loads((R6B / "certificates.json").read_text())
INSTANCES = ("darkly-16", "flatly-16", "lux-16")


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


class Helpers(unittest.TestCase):
    def test_weak_dominance(self):
        self.assertTrue(c6.weakly_dominates((5, 1, 1), (5, 1, 1)))
        self.assertTrue(c6.weakly_dominates((5, 1, 1), (4, 2, 2)))
        self.assertFalse(c6.weakly_dominates((5, 2, 1), (4, 1, 2)))

    def test_collect_verified_uses_exact_instance_and_vector_identity(self):
        node = {"covers": {"flatly-16": {"records": [{"vector": [1, 2, 3], "verified": True}, {"vector": [4, 5, 6], "verified": False}]},
                           "lux-16": {"records": [{"vector": [7, 8, 9], "verified": True}]}}}
        got = set()
        c6.collect_verified(node, "flatly-16", got)
        self.assertEqual(got, {(1, 2, 3)})


class Enumeration(unittest.TestCase):
    def test_isolation_budget_and_initialization(self):
        self.assertEqual(ENUM["budget_s"], 900.0)
        self.assertLessEqual(ENUM["wall_s"], ENUM["budget_s"])
        self.assertIn("empty", ENUM["initialization"])
        used = 0
        for cid in INSTANCES:
            x = ENUM["instances"][cid]
            self.assertTrue(x["state"].startswith("research_finalization/r6b/state/"))
            st = json.loads((ROOT / x["state"]).read_text())
            self.assertEqual(len(st["points"]), x["summary"]["points"])
            self.assertEqual(len(st["pending"]), x["pending_boxes"])
            self.assertEqual(x["complete"], not st["pending"] and not x["unresolved_boxes"])
            self.assertTrue(x["slots"], "every instance must have received an execution attempt")
            used += sum(s["used_s"] for s in x["slots"])
        self.assertLessEqual(used, ENUM["budget_s"])

    def test_darkly_first(self):
        # slot order follows the pass order darkly -> flatly -> lux (timeline timestamps)
        starts = [ENUM["instances"][c]["timeline"][0]["t_s"] for c in INSTANCES]
        self.assertEqual(starts, sorted(starts))


class Certification(unittest.TestCase):
    def test_candidate_sets_valid_and_hash_recorded(self):
        for cid in INSTANCES:
            x = CERT["instances"][cid]
            self.assertEqual(x["state_sha256"], sha(ROOT / x["state"]))
            self.assertEqual(x["witnesses_failing_two_evaluators"], 0)
            self.assertEqual(x["duplicates"], 0)
            self.assertTrue(x["mutually_nondominated"])
            self.assertEqual(x["vectors"], ENUM["instances"][cid]["summary"]["points"])

    def test_global_query_outcome_is_consistent_with_labels(self):
        for cid in INSTANCES:
            x = CERT["instances"][cid]
            g = x["global_query"]
            if g["status"] == "INFEASIBLE":
                self.assertTrue(x["independent_completeness"])
            else:
                self.assertFalse(x["independent_completeness"])
            if g["status"] == "CERTIFIED":    # a feasible counterexample must be verified and not covered by any member
                self.assertFalse(g["counterexample_weakly_dominated_by_a_member"])
                self.assertTrue(x["counterexample_verified"])
                self.assertNotIn("complete", x["label"].split("(")[0].replace("incomplete", ""))
            # a historical MILP checkpoint is never relabelled by an independent result
            self.assertEqual(x["milp_checkpoint"]["complete"], ENUM["instances"][cid]["complete"])

    def test_individual_certification_accounting(self):
        for cid in INSTANCES:
            c = CERT["instances"][cid]["individual_certification"]
            self.assertEqual(c["reused_by_identity"] + c["newly_checked"] + c["unchecked"], c["vectors"])
            self.assertEqual(len(c["unchecked_vectors"]), c["unchecked"])
            self.assertEqual(c["verified_total"], c["reused_by_identity"] + c["newly_verified"])
            for r in c["records"]:
                if r["verified"]:
                    self.assertTrue(r["witness_verified"] and r["attained"] and r["nondominated_proven"])

    def test_budget(self):
        self.assertLessEqual(CERT["wall_s"], CERT["environment"]["budget_s"] + 2)


if __name__ == "__main__":
    unittest.main()
