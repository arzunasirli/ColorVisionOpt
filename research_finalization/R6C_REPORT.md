# R6C: final bounded continuation of the K = 16 exact enumerations

**Result: none of the three K = 16 exact fronts is complete. They are larger certified partial fronts: 1,413 (darkly-16), 1,368 (flatly-16) and 1,664 (lux-16) vectors, 4,445 in all, every one individually verified. For each instance the independent global query again returned a verified feasible counterexample.** The counts are lower bounds on the exact fronts, not size estimates.
Time: enumeration 1,785.9 s of 1,800 s (peak RSS 295 MB); certification 257.7 s of 600 s (peak RSS 295 MB). No budget was extended.

| | darkly-16 | flatly-16 | lux-16 |
|---|---:|---:|---:|
| Certified vectors, before (R6B) → after | 724 → **1,413** | 754 → **1,368** | 788 → **1,664** |
| Newly discovered vectors | 689 | 614 | 876 |
| Pending boxes, before → after | 284 → **294** | 372 → **444** | 262 → **343** |
| Unresolved boxes | 0 → 0 | 0 → 0 | 0 → 0 |
| Enumeration slots (total used) | 5 slots, 664 s | 4 slots, 561 s | 4 slots, 560 s |
| Box solves / MILP calls this phase | 940 / 11,822 | 980 / 12,948 | 1,480 / 19,207 |
| Discovery rate by slot (vectors/s) | 1.30, 1.07, 0.96, 0.95, 0.88 | 1.29, 1.15, 1.03, 0.90 | 2.17, 1.62, 1.34, 1.15 |
| Pending after each slot | 288, 293, 293, 297, 294 | 398, 418, 435, 444 | 293, 316, 321, 343 |
| Stop | time_limit | time_limit | time_limit |
| Witnesses through both evaluators; mutually nondominated | 1,413/1,413; yes | 1,368/1,368; yes | 1,664/1,664; yes |
| **Global `find_uncovered` query (100 s limit)** | **feasible, verified counterexample (2.7 s)** | **feasible, verified counterexample (2.5 s)** | **feasible, verified counterexample (2.9 s)** |
| Counterexample (F1 rank, F2, F3) | (102, 581,407, 5,959) | (130, 4,298,211, 94,266) | (160, 1,390,185, 94,149) |
| Individual certification: reused by identity / newly checked | 724 / 689 | 756 / 612 | 812 / 852 |
| Verified / dominated / unresolved / unchecked | 1,413 / 0 / 0 / 0 | 1,368 / 0 / 0 / 0 | 1,664 / 0 / 0 / 0 |
| **Label** | **certified partial front** | **certified partial front** | **certified partial front** |

## 1. Preserved evidence (task 1)

Before anything ran, each R6B checkpoint was hashed and matched the SHA-256 in `r6b/certificates.json` (darkly `65c0c452…`, flatly `d767b0d4…`, lux `6385669a…`), and its counts matched the certified 724, 754 and 788 vectors with 0 unchecked. The files were copied byte for byte to `r6c/state/*.start.json` and the continuation worked on `r6c/state/*.r6c.json`; the R6B files were not modified (hash check in the tests). The resumed state reloaded to the R6B counts (points, pending, unresolved) before the first new box was solved; enumeration did not restart from empty (the reloaded states held 44,074, 30,643 and 12,728 finished boxes). All R6B vectors and their witnesses are present and identical in the R6C states (checked by vector identity for each instance).

## 2. Continuation (task 2)

Reused `r6b_enumerate.make_enumerator`: the Math 7 `Enumerator` and `milp_box_solver` with the aggregated, aggregated-without-presolve and presolve-off fallbacks and the independent evaluator inside every box solve. No new algorithm and no warm start.

Budget policy: one pooled 1,800 s budget in rounds of 150 s per instance (darkly, flatly, lux), with the slice of a later round scaled in [0.5, 2] by the previous slice's measured rate of pending boxes closed. Because the measured rate was never positive on average, every slice kept the base length and the rotation stayed equal; the last darkly slice was shortened to 118 s by the budget end. No instance finished, so no time was redistributed. Every instance had at least four slots. Checkpoints were written at least every 30 s. No box ended UNRESOLVED (the fallbacks certified 104, 167 and 163 boxes cumulatively).

## 3. Independent certification (task 3; budget 600 s, used 257.7 s)

