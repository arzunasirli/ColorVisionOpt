# Phase 5A3: adaptive graph and candidate-domain repair

**Status: PASS_WITH_BLOCKERS.**

Measured with a corrected audit that is applied to every method:

* Contrast failures fall to **0 on all three references and on the Lux held-out page**, with no new render-detected violations.
* The three quarantined Admin contexts are resolved by an explicit, reported opacity change.
* Shop now optimizes **without a manual edge**.

The blocker is on the second held-out page (Darkly). The frozen generic edge rules did not recognise its status tiles. The separation-first variant then made two
status tiles nearly indistinguishable, and the minimum-deviation variant left one critical pair below the floor. The original page had no critical failures. This regression is reported, not tuned away.

Scope: encoded WCAG contrast and CVD separation on inspected renders; historical Nexus One power model. These are not accessibility, health or battery claims.
All files are under `experiments/phase5a3_adaptive_repair/`. Accepted phases and Codex's files are unchanged. Nothing is committed.
**Note: Phase 5A2 is not committed either** (`experiments/phase5a2_graph_refinement/` is untracked). This phase builds on that working-tree version.

## 1. What changed (details in `RULES.md`, proofs in `FORMULATION.md`)

| Task | Implementation |
| --- | --- |
| 1. Audit mismatch | `audit.py` measures every rendered **paint carrier** inside each annotated element: text, icon-font glyphs, SVG text and SVG icons. It composites them against the ancestor chain, uses non-text 3:1 for graphics, and reports FAILED, UNSUPPORTED or PASSED. The legacy Phase 5A audit is still reported alongside it. Both are applied to every method from fresh page loads. |
| 2. Separation edges | Generic rules R3 (graphic or outline-control boundary), R4 (component surface vs its backing) and R5 (distinct paints co-located in one component). They apply only to paints that are already visibly distinct (ΔE00 ≥ 5) and are non-critical. No selectors or benchmark identifiers are used. |
| 3. Adaptive domains | E1: only endpoints of individually unsatisfiable contexts get a deterministic CIELAB lightness ladder appended. Existing candidates and order are kept, with a cap of 21. |
| 4. RGBA candidates | E2: translucent foregrounds fixed only because of their alpha become variables with the original first and higher alphas only. Contrast uses the exact composite. Every change is reported as a design-property change. |
| 5. Verification | SVG text and monochrome SVG icons are supported, and charts are reported as unsupported. Up to 3 scroll positions are inspected, with a reliability check. |
| 6. Proofs | Expansion soundness, preservation (X ⊆ X⁺), finite termination under explicit caps, the quarantine certificate, and the limits of optimality claims. The core properties are tested. |
| 7. Held-out | Rules were frozen with hashes (`FREEZE.json`) **before** two new pages were written (`heldout/`). Their annotations are read only by `run.py`. The implementation hash at evaluation equals the freeze hash. |

Every returned palette is independently checked in five ways:
- the oracle recomputes objectives and feasibility;
- contrast, separation, fidelity and power are recomputed exactly;
- the painted values are read back;
- the structure signature is compared;
- the hit-stack inspector re-checks every scroll position.

Both audits run afterwards using different code.

## 2. Results (`results/comparison.{csv,json}`, one 168.9 s run, 300 s budget)

"Corrected" is the number of annotated contexts that FAIL the corrected audit (UNSUPPORTED was 0 everywhere). "Detected" counts supported contexts below threshold under the 5A3 inspector, which is graph-independent and identical for every method. ΔE is the mean rendered colour change against the original.
E is Phase 5A3 with the accepted order (separation first). E-min is the predeclared minimum-deviation order.

