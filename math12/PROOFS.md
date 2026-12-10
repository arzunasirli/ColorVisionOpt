# Math 12: certified dynamic conflict-constraint generation

This is a problem-specific application of established outer-loop constraint generation (row generation, or a "lazy constraint" loop implemented by re-solving). **No new general-purpose algorithm is claimed.** SciPy's `milp` has no callback API, so the loop re-solves a rebuilt model each iteration.

## 1. Subproblem (unchanged from Math 8)

For an instance with exactly-one assignment variables x, a separation level λ and an optional power budget ε₃:

  P:  minimize F2(x)  subject to  Σ_c x_ic = 1 for every role i,  F3(x) ≤ ε₃,  and every conflict row of C.

**The conflict set C.** C contains every pair (i, c, j, d) such that either:
- the pair is a hard conflict (WCAG contrast or critical separation, from the accepted instance); or
- the pair is a threshold conflict: an edge (i, j) with D_ij(c, d) < λ.

Its row is x_ic + x_jd ≤ 1.

**Reference model.** This is exactly the accepted pairwise threshold MILP (`math8.run_benchmark.pairwise_model`). The encoded objective F2 and all bounds are unchanged.

## 2. Algorithm (outer loop)

**Start.** R₀ is P without any conflict rows: assignment rows and the F3 budget row only. This initial subset (the **empty conflict subset**) is predeclared.

**Iteration k:**
1. Solve R_k with HiGHS under the accepted settings.
2. If R_k is certified **infeasible** (HiGHS kInfeasible): return INFEASIBLE.
3. If no integral incumbent x_k is available (time limit): stop as UNKNOWN.
4. Check x_k independently against the **complete** set C by direct table lookup. This does not use R_k's rows.
5. If x_k violates some rows V_k ⊆ C, set R_{k+1} = R_k plus new rows:
   - **Variant A (pairwise):** each violated row (i, c, j, d) ∈ V_k.
   - **Variant B (aggregated):** for each violated (i, c, j, d), the aggregated rows x_ic + Σ_{d' ∈ N_ij(c)} x_jd' ≤ 1 and x_jd + Σ_{c' ∈ N_ji(d)} x_ic' ≤ 1, where N_ij(c) = {d' : (i, c, j, d') ∈ C}.
6. If x_k violates no row of C, it is feasible for P:
   - it is **certified optimal** if the R_k solve is OPTIMAL and its dual bound closes the gap (ceil(dual − 10⁻⁶) ≥ F2(x_k)) and x_k passes independent verification;
   - otherwise it is reported as FEASIBLE (uncertified), with the restricted dual bound as a valid lower bound.

**Deadline.** Each solve gets min(per-call limit, remaining subproblem budget). When the budget is exhausted the loop stops. It reports the best P-feasible incumbent found (if any) as FEASIBLE, or else UNKNOWN. It **never** reports OPTIMAL or INFEASIBLE unless certified in the sense above.

## 3. Proofs

**Lemma 1 (validity of added rows).**
- *Variant A:* every added row is a row of P.
- *Variant B:* every added row is valid for the integer feasible set of P. Under the exactly-one rows, the aggregated row for (i, c, j) is satisfied by every binary x satisfying the pairwise rows of C (Math 7 Proposition 1). Every point satisfies the assignment rows: if x_ic = 0 the row reads Σ_{d'∈N} x_jd' ≤ 1; if x_ic = 1, every pairwise row forces x_jd' = 0.

Hence X(P) ⊆ X(R_k) for all k, where X(·) is the integer feasible set. ∎

**Lemma 2 (restricted bound).** opt(R_k) ≤ opt(P). Any certified or dual bound of R_k is a valid lower bound for P.

*Proof.* By Lemma 1, R_k is a relaxation of P with the same objective. ∎

**Theorem 1 (global optimality).** If the loop returns OPTIMAL with x_k, then x_k is optimal for P.

*Proof.* x_k satisfies every row of C (step 4), the assignment rows and the F3 budget (it is feasible for R_k, and this is verified independently), so x_k ∈ X(P). By certification, F2(x_k) = opt(R_k) ≤ opt(P) (Lemma 2) ≤ F2(x_k). ∎

**Theorem 2 (infeasibility).** If R_k is certified infeasible, then P is infeasible.

*Proof.* X(P) ⊆ X(R_k) = ∅. ∎

**Theorem 3 (finite termination).**
- **Bounded growth:** each non-final iteration adds at least one row that x_k violates. Such a row cannot already be in R_k, because x_k is feasible for R_k. There are finitely many candidate rows: |C| pairwise rows, or at most 2·|C| distinct aggregated rows. So at most that many non-final iterations occur.
- **Finite solves:** each solve terminates (a finite MILP under a time limit).
- **Deadline:** with a deadline the loop also stops by time; Theorems 1 and 2 hold for whatever it returns. ∎

**Corollary (no certification of infeasible incumbents).** An incumbent violating any omitted original row is never returned, because step 4 checks the complete set C before any certification. Uncertified intermediate solutions (time limit, numerical failure, open gap) are never reported as OPTIMAL. A failed solve is never reported as INFEASIBLE: only a HiGHS kInfeasible proof of R_k is.

**Ties.** Multiple optimal assignments may exist. The certified objective value is unique, and any returned optimal assignment is acceptable; agreement is checked on values.

## 4. Predeclared benchmark settings

- **Instances:** the Math 8 instances. K=32 and K=64 are primary; K=16 is the control.
- **Subproblems:** the Math 8 subproblems S1, S2 and S3 (normalized separation λ ∈ {1.0, 2.0}, power budgets F3 ≤ F3(original) and ⌊F3(original)/2⌋).
- **Formulations:** full pairwise, full aggregated, dynamic A and dynamic B.
- **Solver settings:** the same HiGHS settings for all (presolve on, zero relative and absolute gap).
- **Budgets:** per-call limit 10 s; per (subproblem, formulation) wall budget 15 s, including model building, rebuilding and constraint checking.
- **Run order:** sequential; strict total budget 300 s; rows checkpointed incrementally.
