# Math 7: proofs and formulation notes

These are problem-specific adaptations of standard ideas: lexicographic ε-constraint box enumeration (in the spirit of Kirlik–Sayın) and conflict aggregation (clique-style strengthening). No novel general-purpose algorithm or theorem is claimed.

**Notation.**
- X is the finite feasible set: one candidate per role, every hard conflict respected.
- Each x ∈ X has an integer vector F(x) = (F1, F2, F3), with F1 maximized and F2, F3 minimized.
- Y = F(X), and N ⊆ Y is the set of nondominated vectors. The vector u dominates v if u1 ≥ v1, u2 ≤ v2, u3 ≤ v3 and u ≠ v.
- A **box** is b = (b2, b3), where each b_k is an integer or +∞, with X(b) = {x ∈ X : F2(x) ≤ b2, F3(x) ≤ b3}.
- lex(b) is the lexicographic optimum of F over X(b) in the order (max F1, min F2, min F3). It is a vector, unique even when several assignments attain it.
- b' ⊇ b means b'_k ≥ b_k for k = 2, 3.

All statements concern the **encoded** objectives (exact rank, integer fidelity, integer power). They do not transfer automatically to the unrounded perceptual or physical quantities.

## A. Box enumeration

**Algorithm.**
- **Start:** the root box (+∞, +∞).
- **Order:** boxes are processed in decreasing lexicographic order of (b2, b3), with +∞ largest.
- **Each box** is classified in one of four ways:
  1. infeasible, inherited from a processed infeasible superset;
  2. lex(b) = z, inherited from a processed superset b' with certified lex(b') = z ∈ b;
  3. solved: certified lex(b), or certified infeasible;
  4. UNRESOLVED.
- **Children:** a box with result z queues (z2 − 1, b3) and (b2, z3 − 1), unless that box is already known.
- **Certification:** a box is solved only when every MILP stage is certified OPTIMAL, or stage 1 is certified INFEASIBLE. A stage that is UNKNOWN, ERROR or NUMERICAL_FAILURE is retried with exact variants: presolve off, exact integer coefficient reduction, and for stage 1 the marginal formulation. If none of these certifies, the box is UNRESOLVED and is never treated as infeasible.

**Lemma 1 (lex optimum is nondominated).** If X(b) ≠ ∅ and z = lex(b), then z ∈ N.

