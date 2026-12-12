# R6F: accelerated K = 16 exact Pareto continuation

**Result: none of the three K = 16 exact fronts is shown complete. Each is a larger partial front, and for each instance the independent global query returned a verified feasible counterexample.** Candidate sets now hold 3,989 (darkly-16), 3,228 (flatly-16) and 2,156 (lux-16) vectors, 9,373 in all, up from 4,445 in R6C. The counts are lower bounds, not size estimates.

**Certification did not finish for two instances.** Only lux-16 has every vector individually certified. The 600 s certification budget ended with 769 darkly and 67 flatly vectors unchecked (listed by identity in `r6f/certificates.json`). Of the vectors checked, none failed. I did not extend the budget.

Time: enumeration 1,793.2 s of 1,800 s (peak RSS 464 MB); certification 598.0 s of 600 s (peak RSS 514 MB).

| | darkly-16 | flatly-16 | lux-16 |
|---|---:|---:|---:|
| Vectors, R6C → R6F | 1,413 → **3,989** | 1,368 → **3,228** | 1,664 → **2,156** |
| Newly discovered | 2,576 | 1,860 | 492 |
| Pending boxes, R6C → R6F | 294 → **0** | 444 → **692** | 343 → **439** |
| Unresolved boxes | 0 → **6** | 0 → 0 | 0 → **1** |
| Stop | queue emptied with 6 unresolved boxes (`unresolved_boxes`) | time_limit | time_limit |
| Slots / enumeration time used | 4 / 634.8 s | 5 / 707.8 s | 4 / 449.3 s |
| Box solves / solver calls | 3,994 / 49,941 | 3,009 / 39,042 | 790 / 10,568 |
| Inherited (feasible + infeasible) | 90,677 + 3,075 | 66,901 + 1,965 | 13,714 + 535 |
| Solver / non-solver time | 623.8 s / 10.9 s (1.7%) | 696.6 s / 11.2 s (1.6%) | 446.3 s / 3.0 s (0.7%) |
| of which checkpoint saves | 9.5 s | 10.0 s | 2.7 s |
| Box solves per s; new vectors per s | 6.29; 4.06 | 4.25; 2.63 | 1.76; 1.10 |
| Final index (maximal infeasible / maximal certified boxes) | 188 / 5,640 | 69 / 5,060 | 76 / 3,353 |
| Global `find_uncovered` | **feasible, verified counterexample (9.5 s)** | **feasible, verified counterexample (4.8 s)** | **feasible, verified counterexample (3.5 s)** |
| Counterexample (F1 rank, F2, F3) | (1001, 4,250,311, 4,561) | (130, 6,443,903, 90,114) | (160, 16,072,345, 11,074) |
| Both evaluators / mutually nondominated | 3,989 / 3,989; yes | 3,228 / 3,228; yes | 2,156 / 2,156; yes |
| Reused by identity / newly checked (all verified, 0 dominated, 0 unresolved) | 1,450 / 1,770 | 1,391 / 1,770 | 1,696 / 460 |
| **Unchecked (budget end)** | **769** | **67** | **0** |
| **Label** | **partial front; individual checks incomplete** | **partial front; individual checks incomplete** | **certified partial front** |

## 1. Starting state and preservation

Each R6C checkpoint was matched by SHA-256 and by counts (vectors, pending, unresolved, 0 unchecked) to `r6c/certificates.json` before anything ran (darkly `ae64f74f…`, flatly `1654e6c9…`, lux `64903758…`). Byte copies are in `r6f/state/*.start.json` and the work is in `r6f/state/*.r6f.json`. The R6C files were not modified. All R6C vectors and witnesses are present and identical in every R6F state. The temporary R6E benchmark states were not used.

## 2. Enumeration

