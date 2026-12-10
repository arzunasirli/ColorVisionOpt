# Math 11: witness-bounded certified ε-Pareto enumeration (formulation and proofs)

This is a problem-specific hybrid. It uses standard ideas (feasible incumbents as lower bounds in a certified search) and claims **no algorithmic novelty**.

## 1. Mechanisms considered and the one selected (chosen before benchmarking)

| Mechanism | Sound? | Useful here? | Decision |
| --- | --- | --- | --- |
| **Witness lower bounds in the certified separation search** (stages 1 and 4 of the Math 10 representative) | Yes. A verified feasible point proves only S* ≥ S(w); optimality still comes from MILP infeasibility proofs | Can skip the first feasibility solve and bisection steps below S(w) | **Selected** |
| Witness-based region pruning (closing boxes) | **No.** Boxes have only upper bounds on F2 and F3, and a witness gives no lower bound on other points' F2 or F3. Closing a box needs a certified bound, not a witness | — | Rejected (unsound) |
| Solver hints or MIP starts | Would be sound | **Unavailable:** `scipy.optimize.milp` (SciPy 1.15.3) has no initial-solution argument | Rejected (API blocker) |
| Witness-guided box priority | Sound: order does not affect Theorems 1–4 | Changes only anytime behavior, not total work, and weakens superset-first inheritance | Not selected |

## 2. Witnesses

**Source.** Witnesses come from the stored Phase 4C NSGA-II final archive (seed 0, 10,000 evaluations). This is a **cached-witness (warm-start) experiment**: the recorded search time is added to the hybrid's end-to-end time, but NSGA-II is not re-run.

**Verification.** Each archive entry (candidate indices plus claimed vector) is mapped to candidate ids and verified with `triobjective.run_math5.verify`, the same independent evaluator used for representatives:
- encoded objectives;
- full-precision separation and fidelity;
- every hard constraint.

An entry is **rejected** if verification fails or the claimed vector differs. Only verified witnesses enter the pool W.

**Status.** A witness is a feasible point. It is never an optimality certificate.

## 3. Witness-bounded threshold search

**Setting.** For bounds (e₂, e₃) (a box in stage 1; (r₂, r₃) in stage 4), let L be the largest F1 among witnesses in W with F2 ≤ e₂ and F3 ≤ e₃ (if any).
- Stage 4 may also use the **internal incumbent**: the stage-3 solver assignment, verified the same way.
- Levels are the distinct separation ranks ≤ the static bound, as in the accepted solver.

**Search:**
- **Start:** without a witness, solve the lowest level exactly as the accepted search does. With a witness, start the lower index at L, with no solve.
- **Bisect:** bisect between the lower index and the top level.
  - A verified MILP solution at level λ raises the lower index to its F1.
  - A certified INFEASIBLE at λ lowers the upper index below λ.
  - Any other status stops the search as **uncertified**.
- **Contradiction:** a verified solution above a proven-infeasible level is also treated as uncertified.
- **Result:** OPTIMAL when lower = upper. The returned assignment is the best verified point: either a MILP solution or the witness.

**Lemma 1 (exactness).** If the search returns OPTIMAL with value z, then z = max {F1(x) : x ∈ X, F2(x) ≤ e₂, F3(x) ≤ e₃}.

*Proof.*
- **z is attained:** the returned assignment is verified feasible within the bounds.
- **Nothing above z is feasible:** let U be the final upper index. Every level above U was proven infeasible, so no feasible x has F1 > levels[U], and lower = upper means levels[U] = z.

The witness affects only *where the search starts*, never *what is certified*. ∎

**Corollary (identical representatives).** The certified stage-1 and stage-4 values match those of the Math 10 search. Stages 2 and 3 are unchanged. So the hybrid representative vector of any box equals the Math 10 representative vector: it is unique by Math 10 Lemma A. The witness assignment returned in stage 4 has F2 = r₂ and F3 = r₃ by the same lemma, and this is checked.

**Theorem (coverage, soundness and termination preserved).** With every box processed in the same order and the same child and inheritance rules, the hybrid produces the same box records and representative vectors as Math 10. The exception is a box certified by one method but left UNRESOLVED by the other, and that is reported. Math 10 Theorems 1–4 therefore apply unchanged:
- every representative is an exact Pareto vector;
- coverage is complete once no box is pending or unresolved;
- termination holds;
- after interruption, the residual region is the set of pending or unresolved boxes.

**No discarded region.** The hybrid never removes or closes a box and never changes a child bound. Witnesses affect only the starting index of searches inside a box, so no uncovered feasible region can be discarded silently.

**Failure modes.** These are all handled conservatively:
- an invalid witness is rejected before use;
- a witness outside the bounds is ignored;
- a dominated witness is admissible (it is just a weaker bound);
- duplicate witnesses are harmless;
- an uncertified stage leaves the box UNRESOLVED, never infeasible.
