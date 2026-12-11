# Phase 5A7 release patch

**Status: PASS_WITH_BLOCKERS.**

Phase 5A7 is committed as `bb7ac39`. This patch is not committed. Earlier phases are unchanged; the patch reuses them through scoped hooks.
Every page used here was viewed in earlier phases, so this is **regression evidence, not held-out evidence**.
Results are in `results/results.json`, from one 122.2 s run of the 180 s budget with no error; the implementation hash in the receipt matches the files.

## Changes
* **Grouping** (`review8.py`). Groups are keyed by semantic role pair (or by family and states when no role pair maps), category, paint property, evidence signature and proposed constraint.
  - Every review id appears in exactly one group (asserted).
  - There are five priority categories: P1 state below the floor, P2 state variant, P3 mixed-paint selection, P4 unlabelled repeat, P5 unmeasurable.
  - Bulk decisions can be given per category or per group, with per-id override. Precedence is id > group > category; conflicts are logged and `defer` keeps an item pending. Nothing is decided implicitly.
* **Detector** (`semantics8.py`).
  - Adds `positive` and `negative` to the vocabulary.
  - Drops margin/padding spacing utilities from family keys; no other class is normalised.
  - Mixed-paint selection pairs (filled active vs text-only siblings) become P3 review items. They are never compiled or audited; accepting one records an acknowledgement only.
* **Bound approvals** (`repair8.py`). `approvals` carries:
  - the source hash (rendered DOM signature) and the reviewed result fingerprint;
  - the group snapshot;
  - decisions;
  - opacity-change fingerprints (role, alpha, hex, targets);
  - the unsupported-context fingerprint.

  A mismatch anywhere makes the item stale. Stale items are not applied and block readiness.
  Phase 5A7 top-level keys are still accepted but count as *unbound*, so readiness stays false.
* **Readiness** requires all of the following:
  - CONVERGED status, with no detected violations and no regressions;
  - no pending review items;
  - bound approvals for every opacity change, and a bound acknowledgement of unsupported contexts;
  - no stale or invalid approvals;
  - an **independent fresh-page verification** (computed paints only) that passes.

## Measurements

| Page (queue only) | Raw items, 5A7 → patch | Groups | Category decisions needed | High relations, 5A7 → patch | Lost items / lost high / pairs in both lists |
| --- | --- | --- | --- | --- | --- |
| Semantic UI | 147 → 156 | **109** (P1 87, P2 17, P5 5) | 3 | 0 → 3 (positive/negative) | 0 / 0 / 0 |
| Spectre labels | 22 → 18 | 18 | 3 | 6 → 10 (error label joins after spacing normalisation) | 0 / 0 / 0 |
| Spectre pagination | 3 → 7 | 4 (incl. 1 P3 mixed: active page) | 3 | 0 → 0 | 0 / 0 / 0 |
| Admin | 4 → 4 | 4 | 1 | 7 → 7 | 0 / 0 / 0 |
| Python docs `marshal` | 5 → 5 | 5 | 2 | 0 → 0 | 0 / 0 / 0 |

**End-to-end flow** (scripted reviewer rule fixed before the run: accept P1, P2 and P3, reject P4 and P5, approve exactly the reviewed opacity changes, acknowledge unsupported contexts):

| Page | Run 1: review | Run 2: decisions + re-optimisation | Run 3: bound approvals + verification |
| --- | --- | --- | --- |
| coverage.py index | not ready: 1 item pending, 2 unsupported | not ready: unsupported not acknowledged, 1 stale approval (reviewed result 1, not 2) | **ready_to_apply = true**. 1 item accepted and enforced. Verification: 0 detected, 0 new, 0 regressions, structure preserved (504 supported contexts, 3 scroll positions). |
| Admin | not ready: 4 items, 7 opacity changes, 13 unsupported | not ready: 7 opacity approvals, unsupported pending | **ready_to_apply = true**. 4 items accepted, 7 opacity changes approved by fingerprint. Verification passed (114 supported contexts). |

**Stale-approval checks.**
- The Admin run-3 approvals reused on a separation-first result: not ready (stale *result* fingerprint).
- The same approvals on the coverage.py page: not ready (stale *source*).

**Regression.** Darkly separation-first, chart card vs canvas: N2 floor 3, preserved (4.4 → 21.5). 0 regressions.

Tests: `test_release_patch.py` 9 and `phase5a7/test_phase5a7.py` 8, for **17/17 passed**.

## Remaining blockers
1. **Semantic UI is still too costly for per-group review.** 156 items in 109 groups, mostly P1 below-floor state pairs without a mapped role pair. Category decisions reduce this to 3, but that is a coarse bulk choice.
   Grouping by role pair only collapses items that map to roles in the extracted graph.
2. **The demo decisions were scripted, not human.** Readiness was demonstrated mechanically; no real reviewer judged these items.
3. **Mixed-paint selection** (Spectre active page) can only be acknowledged, not enforced.
4. Unchanged limits: inferred semantics, default states, ≤ 3 scroll positions, and the declared resource limits. Studio UI work for the approval flow remains (Phase 5B).

## Reproduce
```sh
export OPENBLAS_NUM_THREADS=1 MPLCONFIGDIR=.cache/phase1a/matplotlib PYTHONPATH=src:experiments:.
.venv/bin/python -B experiments/phase5a7_final_release/fetch_sources.py      # pinned upstream pages (local, ignored)
.venv/bin/python -B -m experiments.phase5a7_release_patch.run EMPTY_DIR       # about 125 s
.venv/bin/python -B -m pytest experiments/phase5a7_release_patch/test_release_patch.py experiments/phase5a7_final_release/test_phase5a7.py -q
```
API: `repair8.repair_page(..., verify_page=opener)`. The Studio builds `approvals` with `repair8.approvals_from(result, ...)` from the result the human reviewed.
Phase 5A7 call shapes and keys are kept; `review`, `approval_binding`, `fingerprints` and the stricter `readiness` are added.
