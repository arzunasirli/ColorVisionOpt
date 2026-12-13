# R6: final independent completeness certification (flatly-8, lux-8)

**Result: both exact encoded Pareto fronts are independently certified complete: flatly-8 with 1,680 vectors and lux-8 with 1,050.** The global CP-SAT uncovered-vector query returns INFEASIBLE for each, so the eight numerically unresolved MILP boxes did not need to be investigated. With darkly-8 (666), all three K = 8 instances now have complete, independently certified encoded fronts. The K = 16 fronts were not enumerated.
Solver execution: **10.9 s** (limit 10 min); peak RSS 220 MB; no unknown, timeout or budget exhaustion. The 841 vectors added in R4 are adopted as certified evidence.

## 1. Global completeness query (task 1)

`research_finalization/r6_completeness.py` reuses `math13.cpsat_model.Model.find_uncovered` unchanged. Inspection of the code before use:

- **Full feasible domain.** `_feasibility` builds the model with `_build()` and no budget arguments, so only the exactly-one-per-role constraints and the hard-conflict clauses apply. No F2 or F3 budget and no restriction to the stored boxes.
- **Equality handled correctly.** For every stored vector p the query requires `F1 ≥ p1+1 or F2 ≤ p2−1 or F3 ≤ p3−1`, i.e. "not weakly dominated by p". A feasible vector equal to a stored one, or dominated by one, is therefore excluded; only a vector that no stored vector weakly dominates can be returned. A returned vector is also re-checked by the code (`VerificationError` if it is covered) and again in the driver.
- **Semantics confirmed by tests** on a reduced instance with the exhaustive oracle front: the full front gives INFEASIBLE, dropping any member returns a vector that member weakly dominates and no other member does, and a member itself is never returned (`r6_tests.py`, 5 tests).

Soundness preconditions, checked in the same run: every stored witness passes both evaluators (1,680/1,680 and 1,050/1,050), and each set is mutually nondominated. The stored vectors are also CP-SAT-attained and proven nondominated (R4: 841/841 for the added ones; Math 13 for the accepted ones). INFEASIBLE with attainable, mutually nondominated vectors proves each set is exactly the encoded Pareto set.

| | flatly-8 | lux-8 |
|---|---:|---:|
| Vectors | 1,680 | 1,050 |
| Witnesses passing both evaluators; mutually nondominated | 1,680/1,680; yes | 1,050/1,050; yes |
| **Uncovered-vector query (200 s limit)** | **INFEASIBLE, 3.36 s** | **INFEASIBLE, 1.99 s** |
| Negative control (one vector dropped) | CERTIFIED counterexample, weakly dominated by the dropped vector only, pass | same, pass |
| Counterexample returned | none | none |
| Label | **complete independently certified** | **complete independently certified** |

Machine-readable: `r6/completeness.json`, `r6/completeness.log`, table `paper/evidence/tables/r6_exact_front_completeness.csv`. Solver status is the raw CP-SAT status; UNKNOWN or a timeout would not have counted.

## 2. The eight unresolved boxes (task 2)

Not investigated, because the precondition ("if global completeness is not established") was not met. The historical MILP checkpoints `math7/state/*.json` and the R4 states `r4/state/*.r4.json` are **not** relabelled: R4's states still list 2 (flatly-8) and 6 (lux-8) unresolved boxes. Completeness is certified by the global query, independently of those boxes. This is consistent: the boxes failed numerically, not because they hold vectors. The query shows they hold no vector that the stored set does not already weakly dominate.

## 3. Consolidation (task: scientific evidence)

- **Exact-front sizes and status:** claim E08 (new); P02 marked historical and superseded for K = 8; C04 notes the extension. Summary, README and matrix updated. The accepted hashed tables (`certification_status.*`) keep their historical state; the new table carries the update.
- **Verification records:** 3,808 + 841 = **4,649**, which are **4,046 unique (instance, vector) pairs** (`count_unique_vectors.py`, recomputed, not assumed). 683 of the 841 were in no earlier verified set (the other 158 were cover members of K = 8 ε-covers). The unique counts per instance are 1,680 (flatly-8), 1,050 (lux-8), 666 (darkly-8), which equal the complete fronts, so every earlier K = 8 cover member lies on them.
- **R3 (claim T04, table `r3_min_power_sensitivity.csv`):** the minimum-power separation is not a tie-break artifact (2.14 ΔE00 for lux-16 at F3 = F3_min) and rises to 12.6–17.5 ΔE00 with 6 more encoded units (1.865e-7 mW/pixel, 0.22–0.29% of F3_min). Six units equal the encoding's rounding bound and are not a physical threshold; the power model's resolution (1.12e-4 mW/pixel) is about 600 times larger. Equal encoded power is not equal unrounded power. The caveat is added to N05, H14, the summary and the limitations.
- **NSGA-II against the complete fronts (claim B06, table `r6_nsga2_exact_reference.csv`, `r6/nsga2_exact_reference.json`):** computed from the stored Phase 4C checkpoints and Phase 4C metric code; NSGA-II was not rerun. Median of 10 seeds at 10,000 evaluations:

