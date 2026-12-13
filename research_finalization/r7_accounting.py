"""R7 evidence accounting: recompute every adopted count from the stored machine-readable artifacts.

    python3 research_finalization/r7_accounting.py            # writes research_finalization/r7/accounting.json
                                                              # and paper/evidence/tables/final_results.csv
    python3 research_finalization/r7_accounting.py --check    # also asserts the adopted counts and scans the paper-facing docs

Standard library only. It runs no solver, reads checkpoints and certificates, and writes only the two files above.
A "record" is one stored individual-vector verification (witness through two evaluators, CP-SAT attainability, CP-SAT
nondominance). Historical Math 13 records are counted as the stored set members it examined (the C04 convention of
count_unique_vectors.py). A reuse-by-identity event is NOT a record. Superseded continuation states are never summed: every
phase contributes only the records it newly executed, and unique pairs are distinct (instance, objective vector).
"""

import argparse
import csv
import hashlib
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RF = ROOT / "research_finalization"


def J(p):
    return json.loads((ROOT / p).read_text())


def sha(p):
    return hashlib.sha256((ROOT / p).read_bytes()).hexdigest()


def pts(p):
    return [tuple(v) for v, _ in J(p)["points"]]


def state_info(p):
    d = J(p)
    return {"points": len(d["points"]), "distinct": len({tuple(v) for v, _ in d["points"]}),
            "pending": len(d.get("pending", [])),
            # unresolved boxes are `done` records with status UNRESOLVED (states have no "unresolved" key; fixed at final review)
            "unresolved": sum(1 for _, rec in d.get("done", []) if rec.get("status") == "UNRESOLVED")}


# --------------------------------------------------------------------------- verification records
def verified(rec):
    return bool(rec.get("witness_verified", True)) and bool(rec.get("attained", True)) and not rec.get("dominated", False) \
        and bool(rec.get("nondominated_proven", True)) and not rec.get("unresolved", False)


def records():
    """Chronological list of (phase, instance, vector, verified) for every stored individual-vector record."""
    out = []
    hist = []
    for cid, f in (("flatly-8", "flatly-8.json"), ("lux-8", "lux-8.json"), ("darkly-8", "darkly-8.followup.json")):
        hist += [(cid, v) for v in pts(f"math7/state/{f}")]
    for p in sorted((ROOT / "math10/state").glob("*.json")):
        hist += [(p.stem.rsplit("-", 1)[0], v) for v in pts(str(p.relative_to(ROOT)))]
    out += [("Math13 (historical)", c, v, True) for c, v in hist]

    r1 = J("research_finalization/results/results.json")["added_representatives"]
    for key, d in r1.items():
        cid = key.rsplit("-", 1)[0]
        out += [("R1", cid, tuple(r["vector"]), verified(r)) for r in d["records"]]
    for cid in ("flatly-8", "lux-8"):
        out += [("R4", cid, tuple(r["vector"]), verified(r)) for r in J("research_finalization/r4/certification.json")["instances"][cid]["records"]]
    r5 = J("research_finalization/r5/certificates/certificates.json")["covers"]
    for cid in ("flatly-16", "lux-16"):
        out += [("R5", cid, tuple(r["vector"]), verified(r)) for r in r5[cid]["added_representatives"]["records"]]
    r6a = J("research_finalization/r6a/certificates_final.json")["covers"]
    for cid in ("darkly-16", "flatly-16", "lux-16"):
        out += [("R6A", cid, tuple(r["vector"]), verified(r)) for r in r6a[cid]["representative_checks"]["records"]]
    for ph, path in (("R6B", "r6b"), ("R6C", "r6c"), ("R6F", "r6f")):
        d = J(f"research_finalization/{path}/certificates.json")["instances"]
        for cid in ("darkly-16", "flatly-16", "lux-16"):
            out += [(ph, cid, tuple(r["vector"]), verified(r)) for r in d[cid]["individual_certification"]["records"]]
    g = J("research_finalization/r6g/closure.json")["instances"]
    for cid in ("darkly-16", "flatly-16"):
        out += [("R6G", cid, tuple(r["vector"]), verified(r)) for r in g[cid]["records"]]
    out += [("R6G", "darkly-16", tuple(r["vector"]), verified(r)) for r in J("research_finalization/r6g/recovery.json")["individual_certification"]["records"]]
    h = J("research_finalization/r6h/certificates.json")["instances"]
    for cid in ("flatly-16", "lux-16"):
        out += [("R6H", cid, tuple(r["vector"]), verified(r)) for r in h[cid]["individual_certification"]["records"]]
    out += [("R6I", "flatly-16", tuple(r["vector"]), verified(r)) for r in J("research_finalization/r6i/closure.json")["records"]]
    return out


