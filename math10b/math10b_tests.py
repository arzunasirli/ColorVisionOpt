"""Focused tests for Math 10B.

    PYTHONPATH=src .venv/bin/python -B -m unittest math10b.math10b_tests -v
"""

from __future__ import annotations

import csv
import json
import unittest

from benchmarks import common
from math10 import eps_pareto as ep
from math10 import run_math10 as r10
from math10b import recover as rb
from math7 import pareto_boxes as pb
from triobjective import run_math5 as m5


def read_csv(name):
    with (rb.RES / name).open(newline="") as handle:
        return list(csv.DictReader(handle))


class Diagnostics(unittest.TestCase):
    def test_every_backend_certifies_the_same_verified_vector(self):
        diag = json.loads((rb.RES / "diagnostics.json").read_text())
        self.assertEqual(len(diag), 4)
        for key, d in diag.items():
            replays = [r for r in d["replay"] if r.get("status") != "NOT_RUN"]
            self.assertTrue(all(r["certified"] for r in replays), key)
            vectors = {tuple(r["vector"]) for r in replays}
            self.assertEqual(len(vectors), 1, key)
            run_id, box = key.split(":")
            b2, b3 = json.loads(box)
            v = vectors.pop()
            self.assertLessEqual(v[1], b2)
            self.assertLessEqual(v[2], b3)

    def test_unresolved_boxes_were_the_last_box_of_their_original_run(self):
        for cid, tname in rb.RUNS:
            st = json.loads((r10.STATE / f"{cid}-{tname}.json").read_text())
            solved = [r for _, r in st["done"] if r.get("source") == "solved"]
            self.assertEqual(solved[-1]["status"], pb.UNRESOLVED)
            self.assertEqual(sum(r["status"] == pb.UNRESOLVED for r in solved), 1)


class Recovery(unittest.TestCase):
    def test_originals_unchanged_and_recovery_extends_them(self):
        meta = json.loads((rb.RES / "meta.json").read_text())
        for path, digest in meta["inputs_sha256"].items():
            self.assertEqual(m5.sha256(common.ROOT / path), digest, path)
        self.assertLessEqual(meta["experiment_wall_s"], rb.BUDGET)
        for cid, tname in rb.RUNS:
            orig = json.loads((r10.STATE / f"{cid}-{tname}.json").read_text())
            rec = json.loads((rb.STATE / f"{cid}-{tname}.recovery.json").read_text())
            self.assertTrue({tuple(v) for v, _ in orig["points"]} <= {tuple(v) for v, _ in rec["points"]})

    def test_representatives_reverified_and_nondominated(self):
        for cid, tname in rb.RUNS:
            case, inst, alpha, held = common.instance(cid)
            rec = json.loads((rb.STATE / f"{cid}-{tname}.recovery.json").read_text())
            vecs = [tuple(v) for v, _ in rec["points"]]
            self.assertFalse(any(m5.dominates(u, v) for u in vecs for v in vecs))
            for v, ids in rec["points"]:
                self.assertEqual(m5.vec(m5.verify(case, inst, alpha, held, tuple(ids), tuple(v))), tuple(v))

    def test_coverage_claims_and_residual_regions(self):
        for row in read_csv("recovery_runs.csv"):
            cid, tname = row["instance"], row["tolerance"]
            rec = json.loads((rb.STATE / f"{cid}-{tname}.recovery.json").read_text())
            e = ep.EpsEnumerator(lambda *a: None, 0, 0, rec)
            complete = e.complete()
            self.assertEqual(row["certified_complete_coverage"], str(complete))
            self.assertEqual(complete, not rec["pending"] and not any(r["status"] == pb.UNRESOLVED for _, r in rec["done"]))
            refs, _ = r10.references(cid)
            known = set(refs["phase4c_reference"]) | set(refs["math5_sampled"])
            lv, tol = r10.levels_raw(cid), ep.tolerance(tname)
            open_boxes = [tuple(b) for b in rec["pending"]] + e.unresolved()
            for n in known:
                if not any(ep.covers(tuple(r), n, lv, tol) for r in e.points):
                    self.assertFalse(complete)
                    self.assertTrue(any(pb.contains(b, n) for b in open_boxes), (cid, tname, n))
        coarse = [r for r in read_csv("recovery_runs.csv") if r["tolerance"] == "coarse"]
        self.assertTrue(all(r["certified_complete_coverage"] == "True" for r in coarse))


if __name__ == "__main__":
    unittest.main()
