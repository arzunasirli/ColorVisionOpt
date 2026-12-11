# Phase 5A4: semantic non-regression and analyzer hardening

**Status: PASS_WITH_BLOCKERS.**

**What it achieves.** The Darkly regression is resolved generically. Every 5A4 palette that was produced has:
- 0 detected critical semantic regressions;
- 0 new contrast violations;
- 0 render-detected violations;
- preserved structure.

**Blockers.**
1. External validation is incomplete. The coverage.py page did not finish within the budget, and the npm page has no status semantics.
2. Admin remains REVIEW_REQUIRED because of an uncertain relation.
3. Policy P is infeasible on Admin.
4. The separation-first alternative was not run in the budgeted evaluation.

**Commits (done first, as requested).**
- Phase 5A2: `89323a0`.
- Phase 5A3: `a71b483`.
- Both are pushed and in sync with `origin/main`.
- Shop storefront PNGs stay local, following the repository rule for the unverified Dummy Image placeholder.
- Absolute local paths in result JSON path fields were rewritten to repo-relative form. No measured value changed; this was checked by structural comparison.

Phase 5A4 itself is not committed. All new work is under `experiments/phase5a4_semantic_preservation/`.

## Method (`RULES.md`, proofs in `FORMULATION.md`)

**Detection.**
- *Component families* share a structural key: tag, class tokens with state-word components stemmed (`text-bg-success` becomes `text-bg-*`), `data-*` names, and parent tag.
- *Structured* evidence is a state word in a class-token component, a `data-state`/`data-status`/… value, or ARIA. *Weak* evidence is a state word in the element's own text or title.
- No framework names are hard-coded. Bootstrap `text-bg-*` is matched only through its `success` / `danger` token, and `fixtures/states/` checks the framework-free `data-state` and ARIA cases.

**Confidence.**
- *High*: different structured states, the same paint property, opaque paints, and original robust ΔE00 ≥ 5. These become hard critical relations.
- *Uncertain*: text-only states, unlabelled repeated components, pairs below the floor originally, or translucent paints. These go to human review, and become non-critical edges only when safe.

**Enforcement.** Conflicts forbid every candidate pair with robust ΔE00 (minimum over normal, protan M100, deutan M100, tritan Brettel) below the floor. A fixed end gives unary restrictions.
- Policy **F5**: floor 5.
- Policy **P**: floor max(5, original).
- Neither is relaxed. An infeasible model returns INFEASIBLE with no palette.

**Audit.** After rendering, computed paints are re-read and every detected relation is re-measured. Any regression sets REVIEW_REQUIRED. The same audit is applied to every method, including the original page and the stored 5A3 palettes.

**Unchanged from 5A3.** All of the Phase 5A3 machinery, used without edits through two scoped hooks: contrast repair, RGB and RGBA expansion, SVG, and multi-scroll inspection.

**Defaults.** Minimum-deviation-first is the default. Separation-first remains available in the API and CLI.

**Freeze.** The rules were frozen (`FREEZE.json`) before the external pages were viewed or annotated. The implementation hash at evaluation equals the freeze hash.

## Results (`results/comparison.{csv,json}`; 300 s budget reached on the last page)

**Conditions.** "5A3" is the stored Phase 5A3 minimum-deviation palette. Both 5A4 conditions use minimum deviation first.

**Columns.**
- *Corrected*: failures in the 5A3 corrected contrast audit.
- *Detected*: render-detected contrast violations.
- *Crit. reg.*: detected critical semantic regressions under F5.
- *Ref crit*: annotation critical-edge failures.
- *Short P*: relations below their original separation.
- *Unc. reg.*: uncertain regressions.
- *ΔE*: mean rendered colour change.
- *Power*: modeled µW per pixel, with the unit corrected.

| Page | Condition | Status | Corrected | Detected | Crit. reg. | Ref crit | Short P | Unc. reg. | ΔE | Power µW/px |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Darkly** (regression test) | original | – | 8 | 17 | 0 | 0 | 0 | 0 | 0 | 0.331 |
| | 5A3 | – | 0 | 0 | **1** | **1** | 7 | 0 | 4.96 | 0.252 |
| | **5A4 F5** | CONVERGED | **0** | **0** | **0** | **0** | 7 | 0 | 5.26 | 0.246 |
| | 5A4 P | CONVERGED | 1¹ | 0 | 0 | 0 | 0 | 0 | 11.00 | 0.296 |
| Admin | original | – | 2 | 17 | 0 | 0 | 0 | 0 | 0 | 2.182 |
| | 5A3 | – | 0 | 0 | 0 | 0 | 3 | 1 | 1.49 | 2.165 |
| | 5A4 F5 | REVIEW_REQUIRED² | 0 | 0 | 0 | 0 | 3 | 1 | 1.49 | 2.165 |
| | 5A4 P | **INFEASIBLE**³ | – | – | – | – | – | – | – | – |
| Dashboard | original → 5A4 F5 / P | CONVERGED | 4 → 0 / 0 | 10 → 0 / 0 | 0 | 0 | 0 | 0 | 9.14 | 2.878 → 2.928 |
| Shop | original → 5A4 F5 / P | CONVERGED | 2 → 0 / 0 | 20 → 0 / 0 | 0 | 0 | 0 | 0 | 4.15 | 2.012 → 2.011 |
| Lux | original → 5A4 F5 / P | CONVERGED | 8 → 0 / 0 | 15 → 0 / 0 | 0 | 0 | 1 / 0 | 0 | 3.07 / 3.25 | 2.693 → 2.690 |
| **npm docs (external)** | original, 5A3, 5A4 F5, 5A4 P | CONVERGED | 0 | 0 | 0 | 0 | 0 | 0 | 0.00 | 2.754 |
| coverage.py (external) | – | **not evaluated (budget)**⁴ | | | | | | | | |