PHASES = ["Math13 (historical)", "R1", "R4", "R5", "R6A", "R6B", "R6C", "R6F", "R6G", "R6H", "R6I"]

# --------------------------------------------------------------------------- final adopted exact fronts
FRONTS = [  # id, state, global-query source, label
    ("flatly-8", "research_finalization/r4/state/flatly-8.r4.json"),
    ("darkly-8", "math7/state/darkly-8.followup.json"),
    ("lux-8", "research_finalization/r4/state/lux-8.r4.json"),
    ("flatly-16", "research_finalization/r6h/state/flatly-16.r6h.json"),
    ("darkly-16", "research_finalization/r6g/state/darkly-16.r6g.json"),
    ("lux-16", "research_finalization/r6h/state/lux-16.r6h.json"),
]


def front_rows(recs):
    ver = defaultdict(dict)  # instance -> vector -> earliest verifying phase
    for ph, c, v, ok in recs:
        if ok:
            ver[c].setdefault(v, ph)
    r6 = J("research_finalization/r6/completeness.json")["instances"]
    r6i = J("research_finalization/r6i/certificates.json")["instances"]
    rows = []
    for cid, st in FRONTS:
        info = state_info(st)
        vecs = {tuple(v) for v, _ in J(st)["points"]}
        by_phase = defaultdict(int)
        for v in vecs:
            by_phase[ver[cid].get(v, "UNVERIFIED")] += 1
        if cid in r6:
            g, comp = r6[cid]["global_query"]["status"], True
            cx = None
        elif cid == "darkly-8":
            g, comp, cx = "INFEASIBLE (Math 13 covering query)", True, None
        else:
            q = r6i[cid]["global_query"]
            if cid == "darkly-16":
                g, comp, cx = "INFEASIBLE (R6G)", True, None
            else:
                g, comp, cx = f"counterexample verified ({q['status']})", False, q["counterexample"]
        rows.append({"instance": cid, "K": int(cid.split("-")[1]), "state": st, "state_sha256": sha(st), **info,
                     "verified_vectors": sum(c for p, c in by_phase.items() if p != "UNVERIFIED"),
                     "unverified_vectors": by_phase.get("UNVERIFIED", 0),
                     "certifying_phase_of_final_vectors": dict(sorted(by_phase.items())),
                     "global_query": g, "independently_complete": comp, "counterexample_f1_f2_f3": cx,
                     "label": "complete independently certified (encoded Pareto)" if comp else "certified partial front (lower bound)"})
    return rows


# --------------------------------------------------------------------------- epsilon covers
COVER_STATES = {
    ("flatly-8", "coarse"): "math10/state/flatly-8-coarse.json", ("flatly-8", "medium"): "math10/state/flatly-8-medium.json",
    ("flatly-8", "fine"): "math10/state/flatly-8-fine.json", ("darkly-8", "coarse"): "math10/state/darkly-8-coarse.json",
    ("darkly-8", "medium"): "math10/state/darkly-8-medium.json", ("darkly-8", "fine"): "math10/state/darkly-8-fine.json",
    ("lux-8", "coarse"): "math10/state/lux-8-coarse.json", ("lux-8", "medium"): "math10/state/lux-8-medium.json",
    ("lux-8", "fine"): "math10/state/lux-8-fine.json",
    ("flatly-16", "coarse"): "math10b/state/flatly-16-coarse.recovery.json",
    ("flatly-16", "medium"): "research_finalization/r5/state/flatly-16-medium.recovery.json",
    ("flatly-16", "fine"): "research_finalization/r6a/state/flatly-16-fine.json",
    ("darkly-16", "coarse"): "math10/state/darkly-16-coarse.json", ("darkly-16", "medium"): "math10/state/darkly-16-medium.json",
    ("darkly-16", "fine"): "research_finalization/r6a/state/darkly-16-fine.json",
    ("lux-16", "coarse"): "math10b/state/lux-16-coarse.recovery.json",
    ("lux-16", "medium"): "research_finalization/r5/state/lux-16-medium.recovery.json",
    ("lux-16", "fine"): "research_finalization/r6a/state/lux-16-fine.json",
}


