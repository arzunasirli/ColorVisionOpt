"""Focused tests for the R6H drivers (CP-SAT environment). Reads stored R6H results; no solver call."""
import hashlib
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
R6F, R6G, R6H = (ROOT / "research_finalization" / d for d in ("r6f", "r6g", "r6h"))
ENUM = json.loads((R6H / "enumeration.json").read_text())
CERT = json.loads((R6H / "certificates.json").read_text())
CMP = json.loads((R6H / "darkly16_comparison.json").read_text())
G = json.loads((R6G / "certificates.json").read_text())["instances"]
F_ENUM = json.loads((R6F / "enumeration.json").read_text())["instances"]
INSTANCES = ("flatly-16", "lux-16")


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def points(path):
    return {tuple(v): tuple(w) for v, w in json.loads(Path(path).read_text())["points"]}


class Enumeration(unittest.TestCase):
    def test_start_state_and_preservation(self):
        for c in INSTANCES:
            x = ENUM["instances"][c]
            self.assertTrue(x["integrity"]["matches_r6f_certificate"] and x["integrity"]["matches_r6g_merged_record"])
            self.assertEqual(sha(ROOT / F_ENUM[c]["state"]), F_ENUM[c]["state_sha256"])          # R6F checkpoint untouched
            self.assertEqual(sha(R6H / "state" / f"{c}.start.json"), F_ENUM[c]["state_sha256"])  # byte copy
            self.assertEqual(sha(ROOT / x["state"]), x["state_sha256"])
            old, new = points(R6H / "state" / f"{c}.start.json"), points(ROOT / x["state"])
            self.assertEqual(len(old), G[c]["vectors"])
            self.assertTrue(set(old) <= set(new) and all(new[v] == w for v, w in old.items()))
            self.assertTrue(x["r6f_vectors_and_witnesses_preserved"])

    def test_lux_unresolved_box_recovered_by_original_bounds(self):
        r = ENUM["instances"]["lux-16"]["requeued_unresolved"]
        self.assertEqual([x["box"] for x in r], [[18841445, 68130]])
        self.assertEqual(r[0]["r6f_record"]["status"], "UNRESOLVED")
        rec = r[0]["r6h_record"]
        self.assertEqual(rec["status"], "CERTIFIED")
        self.assertTrue(rec["vector"][1] <= 18841445 and rec["vector"][2] <= 68130)
        self.assertIn("'OPTIMAL', 'OPTIMAL', 'OPTIMAL'", rec["notes"][0])
        self.assertEqual(ENUM["instances"]["flatly-16"]["requeued_unresolved"], [])

    def test_budget_and_slot_accounting(self):
        self.assertLessEqual(ENUM["wall_s"] + ENUM["probe_s_deducted"], ENUM["pool_s"])
        self.assertLessEqual(sum(s["used_s"] for c in INSTANCES for s in ENUM["instances"][c]["slots"]), ENUM["budget_s"])
        for c in INSTANCES:
            x = ENUM["instances"][c]
            sl = x["slots"]
            self.assertTrue(len(sl) >= 2, "every instance had execution opportunities")
            self.assertEqual(sl[0]["points_before"], x["before"]["points"])
            self.assertEqual(sl[-1]["points_after"], x["after"]["points"])
            for a, b in zip(sl, sl[1:]):
                self.assertEqual((a["points_after"], a["pending_after"]), (b["points_before"], b["pending_before"]))
            for k in ("box_solves", "solver_calls", "inherited", "inherited_infeasible"):
                self.assertEqual(sum(s[k] for s in sl), x["after"][k] - x["before"][k])
            for s in sl:
                self.assertAlmostEqual(s["solver_time_s"] + s["non_solver_time_s"], s["used_s"], delta=0.02)
            self.assertEqual(x["complete"], x["after"]["pending"] == 0 and x["after"]["unresolved"] == 0)


class Certification(unittest.TestCase):
    def test_accounting_and_reuse_by_identity(self):
        self.assertLessEqual(CERT["wall_s"], CERT["environment"]["budget_s"])
        prior = set()
        for rel in ("r6g/closure.json", "r6f/certificates.json"):
            d = json.loads((ROOT / "research_finalization" / rel).read_text())
            for c in INSTANCES:
                node = d["instances"].get(c, {})
                recs = node.get("records") or node.get("individual_certification", {}).get("records", [])
                prior |= {(c, tuple(r["vector"])) for r in recs if r.get("verified")}
        for c in INSTANCES:
            x = CERT["instances"][c]
            i = x["individual_certification"]
            self.assertEqual(i["reused_by_identity"] + i["newly_checked"] + i["unchecked"], i["vectors"])
            self.assertEqual(len(i["unchecked_vectors"]), i["unchecked"])
            self.assertEqual(i["verified_total"], i["reused_by_identity"] + i["newly_verified"])
            checked = {(c, tuple(r["vector"])) for r in i["records"]}
            self.assertFalse(checked & prior, "a previously verified vector was rerun")
            self.assertEqual(x["vectors"], len(points(ROOT / ENUM["instances"][c]["state"])))
            self.assertEqual(x["state_sha256"], ENUM["instances"][c]["state_sha256"])

    def test_labels_and_flags_separate(self):
        for c in INSTANCES:
            x = CERT["instances"][c]
            q = x["global_query"]
            self.assertEqual(x["independent_completeness"], q["status"] == "INFEASIBLE")
            if q["status"] == "INFEASIBLE":
                self.assertIn("leave_one_out", x)
            else:
                self.assertFalse(x["label"].startswith("complete"))
            if q["status"] == "CERTIFIED":
                self.assertIs(q["counterexample_weakly_dominated_by_a_member"], False)
            self.assertEqual(x["milp_checkpoint"]["complete"], ENUM["instances"][c]["complete"])


class Comparison(unittest.TestCase):
    def test_darkly_only_exact_percentages(self):
        self.assertEqual(CMP["exact_front"]["vectors"], 3990)
        self.assertEqual(CMP["exact_front"]["vectors"], CERT_DARKLY())
        for k, reps in (("coarse", 5), ("medium", 7), ("fine", 39)):
            self.assertEqual(CMP["epsilon_covers"][k]["representatives"], reps)
            self.assertAlmostEqual(CMP["epsilon_covers"][k]["compression_ratio_exact_over_reps"], 3990 / reps, places=1)
        self.assertEqual(CMP["nsga2"]["archive_vectors_not_weakly_dominated_by_exact_front"], 0)
        self.assertEqual(len(CMP["nsga2"]["runs"]), 10)
        self.assertEqual(set(CMP["k8_vs_k16"]), {"darkly", "flatly", "lux"})
        self.assertNotIn("ratio", CMP["k8_vs_k16"]["flatly"])
        self.assertNotIn("ratio", CMP["k8_vs_k16"]["lux"])
        self.assertNotIn("flatly-16", CMP["nsga2"])


def CERT_DARKLY():
    return G["darkly-16"]["vectors"]


if __name__ == "__main__":
    unittest.main()
