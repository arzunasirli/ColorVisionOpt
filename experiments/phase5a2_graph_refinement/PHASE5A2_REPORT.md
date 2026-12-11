# Phase 5A2: verification-guided semantic graph refinement

**Status: PASS_WITH_BLOCKERS.**

* **What works.** A render-based verifier independent of the extracted graph, a refinement loop with proved monotonicity, preservation, termination and infeasibility
  reporting, a studio-ready JSON/CLI interface, and an unseen fixture where refinement removes all 9 held-out failures that Phase 5A leaves (9 → 0, with 24 added constraints).
* **What does not.** The method as frozen before evaluation (v1.0) did **not** reduce held-out reference violations on any real interface (6 → 6 in total). Improvement on SB Admin
  (4 → 0) appeared only after three post-hoc revisions made after seeing the results, so the three references are no longer held out for those revisions. Dashboard (1 → 1) and
  Shop (1 → 1) show no held-out improvement. Zero reference violations was not reached, and Shop still needs a human edge. All of this is reported below.

All work is under `experiments/phase5a2_graph_refinement/`. Phase 5A files, accepted artifacts and Codex's files are unchanged. Nothing is committed.
Results concern encoded contrast and CVD separation on one viewport, and a historical Nexus One power model. They make no accessibility, health or battery claim.

## 1. Method (details in `FORMULATION.md`, rules in `FROZEN_RULES.md`)

1. Extract the Phase 5A graph, build the accepted candidate domains, and solve the accepted lexicographic threshold MILP.
2. Render the palette in Chromium. The frozen inspector (`inspect.js`) uses computed paint only: for each text line, form-control value or icon glyph it takes the hit stack
   (`elementsFromPoint`), composites the true backdrop, and measures the ratio. It never reads the graph. Opacity, filters, images, non-black translucent layers, covering paint,
   `pointer-events:none` paint, canvas, SVG and images are reported as **unsupported**, never as valid.
3. A supported observation becomes a context only under the soundness conditions S1–S4 (FORMULATION §3). Each added constraint carries DOM paths, foreground and backing evidence, required ratio, observed ratio and reason.
4. Re-solve until no representable violation remains (`CONVERGED_NO_DETECTED_VIOLATIONS`), a review is required, the model is infeasible, or a limit is hit. Constraints are only added, never removed or weakened.
   *Eager* mode adds all representable missing contexts from the original render. *Lazy* mode adds only contexts violated by the rendered palette.

**Proved (FORMULATION §4):** monotone expansion and preservation, finite termination (iterations ≤ distinct keys + 1, cap 5), certified infeasibility reporting, and the equality of rendered and modeled ratio under S1–S3.
Solver certification covers only the compiled model. Render validation covers only sampled supported contexts. Neither implies accessibility.

## 2. Protocol and honesty about revisions

* The rules were frozen (`frozen_v1_0/`) before any evaluation on Flatly, Shop Homepage or SB Admin. Development used only a constructed fixture (`fixtures/unseen/`).
* The **v1.0** run found no held-out improvement. Diagnosis then found: a generic over-conservative occlusion rule (stretched-link cards), a lazy-mode glyph bug, a Phase 5A compile gap
  (failing contexts silently dropped when both ends lie outside its active role set), and contexts that no candidate colour can satisfy.
* Each fix is a **post-hoc revision**: v1.1 (point-aware occlusion, lazy glyph fix), v1.2 (activate roles of every failing supported context), v1.3 (explicit quarantine of
  individually unsatisfiable contexts; strict mode kept). Code and results of every stage are preserved (`frozen_v1_0/`, `posthoc_v1_1/`, `posthoc_v1_2/`, `results_v1_0_frozen/`, `results_v1_1_posthoc/`, `results_v1_2_strict/`, `results/`).
* A second constructed fixture (`fixtures/stretched/`, with an opaque scrim and an unhittable shade as negative controls) validates the v1.1 occlusion fix independently of the references.
* Fixture note: my first `expected.json` demanded 4.5 for 20 px bold titles, which WCAG treats as large text (3). The v1.0 fixture count (2 apparent failures) came from that authoring error. It was corrected and disclosed.
* Four evaluation runs (v1.0, v1.1, v1.2, v1.3) took 60–65 s each, every one well inside the 300 s budget.

## 3. Results

Reference failures use the Phase 5A held-out audit (`reference_audit`). "Detected" counts are the frozen verifier's supported contexts below threshold. Power is modeled µW per pixel (historical Nexus One model) for the full render.
v1.3 numbers are for eager mode. Lazy mode reaches the same palettes on the three references (Admin in 2 iterations).