def cover_rows(recs=None):
    ver = defaultdict(set)
    for ph, c, v, ok in (recs or []):
        if ok:
            ver[c].add(v)
    m13 = {(c["instance"], c["tolerance"]): c for c in J("math13b/results/coverage_results.json")["covers"]}
    r5 = J("research_finalization/r5/certificates/certificates.json")["covers"]
    r5ref = J("research_finalization/r5/certificates/lux-16_raw_refinement.json")
    r6a = J("research_finalization/r6a/certificates_final.json")["covers"]
    rows = []
    for (cid, tol), st in COVER_STATES.items():
        info = state_info(st)
        if (cid, tol) in m13:
            c = m13[(cid, tol)]
            enc, raw, kind, excl, src = c["encoded"]["verdict"], c["raw_exact_eps"]["verdict"], "standard", 0, "math13b/results/coverage_results.json"
            assert c["representatives"] == info["points"], (cid, tol)
        elif (cid, tol) == ("flatly-16", "medium"):
            c = r5[cid]["coverage"]
            enc, raw, kind, excl, src = c["encoded"]["verdict"], c["raw_exact_eps"]["verdict"], "standard", 0, "research_finalization/r5/certificates/certificates.json"
        elif (cid, tol) == ("lux-16", "medium"):
            c = r5[cid]["coverage"]
            enc, kind, excl, src = c["encoded"]["verdict"], "refined", r5ref["exclusions"], "research_finalization/r5/certificates/lux-16_raw_refinement.json"
            raw = r5ref["verdict"]
        else:
            c = r6a[cid]
            enc, kind, excl, src = c["coverage"]["encoded"]["verdict"], "refined", c["raw_refinement"]["exclusions"], "research_finalization/r6a/certificates_final.json"
            raw = c["raw_refinement"]["verdict"]
        ok = enc == "CERTIFIED_COVERED" and raw in ("CERTIFIED_COVERED", "CERTIFIED_COVERED_WITH_EXCLUSIONS")
        rows.append({"instance": cid, "K": int(cid.split("-")[1]), "tolerance": tol, "state": st, "state_sha256": sha(st), "representatives": info["points"],
                     "pending": info["pending"], "unresolved": info["unresolved"], "encoded_coverage": enc, "raw_coverage": raw,
                     "raw_certificate_kind": kind, "verified_exclusions": excl,
                     "representatives_individually_verified": sum(1 for v in pts(st) if v in ver[cid]), "certificate_source": src, "certified": ok})
    return rows


# --------------------------------------------------------------------------- comparisons and indexed enumerator
def comparisons(fronts, covers_list):
    n = {f["instance"]: f["points"] for f in fronts}
    covers = {(c["instance"], c["tolerance"]): c["representatives"] for c in covers_list}
    comp = {}
    for cid in ("flatly-8", "darkly-8", "lux-8", "darkly-16"):
        comp[cid] = {t: round(n[cid] / covers[(cid, t)], 2) for t in ("coarse", "medium", "fine")}
    d16 = J("research_finalization/r6h/darkly16_comparison.json")
    ns = J("research_finalization/r6/nsga2_exact_reference.json")
    exact = {}
    for cid in ("darkly-8", "flatly-8", "lux-8"):
        m = ns[cid]["nsga2_median"]
        exact[cid] = {"exact_vectors": ns[cid]["exact_front_vectors"], "median": m, "exact_hv": ns[cid]["exact_front_hv"]}
    exact["darkly-16"] = {"exact_vectors": d16["exact_front"]["vectors"], "median": d16["nsga2"]["median"],
                          "exact_hv": d16["nsga2"]["exact_front_hv"], "exact_outside_hv_box": d16["nsga2"]["exact_outside_hv_box"]}
    return {"epsilon_cover_compression_exact_over_representatives": comp, "nsga2_vs_complete_exact_fronts": exact,
            "darkly_k8_to_k16_growth": round(n["darkly-16"] / n["darkly-8"], 2),
            "incomplete_front_lower_bounds_no_ratios": {"flatly-16": n["flatly-16"], "lux-16": n["lux-16"]}}