`r6f_enumerate.py` takes the solver from the unchanged `r6b_enumerate.make_enumerator` and passes it to the unmodified `IndexedEnumerator` (`r6e_indexed.py`, SHA-256 `5a53b86b…`). It changes no box ordering, inheritance rule or formulation. Differences from R6C are orchestration only: checkpoints every 30 s instead of every 20 solves (the faster loop would otherwise be save-bound), and per-slot solver, non-solver and index/RSS accounting.

Budget policy: base slice 150 s in the order darkly, flatly, lux. Later slices scale by each instance's previous discovery rate (new vectors per second) against the mean, clipped to [0.5, 2]. Every instance had at least four slots. Darkly's last slot ended after 56.7 s of a 243.5 s allotment because its queue emptied; the remaining time went to the other two.

**Slot overruns.** A slot may overrun its allotment because a box that starts with at least 15 s left can use several fallback stages of up to 20 s each. Lux used 121 s of an 80 s allotment in its third slot and 87 s of 75 s in its fourth. The total stayed within 1,800 s because the global deadline caps the solver. I did not change this rule.

**Darkly-16 emptied its queue but is not complete.** Pending boxes reached 0, but six boxes ended UNRESOLVED (five with stage 3 INFEASIBLE, one stage 1 NUMERICAL_FAILURE; all fallbacks tried). UNRESOLVED boxes are never inherited from, and the enumerator reports `complete = false`. The independent query agrees: a verified feasible counterexample exists. These six boxes are the immediate blocker for darkly-16. Lux-16 also has one unresolved box. Fallbacks certified 223, 306 and 231 boxes cumulatively (all phases).

## 3. Certification (600 s budget, 598.0 s used)

- **Candidate sets valid** for all three (both evaluators, no duplicates, mutually nondominated).
- **Global query:** CP-SAT returned OPTIMAL with a feasible assignment that no member weakly dominates, re-evaluated by both evaluators. All three sets are incomplete. The leave-one-out control applies only to an INFEASIBLE result, so it was not run. UNKNOWN or timeout did not occur.
- **Individual certification:** 4,000 newly checked vectors were all verified (witness through both evaluators, CP-SAT attainability, CP-SAT nondominance), with 0 dominated and 0 unresolved. 92 further new vectors (37, 23 and 32) coincided with earlier verified records and were reused by identity. The 836 remaining new vectors were not reached. I stopped at the budget, as specified, and listed them by identity.
- Because the global query already shows incompleteness, the unchecked vectors do not change any completeness conclusion. They do mean the darkly and flatly fronts are not fully certified.

## 4. Performance analysis (actual recorded results)

**Matched benchmark (R6E, kept separate).** On identical 50-box-solve workloads from the R6C checkpoints, the indexed enumerator was 6.3×, 4.2× and 2.2× faster end to end (darkly, flatly, lux), with identical results. That is the only like-for-like measurement. The numbers below are not.

**Unmatched long runs (different start states, box difficulty and slice lengths; not a speed-up measurement).**

| | R6B (887.7 s, from empty) | R6C (1,785.9 s) | R6F (1,793.2 s) |
|---|---|---|---|
| darkly: vectors; new; solves/s; new vectors/s | 724; 724; 3.07; 2.47 | 1,413; 689; 1.42; 1.04 | 3,989; 2,576; 6.29; 4.06 |
| flatly: vectors; new; solves/s; new vectors/s | 754; 754; 3.90; 2.58 | 1,368; 614; 1.75; 1.09 | 3,228; 1,860; 4.25; 2.63 |
| lux: vectors; new; solves/s; new vectors/s | 788; 788; 3.83; 2.60 | 1,664; 876; 2.64; 1.56 | 2,156; 492; 1.76; 1.10 |
| Pending at end (darkly / flatly / lux) | 284 / 372 / 262 | 294 / 444 / 343 | 0 / 692 / 439 |
| Unresolved at end | 0 / 0 / 0 | 0 / 0 / 0 | 6 / 0 / 1 |
| Non-solver time share (all slots) | not recorded | measured at 50–79% in R6E | 1.7% / 1.6% / 0.7% |
| Peak RSS | 256 MB | 295 MB | 464 MB |
| Completeness | none | none | none |

