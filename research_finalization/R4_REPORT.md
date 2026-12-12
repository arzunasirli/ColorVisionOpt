# R4: bounded exact Pareto-front recovery (flatly-8, lux-8)

**Result: neither front is complete, but both advanced a long way.** Every pending box was processed in both instances, so the open work is now only the unresolved boxes: **2 for flatly-8 and 6 for lux-8** (was 7 and 14). All 841 vectors added relative to the accepted sets are independently certified as attainable and nondominated. The fronts are therefore **partial certified fronts**, not complete certified fronts, and no completeness query was run (it needs zero pending and zero unresolved boxes).

Solver time: recovery 187.9 s (flatly-8) + 110.0 s (lux-8) + CP-SAT certification 29.5 s = **about 5.5 min of the 20 min limit**. The budget was not extended. Both recoveries stopped on their own when the pending queue emptied, well inside their 360 s allowance. I did not start a second cycle on the remaining unresolved boxes, as instructed. Peak RSS: 239 MB and 205 MB (recovery), 182 MB (certification). Apple M1, sequential.

## 1. Checkpoint integrity before reuse

The R2B scratch checkpoints were still on disk. I copied them unchanged to `r4/state/*.start.json`; the SHA-256 match the file hashes in my R2B continuation run (`5614020f…500bf`, `049d109d…9363b`). The R2B record stored only counts, so identity was also checked by content, as follows.

| Check | flatly-8 | lux-8 |
|---|---:|---:|
| Points / pending / unresolved / box solves match the R2B record | 1,229 / 116 / 7 / 2,102 | 778 / 143 / 14 / 1,314 |
| Accepted vectors and witnesses retained (accepted 1,175 / 714) | yes | yes |
| Accepted finished-box records byte-identical, excluding the accepted UNRESOLVED ones (20,398 / 8,637) | yes | yes |
| Vectors added vs accepted / removed | 54 / 0 | 64 / 0 |
| All witnesses pass the project evaluator; mutually nondominated | yes | yes |
| Accepted checkpoint SHA-256 unchanged after the run | yes | yes |

Manifests: `accepted_inputs.sha256` and `MAIN_CLAIMS_ARTIFACTS.sha256` verify with 0 failures after the run. Nothing under `math7/` was written, and no historical checkpoint was edited.

## 2. Recovery (existing Math 7 engine and the darkly-8 recovery mechanism)

Driver `r4_recover_exact.py` generalises `math7/followup_darkly8.py` to an instance id, input checkpoint and output directory. It uses the same `Enumerator`, `milp_box_solver`, `DeadlineSolver` and aggregated-threshold backends (presolve on, then off). It first re-opens the UNRESOLVED boxes, then resumes the pending boxes, with 20 s per solver stage and a checkpoint every 30 s.

| | flatly-8 before → after | lux-8 before → after |
|---|---:|---:|
| Points | 1,229 → **1,680** (+451) | 778 → **1,050** (+272) |
| Pending boxes | 116 → **0** | 143 → **0** |
| Unresolved boxes | 7 → **2** | 14 → **6** |
| Box solves | 2,102 → 2,955 (+853) | 1,314 → 1,838 (+524) |
| Finished boxes | 21,290 → 28,908 | 9,757 → 14,065 |
| Newly solved or inherited boxes | 790 certified, 61 infeasible, 2 unresolved (+ 6,066 / 706 inherited) | 468, 50, 6 unresolved (+ 3,308 / 490 inherited) |
| Boxes certified only by an aggregated fallback | 111 | 54 |

The accepted unresolved boxes behaved as follows: flatly-8 re-opened 5, of which 4 are now resolved and 1 still failed; lux-8 re-opened 11, of which 7 are resolved and 4 still failed. The rest of the unresolved count comes from boxes that were already unresolved in the scratch continuation or that arose during this run. All remaining unresolved boxes have the same cause, `stage 1 NUMERICAL_FAILURE` under every backend variant (default, presolve off, coefficient reduction, aggregated, aggregated without presolve, marginal formulations).

Remaining unresolved boxes (b2, b3 caps on F2 and F3):
- flatly-8: (19750876, 34919), (16722612, 34838)
- lux-8: (17682406, 53013), (15549118, 75097), (13652463, 61813), (12945115, 68569), (12838487, 57950), (12659820, 69310)