def indexed():
    v = J("research_finalization/r6e/validation.json")
    b = J("research_finalization/r6e/benchmark.json")
    return {"validation_mismatches_total": v["mismatches_total"], "validation_instances": list(v["instances"].keys()), "benchmark_instances": list(b["instances"].keys())}


# --------------------------------------------------------------------------- accounting
def accounting(recs, fronts):
    by = defaultdict(list)
    for ph, c, v, ok in recs:
        by[ph].append((c, v, ok))
    per_phase = {ph: {"records": len(by[ph]), "verified": sum(1 for _, _, ok in by[ph] if ok),
                      "unique_pairs": len({(c, v) for c, v, _ in by[ph]})} for ph in PHASES}
    uniq = {(c, v) for _, c, v, ok in recs if ok}
    on_final = {(f["instance"], tuple(v)) for f in fronts for v, _ in J(f["state"])["points"]}
    reuse = {}
    for ph, path in (("R6B", "r6b"), ("R6C", "r6c"), ("R6F", "r6f")):
        d = J(f"research_finalization/{path}/certificates.json")["instances"]
        reuse[ph] = {c: {"reused_by_identity": d[c]["individual_certification"]["reused_by_identity"],
                         "newly_checked": d[c]["individual_certification"]["newly_checked"]} for c in d}
    d = J("research_finalization/r6h/certificates.json")["instances"]
    reuse["R6H"] = {c: {"reused_by_identity": d[c]["individual_certification"]["reused_by_identity"],
                        "newly_checked": d[c]["individual_certification"]["newly_checked"]} for c in d}
    reuse["R6G"] = {"darkly-16": {"reused_by_identity": 3989, "newly_checked": 769 + 1,
                                  "note": "769 closure + 1 recovery vector; 3,989 reused (R6G report, recovery.json)"},
                    "flatly-16": {"newly_checked": 67}}
    reuse["R6I"] = {"flatly-16": {"newly_checked": 460, "reused_by_identity": 4843}}
    r6i1 = (RF / "r6i/closure.attempt1.stdout").read_text()
    return {
        "per_phase": per_phase,
        "verification_records_total": len(recs),
        "verification_records_verified": sum(1 for r in recs if r[3]),
        "unique_instance_vector_pairs_verified": len(uniq),
        "unique_pairs_by_instance": {c: sum(1 for k in uniq if k[0] == c) for c in sorted({k[0] for k in uniq})},
        "unique_pairs_on_final_adopted_fronts": len(uniq & on_final),
        "unique_verified_pairs_not_on_final_adopted_fronts": len(uniq - on_final),
        "final_adopted_vectors": sum(f["points"] for f in fronts),
        "final_adopted_vectors_verified": sum(f["verified_vectors"] for f in fronts),
        "final_adopted_vectors_by_certifying_phase": {ph: sum(f["certifying_phase_of_final_vectors"].get(ph, 0) for f in fronts) for ph in PHASES},
        "reuse_by_identity_events_as_stored_in_certificates_not_records": reuse,
        "r6i_attempt1_output_kept_not_counted": {"file": "research_finalization/r6i/closure.attempt1.stdout", "bytes": len(r6i1),
                                                 "results_lost_to_merge_bug": True, "counts_toward_records": 0},
        "notes": ["Records are summed per phase over newly executed individual checks only; continuation states that supersede one another are not summed.",
                  "R6I attempt 1 produced no stored record (results lost); the 460 records are from the approved rerun.",
                  "Math 13 records are the stored set members it examined (C04 convention); they are not stored per vector in a record list."],
    }