| Interface | Condition | Status | Held-out contrast failures (before → after) | Detected violations (initial → final) | Critical failures | Iter. / constraints added | Worst-case CVD ΔE00 | Fidelity ΔE00 | Power µW/px (orig.) | Pixel coverage |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Dashboard | A: Phase 5A | OPTIMAL | 4 → 1 | 10 → 0 | 0 | 1 / 0 | 33.80 | 12.92 | 2854 (2878) | 0.982 |
| Dashboard | B: v1.0 frozen | CONVERGED | 4 → 1 | 10 → 0 | 0 | 1 / 0 | 33.80 | 12.92 | 2854 | 0.982 |
| Dashboard | B: v1.3 | CONVERGED | 4 → 1 | 10 → 0 | 0 | 1 / 0 | 33.80 | 12.92 | 2854 | 0.982 |
| Shop | A: Phase 5A automatic | ABSTAINED | 1 → n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| Shop | A: Phase 5A + manual edge | OPTIMAL | 1 → 1 | 10 → 10 | 0 | 1 / 0 | 100.0 | 1.34 | 2012 (2012) | 0.137 |
| Shop | B: automatic (v1.0 and v1.3) | ABSTAINED: no supported separation edge | 1 → n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| Shop | C: human edge + v1.0 eager | CONVERGED | 1 → 1 | 10 → 0 | 0 | 1 / 2 | 100.0 | 4.39 | 2011 | 0.137 |
| Shop | C: human edge + v1.3 (eager, lazy) | CONVERGED | 1 → 1 | 10 → 0 | 0 | 1 / 2 (lazy 2 / 1) | 100.0 | 4.39 | 2011 | 0.137 |
| Admin | A: Phase 5A | OPTIMAL | 2 → **4** | 7 → **9** | 0 | 1 / 0 | 24.50 | 15.79 | 2216 (2182) | 0.092 |
| Admin | B: v1.0 frozen (eager, lazy) | REVIEW_REQUIRED | 2 → 4 | 6 → 5 | 0 | 1 / 0 | 24.50 | 15.79 | 2216 | 0.092 |
| Admin | B: v1.1 (eager) | REVIEW_REQUIRED | 2 → 0 | 7 → 5 | 0 | 1 / 4 | 24.50 | 33.40 | 2212 | 0.092 |
| Admin | B: v1.2 strict | INFEASIBLE (certified) | n/a | n/a | n/a | 1 / 4 | n/a | n/a | n/a | n/a |
| Admin | B: v1.3 (eager, lazy) | REVIEW_REQUIRED (3 quarantined) | 2 → **0** | 7 → 3 | 0 | 1 / 4 (lazy 2 / 4) | 24.50 | 29.38 | 2210 (2182) | 0.254 |
| Admin | D: accepted manual graph | accepted | n/a → 0 | n/a | 0 | n/a | 25.51 | 22.25 | 1622 | n/a |
| Dashboard / Shop | D: accepted manual graph | accepted | → 0 / → 0 | n/a | 0 / 0 | n/a | 27.00 / 34.30 | 24.89 / 2.62 | 797 / 2011 | n/a |

Held-out contrast failures in total (dashboard + shop with human edge + admin): **Phase 5A 6, B v1.0 6, B/C v1.3 2** (Dashboard chart-ticks, Shop rating-stars). Accepted manual graphs (D): 0.
Admin's Phase 5A optimization **raises** render-detected violations from 7 to 9. This is the mechanism: it compiled a graph with an incomplete constraint set and moved paints the graph did not constrain.
Detected-violation counts depend on the verifier version (v1.0 rows use the v1.0 inspector, later rows the point-aware one), so Admin's Phase 5A count is 6 → 5 under v1.0 and 7 → 9 under v1.1+. All numbers are in `results/comparison.{csv,json}` and the per-stage directories.

**Graph accuracy against the annotated references** (precision / recall / F1; supported contexts only). Reference annotations are a small hand-picked subset, so precision is a lower bound.

| Interface | Role F1 (A → B) | Separation F1 (A → B) | Contrast P / R / F1, A | Contrast P / R / F1, B v1.3 |
| --- | --- | --- | --- | --- |
| Dashboard | 0.85 → 0.85 | 0.74 → 0.74 | 0.50 / 0.57 / 0.53 | unchanged |
| Shop (automatic graph) | 0.62 → 0.65 | 0.00 → 0.00 | 0.38 / 0.62 / 0.48 | 0.40 / 0.75 / 0.52 |
| Admin | 0.50 → 0.50 | 0.67 → 0.67 | 0.15 / 0.38 / 0.21 | 0.29 / 0.88 / 0.44 |

Refinement adds contrast recall but no separation edges. Missing separation edges stay a human-review item.

**Unseen fixture** (refinement added 24 contexts, some resolving Phase 5A-ambiguous ones. The page has nested text, buttons, links on status tiles, a stretched-link overlay and icon glyphs. Unsupported: gradient chip, SVG and SVG text):

| Condition | Status | Held-out failures (before → after) | Detected final | Iter. / added | CVD | Fidelity |
| --- | --- | --- | --- | --- | --- | --- |
| A: Phase 5A | OPTIMAL | 9 → 9 | 16 | 1 / 0 | 29.78 | 19.07 |
| B: eager | CONVERGED | 9 → **0** | 0 | 1 / 24 | 22.75 | 22.39 |
| B: lazy | CONVERGED | 9 → **0** | 0 | 5 / 22 | 24.50 | 19.66 |

