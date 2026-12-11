# Phase 5A4 formulation and proofs

Notation follows Phase 5A2/5A3. `R` is the set of compiled high-confidence relations `(a, b, φ)`, each with floor `φ`
(5 under F5, `max(5, δ₀)` under P, where `δ₀` is the original robust separation). For candidates `x_a`, `x_b`:
`δ(x_a, x_b) = min_{s ∈ {normal, protan M100, deutan M100, tritan Brettel}} ΔE00(sim_s(x_a), sim_s(x_b))`.

**Proposition 1 (hard floor encoding is exact).** For every compiled relation the model forbids exactly the candidate pairs with
`δ < φ`. If both roles are variables, these are binary conflicts. If one end is fixed at `c`, they are unary restrictions `δ(x_a, c) < φ`, encoded by pairing the forbidden candidate with every
candidate of another role, as in the accepted encoding. Every feasible assignment therefore satisfies `δ ≥ φ` in every primary scenario. *Proof.* Conflicts are generated
from the same `δ` table the evaluator uses, so the enumeration covers all pairs. A pair is excluded iff `δ < φ − 10⁻⁹`. The test `test_floor_conflicts_cover_every_pair_below_the_floor…` checks both cases. ∎

**Proposition 2 (no silent relaxation).** Relations only add conflicts or critical edges. Nothing in Phase 5A4 removes a conflict, lowers a floor or changes a threshold. Contrast quarantine is the
unchanged Phase 5A3 rule for individually unsatisfiable *contrast* contexts, and it is reported. Critical relations are never quarantined.
Hence, if the model with relations is infeasible, the result is INFEASIBLE with no palette. If one relation alone has every pair below its floor, it is listed as an
individually infeasible relation, a solver-independent certificate. ∎

**Proposition 3 (preservation).** All Phase 5A3 constraints and domains are produced by the unchanged Phase 5A3 code. The relations are appended after them. The Phase 5A3 statements
(expansion soundness X ⊆ X⁺, preservation, termination under caps) therefore carry over. The feasible set with relations is the Phase 5A3 feasible set intersected with
`{δ ≥ φ}`. Policy P's feasible set is contained in F5's (`φ_P ≥ φ_F5`), so P is infeasible whenever F5 is, and P's optimum is never better.

**Proposition 4 (termination).** Detection is one finite DOM scan. Relations are pairs of representatives, at most 24 per family. The solve loop is Phase 5A3's
(≤ 5 iterations, ≤ 3 scroll positions, 12 s per MILP with one presolve retry).

**Proposition 5 (audit soundness and limits).** The S6 audit reads computed paints after rendering. If the painted roles are exactly the selected candidates (checked by
the Phase 5A3 read-back) and a relation's members are painted only through their mapped roles, then the rendered `δ` equals the model's `δ` and compiled relations cannot regress.
Regressions can still occur for relations that were not compiled, for uncertain suggestions, or when a member's paint is shared with another role. These are detected
and give REVIEW_REQUIRED. The audit covers only detected relations: a semantic distinction with no structural or state evidence is invisible to it. Passing it does not certify accessibility.

**Optimality.** Certified results are optimal for the finite expanded domains, the compiled contrast, edge and floor constraints, and the objective order. The minimum-deviation default optimizes fidelity first, so separation is
only maximized among the minimum-deviation palettes.
