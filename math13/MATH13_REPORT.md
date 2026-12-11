# Math 13: independent solver cross-validation (OR-Tools CP-SAT)

**Status: PASS.** No disagreements in any comparison. One limitation remains: CP-SAT's own enumeration of the darkly-8 front did not finish within its cap (see §5).

- **Solver:** OR-Tools CP-SAT 9.15.6755 (a SAT-based solver with lazy clause generation). It shares no code with the HiGHS MILP backends or the Math 2 oracle.
- **Small instances:** 626 checks against exhaustive enumeration, 0 mismatches.
- **Math 5:** all 18 payoff rows and all 150 ε-constraint cells agree on the six benchmark instances. CP-SAT certifies the 3 cells that HiGHS left uncertified.
- **darkly-8:** the 666-vector front is **independently certified complete**.
- **Stored sets:** all 3,289 stored certified vectors from Math 7 and 10, plus the 40 Math 5 front vectors, are proven nondominated.
- **Run:** 239.5 s of the 300 s budget, peak RSS 197 MB.

**Base:** commit `cb2c447`. All work is in `math13/`; no accepted file was modified. Everything concerns the **encoded** objectives: exact separation rank (F1), integer fidelity (F2) and integer modeled power (F3).

## 1. Independent model

`cpsat_model.py` builds the model directly from the instance JSON (the oracle contract used by `triobjective/instances/*.json`):

| Element | CP-SAT encoding |
| --- | --- |
| Domains | Boolean `x[r][a]`, `AddExactlyOne` per role |
| Conflicts | One clause per conflict tuple: not all members selected |
| F1 | `s_e = sep_e[a][b]` enforced by `x[i][a] ∧ x[j][b]`; `F1 = AddMinEquality(s_e)`, exact (not a bound) |
| F2, F3 | Linear sums of the stored integers plus `power_constant`; pair-power terms are supported the same way as `s_e` |
| Budgets | `F2 ≤ ε2`, `F3 ≤ ε3`, inclusive |
| Lexicographic order | Each stage is solved to OPTIMAL, its value fixed by an equality, then the next stage runs |
| ε-constraint | Max F1, then min `w2·F2 + w3·F3` subject to `F1 = z*`. The weights are Math 5's stored (R3, R2). |

**Same as the accepted models:**
- candidate domains, integer coefficients and hard constraints;
- the lexicographic orders and the ε-constraint definition.

Nothing is rescaled or rounded. Stage-2 coefficients reach about 4·10¹² and fit exactly in int64.

**Certification rule:**
- Only CP-SAT `OPTIMAL`, or `INFEASIBLE` for a feasibility verdict, counts.
- `FEASIBLE`, `UNKNOWN` and an exhausted budget are `UNCERTIFIED` and never counted as agreement.
- Tests force FEASIBLE and UNKNOWN statuses and check that neither is reported as certified or as infeasible.

**Verification of every returned assignment**, by two evaluators:
- `independent_evaluate` reads the raw JSON directly and shares no code with the model;
- the Math 2 oracle's `evaluate`.

Both must agree on feasibility and on (F1, F2, F3), and both must confirm the budgets. Each stage value must also equal the corresponding verified objective. Stored Math 5, 7 and 10 witness assignments were re-verified the same way: 3,289 stored points plus the 40 points on the Math 5 fronts.

**Dominance queries** (pure feasibility; no objective):
- `find_dominator(p)`: some feasible y with y ≥ p in every objective and strictly better in at least one. INFEASIBLE proves p is nondominated.
- `find_attainer(p)`: a feasible assignment whose vector is exactly p.
- `find_uncovered(N)`: some feasible y that no point of N weakly dominates. INFEASIBLE proves that N, if it is attainable and mutually nondominated, **is** the Pareto set.
- `pareto_front()`: a separate enumeration algorithm, not the Math 7 box method. It repeatedly takes the lexicographic (F1, F2, F3) optimum over feasible vectors that no point found so far weakly dominates.
  - Each optimum is nondominated: a dominator would either lie in the region and be lexicographically better, or be weakly dominated by a found point that then dominates the optimum.
  - When the region is INFEASIBLE, the enumeration is complete.

## 2. Small instances against exhaustive enumeration

