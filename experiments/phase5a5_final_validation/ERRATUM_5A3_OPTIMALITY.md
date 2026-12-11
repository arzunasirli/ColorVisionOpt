# Erratum: Phase 5A3 FORMULATION, Proposition 3 (optimality after domain expansion)

**Original statement** (`phase5a3_adaptive_repair/FORMULATION.md` §2, unchanged): "Because `X ⊆ X⁺`, its true objective vector
is lexicographically at least as good as the best over `∏D_r` in true values."

**Problem.** The inequality `min_{X⁺} f ≤_lex min_X f` holds only for **one and the same objective function `f`** and the same constraint set.
In Phase 5A3 the objective is not invariant under the planning steps that accompany expansion:

1. **Weights.** Fidelity uses the weight `1/|active roles|`. E2 (RGBA) activates previously fixed roles and triggers a recompile. Forced-role activation can do the same.
   Both change `|active|` and add fidelity terms, so `f` changes.
2. **Separation term.** F1 is the minimum over the compiled edge set. It is encoded as a rank among levels present in the instance, and expansion adds levels. Ranks are not comparable across instances. Only the underlying true minimum separation is.
3. **Displayed colours.** For RGBA roles, separation, fidelity and power are evaluated on the composite over a reference backing. A role that changes from fixed to RGBA therefore changes how its terms are computed.
4. **Edges and floors.** Generic edges (R3–R5) and the Phase 5A4/5A5 semantic floors change both the objective and the constraints.

**Corrected statement.** Let `P` and `P⁺` have identical active roles, weights, edges, floors, displayed-colour definitions and constraints, with `D_r ⊆ D_r⁺` for every `r`.
Then `X ⊆ X⁺`, and the certified optimum of `P⁺` is lexicographically no worse than that of `P` in true objective values (true minimum separation, true weighted fidelity, modeled power).
This holds for pure E1 expansion of roles that were already active, with no other change.

If E2, forced activation or any edge or floor change occurs between two solves, **no optimality comparison is claimed**. Each certificate holds only for its own instance.
Feasibility monotonicity (Proposition 2, `X ⊆ X⁺` under identical constraints) is unaffected.

**Impact.** No reported number changes. Phase 5A3 compared methods only through measured audits, not through this proposition.
Statements in the Phase 5A3 report that read as "expansion cannot make the optimum worse" are qualified by this erratum. The historical file is not edited.
