# Phase 5A6: targeted bug fixes and analyzer release gate

**Status: PASS_WITH_BLOCKERS.**

Phase 5A5 is committed as `84d0faf` (pushed, in sync; Shop and third-party renders local). Phase 5A6 is not committed. It is under
`experiments/phase5a6_release_gate/` and leaves earlier phases unchanged.

## Changes (frozen in `FREEZE.json` with the resource policy and defaults, before the two new pages were viewed)

* **B1 own-class markers.** Class tokens whose state component is a selection word are dropped from the family key (Phase 5A5 replaced them with a stem, which split the family).
  Own-class, parent-class and ARIA markers are covered by a framework-free fixture test.
* **B2/B3 review items and decisions.**
  - Selection pairs whose original separation is below the floor become explicit review items.
  - Base-component variants with a state word on one member become review items.
  - `review_decisions: {id: accept|reject}` in the corrections input re-optimizes: accepted items are enforced with the policy floor, rejected items are removed.
* **G1 role budget.** The budget is configurable (default 48). Optional safe grouping (default off) merges only nodes with identical paint, property, kind and class family, and never merges semantic, status, critical, guarded or fixed nodes.
* **N1 non-collapse guard** (default off). R3/R4 structural edges get a floor of min(3, original robust ΔE00). It is never relaxed and never applied to R5 or uncertain items.
* **Defaults:** F5, minimum deviation first, budget 48, grouping off, guard off. Strict P, resource limits, opacity approval, independent verification and µW/px units are unchanged.

## Results (`results/comparison.{csv,json}`; one 203.5 s run of the 300 s budget, no error)

Every palette produced has 0 new contrast violations, 0 render-detected violations, 0 critical and 0 uncertain semantic regressions, and preserved structure.

| Case (regression or new page) | Result |
| --- | --- |
| Admin pagination (regression) | 5A6 default: CONVERGED. 7 compiled relations including selected vs default (ΔE00 8.1), 0 regressions. The guard (18 structural floors) changes nothing (ΔE 1.54, CVD 5.8). |
| Admin, policy P | INFEASIBLE. No fallback (unchanged). |
| Darkly (regression) | Min-dev: CONVERGED, 14 high relations. The new one is active sidebar vs siblings (B1), the pair that collapsed in 5A5; it is now 19.7 (min-dev) and 20.6 (sep-first). |
| | **Remaining collapse:** under separation first, the annotated non-critical *chart card vs canvas* pair (original 4.4, below 5) goes to 0.0 with or without the guard. Generic surface edges, and therefore guards, are proposed only for pairs already ≥ 5 apart. |
| coverage.py index (regression) | B1 now groups `a.button.current` with its siblings. The pair is originally 3.5, below the floor, so it appears as an explicit review item, not silently missed. |
| | **Accepting it** (`review_decisions`) and re-optimizing enforces it: the annotated critical edge goes from failing to passing (ref crit 1 → 0) at a mean colour change of 0.02. |
| Python docs `marshal` (regression; 49 editable roles) | Budget 48: ABSTAINED (default unchanged). |
| | Grouping at budget 48: 5 safe groups, 40 roles, CONVERGED (solve 0.12 s). Budget 64 and 96: CONVERGED, 49 roles (solve 0.14 / 0.13 s). |
| | All three: corrected contrast failures 3 → 0, ΔE 0.11. Scalability is not the bottleneck at this size. |
| | **Missed:** warning vs note admonition (original 2.3, annotated critical). The two sit under different parents (`section`, `dd`), and the B2 base key includes the parent tag, so no review item. Ref crit remains 1. |
| **New: libtheora Doxygen** `theoraenc_8h.html` (1,247 elements) | CONVERGED, 0 failures before and after, no change (ΔE 0). The current navigation tab is drawn with background images, so it is unsupported and no relation is formed. |
| **New: Python docs** `howto/pyporting.html` (Sphinx, 814 elements) | CONVERGED, 0 failures, no change. 6 uncertain review items (repeated components without state words), 0 regressions. The current breadcrumb item is not colour-coded. |

**Guard vs F5.** On Admin min-dev and Darkly separation-first, the guard added 18 and 15 structural floors, with no infeasibility, no change in palette metrics, and 0 guard violations. It neither helped nor hurt on these pages, and it cannot reach pairs that were below 5 originally. It stays off by default.

## Remaining limitations

1. **Subtle originals are unprotected.** Pairs below 5 that carry no state evidence (Darkly chart card vs canvas, 4.4) are neither review items nor guarded. Separation first can collapse them; minimum deviation (the default) does not.
2. **B2 requires the same parent tag.** It misses variants under different parents (Python docs warning vs note).
3. **Role budget.** Raising the default from 48 to 64 is supported by this evaluation (49 roles, 0.14 s), but it was not changed. Grouping is an alternative that keeps 48.
4. **New pages had no colour-coded state.** Neither has a measurable colour-coded state component (Doxygen uses images; the Sphinx breadcrumb is not colour-coded). They confirm no false relations, regressions or changes, but **do not validate selection detection externally**.
   No other locally available framework with colour-coded status components was found. Downloading one requires authorization.
5. **Scope** is unchanged: ≤ 3 scroll positions, default states, inferred relations, and the declared resource limits.

## Files and reproduction

`semantics6.py`, `repair6.py` (frozen), `api.py`, `run.py`, `test_phase5a6.py`, `fixtures/markers/`, `external/*/annotation.json`, `RULES.md`, `FREEZE.json`, `API_NOTES.md`, `results/`.

```sh
export OPENBLAS_NUM_THREADS=1 MPLCONFIGDIR=.cache/phase1a/matplotlib PYTHONPATH=src:experiments:.
.venv/bin/python -B -m experiments.phase5a6_release_gate.run EMPTY_DIR        # about 205 s
.venv/bin/python -B -m pytest experiments/phase5a6_release_gate/test_phase5a6.py experiments/phase5a5_final_validation/test_phase5a5.py -q   # 19 pass
```
