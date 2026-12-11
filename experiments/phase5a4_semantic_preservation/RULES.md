# Phase 5A4 frozen rules (hashes in `FREEZE.json`)

Frozen after development on the Phase 5A references, the Phase 5A3 Lux and Darkly pages (now regression tests, not held out) and
`fixtures/states/`, and **before** the two external pages were viewed or annotated.

All Phase 5A3 rules (`../phase5a3_adaptive_repair/RULES.md`) apply unchanged: contrast, adaptive RGB/RGBA domains, SVG,
multi-scroll, generic edges R3–R5, quarantine and verification. Phase 5A4 adds:

**S1 component family.** Visible XHTML elements with the same structural key: tag, class tokens with any state-word component
replaced by a stem (for example `text-bg-success` becomes `text-bg-*`), sorted `data-*` attribute names, and parent tag. A family needs ≥ 2 members.

**S2 state evidence.**
* *Structured*: a state word as a hyphen/underscore component of a class token; a state value in `data-state|status|variant|severity|level|tone|intent|kind`; or a state word in `aria-label` or `aria-roledescription`.
* *Weak*: a state word in the element's own text (≤ 24 characters) or its `title`.
* The state vocabulary is the fixed list in `semantics.STATE_WORDS` (generic English state words, no framework names).

**S3 high-confidence critical relation.** Two members of one family with different structured states and the same paint property (an opaque background, otherwise text colour),
both opaque, and robust original ΔE00 ≥ 5. Robust means the minimum over the primary scenarios: normal, protan M100, deutan M100 and tritan Brettel.

**S4 uncertain suggestion (human review).** Different states with weak evidence only; different states already below 5 originally; a translucent paint; or a family without
state words whose members' paints differ by ≥ 5. Suggestions with both roles editable and an original value ≥ 5 become **non-critical** edges. They are never hard.

**S5 enforcement.** A high relation that maps to two different role nodes with at least one editable is compiled.
* Both editable: a critical edge, so the accepted model forbids pairs below 5 in every primary scenario.
* For every compiled relation, conflicts forbid every candidate pair whose robust ΔE00 is below the policy floor. A fixed end gives unary restrictions in the accepted pairwise encoding.
* A relation that cannot be compiled is reported and still audited.
* Policies:
  - **F5**: floor 5.
  - **P**: floor max(5, original robust ΔE00).

  The default is F5. Neither policy is relaxed: an infeasible model returns INFEASIBLE with a per-relation certificate when one relation alone is infeasible.

**S6 non-regression audit.** After rendering, computed paints of every relation member are re-read (`semantics.scan`) and the robust ΔE00 recomputed.
* A high relation regresses if it falls below min(5, original) under F5, or below its original value under P.
* An uncertain relation regresses if it falls below min(5, original).
* Any regression turns the status into REVIEW_REQUIRED. Unrendered or translucent members are reported as unsupported.

**S7 objective order.** The default is minimum deviation first (fidelity, separation, power). Separation first stays available.
