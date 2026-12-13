"""Focused tests for the R6F drivers (CP-SAT environment). Reads stored R6F results; no solver call."""
import hashlib
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
R6C, R6F = ROOT / "research_finalization" / "r6c", ROOT / "research_finalization" / "r6f"
ENUM = json.loads((R6F / "enumeration.json").read_text())
CERT = json.loads((R6F / "certificates.json").read_text())
C_CERT = json.loads((R6C / "certificates.json").read_text())
INSTANCES = ("darkly-16", "flatly-16", "lux-16")


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def points(path):
    return {tuple(v): tuple(w) for v, w in json.loads(Path(path).read_text())["points"]}


class Enumeration(unittest.TestCase):
    def test_r6c_evidence_preserved(self):
        for c in INSTANCES:
            x = ENUM["instances"][c]
            self.assertTrue(x["integrity"]["sha256_matches_r6c_certificate"])
            self.assertTrue(x["integrity"]["counts_match_r6c_certificate"])
            self.assertEqual(sha(ROOT / C_CERT["instances"][c]["state"]), C_CERT["instances"][c]["state_sha256"])   # R6C file unchanged
            self.assertEqual(x["start_copy_sha256"], C_CERT["instances"][c]["state_sha256"])                        # byte copy
            self.assertEqual(sha(R6F / "state" / f"{c}.start.json"), x["start_copy_sha256"])
            self.assertEqual(sha(ROOT / x["state"]), x["state_sha256"])

    def test_vectors_and_witnesses_preserved(self):
        for c in INSTANCES:
            old, new = points(R6F / "state" / f"{c}.start.json"), points(ROOT / ENUM["instances"][c]["state"])
            self.assertEqual(len(old), C_CERT["instances"][c]["vectors"])
            self.assertTrue(set(old) <= set(new))
            self.assertTrue(all(new[v] == w for v, w in old.items()))
            self.assertTrue(ENUM["instances"][c]["r6c_vectors_and_witnesses_preserved"])

    def test_resume_not_restart_and_budget(self):
        self.assertLessEqual(ENUM["wall_s"], ENUM["budget_s"] + 1)
        self.assertEqual(ENUM["budget_s"], 1800.0)
        self.assertLessEqual(sum(s["used_s"] for c in INSTANCES for s in ENUM["instances"][c]["slots"]), ENUM["budget_s"])
        firsts = [ENUM["instances"][c]["slots"][0] for c in INSTANCES]
        self.assertTrue(all(f["points_before"] == C_CERT["instances"][c]["vectors"] for f, c in zip(firsts, INSTANCES)))
        for c in INSTANCES:
            x = ENUM["instances"][c]
            self.assertGreater(x["before"]["done_boxes"], 10000)       # reloaded the R6C box records, not an empty state
            self.assertTrue(x["slots"], "every instance had an execution opportunity")
            self.assertEqual(x["complete"], x["after"]["pending"] == 0 and x["after"]["unresolved"] == 0)

    def test_slot_accounting(self):
        for c in INSTANCES:
            x = ENUM["instances"][c]
            sl = x["slots"]
            self.assertEqual(sl[0]["points_before"], x["before"]["points"])
            self.assertEqual(sl[-1]["points_after"], x["after"]["points"])
            for a, b in zip(sl, sl[1:]):
                self.assertEqual(a["points_after"], b["points_before"])
                self.assertEqual(a["pending_after"], b["pending_before"])
            for k in ("box_solves", "solver_calls", "inherited", "inherited_infeasible"):
                self.assertEqual(sum(s[k] for s in sl), x["after"][k] - x["before"][k])
            for s in sl:
                self.assertAlmostEqual(s["solver_time_s"] + s["non_solver_time_s"], s["used_s"], delta=0.02)
                self.assertLessEqual(s["checkpoint_save_s"], s["non_solver_time_s"] + 0.02)


class Certification(unittest.TestCase):
    def test_accounting_and_reuse_by_identity(self):
        for c in INSTANCES:
            x = CERT["instances"][c]
            i = x["individual_certification"]
            self.assertEqual(i["reused_by_identity"] + i["newly_checked"] + i["unchecked"], i["vectors"])
            self.assertEqual(len(i["unchecked_vectors"]), i["unchecked"])
            checked = {tuple(r["vector"]) for r in i["records"]}
            self.assertFalse(checked & set(points(R6F / "state" / f"{c}.start.json")), "an R6C-certified vector was rerun")
            self.assertTrue(all(r["verified"] for r in i["records"] if not r["unresolved"] and not r.get("dominated")))
            self.assertEqual(x["vectors"], len(ENUM["instances"][c] and points(ROOT / ENUM["instances"][c]["state"])))
            self.assertEqual(x["state_sha256"], ENUM["instances"][c]["state_sha256"])

    def test_labels_follow_the_query(self):
        for c in INSTANCES:
            x = CERT["instances"][c]
            q, lab = x["global_query"], x["label"]
            if q["status"] == "INFEASIBLE":
                self.assertTrue(x["independent_completeness"])
                self.assertIn("leave_one_out", x)                        # negative control run before any complete label
                if lab.startswith("complete independently"):
                    self.assertTrue(x["leave_one_out"]["pass"])
                    self.assertEqual(x["individual_certification"]["verified_total"], x["vectors"])
            else:
                self.assertFalse(x["independent_completeness"])
                self.assertNotIn("complete", lab.replace("completeness unverified", "").replace("incomplete", ""))
            if q["status"] == "CERTIFIED":
                self.assertIs(q["counterexample_weakly_dominated_by_a_member"], False)
        self.assertLessEqual(CERT["wall_s"], CERT["environment"]["budget_s"] + 1)

    def test_checkpoints_not_relabelled(self):
        for c in INSTANCES:
            st = json.loads((ROOT / ENUM["instances"][c]["state"]).read_text())
            self.assertEqual(len(st["pending"]) == 0 and not any(r["status"] == "UNRESOLVED" for _, r in st["done"]),
                             ENUM["instances"][c]["complete"])


if __name__ == "__main__":
    unittest.main()
