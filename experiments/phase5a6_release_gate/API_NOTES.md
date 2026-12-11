# Phase 5A6 API notes

```python
from experiments.phase5a6_release_gate.api import refine_html
result = refine_html(entry, output, corrections=None, mode="eager", time_limit_s=120.0, max_iter=5, *, generic_edges=True,
                     adaptive=True, order=(2, 1, 3), policy="F5", role_budget=48, group_roles=False, guard=False)
```

`schema: "phase5a6-1"` keeps every `phase5a5-1` key (and through it 5A4, 5A3 and 5A2). The defaults are unchanged: F5, minimum deviation first.
Strict P without fallback, `RESOURCE_LIMIT` preflight, explicit opacity changes and power in mW/px (`units.mw_to_uw`) are kept.

**Review workflow (accept/reject and re-optimize).**
1. Call `refine_html` and read `semantic.review_queue`. Each item has `review_id`, members, states, evidence, family, reason, original robust ΔE00 and `approval: "pending"`.
2. Write a corrections file:
   `{"review_decisions": {"<review_id>": "accept", "<other_id>": "reject"}}`.
   It may also carry the Phase 5A patch keys (`add_edges`, `edit_nodes`, …).
3. Call `refine_html(..., corrections=path)` again.
   - An accepted item becomes a high-confidence relation with the policy floor (F5: robust ΔE00 ≥ 5) and is enforced and audited.
   - A rejected item is removed from suggestions and audit.
   - `semantic.review_decisions` reports `accepted`, `rejected` and `unknown_ids` (ids that no longer match).
4. An accepted item whose floor cannot be met returns `INFEASIBLE`. It is never silently dropped.

**New fields.**
- `role_budget`: `{budget, grouping, groups}`. `groups` lists every safe merge, so it is auditable.
- `non_collapse_guard`: `{enabled, floor: 3.0, rules, guards, audit}`. The guard is opt-in.

**Review items now include**:
- own-class selection markers whose original separation is below 5 ("different states but originally below the floor");
- base-component variants with a state word on one member ("variant within a base component").
