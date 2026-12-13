# R5: certify and adopt the completed medium ε-covers

**Result: both completed K=16 medium covers are certified and adopted, with one stated difference.** flatly-16 passes every standard check. lux-16 passes every check except the standard raw exact-ε query, which returns a counterexample caused by the query's conservative rounding slack. It is certified instead by a refined raw procedure with one independently verified exclusion. I adopted lux-16 on that basis and labelled it separately everywhere. If you prefer the strict reading ("standard certificate only"), treat lux-16 medium as an experimental candidate. Only the evidence text depends on that choice; nothing accepted changed.

Coverage status now: **15 of 18 covers complete, 0 partial, 3 not attempted** (K=16 fine for all three themes). Manifests: 77/77 and 70/70 valid; no hashed file differs from HEAD; `math10`, `math10b`, `math13`, `math13b`, `math7/state` and `triobjective` are untouched.
Solver execution: about 3.4 min (limit 10): 184 s certification + 11 s refinement + 7 s refinement controls; peak RSS 268 MB (Apple M1, 8 GB). No new optimization run.

## 1. Checkpoint integrity

The R2B scratch checkpoints were still on disk. Their SHA-256 match the R2B record (`1744464b…7e6f`, `49b7e1db…2db02`); I copied them unchanged to `research_finalization/r5/state/`.

| Check | flatly-16 medium | lux-16 medium |
| --- | ---: | ---: |
| Accepted recovery state (points / pending) | 183 / 49 | 149 / 53 |
| Completed checkpoint representatives | 291 | 264 |
| Added / removed / witnesses changed (by objective vector) | 108 / 0 / 0 | 115 / 0 / 0 |
| Pending / unresolved boxes | 0 / 0 | 0 / 0 |
| Accepted finished-box records preserved byte for byte | yes | yes |
| Child-box closure under medium E2 = 250,000, E3 = 3,601 (0 missing) | yes | yes |
| All 291 / 264 witnesses pass both evaluators | yes | yes |
| Duplicates, mutual nondominance | none, yes | none, yes |

The child-box closure check proves the medium tolerance was used: every certified box's two children are present in the finished set. Expected additions 108 + 115 = 223 matched exactly. Both states hold the original Math 10 vectors, so the file is a strict superset by vector.

## 2. Independent certification (CP-SAT 9.15.6755, 8 workers, 30 s per call)

| | flatly-16 | lux-16 |
| --- | ---: | ---: |
| Added vectors: witness / attained (OPTIMAL) / nondominated (INFEASIBLE) | 108 / 108 / 108 | 115 / 115 / 115 |
| Dominated, UNKNOWN, timeout | 0 | 0 |
| Encoded ε-coverage of the whole feasible set | CERTIFIED_COVERED (2.6 s) | CERTIFIED_COVERED (4.3 s) |
| Raw exact-ε coverage, standard Math 13B query | CERTIFIED_COVERED (3.0 s) | **COUNTEREXAMPLE** (2.3 s) |
| Raw exact-ε coverage, refined | not needed | **CERTIFIED_COVERED, 1 exclusion** (10.7 s) |

**The lux-16 raw counterexample.** The returned assignment has vector (968, 23,421,378, 3,088) and is encoded-covered by the set. The standard raw cut subtracts worst-case rounding slack (11 fidelity and 12 power units), so it flags every vector that might be raw-uncovered. Evaluating that assignment and all 264 representatives in unrounded double-precision units (project evaluator), representative (1014, 19,847,848, 6,681) raw-covers it with margins −1.95 ΔE00 (separation), −3.82 ΔE00 (fidelity) and −3.05e-7 mW/pixel (power; tolerance 1.12e-4). So it is not a real gap.

**The refinement** (`refine_raw_coverage.py`, `raw_eval_server.py`) excludes each counterexample assignment that two evaluators and the unrounded double-precision check show to be raw-covered (strict margin < −1e-12), then asks CP-SAT again. INFEASIBLE with k exclusions proves that every feasible assignment is raw-covered, either by the conservative cut (which implies true coverage) or because it is one of the k verified exclusions. A genuine gap returns `GENUINE_RAW_COUNTEREXAMPLE`; UNKNOWN, a timeout or the iteration cap never certify. Here k = 1. It is an extension of the existing treatment, so it is reported as a separate certificate. Power and fidelity use the area-weighted model values, and the full-render held-pixel term is excluded, as in Math 10.

## 3. Negative controls (all passed, per cover)

