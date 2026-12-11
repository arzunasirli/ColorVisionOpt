# Phase 5A5: final targeted analyzer validation

**Status: PASS_WITH_BLOCKERS.**

Phase 5A4 is committed as `afd80e1` (pushed, in sync). Its power-unit erratum is included, and Shop and third-party renders stay local.
Phase 5A5 is not committed. It lives under `experiments/phase5a5_final_validation/` and touches no earlier phase.

## What was added (frozen in `FREEZE.json` before the external pages were viewed)

* **Selection semantics (A1–A4).** `aria-current`, `aria-selected/pressed/checked`, and class-token components {active, current, selected, pressed, checked}. The evidence may sit on the element or on a repeated parent or grandparent.
  In a component family, selected members versus unmarked siblings form high-confidence relations under the unchanged Phase 5A4 rule.
  Rating words are weak evidence and produce review items only. Every uncertain relation gets a stable `review_id`, provenance, and `approval: "pending"` in the API.
* **Resource limits** (declared before evaluation).
  - Preflight: at most 15,000 DOM elements and at most 30,000 px scroll height.
  - At most 60 s per repair.
  - Exceeding a limit returns `RESOURCE_LIMIT`, with the measured values and no palette or validation claim.
* **Strict P.** An infeasible P is never retried with F5 (`policy_fallback: "none"`).
* **Units.** `units.mw_to_uw`, with a regression test against stored Phase 5A2 and 5A4 values.
* **Erratum.** `ERRATUM_5A3_OPTIMALITY.md` corrects the Phase 5A3 claim of lexicographic improvement after domain expansion. It holds only with unchanged active roles, weights, edges, floors and displayed-colour definitions (pure E1 expansion). Otherwise no comparison is claimed.

## Results (`results/comparison.{csv,json}`; one 177.4 s run of the 300 s budget, no error)

**Columns.** "Crit. reg." counts detected critical semantic regressions (Phase 5A5 detector, applied to every condition). "Ref crit" counts annotated critical-edge failures. Power is in µW per pixel (mW × 1000).

### Regression and reference interfaces: 5A5 F5 minimum deviation (default) vs separation first

| Page | Condition | Status | Corrected contrast fails | Detected | Crit. reg. | Ref crit | Ref-edge CVD ΔE00 | Mean ΔE change | Power |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Admin | 5A4 F5 (stored) | – | 0 | 0 | **1** (pagination) | 0 | 5.8 | 1.49 | 2.165 |
| | **5A5 F5 min-dev** | CONVERGED | 0 | 0 | **0** | 0 | 5.8 | 1.54 | 2.165 |
| | 5A5 F5 sep-first | CONVERGED | 0 | 0 | 0 | 0 | 17.3 | 14.30 | 1.274 |
| | 5A5 P min-dev | **INFEASIBLE** (no fallback) | – | – | – | – | – | – | – |
| Darkly | **5A5 F5 min-dev** | CONVERGED | 0 | 0 | 0 | 0 | 4.4 | 5.26 | 0.246 |
| | 5A5 F5 sep-first | CONVERGED | 1¹ | 0 | 0 | 0 | **0.0**² | 14.30 | 0.325 |
| Dashboard | **min-dev** / sep-first | CONVERGED | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 6.6 / 4.5 | 9.14 / 10.62 | 2.928 / 2.927 |
| Shop | **min-dev** / sep-first | CONVERGED | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 27.0 / 27.6 | 4.15 / 11.28 | 2.011 / 2.015 |
| Lux | **min-dev** / sep-first | CONVERGED | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 6.4 / 17.0 | 3.07 / 4.78 | 2.690 / 2.659 |

- The Admin pagination regression is resolved generically. The current page link carries its state on the parent `li` class (`datatable-active`). It now forms a high-confidence selected-vs-default relation, so 7 relations are compiled and there are 0 regressions. The stored 5A4 palette shows 1 critical regression under the new detector.
- All 10 5A5 palettes on the five interfaces converge with 0 new contrast violations, 0 detected violations, 0 critical regressions and preserved structure.

