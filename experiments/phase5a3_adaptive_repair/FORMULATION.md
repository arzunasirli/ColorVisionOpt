# Phase 5A3 formulation: adaptive graph and candidate-domain repair

This builds on Phase 5A2 `FORMULATION.md` (definitions of contexts `c = (f, b, τ, α, ω)`, ratio `ρ_c`, the model `M(C)`, soundness
conditions S1–S4). Claims concern encoded contrast and CVD separation on a finite candidate model of inspected renders, and a historical
Nexus One power model. They are not accessibility, clinical or battery claims.

## 1. Candidates with opacity

A candidate for role `r` is `d = (u, a)` with sRGB `u` and alpha `a ∈ (0, 1]`. For non-RGBA roles `a = 1`. For a context `c` with foreground candidate `(u, a)` and backing candidate `v`:

`ρ_c((u, a), v) = WCAG( a·u + (1−a)·v', v' )`, where `v' = (1 − ω)·v`.

This is the exact rendered composite (CSS `rgba` text over an opaque backing with a black overlay). Hence the Phase 5A2 Proposition 1
(render equals model under S1–S3) holds unchanged with `α` replaced by the candidate's `a`. Separation, fidelity and modeled power use
the *displayed* colour `a·u + (1−a)·β_r` over the role's reference backing `β_r`. This is exact where the role is drawn on `β_r` and an
approximation elsewhere. Power is in any case re-measured on the full render.

## 2. Domain expansion

Let `D_r` be the base domain (original first) and `D_r^+ ⊇ D_r` the expanded domain (E1 appends ladder colours; E2 replaces a fixed translucent
paint `{(u₀, a₀)}` by `{(u₀, a₀), (u₀, a₁), …}` with `a_i > a₀`, the original still first).

**Proposition 1 (soundness of expanded constraints).** For every context and edge the forbidden pairs are computed by the same predicate on
the larger product. The forbidden set restricted to `D_f × D_b` is therefore identical before and after expansion (tested). No constraint
on an existing candidate pair is removed or weakened, and thresholds and critical floors are unchanged. ∎

**Proposition 2 (preservation and monotone feasibility).** Let `X` and `X⁺` be the feasible sets over `∏D_r` and `∏D_r^+` with the same
contexts and edges. Then `X ⊆ X⁺`: any old feasible assignment is still feasible because its pairs keep their status. Hence
expansion can only turn INFEASIBLE into feasible, never the reverse. For each context, `max ρ_c` over `D_f^+ × D_b^+` ≥ `max ρ_c` over
`D_f × D_b`. ∎

**Proposition 3 (what optimality means after expansion).** A certified OPTIMAL answer is optimal over `∏D_r^+` for the compiled
constraints and the lexicographic order used. Because `X ⊆ X⁺`, its true objective vector is lexicographically at least as good as the best
over `∏D_r` *in true values*. The comparison is not exact in encoded ranks: the separation objective is encoded as a rank among the separation levels
present in the model, and expansion adds levels. Fidelity weights `1/|active|` change when E2 activates roles. No optimality claim is made
over continuous colour space, over candidates outside the deterministic ladder and alpha grid, or for graph relationships not compiled.

**Proposition 4 (finite termination under explicit caps).** The domain planning loop recompiles only when E2 converts at least one
RGBA-candidate node into a variable, and each node converts at most once. It therefore runs at most (#RGBA candidates + 1) times. E1 expands each role at
most once and caps every domain at 21 candidates. The refinement loop adds only keys not present before (finite key space, Phase 5A2 Proposition 3)
and stops after at most 5 iterations (reported as LIMIT). Scroll capture inspects at most 3 positions. Each MILP has a 12 s limit, with at
most one presolve retry. ∎

**Proposition 5 (quarantine certificate).** A context with `max_{D_f^+ × D_b^+} ρ_c < τ` is infeasible on its own over the expanded domains, a
solver-independent certificate. It is excluded from the MILP, listed, and the run returns REVIEW_REQUIRED, never CONVERGED. This is a
statement about the finite expanded domains only.

## 3. Generic separation edges

The edges R3–R5 add objective terms only (non-critical). They never remove feasible assignments, so they cannot cause infeasibility. They
change the separation objective, hence the selected palette. The rule "already visibly distinct (ΔE00 ≥ 5) in the original" restricts
them to preserving existing distinctions. Their semantic correctness is an empirical question, measured against held-out annotations,
not a theorem.

## 4. Verification layers (all independent of the reference annotations)

1. **Encoded certificate**: HiGHS lexicographic stages certified OPTIMAL (presolve-off backend, then one presolve-on retry).
2. **Independent recomputation**: oracle objective and feasibility re-evaluation, plus exact contrast, separation, fidelity and power bounds from the
   candidate tables (`model3.evaluate`). A disagreement aborts the solve.
3. **Paint read-back**: the computed style of every role equals the selected `(hex, alpha)`. The structure signature is unchanged.
4. **Render inspection**: hit-stack inspector at all scroll positions. Compiled-key violations give REVIEW_REQUIRED (mismatch).
5. **Evaluation audits** (after the loop): legacy Phase 5A audit and the corrected carrier audit, which uses ancestor-chain compositing (different
   code and method from layer 4).

None of these establishes accessibility. Unsupported contexts are reported and never counted as passed.
