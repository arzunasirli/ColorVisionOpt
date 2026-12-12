# R6B: bounded exact Pareto enumeration for the K = 16 instances

**Result: none of the three K = 16 exact fronts was completed in the 900 s budget. All three are certified partial fronts: every discovered vector is individually verified (724, 754 and 788; 2,266 in all), and for each front the independent global query returned a verified feasible counterexample, so none of the three is complete.** The counts are lower bounds on the exact fronts, not estimates of their sizes.
Time: enumeration 887.7 s of 900 s (peak RSS 256 MB); certification 239.9 s of 300 s (peak RSS 227 MB). No budget was extended.

| | darkly-16 | flatly-16 | lux-16 |
|---|---:|---:|---:|
| Certified vectors found (lower bound on the front) | **724** | **754** | **788** |
| Pending boxes / unresolved boxes | 284 / 0 | 372 / 0 | 262 / 0 |
| Stop reason | time_limit | time_limit | time_limit |
| Slot used (allotted) | 293 s (300) | 292 s (303) | 303 s (315) |
| Box solves / MILP calls | 900 / 11,839 | 1,140 / 15,001 | 1,160 / 15,096 |
| MILP solve time inside the slot | 196 s | 197 s | 269 s |
| Boxes that needed an aggregated or presolve-off fallback | 83 | 101 | 68 |
| Witnesses through both evaluators; mutually nondominated | 724/724; yes | 754/754; yes | 788/788; yes |
| **Global `find_uncovered` query (40 s limit)** | **feasible, verified counterexample (2.3 s)** | **feasible, verified counterexample (1.9 s)** | **feasible, verified counterexample (2.1 s)** |
| Counterexample vector (F1 rank, F2, F3) | (403, 3,033,081, 5,934) | (130, 2,913,924, 94,288) | (520, 18,814,059, 88,127) |
| Individual certification (witness, attained, nondominated) | 724/724 | 754/754 | 788/788 |
| – reused from earlier phases by identity / newly checked | 2 / 722 | 10 / 744 | 10 / 778 |
| Dominated / unresolved / unchecked | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| **Label** | **certified partial front** | **certified partial front** | **certified partial front** |

## 1. Method and safe initialization

Reused unchanged: `math7.pareto_boxes.Enumerator` and `milp_box_solver` (per box: max F1, then min F2, then min F3, with an independent evaluator inside every box solve), `math7.run_part_a.verifier`, and the recovery mechanism of `math7/followup_darkly8.py` (`DeadlineSolver`, aggregated threshold rows with presolve on and off). Per stage the fallbacks are tried in this order: default, aggregated, aggregated without presolve, presolve off, and the first certified result is used. These are the variants that resolved the K = 8 numerical failures in R4; no new algorithm was written. `r6b_enumerate.py` and `r6b_certify.py` only orchestrate.

**Initialization.** Each instance started from the empty exact state (root box (None, None)). The fine ε-covers were not used as a warm start: a complete fine ε-cover is not a complete exact front, and `Enumerator` has no warm start that preserves its invariant (every unexplored vector lies in a pending box). I did not build one. Nothing in a historical directory was written; checkpoints are in `research_finalization/r6b/state/`.

**Budget.** One pooled 900 s budget; instances ran darkly-16, flatly-16, lux-16, each with a share of what remained (300, 303, 315 s). All three therefore got an execution attempt, and no instance finished early to return time. Checkpoints were written at least every 30 s or 20 box solves. No box was left UNRESOLVED, so no numerical failure remained; no backend was retried after exhaustion.

**Progress.** Pending boxes did not shrink toward zero: they stood at 284, 372 and 262 when time ran out, after 900 to 1,160 box solves per instance. The discovery rate was about 2.5 vectors per second at the start (e.g. 80 vectors within 15 s for darkly-16) and slowed. The gap between the MILP time inside the slot (196 to 269 s) and the slot (about 300 s) is enumerator bookkeeping and checkpoint writing; I did not profile it. I make no prediction of how large the exact fronts are or how long they would take.

## 2. Independent global completeness queries

`math13.cpsat_model.Model.find_uncovered` (inspected in R6) searches the full feasible domain for a vector that no member weakly dominates. It ran on each candidate set after the set passed validity checks (both evaluators for every witness, no duplicates, mutual nondominance), even though each historical-style checkpoint has pending boxes, because the query does not depend on the MILP state.

All three returned **feasible** (CP-SAT OPTIMAL, a verified assignment). Each counterexample was re-evaluated by both evaluators and confirmed not weakly dominated by any stored vector (`counterexample_weakly_dominated_by_a_member` = false in all three). Each is a feasible vector the set does not cover, so it is either on the exact front or dominated by an undiscovered front vector, and **each set is provably incomplete**. I did not add these vectors to the sets (that would be a new mechanism). Leave-one-out controls apply only to independently completed fronts, so none were run. The checkpoints' own status (pending boxes, `complete = false`) agrees with the independent result; none was relabelled.

## 3. Individual certification (budget 300 s, used 239.9 s)

