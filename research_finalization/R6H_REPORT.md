# R6H: targeted flatly-16 and lux-16 exact Pareto completion

**Result: neither front is complete. Both are larger certified-by-identity partial fronts, and each independent global query returned a verified feasible counterexample.** Flatly-16 grew from 3,228 to **5,303** vectors and lux-16 from 2,156 to **3,173**. The Lux unresolved box was recovered. The counts are lower bounds, not size estimates. Darkly-16 (3,990, complete) was not rerun.

**Certification did not finish for flatly-16.** 460 of its 5,303 vectors are unchecked because the 900 s budget ended; they are listed by identity in `r6h/certificates.json`. Lux-16 is fully certified (3,173 of 3,173). No budget was extended.

Time: enumeration 1,746.4 s plus a 51 s throughput probe, within the 1,800 s pool (peak RSS 462 MB); certification 898.4 s of 900 s (peak RSS 458 MB).

| | flatly-16 | lux-16 |
|---|---:|---:|
| Vectors, R6F → R6H | 3,228 → **5,303** | 2,156 → **3,173** |
| Newly discovered | 2,075 | 1,017 |
| Pending boxes, before → after | 692 → **697** | 440 → **657** (439 at R6F, plus the requeued unresolved box) |
| Unresolved boxes | 0 → 0 | 1 → **0** |
| Slots / enumeration time used | 6 / 1,047.6 s | 6 / 697.4 s |
| Box solves / inherited (feasible + infeasible) | 3,347 / 78,880 + 2,434 | 1,667 / 30,401 + 1,106 |
| Solver / non-solver time | 1,021.0 s / 26.7 s (2.5%) | 689.4 s / 7.9 s (1.1%) |
| Box solves per s; new vectors per s | 3.19; 1.98 | 2.39; 1.46 |
| Discovery rate by slot (vectors/s) | 2.54, 2.51, 2.30, 1.82, 1.56, 1.25 | 2.10, 1.44, 1.43, 1.27, 1.14, 0.98 |
| Pending after each slot | 655, 638, 598, 664, 680, 697 | 522, 556, 560, 596, 654, 657 |
| Stop | time_limit | time_limit |
| Both evaluators / mutually nondominated | 5,303 / 5,303; yes | 3,173 / 3,173; yes |
| **Global `find_uncovered`** | **feasible, verified counterexample (8.7 s)** | **feasible, verified counterexample (5.6 s)** |
| Counterexample (F1 rank, F2, F3) | (130, 13,896,312, 31,118) | (279, 13,743,594, 59,254) |
| Reused by identity / newly checked (all verified; 0 dominated, 0 unresolved) | 3,359 / 1,484 | 2,264 / 909 |
| **Unchecked (budget end)** | **460** | **0** |
| MILP-style checkpoint flag (kept separate) | `complete = false` | `complete = false` |
| **Label** | **partial front; individual checks incomplete** | **certified partial front** |

## 1. Preservation

Both R6F checkpoints matched `r6f/certificates.json` and the merged R6G record by SHA-256 (flatly `e53e5619…`, lux `b61518e9…`) and by counts, and R6G showed 0 unchecked for both. Byte copies are in `r6h/state/*.start.json` and the work files are `*.r6h.json`. No historical checkpoint or certificate changed. All R6F vectors and witnesses are present and identical in the R6H states. Darkly and K8 were not touched.

## 2. Lux unresolved box (18,841,445, 68,130)

It was removed from `done` and requeued through the enumerator's own `_push`, as in R6G. The CP-SAT lexicographic solver applied the original bounds F2 ≤ 18,841,445 and F3 ≤ 68,130 and returned CERTIFIED with all three stages OPTIMAL, in 0.4 s. The MILP formulations had spent 73.4 s over 31 calls on it and never proved optimality. The vector is inside the box and was verified by both evaluators inside the box solve; it flows through the unchanged child-box rules. No box ended UNRESOLVED in either instance.

## 3. Continuation

- **Backend.** The MILP stack (`.venv`, scipy) and CP-SAT (`math13/.venv`, ortools) are separate environments, so one process cannot use both. I took CP-SAT (the accepted R6G box solver, unchanged) for every box, which avoids the exhausted MILP fallback variants. A 51 s throwaway probe on copies measured 4.1 box solves/s for flatly and 2.8/s for lux, comparable to the MILP rates in R6F (4.25 and 1.76). The probe is deducted from the pool, so enumeration ran with a 1,749 s budget. This was a judgement call, and the probe was too short to compare the two backends on later, harder boxes.
- **Indexed enumerator** (`r6e_indexed.py`, SHA-256 `5a53b86b…`) was unmodified. Box ordering, inheritance and child rules are the Math 7 ones.
- **Slots.** 150 s base slices in the order flatly, lux, then scaled by the previous discovery rate and clipped to [0.5, 2]. Checkpoints were written every 30 s. Lux's last slot ended at 61.5 s because the global deadline came first. Neither queue emptied, so no time was redistributed.

## 4. Certification (900 s budget, 898.4 s used)

- Candidate sets valid for both. Global queries returned OPTIMAL feasible assignments that no member weakly dominates, re-evaluated by both evaluators. Both sets are therefore incomplete, so the leave-one-out control did not apply.
- Individual certification checked 2,393 vectors without an earlier record (1,484 flatly, 909 lux); all verified, none dominated or unresolved. Checks were slower than in R6F (about 0.37 s per vector against 0.14 s), which is why flatly did not finish. The unchecked 460 do not affect the incompleteness conclusion.

## 5. Darkly-16 comparisons from stored results (no reruns)