def claim_count():
    return len(list(csv.DictReader((ROOT / "paper/evidence/CLAIM_LEDGER.csv").open())))


# --------------------------------------------------------------------------- outputs
TABLE_COLS = ["row_type", "instance", "K", "set", "size", "pending_boxes", "unresolved_boxes", "completeness_or_coverage_status",
              "raw_certificate_kind", "individually_verified", "compression_exact_over_reps", "state_path", "state_sha256"]


def table(fronts, covers, comp):
    rows = []
    for f in fronts:
        rows.append({"row_type": "exact_front", "instance": f["instance"], "K": f["K"], "set": "exact encoded Pareto set", "size": f["points"],
                     "pending_boxes": f["pending"], "unresolved_boxes": f["unresolved"],
                     "completeness_or_coverage_status": ("COMPLETE, independently certified (encoded)" + (
                                                          f"; MILP checkpoint keeps {f['unresolved']} historical UNRESOLVED boxes, completeness rests on the CP-SAT global query"
                                                          if f["unresolved"] else "") if f["independently_complete"] else
                                                          "PARTIAL, certified lower bound (verified counterexample)"),
                     "raw_certificate_kind": "n/a (encoded)", "individually_verified": f"{f['verified_vectors']}/{f['points']}",
                     "compression_exact_over_reps": "", "state_path": f["state"], "state_sha256": f["state_sha256"]})
    for c in covers:
        r = comp["epsilon_cover_compression_exact_over_representatives"].get(c["instance"], {}).get(c["tolerance"], "")
        if c["K"] == 16 and c["instance"] != "darkly-16":
            r = ""  # exact front incomplete: no ratio
        rows.append({"row_type": "epsilon_cover", "instance": c["instance"], "K": c["K"], "set": f"{c['tolerance']} epsilon-cover", "size": c["representatives"],
                     "pending_boxes": c["pending"], "unresolved_boxes": c["unresolved"],
                     "completeness_or_coverage_status": f"COVER CERTIFIED (encoded {c['encoded_coverage']}; raw {c['raw_coverage']})",
                     "raw_certificate_kind": c["raw_certificate_kind"] + (f" ({c['verified_exclusions']} verified exclusion{'s' if c['verified_exclusions'] != 1 else ''})" if c["raw_certificate_kind"] == "refined" else ""),
                     "individually_verified": f"{c['representatives_individually_verified']}/{c['representatives']}", "compression_exact_over_reps": r, "state_path": c["state"], "state_sha256": c["state_sha256"]})
    return rows


STALE = [  # (regex, why) scanned in the paper-facing documents; historical wording must carry an explicit "historical"/"accepted run" tag
    (r"K\s*=\s*16[^.\n]*not (yet )?(attempted|enumerated)", "K = 16 no longer unattempted"),
    (r"not attempted\)?[^.\n]*K\s*=\s*16|3 K = 16 fine[^.\n]*not attempted|15 of 18", "fine K = 16 covers are complete; 18 of 18"),
    (r"4,649|4,046 unique", "superseded record totals (R4/R5 era)"),
    (r"complete (encoded )?Pareto fronts? exist[s]? for darkly-8, flatly-8 and lux-8; none for K = 16", "darkly-16 is complete"),
    (r"Complete exact Pareto sets exist only for the three K = 8", "darkly-16 is complete"),
]
DOCS = ["README.md", "paper/evidence/README.md", "paper/evidence/RESEARCH_SUMMARY.md", "paper/evidence/PAPER_RESULTS_SELECTION.md",
        "paper/evidence/REPRODUCTION_MATRIX.md", "paper/evidence/NEGATIVE_RESULTS.md", "paper/FINAL_RESEARCH_FACTS.md", "paper/PAPER_FIGURE_TABLE_PLAN.md"]


