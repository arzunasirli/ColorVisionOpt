# Math 10: certified additive ε-Pareto sets: formulation and proofs

This adapts known ideas to this problem: additive ε-dominance and ε-Pareto sets (e.g. Papadimitriou–Yannakakis; Laumanns et al.) and the Math 7 box enumeration. **No new general-purpose algorithm or theorem is claimed.**

## 1. Objectives, units and encoding

**Domain.** X is the finite feasible set of an accepted instance (one candidate per role, all hard conflicts). For x ∈ X:

| Quantity | Unit | Encoded integer | Physical value from the encoding | Encoding error vs unrounded |
| --- | --- | --- | --- | --- |
| S(x): worst-case separation | raw CIEDE2000 under the accepted scenarios | rank F1 | S = 10·levels[F1] (every edge has normalization 10) | **0**: levels are full-precision values |
| D(x): fidelity deviation | weighted CIEDE2000 | F2 = Σ round(10⁶·w·ΔE) | F2 / 10⁶ | \|F2/10⁶ − D_unrounded\| ≤ δ₂ = 11/(2·10⁶) = 5.5·10⁻⁶ |
| P(x): modeled power | mW per pixel at brightness 255, area-weighted PowerTutor model (historical Nexus One) | F3 | F3 · p_ref / Q with p_ref/Q = 3.10868·10⁻⁸ | ≤ δ₃ = 12·p_ref/(2Q) = 1.865·10⁻⁷ (Math 4C) |

**Minimization coordinates:** g(x) = (−S, D, P). *Clarification (added at final review; the algorithm and results are unchanged):* in §§2–4, D and P denote the **encoded-derived** values F2/10⁶ and F3·p_ref/Q, so N is the encoded Pareto set; statements about unrounded quantities appear only in the paragraph *Unrounded quantities* after Theorem 2. Separation ranks are used **only** as an exact order encoding inside the MILP. Tolerances on S are always applied to the full-precision values S = 10·levels[rank], never to rank differences.

## 2. Definitions

Let Y = g(X), and let N ⊆ Y be the nondominated (Pareto) set.

- **Exact Pareto optimality.** A vector is in N.
- **Additive ε-coverage.** For ε = (ε₁, ε₂, ε₃) ≥ 0, r ε-covers y if r_k ≤ y_k + ε_k for every k. In original units: S(r) ≥ S(y) − ε₁, D(r) ≤ D(y) + ε₂ and P(r) ≤ P(y) + ε₃.
- **Additive ε-Pareto set.** R ⊆ Y is one if every y ∈ Y is ε-covered by some r ∈ R. Since Y is finite, every y is weakly dominated by some n ∈ N, so it suffices to cover N.
- **Nondominance in a discretized space** (not used as the guarantee). Bins or grids can certify only bin-level statements. Here the guarantee is stated directly in original units.
- **Empirical approximation quality.** Hypervolume, IGD+ and the maximum observed error against a known reference set. These are measurements, not guarantees.

**Conservative integer tolerances.** E₂ = ⌊10⁶ ε₂⌋ and E₃ = ⌊ε₃ Q / p_ref⌋, so that E₂/10⁶ ≤ ε₂ and E₃·p_ref/Q ≤ ε₃. For S, the tolerance is applied to full-precision values with a guard γ = 10⁻⁹ ΔE00 that only tightens it.

## 3. Algorithm

**Boxes.** A box b = (b₂, b₃) gives encoded upper bounds on F2 and F3 (an integer or +∞), with X(b) = {x : F2 ≤ b₂, F3 ≤ b₃}. Boxes are processed in decreasing lexicographic (b₂, b₃) order, starting from (+∞, +∞).

**Representative of a box.** Every stage must be certified OPTIMAL, or certified INFEASIBLE in stage 1. A stage that is not certified is retried with exact variants: presolve off and, for separation, the marginal MILP. If that fails, the box is **UNRESOLVED**.

1. s* = max S over X(b). If X(b) = ∅ is certified, the box is infeasible.
2. Set τ = the smallest rank whose S-value is ≥ S(s*) − ε₁ + γ (and τ ≤ rank(s*)). Let r₂ = min F2 over X(b) with F1 ≥ τ.
3. r₃ = min F3 over X(b) with F1 ≥ τ and F2 ≤ r₂.
4. r = an assignment maximizing F1 subject to F2 ≤ r₂ and F3 ≤ r₃.

Return v(b) = (F1(r), r₂, r₃), with its assignment verified independently.

**Children** of a resolved box: (r₂ − E₂ − 1, b₃) and (b₂, r₃ − E₃ − 1), unless already known.

**Inheritance** (as in Math 7):
- A box inherits infeasibility from a processed infeasible superset.
- A box inherits the representative v' of a processed superset b' ⊇ b whenever v' ∈ b.

## 4. Proofs

**Lemma A (stage 4 attains r₂ and r₃).** Let r be the stage-4 result. Then F2(r) = r₂ and F3(r) = r₃, and F1(r) ≥ τ.

