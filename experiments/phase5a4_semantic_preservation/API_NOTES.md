# Phase 5A4 API notes (Phase 5B Studio)

The call shape is the same as Phase 5A3. Every `phase5a3-1` key is kept (and with it every `phase5a2-1` key), so existing readers keep working.

```python
from experiments.phase5a4_semantic_preservation.api import refine_html
result = refine_html(entry, output, corrections=None, mode="eager", time_limit_s=120.0, max_iter=5,
                     generic_edges=True, adaptive=True, order=(2, 1, 3), policy="F5")
```

```sh
OPENBLAS_NUM_THREADS=1 MPLCONFIGDIR=.cache/phase1a/matplotlib PYTHONPATH=src:experiments:. \
  .venv/bin/python -B -m experiments.phase5a4_semantic_preservation.cli --input PAGE --output EMPTY_DIR [--separation-first] [--policy F5|P]
```

**Changed default.** `order=(2, 1, 3)` (minimum deviation first) is now the recommended Studio default. `order=(1, 2, 3)` (`--separation-first`) is the alternative.

**New keys** (`schema: "phase5a4-1"`, `compatible_with: ["phase5a3-1", "phase5a2-1"]`):

| Key | Content |
| --- | --- |
| `critical_floor_policy` | `F5` (ΔE00 ≥ 5 in every primary CVD scenario) or `P` (≥ max(5, original)). |
| `semantic.high_confidence_relations` | Sibling-state pairs: DOM paths, states, evidence, original robust ΔE00, roles and floor, or the reason the pair could not be compiled. |
| `semantic.suggestions_for_review` | Uncertain pairs (text-only states, unlabelled repeated components, below-floor or translucent cases). Each says whether it became a non-critical edge. **Show these for human confirmation.** |
| `semantic.individually_infeasible_relations` | Certificates: relations whose every candidate pair is below the floor. |
| `semantic.audit_high`, `semantic.audit_uncertain` | Rendered robust ΔE00 per relation, the requirement, and `preserved`, `regressed` or `unsupported`. |
| `semantic.critical_regressions`, `semantic.uncertain_regressions` | Counts. A non-zero count always gives `status: REVIEW_REQUIRED`. |

`status` values are unchanged. An INFEASIBLE result under a policy has no palette; the Studio should offer the other policy or a human review, never a silent fallback.
Power values in the API are mW per pixel (see `ERRATUM_POWER_UNITS.md`).