**Separation first vs minimum deviation.** Separation first raises reference-edge separation on Admin and Lux (5.8 → 17.3, 6.4 → 17.0) at 1.6–7× the colour change (Admin 1.54 → 14.30).
It is worse on Dashboard (6.6 → 4.5) and on Darkly:
1. One annotated large-text KPI context fails the annotation's 4.5, although it passes WCAG large-text 3:1 (detected 0). This is the same disagreement as in Phase 5A3 and 5A4.
2. A *non-critical* annotated edge collapses to ΔE00 0 under separation first. Critical relations are unaffected.

Minimum deviation stays the recommended default.

### External pages (selected by a rule fixed before viewing)

| Page (framework) | Preflight | Result |
| --- | --- | --- |
| coverage.py report index (coverage.py's own HTML/CSS), 4,274 elements | pass | 5A4 and 5A5 both CONVERGED. 0 contrast failures before and after, no changes (ΔE 0), 0 regressions. **Ref crit 1 in every condition including the original**: the current filter button vs its siblings (white vs #eee) is ΔE00 1.4, below the annotated floor in the page itself. **The 5A5 detector found 0 relations here** (see blocker 1). |
| Python 3.10 docs, `library/marshal.html` (Sphinx), 382 elements | pass | **ABSTAINED** (5A4 and 5A5): 49 editable roles exceed the frozen cap of 48. The 3 original contrast failures remain. 4 uncertain relations are exposed in the review queue. The annotated warning vs note admonition (ΔE00 2.3) is already below the floor in the original. |
| coverage.py `all.py` page (Phase 5A4 timeout) | **RESOURCE_LIMIT** in under 1 s after load (115,451 elements, 99,435 px) | Correct explicit refusal, no hang. In Phase 5A4 it had consumed the remaining budget. |

## Blockers and limitations

1. **The selection rule misses own-class markers.** When the selection word is in the element's *own* class (`a.button.current`), that token is not stemmed in the Phase 5A4 family key. The current member therefore lands in a different family from its siblings, and no relation is formed.
   It works when the marker is ARIA or on a parent (SB Admin, fixture). Fix: stem selection words in the family key. That changes frozen rules and needs a new freeze and new pages.
2. **Python docs not repaired** because of the role cap (49 > 48). Raising the cap would be post-hoc. A declared larger cap, or role grouping, needs a new evaluation.
3. **External validation stays weak.** Of the two small external pages, one has no repair and the other exercised no relation. Both annotated critical distinctions were already below the floor in the originals.
   No claim of independent external validation of semantic detection is made.
4. **Policy P** is infeasible on Admin (unchanged). F5 is the default.
5. **Scope** is unchanged from Phase 5A3/5A4 (≤ 3 scroll positions, default states, inferred relations).
6. **Pre-run corrections.** One Python docs annotation role was narrowed to a single paint before any method ran. The external page order and loader are evaluation code outside the frozen hash.

## Files and reproduction

`semantics5.py`, `repair5.py` (frozen), `units.py`, `api.py`, `run.py`, `test_phase5a5.py`, `fixtures/nav/`, `external/*/annotation.json`, `RULES.md`, `FREEZE.json`, `API_NOTES.md`,
`ERRATUM_5A3_OPTIMALITY.md`, `results/` (`comparison.*`, `details.json`, `receipt.json`, and per-run `semantic.json` and `override.css`).

```sh
export OPENBLAS_NUM_THREADS=1 MPLCONFIGDIR=.cache/phase1a/matplotlib PYTHONPATH=src:experiments:.
.venv/bin/python -B -m experiments.phase5a5_final_validation.run EMPTY_DIR          # about 180 s
.venv/bin/python -B -m pytest experiments/phase5a5_final_validation/test_phase5a5.py experiments/phase5a4_semantic_preservation/test_phase5a4.py -q   # 20 pass
```
