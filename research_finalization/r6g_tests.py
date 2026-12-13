"""Focused tests for the R6G drivers (CP-SAT environment). Reads stored R6G results; no solver call."""
import hashlib
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
R6F, R6G = ROOT / "research_finalization" / "r6f", ROOT / "research_finalization" / "r6g"
F_CERT = json.loads((R6F / "certificates.json").read_text())["instances"]
CLOSE = json.loads((R6G / "closure.json").read_text())
REC = json.loads((R6G / "recovery.json").read_text())
MERGED = json.loads((R6G / "certificates.json").read_text())["instances"]


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def points(path):
    return {tuple(v): tuple(w) for v, w in json.loads(Path(path).read_text())["points"]}


class Closure(unittest.TestCase):
    def test_exactly_the_unchecked_vectors_were_checked(self):
        for c in ("darkly-16", "flatly-16"):
            old = F_CERT[c]["individual_certification"]
            todo = {tuple(v) for v in old["unchecked_vectors"]}
            got = {tuple(r["vector"]) for r in CLOSE["instances"][c]["records"]}
            self.assertEqual(todo, got)
            self.assertFalse(got & {tuple(r["vector"]) for r in old["records"]}, "a successful R6F check was rerun")
            s = CLOSE["instances"][c]["summary"]
            self.assertEqual((s["checked"], s["verified"], s["unchecked"]), (len(todo), len(todo), 0))
            self.assertEqual(s["dominated"] + s["unresolved"] + s["witness_failures"], 0)
            self.assertEqual(sha(ROOT / F_CERT[c]["state"]), F_CERT[c]["state_sha256"])      # R6F checkpoint untouched
        self.assertLessEqual(CLOSE["wall_s"], CLOSE["budget_s"])
        self.assertEqual(len(F_CERT["darkly-16"]["individual_certification"]["unchecked_vectors"]), 769)
        self.assertEqual(len(F_CERT["flatly-16"]["individual_certification"]["unchecked_vectors"]), 67)

    def test_merged_counts(self):
        for c in ("darkly-16", "flatly-16", "lux-16"):
            self.assertEqual(MERGED[c]["verified"] + MERGED[c]["unchecked"], MERGED[c]["vectors"])
        self.assertEqual(MERGED["flatly-16"]["verified"], MERGED["flatly-16"]["vectors"])
        self.assertEqual(MERGED["flatly-16"]["milp_checkpoint"]["complete"], False)    # historical label untouched
        self.assertIn("unresolved_box_inspection", MERGED["lux-16"])


class Recovery(unittest.TestCase):
    def test_isolated_copies_and_preservation(self):
        self.assertEqual(sha(R6G / "state" / "darkly-16.start.json"), F_CERT["darkly-16"]["state_sha256"])
        self.assertEqual(sha(ROOT / REC["state"]), REC["state_sha256"])
        old, new = points(R6G / "state" / "darkly-16.start.json"), points(ROOT / REC["state"])
        self.assertTrue(set(old) <= set(new) and all(new[v] == w for v, w in old.items()))
        self.assertTrue(REC["r6f_vectors_and_witnesses_preserved"])
        self.assertEqual({tuple(v) for v in REC["new_vectors"]}, set(new) - set(old))

    def test_six_boxes_resolved_by_original_bounds(self):
        boxes = [tuple(x["box"]) for x in REC["six_boxes"]]
        self.assertEqual(len(boxes), 6)
        self.assertEqual(sum(1 for x in REC["six_boxes"] if x["r6f_record"]["status"] == "UNRESOLVED"), 6)
        for x in REC["six_boxes"]:
            r = x["r6g_record"]
            self.assertEqual(r["status"], "CERTIFIED")
            b2, b3 = x["box"]
            self.assertTrue(r["vector"][1] <= b2 and r["vector"][2] <= b3)               # vector inside the original box
            if r["source"] == "solved":
                self.assertIn("['OPTIMAL', 'OPTIMAL', 'OPTIMAL']", r["notes"][0])        # every stage certified optimal
        for s in REC["recovery_steps"]:
            if s["source"] == "solved":
                self.assertIn("'OPTIMAL', 'OPTIMAL', 'OPTIMAL'", s["notes"][0])

    def test_budget_and_accounting(self):
        self.assertLessEqual(REC["wall_s"], REC["budget_s"])
        ic = REC["individual_certification"]
        self.assertEqual(ic["reused_by_identity"] + ic["newly_checked"] + ic["unchecked"], ic["vectors"])
        self.assertEqual(ic["vectors"], REC["after"]["points"])
        self.assertTrue(all(r["verified"] for r in ic["records"]))

    def test_label_follows_conditions(self):
        q, loo, ic = REC["global_query"], REC["leave_one_out"], REC["individual_certification"]
        complete = REC["label"].startswith("complete independently")
        self.assertEqual(complete, q["status"] == "INFEASIBLE" and ic["unchecked"] == 0 and ic["dominated"] == 0 and bool(loo and loo["pass"]))
        if q["status"] == "INFEASIBLE":
            self.assertIsNotNone(loo)                       # negative control run before the label
        self.assertEqual(REC["independent_completeness"], q["status"] == "INFEASIBLE")
        self.assertEqual(REC["complete_milp_checkpoint_flag"], REC["after"]["pending"] == 0 and REC["after"]["unresolved"] == 0)


if __name__ == "__main__":
    unittest.main()