**Instances (29):**
- the tie fixture;
- 24 seeded synthetic instances: 3–5 roles with 2–4 candidates each. Every third seed uses values in 0..3 to force ties, odd seeds add pair power, and 3 instances are infeasible;
- reduced real instances keeping the first 2 candidates per role (darkly-8, flatly-8, lux-8; 2,048 assignments each) and the first 3 for darkly-8 (177,147 assignments).

**Checks per feasible instance:**
- lexicographic optima in all 6 objective orders;
- an ε-constraint grid with oracle range weights, including an infeasible budget below the minimum F2;
- the complete Pareto set from `pareto_front()`;
- a completeness certificate on the oracle front, plus a negative control that drops one point and must be detected.

**Comparison:** objective vectors, and z\*/g\* for ε-constraint. Each returned assignment must be among the oracle's witnesses or attain an oracle-optimal vector.

| Set | Instances | Checks | Mismatches | Uncertified |
| --- | --- | --- | --- | --- |
| Tie fixture + synthetic | 25 (3 infeasible) | 530 | 0 | 0 |
| Reduced real (k = 2) | 3 | 72 | 0 | 0 |
| Reduced real (k = 3, darkly-8) | 1 | 24 | 0 | 0 |
| **Total** | **29** | **626** | **0** | **0** |

- **Ties:** 11 ε-constraint cells had several optimal vectors with the same g\*, and 2 lexicographic optima had several witness assignments. CP-SAT always returned one of the tied optima.
- **Pareto sets:** set equality held for all 26 feasible instances, with up to 36 vectors (196 enumeration solves in total).
- **Infeasible instances** were reported INFEASIBLE in every query.

## 3. The six main instances against Math 5

| Instance | Payoff rows (vector equal) | Certified cells: z\*, g\* equal | Infeasible cells: both INFEASIBLE | Math 5 uncertified cells | Front vectors proven nondominated | Wall |
| --- | --- | --- | --- | --- | --- | --- |
| flatly-8 | 3/3 | 17/17 | 8/8 | — | 7/7 | 1.3 s |
| flatly-16 | 3/3 | 17/17 | 8/8 | — | 9/9 | 7.4 s |
| darkly-8 | 3/3 | 20/20 | 5/5 | — | 5/5 | 1.2 s |
| darkly-16 | 3/3 | 20/20 | 4/4 | 1 → CP-SAT certified | 4/4 | 5.5 s |
| lux-8 | 3/3 | 16/16 | 9/9 | — | 7/7 | 1.2 s |
| lux-16 | 3/3 | 15/15 | 8/8 | 2 → CP-SAT certified | 8/8 | 7.2 s |

- **Assignments:** in every certified cell, the CP-SAT vector also equals Math 5's vector. All 18 payoff rows return the same assignment. Equality of assignments was not required.
- **The 3 cells Math 5 did not certify** are reported separately and are not counted as agreement:
  - **darkly-16** (ε2 = 28,145,790, ε3 = 2,077): HiGHS stage 1 stopped with incumbent 131 and bound 161 after a NUMERICAL_FAILURE. CP-SAT certifies z\* = 140 and g\* = 709,706,538,164. These are exactly the vector and g of the point Math 5 finally reported, (140, 26,638,802, 2,077).
  - **lux-16** (two cells, ε3 = 25,230): HiGHS stage 2 was FEASIBLE only. CP-SAT certifies z\* = 1,112 and g\* = 3,133,109,856,526, matching Math 5's incumbent (1,112, 25,175,754, 19,439).
  - The Math 5 numbers therefore turn out to be optimal. Math 5's own certification status is unchanged: these cells were uncertified there.
- **Longest single ε-constraint solve:** 0.49 s, out of the 10 s limit.

## 4. Darkly-8: complete Pareto set independently certified

**Input:** the Math 7 follow-up checkpoint `math7/state/darkly-8.followup.json`. It holds 666 distinct vectors and no pending boxes.

| Certificate component | Result | Time |
| --- | --- | --- |
| Stored witness re-verified (two evaluators) | 666/666 | — |
| `find_attainer`: vector attainable | 666/666 | 9.2 s |
| `find_dominator`: proven nondominated | 666/666 INFEASIBLE | 6.3 s |
| Mutual nondominance | yes | — |
| `find_uncovered(all 666)`: completeness | **INFEASIBLE** | 1.1 s |
| Negative control: drop (257, 15,541,022, 14,937) | found exactly that vector | 0.8 s |

