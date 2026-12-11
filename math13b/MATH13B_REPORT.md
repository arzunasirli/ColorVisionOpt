# Math 13B: independent verification of additive ε-coverage

**Status: PASS.**
- **Certified:** all **13 of 13** completed Math 10 and Math 10B covers are certified by OR-Tools CP-SAT. Each is certified in two separate senses: encoded coverage, and raw-objective coverage at the exact stated tolerances.
- **Controls:** the negative controls produce independently verified counterexamples.
- **Partial covers:** none is certified.
- **Run:** 12.3 s of the 300 s budget, peak RSS 211 MB.

**Base:** `b7ba56f` (Math 13). All work is in `math13b/`. Earlier phases were not modified. The phase reuses the isolated Math 13 environment and model, `math13/cpsat_model.py`.

## Method

**The question.** For a representative set R and tolerance ε, CP-SAT searches for a **feasible** assignment whose vector y is ε-covered by no r ∈ R.
- Coverage is **certified only if CP-SAT returns INFEASIBLE**.
- A FEASIBLE answer is a counterexample, and it is re-verified independently.
- UNKNOWN or a timeout means not certified.

**Inputs reused unchanged:**
- the accepted instances (`triobjective/instances`);
- the representative sets (`math10/state`, `math10b/state`);
- the raw separation levels, from `math10.run_math10.levels_raw`. That loader re-verifies every rank against the published distances. The levels are exported read-only by `extract_inputs.py`, which runs in the project environment.
- the tolerances, E₂/E₃ and rounding bounds, from `math10.eps_pareto`.

**Two coverage notions, checked separately:**

| Notion | r covers y when | Integer encoding of "not covered by r" |
| --- | --- | --- |
| **Encoded** (Math 10 Theorem 2, identical to `eps_pareto.covers`) | L[r₁] ≥ L[y₁] − ε₁, r₂ ≤ y₂ + E₂, r₃ ≤ y₃ + E₃. L is the full-precision raw ΔE00 levels. | F1 ≥ t_r + 1, or F2 ≤ r₂ − E₂ − 1, or F3 ≤ r₃ − E₃ − 1 |
| **Raw, exact ε** (unrounded area-weighted values) | S(r) ≥ S(y) − ε₁, D(r) ≤ D(y) + ε₂, P(r) ≤ P(y) + ε₃ | F1 ≥ t_r + 1, or F2 < r₂ − 10⁶ε₂ + 11, or F3 < r₃ − ε₃Q/p_ref + 12, in exact rationals |

- **Separation threshold:** t_r = max{k : L[r₁] ≥ L[k] − ε₁}, computed with Math 10's own float expression. S is exact, so the separation condition is identical in both notions.
- **Raw cut construction:** it absorbs the Math 10 rounding bounds in the worst case: |F2 − 10⁶D| ≤ 11·½ and |F3 − P·Q/p_ref| ≤ 12·½. It is therefore a **superset** of the vectors that are raw-uncovered, and INFEASIBLE proves raw coverage at the exact ε.
- **Raw is the stronger claim.** Math 10 itself claimed only ε + 2δ in unrounded units, and that claim follows from encoded coverage by arithmetic.
- **Not included:** the full-render held-pixel term, which Math 10 also excludes.

## Results: completed covers

All covers below are CP-SAT INFEASIBLE in both notions. The representatives' witnesses were re-verified with two evaluators.

| Priority | Instance | Tolerance | Source | \|R\| | Encoded | Raw, exact ε | CP-SAT time (enc / raw) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | darkly-8 | coarse | Math 10 | 5 | **certified** | **certified** | 0.05 / 0.05 s |
| 1 | darkly-8 | medium | Math 10 | 7 | **certified** | **certified** | 0.06 / 0.06 s |
| 1 | darkly-8 | fine | Math 10 | 25 | **certified** | **certified** | 0.10 / 0.09 s |
| 2 | flatly-8 | coarse | Math 10 | 42 | **certified** | **certified** | 0.11 / 0.11 s |
| 2 | lux-8 | coarse | Math 10 | 33 | **certified** | **certified** | 0.11 / 0.11 s |
| 2 | darkly-16 | coarse | Math 10 | 5 | **certified** | **certified** | 0.31 / 0.31 s |
| 2 | flatly-16 | coarse | **Math 10B recovery** | 102 | **certified** | **certified** | 1.16 / 1.21 s |
| 2 | lux-16 | coarse | **Math 10B recovery** | 78 | **certified** | **certified** | 1.25 / 1.20 s |
| 3 | darkly-16 | medium | Math 10 | 7 | **certified** | **certified** | 0.49 / 0.48 s |
| 3 | flatly-8 | medium | Math 10 | 72 | **certified** | **certified** | 0.15 / 0.15 s |
| 3 | lux-8 | medium | Math 10 | 61 | **certified** | **certified** | 0.14 / 0.15 s |
| 3 | flatly-8 | fine | Math 10 | 137 | **certified** | **certified** | 0.23 / 0.22 s |
| 3 | lux-8 | fine | Math 10 | 124 | **certified** | **certified** | 0.23 / 0.23 s |

**Totals:**
- encoded coverage: **13 of 13** certified;
- raw coverage at exact ε: **13 of 13** certified;
- by priority: 3 + 5 + 5 covers;
- all six completed coarse covers, darkly-8 included: 6 of 6.

## Negative controls

**Intentionally incomplete covers:** the darkly-8 coarse cover with each of its 5 representatives removed in turn.
- **Result:** 5 of 5 returned a counterexample.
- **Each counterexample was checked independently:**
  - its assignment re-evaluates to the claimed vector under both evaluators and is feasible;
  - it violates every remaining cut;
  - Math 10's `covers` confirms that no remaining representative covers it, while the removed representative, and the full set, does.

**Natural controls:** the two partial Math 10B covers, flatly-16 medium (49 pending boxes) and lux-16 medium (53 pending boxes).
- **Result:** both return a counterexample, and **each lies inside a stored pending box**, as Theorem 4 predicts.
- **Status:** not certified, and they are not claimed complete.

## Tests

`math13b_tests.py`: **7 of 7 pass.**
- **Threshold:** t_r matches Math 10's `covers` for every rank pair checked.
- **Raw cut:** it equals the worst-case rounding condition, and it is never tighter than the encoded cut.
- **Agreement with enumeration:** CP-SAT's uncovered search agrees exactly with exhaustive enumeration on the three reduced real instances (2,048 assignments each). That covers 3 tolerances × 4 representative sets (the full Pareto set plus random subsets) × 2 notions, for 72 queries: 18 covered and 54 with counterexamples.
- **Stored results:** certification only on INFEASIBLE, controls detected and verified, partial covers never certified, and the budget and memory limits respected.

## Blockers and limitations

- **No blockers.** Every completed cover fit within the budget.
- **flatly-16 medium and lux-16 medium** remain partial covers, as in Math 10B. They are not certified and have counterexamples.
- **Scope of raw coverage:** it concerns unrounded area-weighted model values, given Math 10's stated rounding bounds. The full-render held-pixel term is outside it, as in Math 10.
- **Shared inputs:** the separation levels come from the accepted loader, run read-only in the project environment. The solver, the coverage encoding and the counterexample checks are independent of the HiGHS-based Math 10 code.
