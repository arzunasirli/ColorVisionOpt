"""Focused tests for the R4 drivers (CP-SAT environment; reads stored R4 results, no solver call)."""
import hashlib
import json
import unittest
from pathlib import Path

from research_finalization import r4_certify as c4

ROOT = Path(__file__).resolve().parents[1]
R4 = ROOT / "research_finalization" / "r4"
CERT = json.loads((R4 / "certification.json").read_text())
HIST_SCRATCH = {"flatly-8": "5614020f8fd71280d95752557206c29875479faa4289ef5682e7fa6572c500bf",
                "lux-8": "049d109d08d0647db097268bf092bf5518ac28ca57703dd9748a022d6429363b"}
HIST_ACCEPTED = {"flatly-8": "10e134c8114b1d5580cdce33a957d4487bb9afd9bcce184e575f76250b142481",
                 "lux-8": "5ea708b4228fb841cd22acf8fd1a64cb9a2f3603a4ca36d2131f9028f39a5347"}


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


class R4Tests(unittest.TestCase):
    def test_label_rule(self):
        self.assertEqual(c4.front_label(True, "INFEASIBLE", True), "complete_independently_certified")
        self.assertEqual(c4.front_label(True, "UNCERTIFIED", True), "partial_certified")   # UNKNOWN never completes
        self.assertEqual(c4.front_label(True, None, True), "partial_certified")
        self.assertEqual(c4.front_label(False, "INFEASIBLE", True), "partial_certified")   # boxes remain
        self.assertEqual(c4.front_label(False, None, False), "uncertified")

    def test_historical_files_untouched(self):
        for cid in c4.INSTANCES:
            self.assertEqual(sha(R4 / "state" / f"{cid}.start.json"), HIST_SCRATCH[cid])
            self.assertEqual(sha(ROOT / "math7" / "state" / f"{cid}.json"), HIST_ACCEPTED[cid])

    def test_recovery_records(self):
        for cid in c4.INSTANCES:
            r = json.loads((R4 / f"{cid}_recovery.json").read_text())
            self.assertTrue(r["integrity"]["ok"])
            self.assertTrue(r["accepted_checkpoint_sha256_unchanged"])
            self.assertEqual(r["start_copy_sha256"], HIST_SCRATCH[cid])
            self.assertEqual(r["r4_state_sha256"], sha(R4 / "state" / f"{cid}.r4.json"))
            self.assertEqual(r["complete"], r["after"]["pending"] == 0 and r["after"]["unresolved"] == 0)

    def test_record_integrity(self):
        ri = json.loads((R4 / "record_integrity.json").read_text())
        for cid, r in ri.items():
            self.assertTrue(r["accepted_non_unresolved_records_byte_identical"], cid)
            self.assertEqual(r["reopened_now_certified_or_infeasible"] + r["reopened_still_unresolved"], r["accepted_unresolved_reopened"])
            self.assertEqual(r["accepted_finished_boxes"] - r["accepted_unresolved_reopened"], r["accepted_non_unresolved_records"])

    def test_certification_consistency(self):
        for cid, c in CERT["instances"].items():
            self.assertEqual(c["removed_vs_accepted"], 0)
            self.assertEqual(c["witness_changed_vs_accepted"], 0)
            self.assertEqual(c["removed_vs_start"], 0)
            # certification.json flag is False by design: accepted UNRESOLVED records were re-opened; see record_integrity.json
            self.assertTrue(c["mutually_nondominated"])
            self.assertEqual(c["added_checked"], c["added_vs_accepted"])
            self.assertEqual(c["final_points"], c["final_distinct"])
            self.assertEqual(c["state_sha256"], sha(R4 / "state" / f"{cid}.r4.json"))
            complete = c["pending_boxes"] == 0 and c["unresolved_boxes"] == 0
            if c["label"] == "complete_independently_certified":
                self.assertTrue(complete)
                self.assertEqual(c["completeness_query"]["status"], "INFEASIBLE")
            if not complete:
                self.assertFalse(c["completeness_query"]["attempted"])
                self.assertNotEqual(c["label"], "complete_independently_certified")
            for r in c["records"]:       # success is only a verified record
                if r["verified"]:
                    self.assertTrue(r["witness_verified"] and r["attained"] and r["nondominated_proven"])


if __name__ == "__main__":
    unittest.main()