**Conclusion:** the 666 vectors are exactly the encoded Pareto set of darkly-8. This confirms the Math 7 completeness claim with a different solver and a different argument: one global covering-infeasibility proof instead of box decomposition.

**By implication, Math 10 coverage on darkly-8:** Math 10 showed that its darkly-8 ε-sets cover all 666 vectors. Weak dominance is transitive, so that check now covers the entire feasible set. The ε-covering itself (in physical units) was not recomputed here.

## 5. Soundness of the other stored certified sets

Each stored vector's witness was re-verified, and the vector was then proven nondominated with `find_dominator`.

| Source | Vectors | Proven nondominated | Dominated | Uncertified |
| --- | --- | --- | --- | --- |
| Math 7 partial certified sets (flatly-8, lux-8) | 1,175 + 714 | 1,889 | 0 | 0 |
| Math 7 darkly-8 complete front | 666 | 666 | 0 | 0 |
| Math 10 representatives, all 15 runs (including the partial flatly-16 and lux-16 runs) | 49 (darkly) + 381 (flatly) + 304 (lux) = 734 | 734 | 0 | 0 |
| **Total** | **3,289** (plus 40 Math 5 front vectors in §3) | **3,289** | **0** | **0** |

All of these sets are also mutually nondominated.

## 6. Measurements

**Main run:**
- **Wall time:** 239.5 s of the 300 s budget; user CPU 509 s (8 CP-SAT workers).
- **Peak RSS:** 197 MB (`ru_maxrss`; 207 MB according to `/usr/bin/time -l`), on the M1 with 8 GB.
- **Per-call limit:** min(10 s, remaining). No call reached it.

**Breakdown:**

| Section | Time |
| --- | --- |
| Small instances | 69 s, of which 62 s is the pure-Python oracle on the 177,147-assignment instance |
| Six main instances | 24 s |
| Darkly-8 certificate (attain, nondominance, completeness) | 17 s |
| Darkly-8 self-enumeration (time-capped) | 60 s |
| Stored-set soundness | 69 s |

**Runs:** this is the second full run. The first (240.8 s) gave identical verdicts. It was repeated only to record peak RSS and after fixing a test-found defect in the instance reducer: `pair_power` was dropped, which did not affect any run instance because none has pair power.

## 7. Limitations and blockers

- **CP-SAT's own enumeration of the darkly-8 front is incomplete.** Within the 60 s cap, `pareto_front()` found 229 of 666 vectors, all of them in the Math 7 front, and is UNCERTIFIED. Its cost grows with the covering disjunctions, and the 300 s budget does not allow completing it. The completeness of the darkly-8 front is established by the certificate in §4, not by this enumeration.
- **No new complete fronts.** flatly-8, lux-8 and the K=16 instances were not enumerated to completion. Their stored sets are validated as sound only. The completeness and ε-coverage claims of Math 10 for flatly-8, lux-8 and darkly-16 were **not** re-certified. That would need the ε-covering in physical units (raw ΔE00 separation), which uses data outside the files in scope.
- **Exhaustive comparison only on small instances,** up to 177,147 assignments, because the oracle caps at 10⁶. On the full instances, CP-SAT is compared with Math 5's certified MILP results, not with enumeration.
- **Shared inputs:** the oracle's parser is used for input validation and the oracle's `evaluate` as one of the two evaluators. The model construction, solving and the second evaluator are independent of it.
- **Scope:** all statements concern encoded objectives, with CVD separation simulated and power a modeled historical Nexus One model. There are no physical claims.

## Deliverables

| Path | Contents |
| --- | --- |
| `cpsat_model.py` | CP-SAT model, certification rule, independent evaluator, dominance, attainment, completeness and enumeration queries |
| `run_math13.py` | Budgeted experiment (300 s) |
| `math13_tests.py` | 13 focused tests: oracle agreement, certification rules, verification, and the stored results |
| `results/math13_results.json` | Full per-check record (statuses, raw CP-SAT statuses, vectors, z\*/g\*, runtimes, input SHA-256) |
| `results/comparison_summary.csv` | One row per group and instance |
| `results/run_log.txt` | Run log |
| `requirements-math13.lock` | Pinned packages of the isolated environment |
| `README.md` | Reproduction |