| | exact vectors | exact recovered | recovery rate | HV (fraction of exact) | IGD+ |
|---|---:|---:|---:|---:|---:|
| darkly-8 (check; equals the stored value) | 666 | 198.5 | 29.8% | 1.193 (99.3%) | 0.0026 |
| flatly-8 | 1,680 | 42.0 | 2.5% | 0.914 (91.2%) | 0.0153 |
| lux-8 | 1,050 | 53.5 | 5.1% | 0.862 (88.8%) | 0.0163 |

  No final archive vector of any method (60 archives per instance) escapes weak domination by the exact fronts, and each stored pooled empirical reference vector is on the exact front (1,341 of 1,456 and 841 of 942) or strictly dominated by it (115 and 101), none neither. That agreement is an extra, independent consistency check of completeness; it does not replace the certificate. The physical-unit comparison of E06 is a different normalization and is unchanged.
- **Preserved:** `math7/state` (flatly-8, lux-8) and all hashed artifacts. Manifests: 70/70 accepted inputs and the 77-file main-claim manifest verify with 0 failures after the edits. `CLAIM_LEDGER.csv` was rewritten: 52 claims (+E08, B06, T04). It was parsed and written with the csv module; two pre-existing rows (C04, E04) whose last cell contained unquoted commas are now correctly quoted, with their text unchanged.

## 4. Three notions kept distinct

| Notion | Meaning | Status |
|---|---|---|
| Encoded optimality / nondominance | A vector is an exact optimum or nondominated for the integer model | certified for every stored vector (C04, C06, E07, E08) |
| Raw-unit coverage | Additive ε-coverage in unrounded physical units (ΔE00, mW/pixel) | certified for ε-covers only (E02, E03, E07); not claimed for the exact fronts |
| Full Pareto completeness | No feasible vector escapes the set | darkly-8, flatly-8, lux-8 in encoded units; none for K = 16 |

## 5. Tests

`r6_tests.py`: 5 tests pass (3.7 s; query semantics on a reduced instance, stored certificates). `r4_tests.py`: 5 tests pass. No full regression suite was run.

## 6. Commands

```sh
PYTHONPATH=. math13/.venv/bin/python -B -m research_finalization.r6_completeness
PYTHONPATH=src:. .venv/bin/python -B -m research_finalization.r6_nsga2_exact_reference
python3 research_finalization/count_unique_vectors.py --out research_finalization/results/unique_vectors.json
PYTHONPATH=. math13/.venv/bin/python -B -m unittest research_finalization.r6_tests research_finalization.r4_tests -v
```

## 7. Remaining limitations

- All fronts are in encoded units (integer separation rank, fidelity, power); no claim is made about perceptual or physical equivalence.
- The R4 states came from a bounded continuation on scratch copies; they were not reproduced from scratch. Completeness does not depend on the continuation: any vector set that passes the query is complete.
- The historical MILP checkpoints are still incomplete (2 and 6 numerical failures) and are not relabelled.
- K = 16 exact fronts and K = 16 fine ε-covers remain unattempted.
- Simulated CVD, a single historical power model, and a small benchmark remain as in the evidence summary.

## 8. Changed files (all uncommitted)

New: `research_finalization/{R4_REPORT.md, R6_REPORT.md, r4_recover_exact.py, r4_certify.py, r4_tests.py, r6_completeness.py, r6_nsga2_exact_reference.py, r6_tests.py, r4/, r6/}`, `paper/evidence/tables/{r3_min_power_sensitivity.csv, r6_exact_front_completeness.csv, r6_nsga2_exact_reference.csv}`.
Modified: `paper/evidence/{CLAIM_LEDGER.csv, NEGATIVE_RESULTS.md, PAPER_RESULTS_SELECTION.md, README.md, REPRODUCTION_MATRIX.md, RESEARCH_SUMMARY.md}`, `research_finalization/count_unique_vectors.py`, `research_finalization/results/unique_vectors.json`.

## 9. Suggested commit message

```
research(R4-R6): complete flatly-8 and lux-8 exact fronts and consolidate evidence

R4 resumes the R2B checkpoints (+841 vectors, all attained and nondominated).
R6 certifies by a global CP-SAT uncovered-vector query (INFEASIBLE, 3.4 s and
2.0 s) that the flatly-8 (1,680) and lux-8 (1,050) sets are the complete encoded
Pareto fronts, regardless of 2 and 6 numerically unresolved MILP boxes. Adds
claims E08, B06 (NSGA-II vs exact fronts, from stored runs) and T04 (R3
minimum-power sensitivity with model-resolution caveat). Records: 4,649
(4,046 unique). Historical checkpoints and manifests unchanged.
```