Every vector was certified by the three checks of R1 (`classify`): witness through both evaluators, CP-SAT attainability (exact vector), CP-SAT nondominance (dominator search INFEASIBLE). Results: 2,266/2,266 verified, 0 dominated, 0 unresolved, 0 unchecked, so no closure list of unchecked identities is needed (`unchecked_vectors` is empty for all three). Verified records from earlier phases (R6A fine covers, R5, R1) were reused by exact (instance, vector) identity where a vector coincided: 2, 10 and 10 vectors; the other 2,244 were checked now. The low overlap is expected: the earlier verified vectors are ε-cover representatives, which are sparse among exact-front vectors.

## 4. K = 8 and K = 16 compared

| Instance | K = 8 exact front | K = 8 enumeration effort (cumulative, incl. accepted and recovery runs) | K = 8 fine ε-cover reps | K = 16 certified vectors at 300 s | K = 16 pending boxes | K = 16 fine ε-cover reps |
|---|---|---|---:|---:|---:|---:|
| darkly | **666, complete** | 1,074 box solves, 11,239 calls, 51 s | 25 | ≥ 724 | 284 | 39 |
| flatly | **1,680, complete** | 2,955 box solves, 32,857 calls, 409 s | 137 | ≥ 754 | 372 | 549 |
| lux | **1,050, complete** | 1,838 box solves, 20,952 calls, 479 s | 124 | ≥ 788 | 262 | 473 |

- darkly-16 already holds more certified vectors (≥ 724) than the complete darkly-8 front (666) after 293 s, with 284 boxes still open, so its exact front is larger than the K = 8 one. For flatly and lux the K = 16 partial counts are below the K = 8 totals, which says nothing about the final sizes, since all three are incomplete.
- The fine ε-covers are much smaller than the exact K = 8 fronts, but I do **not** compute compression or recovery percentages for K = 16 because the exact fronts are unknown. The K = 8 ratios (e.g. 25 of 666) are not extrapolated.
- Set types stay distinct: complete encoded Pareto fronts (K = 8 only), certified partial fronts (the three K = 16 sets here), and ε-covers (all 18 configurations complete).

## 5. What is and is not claimed

- **Claimed:** 724, 754 and 788 K = 16 encoded Pareto vectors are individually verified (attained, nondominated), mutually nondominated, and independently certified; each K = 16 front is shown incomplete by a verified counterexample.
- **Not claimed:** any completeness for K = 16; any size estimate of the K = 16 fronts; exact compression or recovery for K = 16; that the K = 16 fronts are reachable in a longer run.
- Encoded objectives only; simulated CVD; historical power model.

## 6. Manifest integrity and preservation

`accepted_inputs.sha256` (70 files) and `MAIN_CLAIMS_ARTIFACTS.sha256` (77 files): 0 failures. Git shows only new files; no accepted checkpoint, certificate, ledger or manifest changed. The matplotlib cache was directed to the scratch directory, so none was created in the repository. The evidence ledger is untouched, as in R6A; consolidation is for R7.

## 7. Tests

`r6b_tests.py`: 8 tests pass (0.14 s; no solver call): dominance helper, identity-based reuse of earlier records, isolation, budget, empty initialization, every instance attempted and Darkly first, candidate-set validity and hashes, consistency between the global query outcome and the labels (a verified counterexample forbids a "complete" label; the checkpoint status is not relabelled), and the certification accounting (reused + newly checked + unchecked = vectors). No full regression suite was run.

## 8. Commands

```sh
PYTHONPATH=src:. .venv/bin/python -B -m research_finalization.r6b_enumerate --budget 900
PYTHONPATH=. math13/.venv/bin/python -B -m research_finalization.r6b_certify --budget 300
PYTHONPATH=. math13/.venv/bin/python -B -m unittest research_finalization.r6b_tests -v
```
Outputs in `research_finalization/r6b/`: `state/*.json` (resumable checkpoints; re-running `r6b_enumerate` resumes from them), `enumeration.json`, `enumeration.log`, `certificates.json`, `certification.log`, `*.stdout`.

## 9. Remaining limitations

- All three K = 16 exact fronts remain open (284, 372 and 262 pending boxes in the checkpoints). Continuing needs a new decision and budget; the checkpoints can be resumed.
- Pending-box counts did not fall, so the work remaining is not predictable from these runs.
- The R6B enumeration ran once and was not reproduced from scratch.

## 10. Changed files (all new, uncommitted)

`research_finalization/{R6B_REPORT.md, r6b_enumerate.py, r6b_certify.py, r6b_tests.py, r6b/}`.

Suggested commit message:

```
research(R6B): bounded exact enumeration for the K=16 instances

Run the Math 7 box enumeration (aggregated fallbacks, empty start) for darkly-16,
flatly-16 and lux-16 under a pooled 900 s budget: 724, 754 and 788 vectors, 284/372/262
pending boxes, 0 unresolved. All 2,266 vectors are individually attained and nondominated
(CP-SAT, 240 s). Global find_uncovered queries return verified feasible counterexamples,
so all three fronts are certified partial fronts, not complete. Accepted artifacts unchanged.
```
