# R6A (with closure): the three K = 16 fine ε-covers

**Result: all three K = 16 fine covers were enumerated to completion (0 pending, 0 unresolved boxes) and are now fully certified:** encoded coverage and refined raw coverage (CP-SAT), every representative individually verified (39/39, 549/549, 473/473; 0 dominated, 0 unresolved), and all leave-one-out controls resolved and verified. The first R6A pass (300 s) left two gaps for flatly-16 and lux-16 (190 of 549 and 181 of 473 representatives checked; 6 of 8 control queries resolved). A closure run (§3b, 162.5 s of the 600 s allowed) finished exactly those checks. The tables below show the final state; the historical receipts of the first pass are preserved in `r6a/certificates.json`.

| | darkly-16 fine | flatly-16 fine | lux-16 fine |
|---|---:|---:|---:|
| Representatives | **39** | **549** | **473** |
| Pending / unresolved boxes | 0 / 0 | 0 / 0 | 0 / 0 |
| Enumeration stop | complete | complete | complete |
| Box solves / MILP calls | 49 / 1,030 | 818 / 17,824 | 698 / 15,064 |
| Enumeration wall time | 10 s | 354 s | 363 s |
| Encoded ε-coverage (CP-SAT) | CERTIFIED_COVERED | CERTIFIED_COVERED | CERTIFIED_COVERED |
| Raw exact-ε, **standard** query | COUNTEREXAMPLE (false positive) | COUNTEREXAMPLE (false positive) | COUNTEREXAMPLE (false positive) |
| Raw exact-ε, **refined** (R5 procedure) | CERTIFIED_COVERED, 2 exclusions | CERTIFIED_COVERED, 26 exclusions | CERTIFIED_COVERED, 19 exclusions |
| Witnesses through both evaluators | 39/39 | 549/549 | 473/473 |
| Per-representative CP-SAT check (attained, nondominated) | 39/39 | **549/549** (190 in pass 1 + 359 in closure) | **473/473** (181 + 292) |
| Dominated / unresolved representatives | 0 / 0 | 0 / 0 | 0 / 0 |
| Leave-one-out control (same 8 sampled) | 7 counterexamples, 1 redundant | 4 counterexamples, 4 redundant, 0 unresolved | 7 counterexamples, 1 redundant, 0 unresolved |
| Corrupted witness rejected | yes | yes | yes |
| **Label** | **fully certified** | **fully certified** | **fully certified** |

## 1. Tolerance and setup (task 1)

Verified against the existing definition before running: ε₁ = 0.5 ΔE00, ε₂ = 0.10 ΔE00, ε₃ = 5.58e-5 mW/pixel = 0.0558 µW/pixel (`HELD_BOUND`), giving the conservative integer tolerances E2 = 100,000 and E3 = 1,794 (floor rules and the 1e-9 separation guard unchanged). `math13b/results/inputs.json` carries the same values. Nothing about the encoding was changed.

Reused unchanged: `math10.eps_pareto` (`EpsEnumerator`, `milp_eps_solver`), `math10.run_math10.levels_raw`, the Math 10B exact fallback variants (presolve off, presolve off + exact coefficient reduction, aggregated rows with presolve on and off), the Math 7 independent verifier inside every box solve, and for certification Math 13, Math 13B, the R1 `classify` and the reviewed R5 `refine_raw_coverage`. The new code (`r6a_enumerate.py`, `r6a_certify.py`) only orchestrates these.

## 2. Execution (task 2)

Each cover started from an **empty** state in `research_finalization/r6a/state/`; no coarse or medium information was reused. No accepted file was written. Pooled budget 900 s: pass 1 gave darkly-16 up to a third, flatly-16 a half of what remained, lux-16 the rest; a finished instance returns its time. Actual: darkly-16 10 s (allotted 300), flatly-16 354 s (of 445), lux-16 363 s (of 535). **Total 727.7 s of 900 s; the budget was not extended and no second pass was needed.** Checkpoints were saved every 10 box solves. No box ended UNRESOLVED, so no new fallback was needed beyond the existing exact variants that run inside the box solver. Peak RSS 222 MB.