def doc_scan():
    hits = []
    for d in DOCS:
        p = ROOT / d
        if not p.exists():
            hits.append((d, 0, "MISSING FILE"))
            continue
        for i, line in enumerate(p.read_text().splitlines(), 1):
            for rx, why in STALE:
                if re.search(rx, line) and not re.search(r"historical|superseded|accepted run|at that time|at the time|were partial|was partial|then ", line, re.I):
                    hits.append((d, i, why + ": " + line.strip()[:140]))
    return hits


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    recs = records()
    fronts = front_rows(recs)
    covers = cover_rows(recs)
    comp = comparisons(fronts, covers)
    acc = accounting(recs, fronts)
    out = {"phase": "R7", "final_exact_fronts": fronts, "epsilon_covers": covers, "comparisons": comp, "indexed_enumerator": indexed(),
           "accounting": acc, "ledger_claim_count": claim_count(),
           "cover_certificate_kinds": {k: sum(1 for c in covers if c["raw_certificate_kind"] == k) for k in ("standard", "refined")}}
    (RF / "r7").mkdir(exist_ok=True)
    (RF / "r7/accounting.json").write_text(json.dumps(out, indent=1, default=str) + "\n")
    rows = table(fronts, covers, comp)
    with (ROOT / "paper/evidence/tables/final_results.csv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, TABLE_COLS)
        w.writeheader()
        w.writerows(rows)
    print(json.dumps({k: v for k, v in out.items() if k not in ("final_exact_fronts", "epsilon_covers")}, indent=1, default=str)[:6000])
    if not a.check:
        return 0
    bad = []
    exp_f = {"flatly-8": 1680, "darkly-8": 666, "lux-8": 1050, "flatly-16": 5303, "darkly-16": 3990, "lux-16": 3173}
    for f in fronts:
        if f["points"] != exp_f[f["instance"]] or f["verified_vectors"] != f["points"] or f["unverified_vectors"]:
            bad.append(("front", f["instance"], f["points"], f["verified_vectors"]))
    if sum(exp_f.values()) != 15862 or acc["final_adopted_vectors"] != 15862:
        bad.append(("total", acc["final_adopted_vectors"]))
    complete = {f["instance"] for f in fronts if f["independently_complete"]}
    if complete != {"flatly-8", "darkly-8", "lux-8", "darkly-16"}:
        bad.append(("complete set", complete))
    exp_c = {("flatly-8", "coarse"): 42, ("flatly-8", "medium"): 72, ("flatly-8", "fine"): 137, ("darkly-8", "coarse"): 5, ("darkly-8", "medium"): 7,
             ("darkly-8", "fine"): 25, ("lux-8", "coarse"): 33, ("lux-8", "medium"): 61, ("lux-8", "fine"): 124, ("flatly-16", "coarse"): 102,
             ("flatly-16", "medium"): 291, ("flatly-16", "fine"): 549, ("darkly-16", "coarse"): 5, ("darkly-16", "medium"): 7, ("darkly-16", "fine"): 39,
             ("lux-16", "coarse"): 78, ("lux-16", "medium"): 264, ("lux-16", "fine"): 473}
    for c in covers:
        if c["representatives"] != exp_c[(c["instance"], c["tolerance"])] or c["pending"] or c["unresolved"] or not c["certified"] \
                or c["representatives_individually_verified"] != c["representatives"]:
            bad.append(("cover", c["instance"], c["tolerance"], c["representatives"]))
    if len(covers) != 18 or out["cover_certificate_kinds"] != {"standard": 14, "refined": 4}:
        bad.append(("cover kinds", out["cover_certificate_kinds"]))
    if acc["verification_records_total"] != acc["verification_records_verified"]:
        bad.append(("unverified record present",))
    if indexed()["validation_mismatches_total"] != 0:
        bad.append(("indexed mismatches",))
    hits = doc_scan()
    for h in hits:
        bad.append(("stale-doc",) + h)
    print("\nCHECK:", "PASS" if not bad else "FAIL")
    for b in bad:
        print("  ", b)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