| Interface | Method | Corrected fail | Legacy fail | Detected | Ref. critical | Ref-edge CVD ΔE00 | Mean ΔE change | Power µW/px |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Dashboard | original | 4 | 4 | 10 | 0 | 6.6 | 0 | 2878 |
| | A Phase 5A | 0 | 1 | 0 | 0 | 7.5 | 8.60 | 2854 |
| | B Phase 5A2 | 0 | 1 | 0 | 0 | 7.5 | 8.60 | 2854 |
| | D manual graph | 0 | 0 | 0 | 0 | 27.0 | 37.97 | 797 |
| | **E** / E-min | **0** / 0 | 1 / 1 | **0** / 0 | 0 / 0 | 4.5 / 6.6 | 10.62 / 9.14 | 2927 / 2928 |
| Shop | original | 2 | 1 | 20 | 0 | 24.8 | 0 | 2012 |
| | A (manual edge) | 2 | 1 | 20 | 0 | 24.8 | 0.30 | 2012 |
| | B (human edge) | 2 | 1 | 10 | 0 | 24.8 | 2.38 | 2011 |
| | D manual graph | 0 | 0 | 0 | 0 | 34.3 | 3.31 | 2011 |
| | **E (automatic)** / E-min | **0** / 0 | 1 / 1 | **0** / 0 | 0 / 0 | 27.6 / 27.0 | 11.28 / 4.15 | 2015 / 2011 |
| Admin | original | 2 | 2 | 17 | 0 | 5.8 | 0 | 2182 |
| | A Phase 5A | 4 | 4 | 20 (4 new) | 0 | 7.4 | 2.27 | 2216 |
| | B Phase 5A2 | 0 | 0 | 16 (1 new) | 0 | 7.4 | 3.55 | 2210 |
| | D manual graph | 0 | 0 | 14 | 0 | 25.5 | 3.02 | 1622 |
| | **E** / E-min | **0** / 0 | 0 / 0 | **0** / 0 | 0 / 0 | 17.3 / 5.8 | 13.98 / **1.49** | 1274 / 2165 |
| **Lux (held-out)** | original | 8 | 5 | 15 | 0 | 7.2 | 0 | 2693 |
| | A Phase 5A | INFEASIBLE | – | – | – | – | – | – |
| | B Phase 5A2 | 3 | 2 | 5 | 0 | 7.2 | 3.49 | 2692 |
| | **E** / E-min | **0** / 0 | 0 / 0 | **0** / 0 | 0 / 0 | 17.0 / 6.4 | 4.78 / 3.07 | 2659 / 2690 |
| **Darkly (held-out)** | original | 8 | 7 | 17 | 0 | 4.4 | 0 | 331 |
| | A Phase 5A | 6 | 5 | 10 | 0 | 12.4 | 3.84 | 297 |
| | B Phase 5A2 | 1 | 0 | 2 | **1** | 4.2 | 6.80 | 230 |
| | **E** / E-min | **4** / 0 | 4 / 0 | **0** / 0 | **2** / **1** | 0.0 / 4.2 | 12.25 / 4.96 | 268 / 252 |

No new render-detected violation in any E row (Phase 5A introduces 4 on Admin). Structure was preserved in every painted row. E ran in 2.5–6.6 s per page (solver time ≤ 1.1 s).

**Totals.**
* Corrected contrast failures, references (original / A / B / D / E / E-min): 8 / 6 / 2 / 0 / 0 / 0.
* Corrected contrast failures, held-out pages (original / B / E / E-min): 16 / 4 / 4 / 0. Phase 5A is infeasible on Lux and has 6 on Darkly.

**Admin quarantine resolved.**
* Without adaptive domains (`E_phase5a3_no_adaptive`): 9 contexts are individually unsatisfiable. All are white at alpha 0.25 on the dark sidebar or navbar, with a best ratio of 2.27. They are the 3 Phase 5A2 navbar labels plus 6 sidebar SVG icons that are newly inspected. The run is REVIEW_REQUIRED with 10 detected violations.
* E1 alone (lightness ladder on the backing) cannot fix them.
* E2 raises the alpha of the label role and the 6 icon roles from **0.25 to 0.5**, which is reported as a design-property change. The run then converges with 0 detected and 0 quarantined.
* On Lux, E2 raises 3 translucent text roles from 0.75 to 0.9.

**Shop without manual edges.** Generic rules propose 42 edges, including outline-control and glyph boundaries. Corrected failures go 2 → 0, detected 20 → 0, and reference-edge CVD 24.8 → 27.6. The ablation without generic edges abstains as before.
During development, R5 was added after the R3–R4 version made the star glyphs identical to the sale badge (critical violation). With R5 the reference critical count is 0.

## 3. Failures, trade-offs and limitations

