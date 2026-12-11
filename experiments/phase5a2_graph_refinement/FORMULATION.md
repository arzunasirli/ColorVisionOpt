# Phase 5A2 formulation: verification-guided graph refinement

Scope: encoded WCAG contrast and CVD separation on a finite candidate model of one rendered viewport. Nothing here certifies
accessibility, health, clinical or battery outcomes. Power is the historical single-device (Nexus One PowerTutor) model.

## 1. Objects

* Roles `V` (graph nodes: groups of paints that are recolored together), a subset `E ⊆ V` of editable roles, and for each
  *active* role `r` a finite candidate domain `D_r` (|D_r| = 8, `D_r[0]` is the original colour). Inactive and fixed roles keep their original colour.
* A **context** `c = (f, b, τ, α, ω)`: foreground role or hex `f`, backing role or hex `b`, threshold `τ ∈ {3, 4.5}`, foreground alpha `α`, black overlay `ω`.
  For colours `u, v` the encoded ratio is `ρ_c(u, v) = WCAG(α·u + (1-α)·v(1-ω), v(1-ω))`. Its forbidden pair set is `P_c = {(u, v) ∈ D_f × D_b : ρ_c(u, v) < τ}`.
  A context with one fixed end is a unary restriction of the other end, expressed through the existing pairwise conflict encoding.
* `C` is the set of **supported compiled contexts**, `S` the separation edges and critical floors. Both come from Phase 5A and are not changed.
  `M(C)` is the accepted lexicographic threshold MILP over `∏ D_r` with conflicts `P_c` (c ∈ C) and `S`.

## 2. Two different guarantees

* **Solver certification** (`Cert`): a statement about `M(C)` only. A certified OPTIMAL answer is optimal over the finite domain for the constraints actually compiled.
  A certified INFEASIBLE answer means no assignment in `∏ D_r` satisfies `C ∪ S`. Neither says anything about constraints that were never compiled.
* **Render validation** (`Val`): measured contrast of the *supported* text and glyph contexts in one Chromium viewport render. It is a finite sample.
  Unsupported contexts are listed, never counted as valid. `Val` finding nothing does not imply that nothing is wrong.

The method therefore **never** states "accessible" or "no violations". Its strongest statement is
`CONVERGED_NO_DETECTED_VIOLATIONS`: the certified palette satisfies every supported context that the frozen inspector could measure.

## 3. When may a measured relationship be compiled? (soundness conditions)

A measured observation `o` (a text line or glyph with sample points `x_1..x_m`) becomes context `c_o` only if all of the following hold.

* **(S1) Supported.** The inspector reports no issue at any sample point: the element is in the hit stack, nothing above it paints at the point, no
  pointer-events-none paint overlaps it, the stack is identical at all points, and no layer has opacity, filter, blend, backdrop-filter, image or non-black translucent paint at or above the backing.
* **(S2) Backing.** The backing `b` is the topmost layer with alpha 1 in the hit stack. Everything above it is alpha 0 or translucent black (these give `ω`).
* **(S3) Control.** `f` and `b` are role nodes (or `b` is a fixed hex or white), the override CSS changes exactly the recorded occurrences, and the structure signature is unchanged after painting.
* **(S4) Representable.** At least one of `f`, `b` is editable. If the foreground is a glyph without a colour atom, a new role `g_k` is created for it; existing role ids are never renumbered.

**Proposition 1 (render equals model).** Under S1–S3, for any assignment `x` the rendered contrast at every sample point of `o` equals
`ρ_c(x_f, x_b)` up to floating point error. *Proof sketch.* By S1 and S2 the colour behind the text at each sample point is
`b·(1-ω)` composited over white, and layers below an opaque backing do not contribute. The foreground paint is `f` with alpha `α`.
By S3 the only paints that change with `x` are those of `f` and `b`. The remaining terms are constants. The WCAG ratio is a function of these two composited colours only. ∎

