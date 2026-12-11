# Frozen verification and refinement rules (Phase 5A2)

Frozen before any evaluation on Flatly, Shop Homepage or SB Admin. The only development inputs were the
constructed fixture in `fixtures/unseen/` and the Phase 5A failure counts quoted in the task. Reference graphs
(`design.INTERFACES`, `data/derived/phase1c/graphs/flatly.json`) are read only by `run.py` after a loop has ended.

## Inspector (`inspect.js`, computed paint only)
1. Visible XHTML elements inside the initial viewport (Phase 5A visibility rule). Everything else is not inspected.
2. **Text context**: an element with a direct non-empty text node (up to 3 sample points at the centres of the first, middle and
   last text line boxes), or an `input`/`textarea`/`select` with a non-empty value (box centre).
   **Glyph context**: an element with no direct text and a `::before`/`::after` with non-empty generated content and no own
   background. It is a graphical object (threshold 3). If the pseudo-element sets a colour different from the element colour the
   context is unsupported, since an element-level colour override cannot reach it.
3. Thresholds: 4.5 for text; 3 for large text (>= 24 px, or bold and >= 18.667 px) and glyphs.
4. Backdrop: `document.elementsFromPoint` at each sample point. Layers are the element and everything beneath it in paint order.
   The point is **unsupported** if any of the following holds: the element is not in the hit stack; any element above it paints
   (background, image, border, shadow, outline, text, replaced content, backdrop filter, painting pseudo-element); a painting
   `pointer-events:none` element overlaps the point; the stack differs between sample points; any layer or ancestor has
   opacity != 1, filter, blend mode or backdrop-filter; any layer at or above the backing paint has a background image;
   any translucent non-black layer lies above the backing paint; or a colour uses unsupported syntax.
   A transparent hit-test overlay (for example a stretched link) is not painting and is therefore not an occlusion.
5. SVG interiors, canvas, images, video, iframes and SVG text are never validated. They are listed as unsupported.
6. Observed ratio: composite of all layers over white, then the foreground (with its alpha), WCAG relative-luminance ratio.

## Representation
7. Backing paint = topmost layer with alpha 1. Translucent black layers above it are the only supported overlay
   (`black_overlay_alpha`, as in Phase 5A). No opaque layer means white.
8. Foreground and backing map to role nodes through the existing `(path, property)` occurrences. A backing without a node becomes
   a fixed hex. A foreground without a node is created only for glyph contexts (new ids `gNNN`, never renumbering existing ids).
9. A context is **representable** when it is supported, its foreground has a node and at least one end is editable.
   Otherwise it is reported (REVIEW_REQUIRED if it is violated).
10. Key = (foreground, background, threshold, overlay). A context is **compiled** when its key is in the supported contexts.

## Refinement loop
11. Eager mode adds every representable supported context missing from the graph, using the original render. Lazy mode starts
    with the Phase 5A graph. Both modes add representable contexts violated by the rendered optimized palette. Nothing is removed or weakened.
12. The solver is the accepted lexicographic threshold MILP via Phase 5A `solve_page`, with one extension (`compile_refined`):
    editable endpoints of a refinement-added context that already fails at the original paint become variables
    (Phase 5A drops contexts whose endpoints are both outside its active set).
13. Terminal statuses: CONVERGED_NO_DETECTED_VIOLATIONS, REVIEW_REQUIRED, INFEASIBLE, ABSTAINED, LIMIT, UNKNOWN. Infeasible or uncertified
    solves never return a palette as the answer. Maximum 5 iterations; wall budget per run.
14. A violation of an already compiled key in the render is a solver/render mismatch and gives REVIEW_REQUIRED.

## Revision log (post-hoc; the original rules are preserved in `frozen_v1_0/`)
Revisions were made after seeing the reference results. The reference interfaces are therefore **not held out** for v1.1 and later.

* **v1.1** (`posthoc_v1_1/` keeps the code): (a) rule 4 became point-aware: an element above the text counts as painting only where its own box paint,
  border or text covers the sample point (v1.0 treated any element with direct text as covering its whole hit area, which marked every stretched-link card as unsupported);
  (b) lazy mode now also adds glyph violations that still need a role node (a v1.0 bug); (c) fixture `expected.json` title thresholds corrected from 4.5 to 3 (20 px bold is large text).
* **v1.2** (`posthoc_v1_2/`): rule 12 applies to every supported context that fails at the original paint, not only refinement-added ones.
* **v1.3** (current): contexts that no candidate pair can satisfy are quarantined and reported (REVIEW_REQUIRED). Strict mode keeps them and returns INFEASIBLE (that run is `results_v1_2_strict/`).
