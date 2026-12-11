# Phase 5A3 frozen rules

Frozen (hashes in `FREEZE.json`) after development on the Phase 5A references (Flatly dashboard, Shop Homepage, SB Admin) and
constructed fixtures, and **before** the two held-out pages in `heldout/` were written. The held-out pages and their
`annotation.json` files are read only by `run.py` after a method has produced its palette.

## Inspection (`inspect3.js`, `capture.py`)
1. Phase 5A2 v1.3 inspector rules unchanged for HTML text, form values and icon-font glyphs (hit-stack backdrop, point-aware occlusion).
2. **SVG text**: `<text>` with a solid fill, fill-opacity 1, no stroke and no painted SVG shape beneath it in the hit stack. Threshold by text size.
   **SVG icon**: an outermost `<svg>` without text whose painted shapes share exactly one solid fill, with no strokes and fill-opacity 1. Threshold 3.
   Charts and illustrations (several paints, strokes, gradients, patterns, filters, masks, clips, embedded images) are reported as unsupported.
3. **Scroll positions**: 0, H, 2H (H = viewport height) while below the document height, at most 3. Positions are de-duplicated after clamping.
   The structure signature at scroll 0 must be identical before and after scrolling; otherwise only the initial viewport is kept and this is reported.
   For each path, the first supported observation is used. If supported observations at different positions disagree on paint or backdrop, the path is unsupported.
4. Pixel areas and full-render modeled power use the initial viewport screenshot only.

## Representation
5. Phase 5A2 rules 7–10. A foreground without a role node gets a new node (`gNNN`) for glyph, SVG text and SVG icon contexts.
   The node recolours exactly the observed paint targets (the element for glyphs, `<text>`, or every shape of the icon) through `color` or `fill`.
6. A translucent foreground paint that Phase 5A fixed only because of its alpha is an **RGBA candidate**. A context between it and a fixed backing is representable.

## Separation edges (no selectors, classes or benchmark identifiers)
7. R1 status variants (critical) and R2 filled control or mark boundary (Phase 5A, unchanged).
8. R3: a supported glyph or SVG icon versus its backing role; and an outline control (transparent background, all borders ≥ 1 px in its text colour) versus its backing.
9. R4: a surface with its own opaque background role that backs at least one supported context, versus the opaque paint directly beneath it in its ancestor chain.
10. R5: inside a component-sized surface (opaque background, ≤ 25 % of the 1280×960 viewport), all distinct paints of its descendants are separated pairwise. Components with more than 8 paints are skipped and reported.
11. R3–R5 apply only when both paints are already visibly distinct (normal-vision CIEDE2000 ≥ 5) and at least one is editable. They are non-critical. Proposed and skipped edges are reported.

## Compilation and domains
12. Phase 5A compile semantics plus Phase 5A2 v1.2 activation of failing supported contexts, with an explicit role cap of **48** (Phase 5A: 32).
13. Base domain: the accepted `candidate_colors(policy, original, 8)`, with the original first.
14. **E1** (RGB): every editable endpoint of an individually unsatisfiable context, if not yet expanded, has appended to it the CIELAB lightness ladder at its original hue
    (L* = 0, 10, …, 100; chroma reduced by bisection into sRGB), plus black and white. Duplicates are skipped, existing candidates keep their order, and the cap is 21 candidates.
15. **E2** (RGBA): if a context is still unsatisfiable and its foreground is an RGBA candidate, that paint becomes a variable with candidates
    (original rgb, original alpha) followed by the same rgb at alpha ∈ {0.5, 0.6, 0.7, 0.8, 0.9, 1.0} above the original. Every selected alpha change is reported as a design property change.
    Contrast is exact per pair. Displayed colour for separation, fidelity and power is the composite over the role's reference backing (first context's backing).
16. Contexts still unsatisfiable are quarantined and reported, never weakened. Strict and ablation runs can disable E1/E2 (`adaptive=False`).

## Solving and loop
17. Accepted lexicographic threshold MILP. The primary order is (separation, fidelity, power), as in Phase 5A/5A2. The predeclared variant is (fidelity, separation, power).
    The backend is presolve off (Phase 5A). If a run is uncertified and not infeasible, it is retried once with presolve on, and only certified answers are accepted.
18. Eager addition of every representable missing context, then violation-driven additions. At most 5 iterations. Statuses as in Phase 5A2.
19. Every returned palette is recomputed independently (oracle objectives, separation, contrast, fidelity and power bounds), painted, read back, structure-checked and re-inspected at all scroll positions.

## Evaluation audit (`audit.py`; shared by all methods)
20. The legacy Phase 5A audit is kept and reported unchanged.
21. Corrected audit: within each annotated element, every rendered paint carrier (direct text, icon-font glyph, SVG text, SVG icon) across the whole document, composited against its ancestor background chain.
    Text uses the annotated requirement; glyphs and SVG icons use min(requirement, 3). Background-paint contexts keep the Phase 5A measurement.
    The result is FAILED, UNSUPPORTED or PASSED, and unsupported is never counted as passed.
22. Reference-edge CVD separation uses rendered carrier paints for colour roles.
23. Common change metric: the mean CIEDE2000 between original and new displayed foreground and backdrop over observations supported in both renders.