Consequently, when `ρ_c(x_f, x_b) ≥ τ`, the observed sampled contrast is at least `τ`. The loop checks this on the render. A violation of a compiled key
is reported as a solver/render mismatch (REVIEW_REQUIRED) and is never silently accepted.

## 4. Refinement operator and guarantees

Let `C_0` be the Phase 5A supported contexts (plus an optional human patch, kept as a separate condition). Iteration `k`:

1. `x_k = Cert(M(C_k))`. If not OPTIMAL stop (INFEASIBLE, UNKNOWN or ABSTAINED).
2. Paint `x_k`, inspect, and classify observations. Let `B_k` be the supported observations with `ratio < τ`.
3. `N_k` = representable observations in `B_k` with a key not in `C_k`. If `N_k = ∅`, stop. Otherwise `C_{k+1} = C_k ∪ {c_o : o ∈ N_k}`.

*Eager* mode additionally sets `C_1 = C_0 ∪ {all representable supported observations missing from C_0}` from the original render.

**Proposition 2 (monotone expansion and preservation).** `C_k ⊆ C_{k+1}` and every context is copied verbatim, so `Feas(M(C_{k+1})) ⊆ Feas(M(C_k))`
when the active role set is unchanged, and every certified solution of iteration `k+1` satisfies every constraint compiled at iteration `k`.
When roles are added (§5) the old coordinates keep exactly their old constraints, so the projection of a feasible point to the old roles is feasible for the old constraints.
Objective values are not compared across iterations because the fidelity weight `1/|active|` is part of the accepted model and changes with |active|. ∎

**Proposition 3 (finite termination).** The key space `(f, b, τ, ω)` is finite: role ids are fixed after extraction (glyph roles are created from the finite observation set),
`b` is a role id or one hex value present in the page, `τ ∈ {3, 4.5}`, and `ω` takes finitely many values. Each non-terminal iteration adds at least one key not present before.
Hence the number of iterations is at most the number of distinct representable keys plus one. A hard cap of 5 iterations is also enforced, and reaching it reports LIMIT. ∎

**Proposition 4 (infeasibility reporting).** If `Cert(M(C_k))` is INFEASIBLE, then `∏ D_r` contains no assignment satisfying `C_k ∪ S`.
The method returns INFEASIBLE with no palette as the answer. A palette from an earlier iteration is attached only as a labelled fallback that violates the newly added contexts.
Infeasibility is a statement about the finite candidate domain, not about all possible recolorings. If a single context has `max_{D_f×D_b} ρ_c < τ`, that context is an *irreducible
infeasible subset of size one*, a certificate that does not depend on the solver. ∎

**Quarantine (explicit, not silent).** In the default mode each context with `max ρ_c < τ` is excluded from the MILP and reported with its best achievable ratio.
The returned palette is optimal for `C \ Q` and the status is REVIEW_REQUIRED whenever `Q ≠ ∅`. Strict mode (`quarantine_unsatisfiable=False`) keeps them and returns INFEASIBLE.
No threshold is changed and no other constraint is removed.

## 5. Compilation gap exposed by verification (refinement-side compiler)

Phase 5A activates only roles that lie on a separation edge, or share a context with one. A supported context whose endpoints are both outside that set is **dropped** at compile time.
That is harmless when the context already passes (neither paint moves) and silently wrong when it fails. `compile_refined` activates the editable endpoints of every
supported context that fails at the original paint (v1.2). By construction `D_r[0]` is the original colour, so the earlier assignment extends to the enlarged problem (new roles at their originals)
and the enlargement only adds decision variables. Every other step is the Phase 5A compiler.

## 6. Evaluation protocol

The loop (`refine_page`) takes no reference graph. `run.py` reads the annotated reference graphs only after a loop ends, for precision/recall/F1 against the annotations,
for the held-out contrast and critical-edge audit (`reference_audit`), and for comparison. Human-confirmed edges are the separate condition C.