## 3. Independent certification, first pass (budget 300 s, used 298.1 s; peak RSS 276 MB). Superseded where stated by §3b

Integrity (all three): SHA-256 recorded, zero pending and unresolved boxes, child-box closure under E2 = 100,000 and E3 = 1,794 (0 children missing, which proves the fine tolerance was used), no duplicate vectors, mutual nondominance, all witnesses pass both evaluators.

**Coverage.** Encoded coverage is INFEASIBLE (certified) for all three, in 1.1 s, 6.5 s and 6.9 s. The standard raw exact-ε query returns a counterexample for all three, as for the R5 lux-16 medium cover: the standard cut subtracts worst-case rounding slack, so it flags vectors that might be raw-uncovered. The reviewed R5 refinement checks each returned assignment with two evaluators and an unrounded double-precision evaluation, and excludes it only when a representative raw-covers it with a strict, floating-point-safe margin (negative in all three coordinates). It then re-asks CP-SAT; INFEASIBLE proves every feasible assignment is raw-covered, except the k verified exclusions, which are individually raw-covered. Results: 2, 26 and 19 exclusions (5 s, 66 s, 50 s); every excluded assignment has strictly negative margins in separation, fidelity and power (power margins about −1e-7 to −3.5e-7 mW/pixel; separation margins −0.5 to −1.35 ΔE00). A genuine counterexample would have returned `GENUINE_RAW_COUNTEREXAMPLE`. **The standard and refined certificates are recorded separately** (`certificates.json`, `*_raw_refinement.json`). None of the three has the standard raw certificate. The refinement uses IEEE double precision, not exact arithmetic.

**Per-representative checks (witness, CP-SAT attainability, CP-SAT nondominance), first pass.** Spread evenly across covers within the remaining time after coverage and controls: darkly-16 39/39; flatly-16 190 of 549; lux-16 181 of 473. Every checked representative was verified (0 dominated, 0 unresolved). **The unchecked 359 and 292 are NOT_CHECKED; they are not claimed individually nondominant.** Coverage does not depend on this: an ε-cover needs only that each representative is an attained vector, and attainment of all 549 and 473 is established by the two-evaluator check of every stored witness. What is missing is the individual-nondominance statement (as in C06 or E07) for those representatives.

**Negative controls, first pass (completed in §3b).** (a) Seeded leave-one-out sample of 8 representatives per cover: each removal must give a verified counterexample or be reported redundant. darkly-16: 7 counterexamples, 1 redundant, pass. flatly-16: 4 counterexamples and 2 redundant, all verified, but 1 query was UNRESOLVED (30 s call limit or time cap) and 1 NOT_RUN. lux-16: 6 counterexamples, verified, 1 UNRESOLVED and 1 NOT_RUN. My pre-declared rule requires zero unresolved queries, so these two controls are recorded as not passed. In substance no control contradicted anything: every completed query produced a verified result, and each cover had several verified counterexamples, which shows the query can detect a missing representative. (b) A corrupted witness is rejected by the two-evaluator check (3/3). The controls from R5 against accepted partial covers were not repeated, since no partial fine cover exists.

## 3b. Closure run (only the missing checks)

`r6a_closure.py` (CP-SAT env; budget 600 s, **used 162.5 s; peak RSS 202 MB**) read the historical `certificates.json` unchanged and wrote `closure.json`, `certificates_final.json` and `closure.log`. No enumeration, no global coverage certificate and none of the 410 verified representatives was rerun.

