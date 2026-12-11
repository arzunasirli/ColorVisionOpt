# Phase 5A6 frozen rules and resource policy (hashes in `FREEZE.json`)

All Phase 5A3–5A5 rules apply unchanged, including the resource preflight (≤ 15,000 elements, ≤ 30,000 px, ≤ 60 s per repair),
strict policies without fallback, explicit opacity changes, independent verification and µW/px power units. Phase 5A6 adds:

- **B1 own-class markers.** A class token whose state component is a selection word (active, current, selected, pressed, checked) is
  *dropped* from the family key, so a marked element and its unmarked siblings form one family. The marked member keeps its state.
  Unmarked siblings become `default` (Phase 5A5 A2). Parent-class and ARIA markers work as in Phase 5A5.
- **B2 base-component review items.** Same tag, same first class token and same parent tag form a base family. Members from different
  Phase 5A4 families with different own paints, where at least one carries a state or selection word, become **review items only**
  (uncertain, never hard). Pairs whose original robust ΔE00 is below 5 are always reported as review items ("originally below the floor"),
  never dropped silently.
- **B3 review decisions.** The corrections input accepts `review_decisions: {review_id: accept|reject}`. An accepted item becomes a
  high-confidence relation (floor by policy). A rejected item is removed. The run re-optimizes. Other values are refused.
- **G1 role budget and safe grouping.**
  - The role budget is a parameter (default **48**, unchanged).
  - Optional grouping (default **off**) merges nodes only if they share property, hex, opacity, kind, subtype and class family, and differ only in parent context.
  - Grouping never merges status nodes, fixed nodes, members of any detected semantic relation, critical-edge endpoints or guarded roles. RGB equality alone is never enough.
- **N1 non-collapse guard** (optional, default **off**). Reliable structural edges (R3 graphic or outline boundary, R4 component surface) get a
  hard robust floor of min(3, original robust ΔE00). The guard never exceeds the original separation, never applies to R5 or uncertain
  items, and is never relaxed. Guard results are audited from the read-back palette.
- **Defaults.** F5, minimum deviation first, role budget 48, grouping off, guard off.

**New pages.** The selection rule was fixed before viewing:
- the largest libtheora Doxygen page with a `current` tab (`theoraenc_8h.html`, Doxygen);
- the smallest Python 3.10 HOWTO page with an admonition (`howto/pyporting.html`, Sphinx).

Annotations are written after the freeze and read only by `run.py`.
