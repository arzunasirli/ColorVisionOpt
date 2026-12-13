"""Focused tests for the R6I closure (CP-SAT environment). Reads stored results; no solver call."""
import hashlib
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
R6H, R6I = ROOT / "research_finalization" / "r6h", ROOT / "research_finalization" / "r6i"
H = json.loads((R6H / "certificates.json").read_text())["instances"]
HE = json.loads((R6H / "enumeration.json").read_text())["instances"]
CLOSE = json.loads((R6I / "closure.json").read_text())
MERGED = json.loads((R6I / "certificates.json").read_text())["instances"]


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


class Closure(unittest.TestCase):
    def test_exactly_the_460_unchecked_vectors(self):
        old = H["flatly-16"]["individual_certification"]
        todo = {tuple(v) for v in old["unchecked_vectors"]}
        got = {tuple(r["vector"]) for r in CLOSE["records"]}
        self.assertEqual((len(todo), got), (460, todo))
        self.assertFalse(got & {tuple(r["vector"]) for r in old["records"]}, "a verified record was rerun")
        s = CLOSE["summary"]
        self.assertEqual((s["checked"], s["verified"], s["unchecked"], s["dominated"], s["unresolved"], s["witness_failures"]), (460, 460, 0, 0, 0, 0))
        self.assertTrue(all(r["verified"] and r["witness_verified"] and r["attained"] and r["nondominated_proven"] for r in CLOSE["records"]))
        self.assertLessEqual(CLOSE["wall_s"], CLOSE["budget_s"])

    def test_checkpoints_and_history_untouched(self):
        for c in ("flatly-16", "lux-16"):
            self.assertEqual(sha(ROOT / HE[c]["state"]), HE[c]["state_sha256"])
            self.assertEqual(MERGED[c]["state_sha256"], HE[c]["state_sha256"])
        self.assertEqual(CLOSE["r6h_state_sha256"], HE["flatly-16"]["state_sha256"])
        self.assertEqual(H["flatly-16"]["individual_certification"]["unchecked"], 460)    # R6H receipt still says 460

    def test_final_adopted_sets(self):
        want = {"darkly-16": (3990, "INFEASIBLE", True), "flatly-16": (5303, "CERTIFIED", False), "lux-16": (3173, "CERTIFIED", False)}
        for c, (n, q, complete) in want.items():
            m = MERGED[c]
            self.assertEqual((m["vectors"], m["verified"], m["unchecked"]), (n, n, 0))
            gq = m["global_query"]
            self.assertEqual(gq if isinstance(gq, str) else gq["status"], q)
            self.assertEqual(m["label"].startswith("complete"), complete)
        for c in ("flatly-16", "lux-16"):                                                   # counterexamples preserved, verified
            self.assertEqual(MERGED[c]["global_query"]["counterexample"], H[c]["global_query"]["counterexample"])
            self.assertIs(MERGED[c]["global_query"]["counterexample_weakly_dominated_by_a_member"], False)
            self.assertFalse(MERGED[c]["independent_completeness"])
            self.assertFalse(MERGED[c]["milp_checkpoint"]["complete"])
        self.assertTrue(MERGED["darkly-16"]["leave_one_out_pass"])


if __name__ == "__main__":
    unittest.main()
