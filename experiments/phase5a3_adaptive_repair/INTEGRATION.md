# Phase 5A3 integration (Phase 5B Studio)

Phase 5A3 keeps the Phase 5A2 call shape and every `refinement_result.json` key, so the Studio can switch modules without changing how it reads results.

```python
from experiments.phase5a3_adaptive_repair.api import refine_html
result = refine_html(entry, output, corrections=None, mode="eager", time_limit_s=120.0, max_iter=5,
                     generic_edges=True, adaptive=True, order=(1, 2, 3))   # order=(2, 1, 3): minimum deviation first
```

```sh
OPENBLAS_NUM_THREADS=1 MPLCONFIGDIR=.cache/phase1a/matplotlib PYTHONPATH=src:experiments:. \
  .venv/bin/python -B -m experiments.phase5a3_adaptive_repair.cli --input PAGE --output EMPTY_DIR [--min-deviation] [--no-adaptive] [--no-generic-edges] [--corrections FILE]
```

`schema` is `phase5a3-1` and `compatible_with` is `phase5a2-1`. Unchanged 5A2 keys: `status`, `extracted_graph`, `final_graph`, `refinement_history`, `added_constraints`,
`solver`, `verification`, `final_detected_violations`, `unsupported_contexts`, `review`, `quarantined_contexts`, `selected_palette` (role → hex),
`objectives`, `worst_case_cvd_delta_e00`, `fidelity_delta_e00`, `full_render_modeled_power_historical_nexus_one`, `render_paths`, `css_override_path`, `notice`.

New keys:

| Key | Content |
| --- | --- |
| `selected_palette_rgba` | role → `{hex, alpha}`. Use this to render a preview. `selected_palette` alone loses alpha. |
| `design_property_changes` | Every role whose opacity changed (original and selected alpha). Show these to the user as design changes needing approval. |
| `domain_expansions` | E1 (lightness ladder) and E2 (RGBA) steps: roles, triggering context and domain size. |
| `generic_edges_added`, `generic_edges_skipped` | Automatically proposed separation edges (R3–R5) with evidence, and those rejected. |
| `inspected_scope` | Scroll positions inspected, page height, and whether extra positions were reliable. |
| `objective_order` | `[1, 2, 3]` separation first (accepted default) or `[2, 1, 3]` minimum deviation first. |

Each added constraint also carries `kind` (`text`, `glyph`, `svg-text`, `svg-icon`), `paint_targets` and `scroll_y`.
`solver.solver_attempts` lists the presolve-off run and, if it ran, the presolve-on retry.

Studio rules: treat REVIEW_REQUIRED, INFEASIBLE and ABSTAINED as blocking. Show unsupported contexts and design-property changes. Never show "accessible" or "passes WCAG".
Separation edges are inferred and can miss status semantics (see the report, Darkly held-out). Offer human edge review before applying a palette.