1. **Darkly held-out critical regression.**
   - The KPI tiles use Bootstrap 5.3 `text-bg-*` classes. Neither the frozen status rule (R1) nor R5 relates sibling tiles in separate columns, so no edge protects them.
   - E (separation first) pushes warning against danger to ΔE00 1.6 and success against danger to 4.7, giving 2 new critical failures. E-min and Phase 5A2 leave warning vs danger at 4.2 (1 critical). The original page had 0.
   - Not fixed after seeing held-out results. A generic sibling-component rule is the proposed next step, to be frozen and tested on new pages.
2. **Darkly E contrast count 4 is an annotation-threshold disagreement.** The failing carriers are the large KPI values (h3, ≥ 24 px). WCAG and the inspector use 3:1 for them, and they pass at 3.26–3.92.
   The held-out annotation, as authored, requires 4.5 for the whole tile. The annotation was not changed after the run.
3. **Fidelity cost of the accepted order.** Separation-first changes rendered colour far more (mean ΔE 10.6–14.0 on references) than Phase 5A2 (2.4–8.6), because generic edges enlarge the max-min separation objective.
   The predeclared minimum-deviation order reaches the same contrast results with 1.49–9.14, but gives up separation (Admin reference CVD 5.8 vs 17.3). The choice belongs to the user, and the API exposes it.
4. **Graph accuracy against annotations falls**, because proposals far outnumber annotations. Role / separation / contrast F1:
   - Admin: 0.25 / 0.35 / 0.12, against 0.50 / 0.67 / 0.44 for 5A2.
   - Dashboard separation: 0.39, against 0.74.
   - Precision is the main loss. Annotations are small subsets.
5. **Held-out evidence is limited.** Two pages that I authored after the freeze, on two real Bootswatch themes. No external templates were acquired, because downloading would need network authorization.
   Before the run, without any method output, the annotations were corrected for translucent role paints and a transparent chart surface. The evaluation loader also lets blocked Google Fonts imports fall back to local fonts, as the accepted dashboard loader does.
   Those loader and annotation changes are outside the frozen hash.
6. **Scope.** At most 3 scroll positions. Pixel areas and power use the initial viewport. No hover or focus states. Charts, gradients, images and canvas are reported as unsupported (Darkly 2, Admin 12, Shop 16 per render).
   The corrected audit uses ancestor compositing and does not see occlusion. The legacy audit is reported next to it.
7. **Optimality** is certified only over the finite expanded domains and compiled constraints (FORMULATION §2). Ranks are not comparable across differently expanded instances. The presolve-on fallback fired during development (SVG fixture) but never in the evaluation run; the attempts are recorded per solve.
8. The Phase 5A role cap was raised from 32 to 48 in the Phase 5A3 compiler. Phase 5A files are unchanged.

## 4. Files and reproduction

`inspect3.js`, `capture.py`, `verify3.py`, `edges.py`, `model3.py`, `repair.py` (the frozen implementation), `audit.py`, `run.py`, `api.py`, `cli.py`,
`test_phase5a3.py`, `fixtures/svg/`, `heldout/` (2 pages plus annotations), `RULES.md`, `FORMULATION.md`, `FREEZE.json`, `INTEGRATION.md`, `results/`.
Results include per-run `before.png`, `after.png`, `override.css`, `graph_final.json`, `repair.json` and `evaluation_detail.json`, plus `audits.json` with per-context carrier details.

```sh
export OPENBLAS_NUM_THREADS=1 MPLCONFIGDIR=.cache/phase1a/matplotlib PYTHONPATH=src:experiments:.
.venv/bin/python -B -m experiments.phase5a3_adaptive_repair.run EMPTY_DIR        # about 170 s
.venv/bin/python -B -m pytest experiments/phase5a3_adaptive_repair/test_phase5a3.py experiments/phase5a2_graph_refinement/test_phase5a2.py experiments/phase5a_graph_extraction/test_phase5a.py -q   # 27 pass
```

## 5. Blockers

* The Darkly status-tile regression needs a generic sibling-component separation rule. It must be frozen and evaluated on new, ideally externally authored, interfaces.
* Phase 5A2 and 5A3 both need review and commit, in dependency order.
* Decide the default objective order for the Studio (separation first, or minimum deviation).
