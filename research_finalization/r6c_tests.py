"""Focused tests for the R6C drivers (CP-SAT environment). Reads stored R6C results; no solver call."""
import hashlib
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
R6B, R6C = ROOT / "research_finalization" / "r6b", ROOT / "research_finalization" / "r6c"
ENUM = json.loads((R6C / "enumeration.json").read_text())
CERT = json.loads((R6C / "certificates.json").read_text())
B_CERT = json.loads((R6B / "certificates.json").read_text())
INSTANCES = ("darkly-16", "flatly-16", "lux-16")


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def points(path):
    return {tuple(v): tuple(w) for v, w in json.loads(Path(path).read_text())["points"]}


class Enumeration(unittest.TestCase):
    def test_r6b_evidence_preserved(self):
        for c in INSTANCES:
            x = ENUM["instances"][c]
            self.assertTrue(x["integrity"]["sha256_matches_r6b_certificate"])
            self.assertEqual(sha(ROOT / B_CERT["instances"][c]["state"]), B_CERT["instances"][c]["state_sha256"])   # R6B file unchanged
            self.assertEqual(x["start_copy_sha256"], B_CERT["instances"][c]["state_sha256"])                      # byte copy
            self.assertEqual(sha(R6C / "state" / f"{c}.start.json"), x["start_copy_sha256"])

    def test_vectors_and_witnesses_of_r6b_preserved(self):
        for c in INSTANCES:
            old, new = points(R6C / "state" / f"{c}.start.json"), points(ROOT / ENUM["instances"][c]["state"])
            self.assertTrue(set(old) <= set(new))
            self.assertTrue(all(new[v] == w for v, w in old.items()))
            self.assertTrue(ENUM["instances"][c]["r6b_vectors_and_witnesses_preserved"])

    def test_resume_not_restart_and_budget(self):
        self.assertLessEqual(ENUM["wall_s"], ENUM["budget_s"])
        self.assertEqual(ENUM["budget_s"], 1800.0)
        for c in INSTANCES:
            x = ENUM["instances"][c]
            self.assertEqual(x["before"]["points"], B_CERT["instances"][c]["vectors"])
            self.assertGreater(x["before"]["done_boxes"], 10000)       # reloaded the R6B box records, not an empty state
            self.assertTrue(x["slots"])
            self.assertEqual(x["complete"], x["after"]["pending"] == 0 and x["after"]["unresolved"] == 0)
        self.assertLessEqual(sum(s["used_s"] for c in INSTANCES for s in ENUM["instances"][c]["slots"]), ENUM["budget_s"])


class Certification(unittest.TestCase):
    def test_accounting_and_reuse_by_identity(self):
        for c in INSTANCES:
            x = CERT["instances"][c]
            i = x["individual_certification"]
            self.assertEqual(i["reused_by_identity"] + i["newly_checked"] + i["unchecked"], i["vectors"])
            self.assertEqual(len(i["unchecked_vectors"]), i["unchecked"])
            checked = {tuple(r["vector"]) for r in i["records"]}
            old = set(points(R6C / "state" / f"{c}.start.json"))
            self.assertFalse(checked & old, "an R6B-certified vector was rerun")
            self.assertGreaterEqual(i["reused_by_identity"], len(old))
            for r in i["records"]:
                if r["verified"]:
                    self.assertTrue(r["witness_verified"] and r["attained"] and r["nondominated_proven"])

    def test_global_query_and_labels(self):
        for c in INSTANCES:
            x = CERT["instances"][c]
            g = x["global_query"]
            self.assertEqual(x["independent_completeness"], g["status"] == "INFEASIBLE")
            if g["status"] == "CERTIFIED":
                self.assertFalse(g["counterexample_weakly_dominated_by_a_member"])
                self.assertIn("partial", x["label"])
            self.assertEqual(x["milp_checkpoint"]["complete"], ENUM["instances"][c]["complete"])
            self.assertEqual(x["state_sha256"], sha(ROOT / x["state"]))
            self.assertEqual(x["vectors"], ENUM["instances"][c]["after"]["points"])

    def test_budget(self):
        self.assertLessEqual(CERT["wall_s"], CERT["environment"]["budget_s"] + 2)


if __name__ == "__main__":
    unittest.main()