- **Leave-one-out controls.** The original seeded sample (`Random(0)`, 8 representatives) was regenerated and matched the stored removed vectors row by row (the run aborts if it differs); only the four unfinished rows were re-queried, with a 120 s limit instead of the first pass's shared cap. Results: flatly-16 row 6 (was UNRESOLVED) INFEASIBLE in 8.8 s, so the removed representative is redundant; flatly-16 row 7 (was NOT_RUN) INFEASIBLE in 8.0 s, redundant; lux-16 row 6 (was UNRESOLVED) a feasible counterexample in 5.5 s, independently verified by two evaluators and every cut and covered by the removed representative; lux-16 row 7 (was NOT_RUN) INFEASIBLE in 6.9 s, redundant. No sample was replaced. "Redundant" is reported only for INFEASIBLE; none of the four was decided by a timeout. The earlier UNRESOLVED/NOT_RUN rows were time-cap effects of the first pass, not hard queries (all four finished in under 9 s).
- **Representatives.** Unchecked representatives were found by vector identity (a vector with no verified record), not by position: 359 for flatly-16 and 292 for lux-16, 651 in all, matching the earlier counts. Each passed the two-evaluator witness check, CP-SAT attainability (OPTIMAL, exact vector) and nondominance (dominator search INFEASIBLE): 651/651 verified, 0 dominated, 0 unresolved. The merged records contain every state vector exactly once.
- **Labels** are assigned by the declared rule only: integrity, encoded coverage, refined raw coverage, all representatives verified, no dominated or unresolved, every control resolved and verified, corrupted witness rejected. All three covers satisfy it.

## 4. Comparison with the accepted covers (task 4)

Representatives and solver effort. Coarse and medium counts are from the accepted covers. Calls and times for flatly-16 and lux-16 coarse/medium are cumulative over the original, recovery and continuation runs of those states, so they are indicative only. The fine runs are single runs from empty.

| Instance | Coarse reps | Medium reps | **Fine reps** | Coarse / medium / **fine** box solves | Coarse / medium / **fine** MILP calls | Coarse / medium / **fine** solver time (s) |
|---|---:|---:|---:|---|---|---|
| darkly-16 | 5 | 7 | **39** | 9 / 10 / **49** | 124 / 171 / **1,030** | 1.1 / 1.7 / **9.9** |
| flatly-16 | 102 | 291 | **549** | 145 / 445 / **818** | 2,835 / 9,186 / **17,824** | 53 / 168 / **349** |
| lux-16 | 78 | 264 | **473** | 113 / 374 / **698** | 2,120 / 7,773 / **15,064** | 44 / 175 / **360** |

Certification status: coarse and medium covers of flatly-16 and lux-16 were certified (E02/E03, E07 for medium; lux-16 medium only by the refined raw procedure); darkly-16 coarse and medium were certified in Math 13B. The fine covers add: encoded coverage certified for all three; raw coverage certified by the refined procedure for all three, never by the standard one.

Effect of tighter tolerances. In these runs, tighter tolerances increased the representative count and the solver effort on all three instances (fine / medium: 5.6×, 1.9× and 1.8× representatives for darkly-16, flatly-16 and lux-16; solve time 5.8×, 2.1× and 2.1×). The count rose with every tightening here, but I make **no claim of monotonic growth in general, and no claim that these covers have minimum cardinality**: they are what the box procedure returns, not optimized sets. The fine cover is not derived from, and not implied by, the medium or coarse covers; each was certified on its own.

## 5. Status of the 18 ε-cover configurations

| Instance | K = 8 coarse / medium / fine | K = 16 coarse / medium / fine |
|---|---|---|
| darkly | complete (3) | complete (2) + **fine complete (R6A)** |
| flatly | complete (3) | complete (2, medium via R5) + **fine complete (R6A)** |
| lux | complete (3) | complete (2, medium via R5) + **fine complete (R6A)** |

**18 of 18 covers are complete (0 partial, 0 not attempted).** Certification: encoded coverage is certified for all 18. Raw exact-ε coverage has a standard certificate for 14 covers and a refined one for 4 (lux-16 medium from R5, and the three fine covers). All three fine covers are fully certified under the declared rule.

## 6. What is and is not claimed