- **Candidate sets valid:** every witness passes both evaluators, no duplicates, mutually nondominated, for all three.
- **Global query:** for each instance CP-SAT returned OPTIMAL with a feasible assignment that no stored vector weakly dominates; it was re-evaluated by both evaluators and the driver confirmed no member weakly dominates it. So each set is incomplete and the partial-front label stays. UNKNOWN or timeout did not occur. The negative control (leave-one-out) applies only to an INFEASIBLE set, so none was run. The MILP checkpoints are not relabelled by this result and say the same thing (`complete = false`, 294, 444, 343 pending boxes).
- **Individual certification of genuinely new vectors only.** The 724, 754 and 788 R6B vectors were reused by exact (instance, vector) identity from the R6B certificates; 2,179 vectors had no earlier verified record. Of these, 689 + 612 + 852 = 2,153 were checked now (witness through both evaluators, CP-SAT attainability, CP-SAT nondominance, all verified, 0 dominated, 0 unresolved). The other 26 vectors (2 flatly, 24 lux) coincided with verified records from earlier phases (ε-cover representatives) and were reused by identity, not rerun. `unchecked_vectors` is empty for all three.

## 4. Before and after, and whether more continuation is justified (task 4)

| | R6B (900 s) | R6C (+1,786 s) | Net |
|---|---:|---:|---:|
| darkly-16 vectors / pending | 724 / 284 | 1,413 / 294 | +689 / +10 |
| flatly-16 vectors / pending | 754 / 372 | 1,368 / 444 | +614 / +72 |
| lux-16 vectors / pending | 788 / 262 | 1,664 / 343 | +876 / +81 |

What the measurements show, without extrapolating:
- **No sign of closing the search.** In all three instances the pending count after the continuation is higher than before it, and there is no slot in which any instance's pending boxes fell appreciably (darkly changed by −3 to +5 per slot; flatly and lux grew in every slot). Each new vector adds children to the queue as fast as boxes are closed.
- **The discovery rate fell** in every instance from slot to slot (darkly 1.30 → 0.88, flatly 1.29 → 0.90, lux 2.17 → 1.15 vectors/s). A falling rate and a non-falling pending count are both consistent with a front that is much larger than what was found. They do not tell how large it is, and I make no estimate of the final sizes or of the time needed.
- **Judgement.** The measured results do not support that further continuation of this method at this scale would complete the fronts: three bounded attempts (900 s, then 1,786 s) ended with open boxes that were not decreasing. More vectors can certainly be found with more time, but I see no evidence in these data that completion is within reach. Whether more partial vectors justify more compute is a decision about value, not a finding.
- Pending boxes are not an estimate of missing vectors, and a decreasing pending count would not have proved completeness; only the global query could.

## 5. What is and is not claimed

- **Claimed:** 1,413, 1,368 and 1,664 K = 16 encoded Pareto vectors are individually verified and mutually nondominated; each K = 16 front is shown incomplete by a verified counterexample; the R6B certified vectors and witnesses were preserved.
- **Not claimed:** completeness of any K = 16 front; any estimate of the final front sizes; compression or recovery percentages for K = 16 against the fine ε-covers (39, 549, 473 representatives, which stay valid covers but are not compared with an unknown front).
- Encoded objectives only; simulated CVD; historical power model.
- The K = 8 results are unchanged: complete fronts for darkly-8 (666), flatly-8 (1,680) and lux-8 (1,050).

## 6. Manifests, tests, commands

`accepted_inputs.sha256` (70 files) and `MAIN_CLAIMS_ARTIFACTS.sha256` (77 files) verify with 0 failures; git shows only new files (R6A, R6B, R6C directories, drivers, reports and tests); no accepted file and no earlier R6 result changed. The matplotlib cache was directed to the scratch directory. The evidence ledger was not touched (R7).

`r6c_tests.py`: 6 tests pass (0.5 s; no solver call): R6B checkpoint hashes and byte copies, preservation of every R6B vector and witness by identity, resume not restart, budgets, accounting (reused + newly checked + unchecked = vectors, no R6B-certified vector rerun, only verified records), and the consistency of the global query with the labels. No full regression suite was run.

```sh
PYTHONPATH=src:. .venv/bin/python -B -m research_finalization.r6c_enumerate --budget 1800
PYTHONPATH=. math13/.venv/bin/python -B -m research_finalization.r6c_certify --budget 600
PYTHONPATH=. math13/.venv/bin/python -B -m unittest research_finalization.r6c_tests -v
```
Outputs in `research_finalization/r6c/`: `state/*.start.json` (historical copies), `state/*.r6c.json` (resumable checkpoints), `enumeration.json`, `enumeration.log`, `certificates.json`, `certification.log`, `*.stdout`.

## 7. Changed files (all new, uncommitted)

`research_finalization/{R6C_REPORT.md, r6c_enumerate.py, r6c_certify.py, r6c_tests.py, r6c/}`.

Suggested commit message:

```
research(R6C): final bounded continuation of the K=16 exact enumerations

Resume the certified R6B checkpoints for 1,786 s (pooled 1,800 s): darkly-16 724->1,413,
flatly-16 754->1,368, lux-16 788->1,664 vectors; pending boxes 294/444/343, 0 unresolved.
2,179 new vectors; all 4,445 vectors are individually attained and nondominated (CP-SAT).
Global find_uncovered queries again return verified feasible counterexamples, so all three
fronts remain certified partial fronts; pending counts did not fall. R6B evidence preserved.
```