Darkly detail: 13 high-confidence relations, among the KPI tiles and the log badges, are all compiled. Warning vs danger stays at its original 13.9 under P and ≥ 5 under F5, where 5A3 had left it at 4.2.

1. Darkly P: the large KPI value on the danger tile has a ratio of 3.96. It passes WCAG's large-text 3:1 (render-detected 0) but fails the annotation's 4.5 for the whole tile, the same disagreement documented in Phase 5A3.
2. Admin F5: one *uncertain* relation, two SB Admin table pagination links with no state words (repeated component, different paints), collapses to ΔE00 0 exactly as it does in 5A3. The audit catches it and withholds CONVERGED. It needs human review.
3. Admin P: preserving all six original card separations (5.8 to 52.4) together with the contrast repairs is infeasible over the finite domains. No single relation is infeasible on its own, so there is no one-relation certificate. The combination is reported as INFEASIBLE, not relaxed.
4. The largest coverage.py page in `colour/htmlcov` (`all.py`, about 99,000 px tall, more than 150,000 DOM elements) was selected by the pre-declared rule. Even its original-state audit did not finish within the remaining ~146 s.

**Totals over the pages evaluated** (Darkly, Admin, Dashboard, Shop, Lux, npm):
- 5A4 F5 produced 6/6 palettes with 0 critical regressions, 0 new contrast violations and 0 render-detected violations.
- Corrected contrast failures went from 24 originally to 0, against 0 for 5A3.
- Reference critical failures: 0, against 1 for 5A3 (Darkly).
- Structure was preserved in every painted row.
- Per-page wall time was 2.7 to 6.7 s.

## Trade-offs and negative results

- **F5 allows large reductions above the floor.** On Darkly, 7 relations drop below their original separation while staying above 5. Policy P removes those shortfalls, but raises the mean colour change from 5.26 to 11.00 and fails one annotated large-text context. On Admin, P is infeasible.
- **No relations on Shop.** Shop has no state words, so it yields 0 high-confidence relations. Its badge vs star distinction is protected only by the Phase 5A3 non-critical R5 edges.
- **External validation is not achieved.** npm docs confirms there are no spurious relations and no changes on a non-Bootstrap page. The only external page with status semantics (coverage.py, whose states appear as abbreviations and visible text) exceeded the budget.
  I make **no claim of independent external validation** of semantic detection.
- **Separation-first not run.** The alternative order was scheduled last and did not run within the budget. It is implemented but not measured.

## Power-unit erratum (task 8)

Confirmed. The Phase 5A2 and 5A3 reports printed mW/px × 10⁶ and labelled it µW/px. Those values are nW/px; for example, 2878 nW/px = 2.878 µW/px = 0.002878 mW/px.
`ERRATUM_POWER_UNITS.md` lists every affected location without editing the historical files. Relative changes and conclusions are unaffected. Phase 5A4 reports µW/px = mW/px × 1000.

## Files and reproduction

`semantics.py`, `repair4.py` (frozen), `api.py`, `cli.py`, `run.py`, `test_phase5a4.py`, `fixtures/states/`, `external/*/annotation.json`, `RULES.md`, `FORMULATION.md`, `FREEZE.json`, `API_NOTES.md`,
`ERRATUM_POWER_UNITS.md`, `results/` (`comparison.*`, `details.json`, `receipt.json`, and per-run `semantic.json`, `override.css` and renders).

Annotation corrections made before any method ran on the external pages:
- coverage.py: the missed-line role was narrowed to one shade.
- npm: the banner role points at the element that paints it.

The `run.py` page order was changed to put the very large page last. `run.py` is outside the frozen hash.

```sh
export OPENBLAS_NUM_THREADS=1 MPLCONFIGDIR=.cache/phase1a/matplotlib PYTHONPATH=src:experiments:.
.venv/bin/python -B -m experiments.phase5a4_semantic_preservation.run EMPTY_DIR
.venv/bin/python -B -m pytest experiments/phase5a4_semantic_preservation/test_phase5a4.py experiments/phase5a3_adaptive_repair/test_phase5a3.py -q   # 22 pass
```

## Blockers

1. **External semantic validation.** Run the frozen 5A4 on coverage.py in its own budget, or with a DOM-size cap declared in advance, plus at least one more external interface with status components.
2. **Admin pagination.** The uncertain relation needs human review, or an *active/current-page* evidence rule. The latter is a new rule that would require a new freeze and new held-out pages.
3. **Policy P.** It is infeasible on Admin. Choose F5 as the Studio default (as implemented) or offer P per relation.
4. **Separation-first.** Measure it in a separate budgeted run.