*Proof.* The stage-3 assignment is feasible for stage 4, so F1(r) is at least its F1, which is ≥ τ. Also r ∈ X(b), because r₂ ≤ b₂ and r₃ ≤ b₃.
- By stage 2, F2(r) ≥ r₂; with the stage-4 bound F2(r) ≤ r₂, this gives F2(r) = r₂.
- By stage 3, F3(r) ≥ r₃; with the stage-4 bound F3(r) ≤ r₃, this gives F3(r) = r₃. ∎

**Theorem 1 (soundness: every representative is an exact nondominated vector).** v(b) ∈ N.

*Proof.* Suppose y = g(x') dominates v(b). Then F2(x') ≤ r₂ and F3(x') ≤ r₃, so x' is feasible for stage 4, and F1(x') ≤ F1(r). Domination requires F1(x') ≥ F1(r), so F1(x') = F1(r) ≥ τ, and x' ∈ X(b).
- If F2(x') < r₂, that contradicts stage 2.
- Otherwise F2(x') = r₂, and F3(x') < r₃ contradicts stage 3. ∎

Inherited representatives are representatives of other boxes, so they too belong to N. Each returned vector is also re-verified independently.

**Lemma B (coverage of the separation coordinate).** For every n ∈ N ∩ X(b): S(r) ≥ S(n) − ε₁.

*Proof.* S(n) ≤ S(s*) because s* is the maximum in the box. Also S(r) ≥ S(τ) ≥ S(s*) − ε₁ + γ ≥ S(n) − ε₁. ∎

This lemma also holds for a representative inherited from a superset b' ⊇ b: S*(b) ≤ S*(b'), so S(r') ≥ S*(b') − ε₁ ≥ S(n) − ε₁.

**Lemma C (children cover what the representative misses).** If n ∈ N ∩ X(b) is not ε-covered by v(b), then n lies in at least one child box.

*Proof.* By Lemma B the separation coordinate is covered, so coverage fails in coordinate 2 or 3.
- **Coordinate 2:** it is covered exactly when r₂ ≤ F2(n) + E₂ (integers). It fails exactly when F2(n) < r₂ − E₂, i.e. F2(n) ≤ r₂ − E₂ − 1. Then n lies in (r₂ − E₂ − 1, b₃), because F3(n) ≤ b₃.
- **Coordinate 3:** symmetrically, it fails exactly when F3(n) ≤ r₃ − E₃ − 1, so n lies in (b₂, r₃ − E₃ − 1). ∎

**Theorem 2 (coverage and completeness).** If no box is pending or UNRESOLVED, then the returned set R ε-covers every n ∈ N, and hence every y ∈ Y, in encoded-derived units.

*Proof.* Fix n ∈ N; the root contains n.
- **Each step:** a processed box B ∋ n is feasible, because it contains x_n. It is not UNRESOLVED by assumption, so it has a representative, solved or inherited.
- **Stop or descend:** either that representative covers n, or Lemma C puts n in a child C. C has one bound strictly smaller than B's and the other bound unchanged; it was queued unless already known, and since nothing is pending, it was processed.
- **Finiteness:** the bounds of boxes in the chain stay ≥ n's coordinates, and integers bounded below cannot decrease forever. So the chain is finite and ends in a box whose representative covers n. ∎

**Unrounded quantities.** Combining the guarantee on encoded-derived values with the encoding errors of §1 gives:
- S(r) ≥ S(n) − ε₁ exactly;
- D(r) ≤ D(n) + ε₂ + 2δ₂;
- P_model(r) ≤ P_model(n) + ε₃ + 2δ₃.

Here P_model is the area-weighted model. The full-render modeled power additionally differs by at most the Math 4C held-pixel bound per palette. That is a model-approximation term, not part of this guarantee.

**Theorem 3 (termination).** At most (|R| + 1)² distinct boxes are processed, with |R| ≤ |N|. Each box makes finitely many MILP calls.

*Proof.* Every bound is +∞ or of the form r_k − E_k − 1 for a returned representative. Distinct boxes are processed at most once, and representatives are distinct members of N (Theorem 1). Overlapping boxes may return the same representative; this is counted and never assumed to produce new points. ∎

**Theorem 4 (interrupted runs and unresolved boxes).** At any stopping point, every n ∈ N is either ε-covered by R or lies in some box that is pending or UNRESOLVED.

*Proof.* Run the chain of Theorem 2. It can stop only at a box that was never processed (pending) or not resolved; otherwise it ends in coverage. ∎

**Corollaries:**
- An UNRESOLVED box is never treated as empty. Its region is reported as possibly uncovered.
- Certified coverage of the whole feasible objective space is claimed **only** when there are no pending or unresolved boxes.
- After an interruption, the certified statement is the residual-region statement of Theorem 4.

**Ties and bin boundaries.**
- Ties within a box leave v(b) unique as a vector, by Lemma A and stage 4. Different witness assignments may attain it.
- Boundary cases are inclusive in integers (r₂ ≤ F2(n) + E₂). The S tolerance is applied with the guard γ on full-precision values.
- Equal vectors returned by different boxes are deduplicated.