- **Claimed:** three complete fine K = 16 additive ε-covers (encoded), with CP-SAT certificates of encoded coverage and refined raw exact-ε coverage. The evidence is independent of the MILP: CP-SAT returns INFEASIBLE on the uncovered-vector query.
- **Claimed for all three covers:** every representative individually attained and nondominated (1,061/1,061 over the three covers), and the declared leave-one-out and corrupted-witness controls pass.
- **Not claimed:** a standard raw certificate for any fine cover (all three use the refined procedure); minimum cardinality; any Pareto-front completeness for K = 16; that the fine covers follow from the medium or coarse ones.
- The refined procedure is reviewed, but it is a floating-point check with a safety margin and was previously used for one exclusion; here it uses up to 26. The exclusions are listed with their margins in `*_raw_refinement.json` for audit.

## 7. Manifest integrity and preservation

`accepted_inputs.sha256` (70 files) and `MAIN_CLAIMS_ARTIFACTS.sha256` (77 files) verify with 0 failures. Git shows only new files (`r6a/`, three drivers, tests); no accepted checkpoint, certificate, ledger or hashed artifact was modified. Evidence-ledger consolidation is deferred to R7, as asked. A transient `.cache/matplotlib` directory created by the refinement subprocess was removed.

## 8. Tests

`r6a_tests.py`: 12 tests pass (0.05 s; reads stored results), 7 for the first pass and 5 for the closure (historical receipt hash unchanged, no historical record rerun, identity-based coverage of every vector exactly once, original control sample unchanged and only verified results count as resolved, label only when every check holds). The first 7 check the fine tolerance against the accepted definition, budget and isolation, Darkly-first order, per-cover integrity, separate standard and refined raw certificates (every exclusion strictly raw-covered), the counts of checked and unchecked representatives, and that the control rule was not relaxed. No full regression suite was run.

## 9. Commands

```sh
PYTHONPATH=src:. .venv/bin/python -B -m research_finalization.r6a_enumerate --budget 900
PYTHONPATH=. math13/.venv/bin/python -B -m research_finalization.r6a_certify --budget 300 --project-python .venv/bin/python
PYTHONPATH=. math13/.venv/bin/python -B -m research_finalization.r6a_closure --budget 600
PYTHONPATH=. math13/.venv/bin/python -B -m unittest research_finalization.r6a_tests -v
```
Outputs in `research_finalization/r6a/`: `state/*-fine.json` (checkpoints), `enumeration.json`, `enumeration.log`, `certificates.json` (historical first pass), `certificates_final.json` (merged), `closure.json`, `closure.log`, `certification.log`, `*_raw_refinement.json`, `*.stdout`.

## 10. Remaining limitations

- No certification gap remains for the three fine covers. The only qualification on raw coverage is the next point.
- Raw coverage is certified only by the refined, double-precision procedure with exclusions.
- Encoded and modeled-power units only; simulated CVD.
- Enumeration ran once; the result is not reproduced from scratch. Because the enumerator is deterministic given solver results and the covers are independently certified, the claims do not depend on a rerun.

## 11. Changed files (all new, uncommitted)

`research_finalization/{R6A_REPORT.md, r6a_enumerate.py, r6a_certify.py, r6a_closure.py, r6a_tests.py, r6a/}`. Total additional solver time after the first pass: 162.5 s.

Suggested commit message:

```
research(R6A): complete and fully certify the three K=16 fine epsilon-covers

Enumerate darkly-16 (39), flatly-16 (549) and lux-16 (473) fine covers from empty
state with the Math 10 algorithm and exact fallbacks (0 pending, 0 unresolved; 728 s
of 900 s). Encoded coverage certified by CP-SAT for all three; raw exact-epsilon
coverage certified by the refined R5 procedure (2, 26, 19 verified exclusions).
All 1,061 representatives are individually attained and nondominated (CP-SAT) and every
leave-one-out control is resolved and verified; the closure run finished the 651
representatives and four control queries left open in the first pass.
18 of 18 epsilon-cover configurations are now complete. Accepted artifacts unchanged.
```