The fixture shows the mechanism in isolation but is not independent evidence: its design and v1.1 were developed against it.

**Runtime.** Refinement per interface took 2.9–6.3 s wall (solver ≤ 0.3 s, the rest rendering, screenshots and inspection). The lazy fixture run took 17.8 s over 5 iterations. Whole evaluation: 65.4 s.
**Unsupported contexts** (v1.3): Dashboard 0, Shop 8, Admin 20, fixture 3. Reasons are image/canvas/SVG interiors, covering paint, backgrounds with images and opacity or translucent layers.

## 4. Failures, regressions and limits

1. **Frozen method failed the main target.** v1.0 gave 6 → 6 held-out failures. Improvement is conditional on post-hoc revisions.
2. **Dashboard chart-ticks and Shop rating-stars still fail the held-out audit, by an annotation mismatch rather than a rendering failure.** The audit measures a container's `color`
   (`.chart-labels`, `.text-warning`). The visible label spans and star glyphs are children with their own paint. Measured: label spans change 149,165,166 → 70,82,83 and in-viewport star glyphs 255,193,7 → 153,115,0, while the
   containers stay unchanged. Below-fold stars are outside the frozen viewport scope. These two failures are therefore not evidence of improvement or of a remaining visible violation, and are counted as failures here.
3. **Shop cannot run automatically.** The graph has no supported separation edge (`ABSTAINED`). A human edge (the Phase 5A review file) is required, and then refinement only adds 2 contrast contexts.
4. **Admin is REVIEW_REQUIRED.** Three Phase 5A navbar contexts use translucent white (alpha 0.25) text on an editable background. No candidate colour gets above 2.27 against 4.5, so each is individually unsatisfiable.
   Phase 5A silently dropped them. They remain visibly low contrast and are reported, not fixed. Strict mode gives certified INFEASIBLE.
5. **Cost of the fix.** Admin fidelity ΔE00 worsens from 15.79 to 29.38 (the accepted manual graph: 22.25) and modeled power moves +1.3% from the original (2182 → 2210). Coverage rises from 9.2% to 25.4%. Worst-case CVD separation is unchanged (24.5).
6. **Not generalization evidence.** Only the two constructed fixtures are unseen, and both informed development. New unseen pages are needed before any generality claim.
7. **Scope limits.** Initial viewport, light DOM, default state only. No hover, focus or dynamic states, below-fold content, SVG or canvas interiors, pseudo-element backgrounds, or non-contrast criteria.
   Verifier output is a finite sample: no detected violations does not imply no violations.
8. **In-process patch.** `refined_compile` temporarily replaces `compile_graph` in the Phase 5A module during a solve and restores it afterwards. Phase 5A files are not edited.

## 5. Files

| Path | Role |
| --- | --- |
| `FORMULATION.md`, `FROZEN_RULES.md` | Mathematics, rules and the revision log |
| `inspect.js`, `verify.py`, `refine.py` | Inspector, classifier and loop |
| `api.py`, `cli.py`, `INTEGRATION.md` | Studio interface and documentation |
| `run.py`, `test_phase5a2.py` | Evaluation and tests (15 pass with the Phase 5A tests) |
| `fixtures/unseen/`, `fixtures/stretched/` | Constructed pages with hand-authored expectations or negative controls |
| `results/` | v1.3 results: `comparison.{csv,json}`, `receipt.json`, and per run `before.png`, `after.png`, `override.css`, `graph_final.json`, `refinement.json`, `evaluation.json` |
| `results_v1_0_frozen/`, `results_v1_1_posthoc/`, `results_v1_2_strict/`, `frozen_v1_0/`, `posthoc_v1_1/`, `posthoc_v1_2/` | Preserved earlier stages |

## 6. Reproduce

```sh
export OPENBLAS_NUM_THREADS=1 MPLCONFIGDIR=.cache/phase1a/matplotlib PYTHONPATH=src:experiments:.
.venv/bin/python -B -m experiments.phase5a2_graph_refinement.run EMPTY_OUTPUT_DIR            # all conditions, about 65 s
.venv/bin/python -B -m pytest experiments/phase5a2_graph_refinement/test_phase5a2.py experiments/phase5a_graph_extraction/test_phase5a.py -q
.venv/bin/python -B -m experiments.phase5a2_graph_refinement.cli --input PAGE --output EMPTY_DIR --mode eager   # one page
```

Condition A uses the saved Phase 5A outputs and re-verifies its stored CSS with the frozen verifier (no new Phase 5A solve). Condition D reads the accepted summaries.
`results_v1_*` directories were produced by earlier versions of `run.py` (`frozen_v1_0/run.py`) and the code stages listed above.

## 7. Blockers before Phase 5B and the final report

* Evaluate on unseen pages with frozen v1.3 rules before claiming improvement beyond these three interfaces.
* Decide whether the held-out audit should measure rendered text elements instead of container properties (that would change both Phase 5A and 5A2 counts).
* Separation edges still need a human review step (Shop, plus all non-status components).
