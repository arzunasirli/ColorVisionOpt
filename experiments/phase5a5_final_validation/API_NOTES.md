# Phase 5A5 API notes

The call shape is unchanged from Phase 5A4 (`refine_html(entry, output, corrections=None, mode="eager", time_limit_s=120.0, max_iter=5, *, generic_edges=True, adaptive=True, order=(2, 1, 3), policy="F5")`).
`schema: "phase5a5-1"` keeps every `phase5a4-1` / `phase5a3-1` / `phase5a2-1` key. Defaults: F5, minimum deviation first.

| Addition | Meaning |
| --- | --- |
| `status: "RESOURCE_LIMIT"` | A declared limit was exceeded: more than 15,000 DOM elements, more than 30,000 px scroll height, or more than 60 s of repair. The response has `preflight` (measured values and limits), `abstain_reason`, `selected_palette: null`, and a notice that nothing was validated. |
| `preflight` | `{elements, scroll_height, limits, exceeded, preflight_s}` on every response. |
| `semantic.review_queue` | Uncertain relations for human approval. Each has `review_id` (stable SHA-1 prefix of members and property), `approval: "pending"`, members (DOM paths), property, states, evidence, family, reason, original robust ΔE00, roles, and whether it became a non-critical edge. The Studio should record the approval decision against `review_id`. Approved items can be supplied as hard edges through `corrections` (`add_edges` with `critical: true`). |
| `policy_fallback: "none"` | An infeasible P (or F5) run returns `INFEASIBLE` with no palette. It is never retried with another policy. |

High-confidence relations now include selected, current, pressed and checked components versus their siblings, with the evidence path (`aria-current`, `aria-selected`, a class token, or the same evidence on a repeated parent or grandparent).
Power is in mW per pixel. Convert with `units.mw_to_uw`.