## 3. Independent certification (CP-SAT 9.x, 20 s per call)

Reused `verify_recovered.classify` and the Math 13 model; no new method. Each vector added relative to the **accepted** set was checked for three things: the stored witness under both evaluators, attainability (a CP-SAT feasible assignment with exactly that vector) and nondominance (CP-SAT dominator search returns INFEASIBLE).

| | flatly-8 | lux-8 |
|---|---:|---:|
| Vectors added vs accepted (of which since the R2B scratch state) | 505 (451) | 336 (272) |
| Witness verified / attained / nondominance proved | 505 / 505 / 505 | 336 / 336 / 336 |
| Dominated, UNKNOWN or timeout | 0 | 0 |
| Removed vs accepted; witness changed vs accepted | 0; 0 | 0; 0 |
| Final set mutually nondominated | yes | yes |
| Completeness query (uncovered-vector search) | not run (2 unresolved boxes) | not run (6 unresolved boxes) |
| **Label** | **partial certified front** | **partial certified front** |

New vectors in this run versus the accepted sets (actual set differences, not point counts): 505 and 336 respectively; versus the R2B scratch state, 451 and 272. Machine-readable: `r4/certification.json` (every per-vector record), `r4/record_integrity.json`, `r4/*_recovery.json` (timeline, box statuses, stats, pending and unresolved lists), `r4/state/*.r4.json` (final checkpoints).

## 4. What is and is not claimed

- **Certified individual nondominance:** yes, for the 841 added vectors and (earlier) the accepted ones. This holds regardless of the unresolved boxes.
- **Partial certified fronts:** yes. 1,680 (flatly-8) and 1,050 (lux-8) mutually nondominated, attainable vectors. They are lower bounds on the front size.
- **Complete fronts:** **not claimed.** The unresolved boxes could each hide further vectors, and no INFEASIBLE uncovered-vector result exists. Pending count reaching 0 and the solver stopping do not establish completeness. The solver did not fail to terminate; those boxes failed numerically in the MILP backend.
- Not adopted into the evidence ledger: the new vectors are independently verified, but a partial set changes no accepted claim, so I added no evidence records, tables or claim changes and left the `math7/` accepted states and the hashed manifests untouched. Adoption, if wanted, is a separate step.

## 5. Tests

`r4_tests.py` (5 tests, pass): the labelling rule (UNKNOWN or remaining boxes never yield "complete"), historical files untouched, recovery records consistent, record integrity, certification consistency. They read stored results and do not call a solver.

## 6. Commands

```sh
PYTHONPATH=src:. .venv/bin/python -B -m research_finalization.r4_recover_exact flatly-8 --scratch <R2B scratch>/flatly-8.json --seconds 360
PYTHONPATH=src:. .venv/bin/python -B -m research_finalization.r4_recover_exact lux-8   --scratch <R2B scratch>/lux-8.json   --seconds 360
PYTHONPATH=. math13/.venv/bin/python -B -m research_finalization.r4_certify --out research_finalization/r4 --budget 600
PYTHONPATH=. math13/.venv/bin/python -B -m research_finalization.r4_certify --records-only
PYTHONPATH=. math13/.venv/bin/python -B -m unittest research_finalization.r4_tests -v
```
The R2B scratch files lived outside the repository; `r4/state/*.start.json` are exact copies, so a rerun can start from them.

## 7. Changed files (all new, uncommitted)

`research_finalization/R4_REPORT.md`, `r4_recover_exact.py`, `r4_certify.py`, `r4_tests.py`, `r4/` (`state/*.start.json`, `state/*.r4.json`, `*_recovery.json`, `certification.json`, `certification.log`, `certify.stdout`, `record_integrity.json`, `*.log`).

Suggested commit message:

    research(R4): bounded exact-front recovery for flatly-8 and lux-8

    Resume the R2B checkpoints with the Math 7 engine and aggregated fallback
    backends: pending boxes 116->0 and 143->0, unresolved 7->2 and 14->6,
    +505 / +336 vectors vs the accepted sets, all independently certified
    (attainable, nondominated; CP-SAT). Fronts remain partial: unresolved boxes
    (stage-1 numerical failures) prevent a completeness certificate.
