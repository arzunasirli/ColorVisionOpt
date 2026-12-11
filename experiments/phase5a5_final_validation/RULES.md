# Phase 5A5 frozen rules (hashes in `FREEZE.json`)

All Phase 5A3 and 5A4 rules apply unchanged: contrast, adaptive RGB/RGBA domains, SVG, multi-scroll, generic edges, sibling-state
relations S1–S6, F5/P floors without fallback, and the non-regression audit. Phase 5A5 adds:

**A1–A4 selection semantics** (`semantics5.py`).
- **A1.** `aria-current` (not "false"), `aria-selected|pressed|checked="true"`, or a class-token component in {active, current, selected, pressed, checked} marks an element as selected.
  The evidence may sit on the element or on a parent or grandparent that is a repeated item. `…="false"` marks it unselected.
- **A2.** In a family with selected and unselected members, the unselected ones get the structured state "default". The unchanged S3 rule then decides whether the pair is high confidence.
- **A3.** Rating and fill words {fill, filled, half, empty, outline} are weak evidence only. They produce uncertain suggestions that need human confirmation.
- **A4.** Every suggestion gets a stable `review_id` (SHA-1 of its members and property), its provenance, and `approval: "pending"`.

**R1–R3 resource limits** (declared before evaluation; `repair5.py`).
- R1: at most 15,000 DOM elements.
- R2: at most 30,000 px scroll height.
- R3: at most 60 s wall time per repair.
- R1 and R2 are checked by a preflight before any analysis; exceeding either returns `RESOURCE_LIMIT` with the measured values, no palette, and no validation claim.
- Reaching R3 during repair also returns `RESOURCE_LIMIT`. Reaching the 5-iteration cap stays `LIMIT`.

**Defaults.** F5 and minimum deviation first. P is never retried with F5 (`policy_fallback: "none"`).

**Evaluation pages.** The selection rule was fixed before the pages were viewed:
- the smallest coverage.py index page in `colour/htmlcov` (`index.html`);
- the smallest Python 3.10 documentation library page containing both a warning admonition and a current-navigation marker (`library/marshal.html`, Sphinx);
- the Phase 5A4 oversized coverage page, as a resource-limit check.

Annotations are written after the freeze and read only by `run.py`.
