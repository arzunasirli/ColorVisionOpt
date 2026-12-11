# Phase 5A7 frozen rules (hashes in `FREEZE.json`)

All Phase 5A3–5A6 rules apply unchanged. That includes:
- resource limits (≤ 15,000 elements, ≤ 30,000 px, ≤ 60 s per repair);
- strict F5 and P without fallback;
- explicit opacity changes and review decisions;
- independent verification;
- µW/px power units.

Phase 5A7 adds:

- **N2 sub-5 surface non-collapse.** A surface with its own opaque role that backs supported content, over the opaque paint directly
  beneath it (the R4 conditions, without the ≥ 5 requirement), whose original robust ΔE00 is below 5 and whose normal-vision ΔE00 is ≥ 1, gets a
  hard floor of **min(3, original robust ΔE00)**.
  - It never exceeds the original separation.
  - It adds no objective edge.
  - It is encoded unary when one end is fixed.
  - It is audited from the read-back palette.
  - N1 (Phase 5A6, R3/R4 ≥ 5, floor 3) stays as before. With `guard=True` (the new default) both are active.
- **C1 cross-parent review families.** The base-component key is tag plus first class token (no parent tag). Cross-parent variants become **review items only**, never critical constraints.
- **Defaults.** Minimum deviation first, F5, **role budget 64**, grouping off, guard on.
- **R1 readiness gate.** `readiness` reports solver status, certification, detected violations, pending review items, pending opacity approvals and unsupported contexts.
  `ready_to_apply` is true only when all of the following hold:
  - the status is CONVERGED;
  - there are no detected violations, no semantic or non-collapse regressions, no pending review items and no unapproved opacity changes;
  - unsupported contexts are explicitly acknowledged (`acknowledge_unsupported: true`).

  Approvals come through the corrections input (`approved_design_changes`, `review_decisions`, `acknowledge_unsupported`).

External validation pages and criteria are fixed in `SELECTION.md` (written before this freeze).
