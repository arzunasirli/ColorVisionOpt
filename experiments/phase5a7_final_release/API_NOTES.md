# Phase 5A7 API notes

`refine_html(entry, output, corrections=None, mode="eager", time_limit_s=120.0, max_iter=5, *, generic_edges=True, adaptive=True,
order=(2, 1, 3), policy="F5", role_budget=64, group_roles=False, guard=True)`. The schema is `phase5a7-1`, and every `phase5a6-1` key is kept.

**Changed defaults.** `role_budget` 64 (was 48). `guard` on (N1 structural ≥ 5 floors plus N2 sub-5 surface floors, both min(3, original)). Grouping is still off.

**`readiness`: the only signal that CSS may be applied.**

| Field | Meaning |
| --- | --- |
| `solver_status`, `certified` | The loop status and the MILP certificate. Convergence by itself is **not** readiness. |
| `detected_violations` | Supported contexts below threshold after rendering. |
| `pending_review_items` | Review ids still awaiting accept or reject. |
| `pending_design_approvals` | Roles whose opacity changed and are not yet approved. |
| `unsupported_contexts`, `unsupported_acknowledged` | Contexts that were not validated, and whether the user acknowledged them. |
| `ready_to_apply`, `blocking_reasons` | `true` only if converged, with no violations, no regressions, no pending items, all opacity changes approved and unsupported contexts acknowledged. |

**Corrections input** (re-run to apply):

```json
{"review_decisions": {"<review_id>": "accept", "<other_id>": "reject"},
 "approved_design_changes": ["g000", "r009"],
 "acknowledge_unsupported": true}
```

Phase 5A patch keys (`add_edges`, …) are also accepted. An accepted review item becomes a hard relation, and if it cannot be met the result is `INFEASIBLE`.
Strict P (no fallback), `RESOURCE_LIMIT`, independent verification and mW/px power (convert with `units.mw_to_uw`) are unchanged.

**Studio display guidance.** Show four separate indicators: solver status, detected violations, pending decisions (reviews and opacity approvals), and unsupported contexts.
Enable "Apply CSS" only when `ready_to_apply` is true.