1. Accepted partial covers (49 and 53 pending boxes) give verified counterexamples in both notions, inside a pending box. The refined procedure returns `GENUINE_RAW_COUNTEREXAMPLE` for both, so the refinement does not excuse real gaps.
2. Seeded leave-one-out sample of 20 representatives per cover: flatly 7 verified counterexamples and 13 redundant; lux 5 and 15; 0 unresolved. Redundant representatives are reported, not hidden.
3. The medium cover checked against the fine tolerance returns a verified counterexample (a medium cover is not a fine cover).
4. A corrupted witness is rejected by the two-evaluator check.
Unit tests also force UNKNOWN and an exhausted budget (R1 tests) and confirm neither counts.

## 4. Updated scientific evidence

- New claim **E07** in the ledger (49 claims). E04, C06 and the limitation text now state that the medium covers were partial when those claims were made and are completed in E07. Historical wording of the accepted numbers is preserved.
- Records: 3,289 (Math 13) + 296 (R1) + 223 (R5) = **3,808 verification records, 3,363 unique (instance, vector) pairs** (recomputed, not assumed); 180 of the 223 added vectors were not in any earlier verified set.
- `NEGATIVE_RESULTS.md`, `RESEARCH_SUMMARY.md`, `PAPER_RESULTS_SELECTION.md`, `REPRODUCTION_MATRIX.md` (row 7) and `paper/evidence/README.md` updated. New table `tables/r5_medium_cover_certification.csv`. The hashed `certification_status` tables keep their historical state.
- Distinctions kept: individual nondominance and attainability (C04, C06, E07) versus global ε-coverage (E02, E07) versus Pareto-front completeness (only darkly-8). The covers come from a continuation run, not from the originally accepted run, and that run was not reproduced from scratch.

## 4b. Post-review correction (targeted code review of the refinement)

The review (see `R5_REVIEW.md`) found the refinement logically sound and made three small corrections: (1) the text called the check "exact"; it is IEEE double-precision arithmetic, and the wording is corrected in code and in this report (the stored `lux-16_raw_refinement.json` still carries the older `note` text; it is an accepted artifact and was not edited); (2) the float margin rule is now scale-aware (`float_safe_covered`) and the recorded margins pass it by orders of magnitude; (3) future runs also write an explicit `excluded_assignments` list. The stored certificate was produced by the earlier code; its recorded numbers pass the new rule (regression test), and the solver run was not repeated.

## 5. Tests

`research_finalization/r5_tests.py` (18 tests after the review) and `finalization_tests.py` (9 tests): 27/27 pass. They check hashes, preservation of accepted records, recomputed integrity, certificate contents (including that lux-16's standard raw failure is recorded), the refined certificate and the controls.

## 6. Commands

```sh
PYTHONPATH=. math13/.venv/bin/python -B -m research_finalization.certify_medium_covers --state-dir research_finalization/r5/state --out DIR
PYTHONPATH=. math13/.venv/bin/python -B -m research_finalization.refine_raw_coverage --instance lux-16 \
  --state research_finalization/r5/state/lux-16-medium.recovery.json --project-python .venv/bin/python --out FILE
PYTHONPATH=. math13/.venv/bin/python -B -m unittest research_finalization.r5_tests research_finalization.finalization_tests -v
python3 research_finalization/count_unique_vectors.py --out research_finalization/results/unique_vectors.json
```
The first command ran in a scratch clone against the same files; `certificates.json` records its path as `r5_candidates`, which is where the files sat during the run, before I moved them to `r5/state/` (same hashes, see `r5/ADOPTION.json`).

## 7. Remaining limits

- lux-16 medium rests on a refined, not the standard, raw certificate (your call whether to keep it).
- The completion was produced by a bounded continuation; a from-scratch reproduction of the completed state was not run.
- K=16 fine covers and all exact-front completion remain open (R4).

## 8. Changed files (uncommitted)

Modified: `paper/evidence/{CLAIM_LEDGER.csv, NEGATIVE_RESULTS.md, PAPER_RESULTS_SELECTION.md, README.md, REPRODUCTION_MATRIX.md, RESEARCH_SUMMARY.md}`, `research_finalization/count_unique_vectors.py`, `research_finalization/results/unique_vectors.json`.
New: `paper/evidence/tables/r5_medium_cover_certification.csv`; `research_finalization/{R5_REPORT.md, certify_medium_covers.py, refine_raw_coverage.py, raw_eval_server.py, r5_tests.py, r5/ADOPTION.json, r5/state/, r5/certificates/}`.

## 9. Suggested commit message

```
feat(research): certify and adopt completed K=16 medium epsilon-covers

Completing the flatly-16 and lux-16 medium covers adds 108 and 115
representatives (0 pending, 0 unresolved). All 223 are independently attained
and nondominant (CP-SAT); both covers have certified encoded coverage. flatly-16
also has the standard raw exact-epsilon certificate. lux-16's standard raw query
fails on conservative rounding slack and is certified by a refined procedure with
one independently verified exclusion. Covers: 15 of 18 complete, 0 partial. Records:
3,808 (3,363 unique). No hashed accepted file changed.
```
