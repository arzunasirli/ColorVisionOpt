# Phase 5A7: final semantic fixes and external validation

**Status: PASS_WITH_BLOCKERS.**

Phase 5A6 is committed as `5084126` (pushed, in sync). Phase 5A7 is not committed. It lives under `experiments/phase5a7_final_release/`; earlier phases are unchanged.

## Changes (frozen in `FREEZE.json` before any external source was downloaded)

* **N2 sub-5 non-collapse floors.** Reliable surface/backdrop pairs (the R4 conditions) whose original robust ΔE00 is below 5 and whose normal-vision ΔE00 is ≥ 1 get a hard floor of min(3, original).
  It never exceeds the original, adds no objective edge, and is audited. Together with N1, `guard` is now on by default.
* **C1 cross-parent review families.** The base-component key no longer includes the parent tag. Results are review items only.
* **Defaults.** Minimum deviation, F5, **role budget 64**, grouping off, guard on.
* **Readiness gate.** Solver status, detected violations, pending reviews, pending opacity approvals and unsupported contexts are reported separately.
  `ready_to_apply` requires all of them to be clear, with approvals and acknowledgements supplied through the corrections input.
* **External selection.** Criteria and pages were fixed in `SELECTION.md`. Sources are pinned with SHA-256 hashes and MIT licences in `external/SOURCES.json`. The source files are downloaded by `fetch_sources.py` into an ignored directory and are not redistributed.
  Materialize failed criterion C2 (no prebuilt page at the pinned commit). It was replaced, before anything was rendered, by Semantic UI under a predeclared rule.

## Results (`results/comparison.{csv,json}`; one 210.2 s run of the 300 s budget, no error)

Every palette produced has 0 new contrast violations, 0 render-detected violations, 0 critical and 0 uncertain semantic regressions, and preserved structure.
Every 5A7 run reports `ready_to_apply: false` with explicit blocking reasons (pending reviews, opacity approvals, unacknowledged unsupported contexts). None is mislabelled ready.

### External validation (upstream, pinned)

| Page (ecosystem, commit) | Contrast (corrected fails before → after) | Semantic detection | Annotated critical edges |
| --- | --- | --- | --- |
| Spectre.css `elements/labels.html` (`8847251`) | 4 → 0 (render-detected 30 → 0), ΔE 2.53 | **6 high-confidence status-label relations** (primary, secondary, success, warning), all preserved. The error label sits in another family (different spacing class), so it was missed. 22 review items. | 6/6 pass before and after (minimum 9.7) |
| Spectre.css `components/pagination.html` (`8847251`) | 1 → 0 (77 → 0), ΔE 1.31 | No high relation: the active page has a filled background and inactive pages are text-only, so the paint properties differ. 3 review items. | Active page vs canvas: passes (45.7) |
| Semantic UI `examples/bootstrap.html` (`597843a`) | 2 → 0 (11 → 0), ΔE 1.15 | No high relation: *positive* and *negative* are not in the frozen vocabulary. 147 review items, of which 131 are base-component variants (noisy). Positive vs error message ink (originally 4.7) is a review item, not enforced. | 3 of 4 pass. **Positive vs error message ink fails in the original (4.7) and in every method**, because it is pending human review. |

**Positive evidence.** Spectre labels show independent detection and preservation of colour-coded status semantics on an external framework.
**Negative evidence.** Two of three pages showed detection gaps: different paint properties, and words outside the vocabulary. One annotated below-floor distinction is left to review.

### Regression cases

| Case | Result |
| --- | --- |
| Darkly chart card vs canvas, separation first | **Fixed.** N2 floor min(3, 4.4): the pair goes 4.4 → 21.5 under 5A7, against 0.0 under 5A6. Reference-edge CVD goes 0.0 → 20.2. One large-text annotation disagreement remains (unchanged). |
| Python docs warning vs note | **Now a review item** (cross-parent `div|admonition`, original 2.3). It runs at budget 64: contrast fails 3 → 0, ΔE 0.11. |
| Admin pagination | Preserved (7 high relations, 0 regressions). Not ready: 4 reviews, 7 opacity approvals, 13 unsupported contexts. |
| Review workflow, coverage.py index | The default leaves 1 pending item (ref crit 1). **Accept**: the item is enforced and ref crit goes 1 → 0. **Reject**: the item is removed, ref crit stays 1 and the queue is empty. Both decisions are reported in `review_decisions`. |

N2 added 1 to 11 sub-5 floors per page, with no infeasibility and 0 guard violations. Under minimum deviation it changed nothing measurable (it binds only when separation first pushes a subtle pair).

## Remaining blockers

1. **The review queue is too noisy on some pages.** Semantic UI produced 147 items (131 from the cross-parent base-component rule), and Spectre labels 22. With readiness requiring zero pending items, these pages need many human decisions. Grouping or prioritising the queue is needed before release.
2. **Vocabulary and paint-property gaps.** Words like *positive* and *negative* are not detected. Selection with mixed paint (filled active vs text-only inactive) is not related, and siblings with different utility classes split families (the Spectre error label).
3. **External semantic validation is partial.** It is positive on one page (Spectre labels) and only contrast and no-regression on the other two. One annotated critical distinction that was below the floor in the original (Semantic UI, 4.7) is unresolved until a human accepts it.
4. **The opacity approval and unsupported acknowledgement steps** are API-level only. Studio UI work remains (Phase 5B).

## Files and reproduction

`repair7.py` (frozen), `api.py`, `run.py`, `fetch_sources.py`, `test_phase5a7.py`, `SELECTION.md`, `RULES.md`, `FREEZE.json`, `API_NOTES.md`, `external/SOURCES.json`, `external/*/annotation.json`, `results/`.

```sh
.venv/bin/python -B experiments/phase5a7_final_release/fetch_sources.py           # pinned upstream sources (local, ignored)
export OPENBLAS_NUM_THREADS=1 MPLCONFIGDIR=.cache/phase1a/matplotlib PYTHONPATH=src:experiments:.
.venv/bin/python -B -m experiments.phase5a7_final_release.run EMPTY_DIR             # about 210 s
.venv/bin/python -B -m pytest experiments/phase5a7_final_release/test_phase5a7.py experiments/phase5a6_release_gate/test_phase5a6.py -q   # 17 pass
```