Exact front: 3,990 vectors (`r6g/state/darkly-16.r6g.json`). Machine-readable: `r6h/darkly16_comparison.json`.

| Stored ε-cover | Representatives | Compression (3,990 / reps) | Reps on the exact front |
|---|---:|---:|---:|
| coarse | 5 | 798× | 5 of 5 |
| medium | 7 | 570× | 7 of 7 |
| fine | 39 | 102.3× | 39 of 39 |

- **Scope of the compression ratio.** These are counts of stored covers over the exact front size, with no claim of cover optimality. The covers are ε-coverage in raw units (certified separately), not recovery of the exact front.
- **NSGA-II (stored Phase 4C checkpoints, seeds 0–9, 10,000 evaluations; not rerun)**, with the stored Phase 4B normalization and hypervolume reference point. Median over 10 seeds: archive 407.5; exact vectors recovered 44.0 of 3,990 (**1.1%**); hypervolume 1.181 against exact 1.208 (**97.7%**); IGD+ 0.0051.
- **Hypervolume caveat.** 95 exact vectors lie outside the stored hypervolume reference box (normalized value ≥ 1.1 in some objective), so they add nothing to the hypervolume. The reference point is the stored one and was not changed.
- **Consistency checks.** No final archive vector of any of the 30 stored archives escapes weak domination by the exact front. The stored pooled reference (matched pooled empirical, 1,271 vectors) has 451 vectors on the exact front and 820 strictly dominated by it. Only the pooled reference was used for the stored protocol; recovery and IGD+ here use the exact front as the reference, as R6 did for K = 8.
- **K = 8 versus K = 16 exact sizes.** Darkly: 666 → 3,990 (5.99×). Flatly-8 is 1,680 and lux-8 is 1,050, but their K = 16 fronts are incomplete (5,303 and 3,173 are lower bounds), so I computed no ratio and no recovery percentages for them.

## 6. What is and is not claimed

- **Claimed:** 3,092 new K = 16 vectors were found (2,075 flatly, 1,017 lux); 2,393 were individually certified now; the Lux unresolved box is certified; every stored vector and witness from R6F is preserved; both sets are incomplete (verified counterexamples).
- **Not claimed:** completeness of flatly-16 or lux-16; a certified status for the 460 unchecked flatly vectors; any front size or completion estimate; any exact recovery percentage for flatly or lux; that the CP-SAT backend is faster than MILP in general (the runs are unmatched).
- Encoded objectives only; simulated CVD; historical power model.

## 7. Unmatched performance context

| | R6F (MILP, 1,793 s) | R6H (CP-SAT, 1,746 s) |
|---|---|---|
| flatly: new vectors/s; box solves/s | 2.63; 4.25 | 1.98; 3.19 |
| lux: new vectors/s; box solves/s | 1.10; 1.76 | 1.46; 2.39 |
| Non-solver share | 1.6% (flatly); 0.7% (lux) | 2.5%; 1.1% |
| Pending at end (flatly / lux) | 692 / 439 | 697 / 657 |
| Peak RSS | 464 MB | 462 MB |

Different backend, start state, box difficulty and slice lengths: these are not a speed comparison. The discovery rate fell with every slot in both instances, and pending boxes did not decrease.

## 8. Blockers and next steps

1. Flatly-16 and lux-16 queues are not shrinking (697 and 657 pending). I have no evidence on how many boxes remain and make no estimate.
2. 460 flatly vectors need individual certification; the identity-based flow skips the 4,843 already verified.
3. Next experiments are outside R6H and need a decision about value and compute.

## 9. Manifests, tests, commands

`accepted_inputs.sha256` (70/70) and `MAIN_CLAIMS_ARTIFACTS.sha256` (77/77) verify with 0 failures. `r6e_indexed.py` is unchanged. Git shows only new files. `r6h_tests.py`: 6 tests pass (1.5 s, no solver call): start state and preservation, Lux box recovery under its original bounds, budget and slot accounting, certification accounting with no rerun of verified records, label and flag separation, Darkly-only exact comparison. No full regression suite was run.

```sh
PYTHONPATH=. math13/.venv/bin/python -B -m research_finalization.r6h_enumerate --budget 1749
PYTHONPATH=. math13/.venv/bin/python -B -m research_finalization.r6h_certify --budget 900
PYTHONPATH=src:. .venv/bin/python -B -m research_finalization.r6h_darkly_compare
PYTHONPATH=. math13/.venv/bin/python -B -m unittest research_finalization.r6h_tests -v
```

Outputs in `research_finalization/r6h/`: `state/`, `enumeration.json`, `enumeration.log`, `certificates.json`, `certification.log`, `darkly16_comparison.json`, `*.stdout`.

## 10. Changed files (all new, uncommitted)

`research_finalization/{R6H_REPORT.md, r6h_enumerate.py, r6h_certify.py, r6h_darkly_compare.py, r6h_tests.py, r6h/}`.

Suggested commit message:

```
research(R6H): continue flatly-16 and lux-16 exact enumeration; Darkly-16 comparisons

Resume the R6F checkpoints with the unchanged IndexedEnumerator and the CP-SAT lexicographic box
solver for 1,746 s (+51 s probe; pool 1,800 s): flatly-16 3,228->5,303, lux-16 2,156->3,173 vectors.
The lux unresolved box is certified. Global find_uncovered queries return verified counterexamples
for both, so neither front is complete. 2,393 new vectors certified; 460 flatly unchecked at the
900 s budget end. Add stored-result Darkly-16 comparisons (epsilon-cover compression, NSGA-II
recovery 1.1%, HV 97.7%, IGD+ 0.0051, K8 vs K16). Earlier evidence preserved.
```