*Proof.* Suppose y = F(x') dominates z for some x' ∈ X. Then y2 ≤ z2 ≤ b2 and y3 ≤ z3 ≤ b3, so x' ∈ X(b). Since y1 ≥ z1, there are three cases:
- y1 > z1 contradicts the maximality of z1.
- If y1 = z1 and y2 < z2, that contradicts the minimality of z2.
- If y1 = z1, y2 = z2 and y3 < z3, that contradicts the minimality of z3.

The remaining case, y = z, is excluded by dominance. ∎

**Lemma 2 (inheritance is exact).** If b' ⊇ b, z = lex(b') and z ∈ b, then lex(b) = z. If X(b') = ∅, then X(b) = ∅.

*Proof.* X(b) ⊆ X(b'). Because z ∈ b, an assignment attaining z lies in X(b). A lexicographic optimum over a set that stays attainable in a subset is the optimum over that subset. The infeasible case is immediate. ∎

**Lemma 3 (children cover the rest of the box).** Let z = lex(b) and n ∈ N ∩ b with n ≠ z. Then n lies in child (z2 − 1, b3) or child (b2, z3 − 1).

*Proof.* By lexicographic optimality, n1 ≤ z1.
- **If n1 = z1:** then n2 ≥ z2. If also n2 = z2, then n3 > z3, so z dominates n, which is impossible. Hence n2 > z2, and nondominance by z forces n3 < z3, so n3 ≤ z3 − 1.
- **If n1 < z1:** nondominance by z forces n2 < z2 or n3 < z3.

In every case, n2 ≤ z2 − 1 or n3 ≤ z3 − 1, while n2 ≤ b2 and n3 ≤ b3 still hold. ∎

**Theorem 1 (soundness).** Every certified vector the algorithm returns is in N.

*Proof.* Each returned vector is lex(b) for some box b. Either it was certified by a solver, with the returned assignment independently re-evaluated, or it was inherited, which Lemma 2 justifies. Lemma 1 then applies. This holds after any interruption: a partial run returns a subset of N, a *partial certified set*. ∎

**Theorem 2 (completeness).** If no box is pending or UNRESOLVED, the returned set equals N.

*Proof.* Take n ∈ N and build a chain of processed boxes, each containing n.
- **Start:** the root contains n.
- **Extend:** if a box B in the chain contains n, then X(B) ∋ x_n is nonempty. B is therefore not infeasible, and by assumption not UNRESOLVED, so B has a certified result z. If z = n, the chain stops. Otherwise Lemma 3 gives a child C of B containing n.
  - C was queued, unless it was already known; either way it was processed, because nothing is pending.
  - C has one bound strictly smaller than B's, and the other bound equal.
- **Termination of the chain:** each bound of a box in the chain is ≥ the matching component of n, and integers bounded below cannot decrease forever. So the chain is finite, and it can only end in a box whose result is n. Hence n is returned. ∎

**Theorem 3 (termination).** At most (|N| + 1)² distinct boxes are processed. Each is processed once, and each solve makes finitely many MILP calls.

*Proof.* Every box bound is either +∞ or z_k − 1 for some returned z ∈ N; children only copy a parent bound or set one to z_k − 1. So both coordinates take values in sets of size at most |N| + 1. The queue rejects boxes already processed or queued, so each distinct box is processed at most once.

Overlapping boxes may return the same vector more than once. The proof does **not** assume that each solve finds a new point: duplicates are counted (`duplicate_vectors`) and stored once. Each lexicographic solve is a finite threshold binary search plus two MILPs. ∎

**Remark (efficiency, not needed for correctness).** Processing boxes in decreasing (b2, b3) order means every superset of a box is processed before the box itself. Inheritance (Lemma 2) then resolves many boxes without a solver call.

**Interruption and resumption.** The state is saved after every box: processed boxes with their results, pending boxes and found vectors. A resumed run continues the same deterministic loop, so Theorems 1–3 apply to the combined run.

## B. Conflict aggregation

**Pairwise form.** A threshold model at level λ contains, for every forbidden candidate pair, a row x_ic + x_jd ≤ 1. The forbidden pairs are hard WCAG and critical-separation conflicts, plus pairs with D_ij(c, d) < λ.

**Aggregated form.** Replace all pairwise rows for a role pair (i, j) by:

  x_ic + Σ_{d ∈ N_ij(c)} x_jd ≤ 1  for every c with N_ij(c) ≠ ∅,

together with the same rows with the roles of i and j swapped. Here N_ij(c) is the set of candidates d of role j that conflict with candidate c of role i. The assignment rows Σ_c x_ic = 1 stay. Every pair (c, d) is covered by the row for (i, c).

**Proposition 1 (integer equivalence).** Under the exactly-one assignment rows, the binary feasible sets coincide.

*Proof.*
- **Aggregated ⇒ pairwise:** every pairwise row (c, d) is implied by the aggregated row for (i, c), because all variables are nonnegative.
- **Pairwise ⇒ aggregated:** take a binary x satisfying the pairwise rows.
  - If x_ic = 0, the aggregated row reads Σ_{d ∈ N} x_jd ≤ Σ_d x_jd = 1.
  - If x_ic = 1, every pairwise row forces x_jd = 0 for each d ∈ N_ij(c), so the left side equals 1. ∎

**Proposition 2 (LP containment).** P_agg ⊆ P_pair, where P is the LP relaxation (0 ≤ x ≤ 1, assignment rows, budgets and the conflict rows of each form).

*Proof.* Each pairwise row is the aggregated row with nonnegative terms dropped. So every point satisfying the aggregated rows satisfies the pairwise rows. ∎

**Proposition 3 (strict strengthening is possible).**
- **Setup:** role i has candidates {c, c'} and role j has {d1, d2}, with conflicts (c, d1) and (c, d2).
- **Point:** x_ic = x_ic' = x_jd1 = x_jd2 = 1/2.
- **In P_pair:** the assignment rows hold (1/2 + 1/2 = 1), and the pairwise rows hold (1/2 + 1/2 = 1).
- **Not in P_agg:** the aggregated row gives x_ic + x_jd1 + x_jd2 = 3/2 > 1.

So the containment can be strict. Whether it is strict, and whether it helps the solver, depends on the instance; neither is claimed in general. ∎

**Marginal formulation (comparison only).** Variables y_ij^ab ≥ 0 with row and column marginals. Fixing z ≥ λ in `z ≤ Σ D y` gives the same integer feasible set for the threshold problem; for binary x the marginals force y = x xᵀ (Math 1). Its LP relaxation is a different polytope in a lifted space, so it is compared only through a shared objective (minimize F2) and LP feasibility, never through incomparable bounds.
