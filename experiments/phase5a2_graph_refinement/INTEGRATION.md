# Phase 5A2 integration interface (for Phase 5B Studio)

## CLI

```sh
OPENBLAS_NUM_THREADS=1 MPLCONFIGDIR=.cache/phase1a/matplotlib PYTHONPATH=src:experiments:. \
  .venv/bin/python -B -m experiments.phase5a2_graph_refinement.cli \
  --input PAGE.html|DIR --output EMPTY_DIR_OUTSIDE_THE_SOURCE [--mode eager|lazy] [--corrections review.json] [--time-limit 120]
```

Prints `STATUS path/to/refinement_result.json`. The page is loaded offline from its own directory only (host `cvo-local.test`); any other request is blocked and gives ABSTAINED.
Output must be outside the source project. The output directory must be empty.

## Python

```python
from experiments.phase5a2_graph_refinement.api import refine_html
result = refine_html(entry, output, corrections=None, mode="eager", time_limit_s=120.0, max_iter=5)
```

`corrections` is a Phase 5A patch (`add_edges`, `edit_nodes`, `merge`, `drop_*`), which is the separate human-assisted condition (`condition: "human-assisted"`).
Playwright is started inside the call; do not call it from an already running Playwright sync context.

## `refinement_result.json` (schema `phase5a2-1`)

| Field | Content |
| --- | --- |
| `status` | `CONVERGED_NO_DETECTED_VIOLATIONS`, `REVIEW_REQUIRED`, `INFEASIBLE`, `ABSTAINED`, `LIMIT`, `UNKNOWN`. Never a certification of accessibility. |
| `extracted_graph`, `final_graph` | Phase 5A graph schema (`nodes`, `edges`, `contexts`, `warnings`). The final graph additionally has refinement contexts (`correction: "verification-refinement"`, ids `vK-NNN`) and glyph roles (`gNNN`). |
| `refinement_history` | Per iteration: constraints before, solver status, certified flag, detected violations, supported and unsupported counts, constraints added, quarantined count. |
| `added_constraints` | Per added context: DOM paths, reason, required ratio, ratio at detection, foreground evidence (role, computed colour, declaration hints), background evidence (layer paths, overlay), and the ambiguous Phase 5A context it resolves, if any. |
| `solver`, `verification` | Certification record, and the render check (supported contexts, compiled contexts satisfied, structure preserved). |
| `final_detected_violations`, `review`, `quarantined_contexts` | Supported contexts still below threshold, every REVIEW_REQUIRED item with its reason, and contexts that no candidate pair can satisfy (with best achievable ratio). |
| `unsupported_contexts` | Reasons with counts and example DOM paths. These are not validated. |
| `selected_palette`, `objectives` | Role to hex map and the integer objective triple (rank, weighted fidelity, modeled power). `worst_case_cvd_delta_e00`, `fidelity_delta_e00`, `full_render_modeled_power_historical_nexus_one`. |
| `render_paths`, `css_override_path` | `before.png`, `after.png` and `override.css`, which only recolors the recorded occurrences. |
| `notice` | Fixed statement that detected-violation checks cover supported contexts only. |

Each iteration directory (`iterK/`) holds the compiled instance, solver record, CSS and render.

## Studio rules

* Show `status` first. Treat REVIEW_REQUIRED, INFEASIBLE and ABSTAINED as blocking, with the listed items.
* Only `override.css` should be offered as the change. It carries no markup, text or geometry edits.
* Show unsupported contexts and below-fold scope explicitly. Never display "accessible" or "passes WCAG".