- Rates per second use slot times (R6B and R6C from their recorded slots, R6F from `enumeration.json`).
- **Overhead:** the non-solver share fell to under 2%, so the run is solver-bound. This is consistent with R6E.
- **Rates fell within the run.** Discovery rates by slot, darkly 3.38 → 4.88 vectors/s (rose); flatly 3.24 → 2.19; lux 1.74 → 0.30. Lux's box solves per second fell to 0.39 in its last slot. Later lux boxes were harder to solve; the data do not say why.
- **Pending boxes:** darkly's queue emptied. Flatly's and lux's grew (444 → 692, 343 → 439). Pending counts are not estimates of missing vectors.
- **Memory and index:** the index grew with the vector count (e.g. darkly 1,805 → 5,640 maximal certified boxes) and RSS rose to 464 MB, with no pressure on an 8 GB machine.
- I make no estimate of the final front sizes or completion times.

## 5. What is and is not claimed

- **Claimed:** 4,928 new K = 16 encoded vectors were found. 4,000 of them were individually certified now and 92 were reused by identity, so 4,092 of 4,928 are certified. 836 are unchecked. All R6C vectors and witnesses are preserved. Lux-16 is fully certified at 2,156 vectors. Verified counterexamples show all three fronts are incomplete.
- **Not claimed:** completeness of any K = 16 front; a certified status for the 836 unchecked darkly and flatly vectors; any front size or completion estimate.
- Encoded objectives only; simulated CVD; historical power model. K = 8 results are unchanged.

## 6. Blockers and next steps

1. Darkly-16: six UNRESOLVED boxes; the unchanged fallbacks did not certify them. Resolving them needs a decision (budget or a different solve strategy), outside R6F.
2. Darkly-16 and flatly-16: 769 and 67 vectors still need individual certification. The existing identity-based flow will skip the 4,000 already verified (in `r6f/certificates.json`).
3. Flatly-16 and lux-16: pending boxes still grow or stay flat.

## 7. Manifests, tests, commands

`accepted_inputs.sha256` (70/70) and `MAIN_CLAIMS_ARTIFACTS.sha256` (77/77) verify with 0 failures, before and after. Git shows only new files; no accepted file, no R6A–R6E result and no tracked file changed. `r6f_tests.py`: 7 tests pass (2.3 s, no solver call): checkpoint hashes and byte copies, vector and witness preservation, resume, budget, slot accounting, certification accounting and reuse by identity, label consistency, checkpoint status. The first run failed one test, which summed allotted time, a bug in the test and not in the results. It now checks used time. No full regression suite was run.

```sh
PYTHONPATH=src:. .venv/bin/python -B -m research_finalization.r6f_enumerate --budget 1800
PYTHONPATH=. math13/.venv/bin/python -B -m research_finalization.r6f_certify --budget 600
PYTHONPATH=. math13/.venv/bin/python -B -m unittest research_finalization.r6f_tests -v
```

Outputs in `research_finalization/r6f/`: `state/`, `enumeration.json`, `enumeration.log`, `certificates.json`, `certification.log`, `*.stdout`.

## 8. Changed files (all new, uncommitted)

`research_finalization/{R6F_REPORT.md, r6f_enumerate.py, r6f_certify.py, r6f_tests.py, r6f/}`.

Suggested commit message:

```
research(R6F): indexed continuation of the K=16 exact enumerations

Resume the certified R6C checkpoints with the R6E IndexedEnumerator for 1,793 s (pooled 1,800 s):
darkly-16 1,413->3,989, flatly-16 1,368->3,228, lux-16 1,664->2,156 vectors. Non-solver time <2%.
Global find_uncovered queries return verified feasible counterexamples for all three, so no front is
complete. Darkly-16 queue emptied with 6 unresolved boxes. 4,000 new vectors certified; 836 unchecked
(769 darkly, 67 flatly) at the 600 s budget end. R6C evidence preserved.
```
