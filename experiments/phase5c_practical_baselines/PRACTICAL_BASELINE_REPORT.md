# Phase 5C — Practical baselines and certified trade-offs

**PASS.** The frozen baselines were evaluated on five manually annotated interfaces and both candidate sizes. The benchmark audited 90 palettes, including 40 saved ColorVisionOpt solutions. All 15 practical RGB variants and 28 of 30 candidate-constrained variants passed the annotated hard checks. The results show where inexpensive recoloring suffices, where the optimizer finds stronger trade-offs, and where the available reference sets leave the comparison open.

## Design

The five interfaces are Flatly, Darkly and Lux dashboards, Shop Homepage and SB Admin. The dashboard annotations come from Phase 1C and the upstream template annotations from Phase 4D. The four baselines are the original, dark conversion, Okabe–Ito mapping and greedy repair. Dark conversion, the semantic mapping of published swatches and the contrast adjustments are project rules. The recipes, projection, stopping condition and tie-breaking were frozen before scoring. [Frozen baseline design](BASELINE_DESIGN.md) · [Source inventory and license notes](SOURCE_INVENTORY.md)

The independent audit samples CSS role colors and annotated contrast contexts in Chromium, computes raw separation and mean equal-role normal-vision ΔE00 from nominal RGB, and verifies the saved objective vectors and hard constraints. The four primary scenarios determine critical feasibility. The six additional Math 9B scenarios quantify supplementary robustness. Modeled power is the historical device-specific Nexus One PowerTutor content term at brightness 255, averaged over every screenshot pixel, including blends and antialiasing. Certified comparisons use the separate encoded role-area power approximation. [Per-interface JSON and CSV](results/) · [Power and separation figure](results/figures/power_separation.pdf)

## Rendered comparisons

Each cell lists worst primary separation in ΔE00, mean design deviation in ΔE00 and modeled full-render power change from the original. Parenthesized values in the original column are counts of annotated WCAG failures. All other table entries passed the applicable annotated checks.

| Interface | Original separation (WCAG failures) | Dark conversion, RGB | Okabe–Ito, RGB | Greedy repair, RGB | Saved K=8 balanced |
|---|---:|---:|---:|---:|---:|
| Flatly | 6.63 (4) | 6.63 / 23.09 / −94.55% | 10.55 / 9.18 / −0.79% | 6.63 / 1.95 / +1.80% | 25.58 / 21.61 / −94.02% |
| Darkly | 6.21 (3) | 6.21 / 0.52 / +0.76% | 10.55 / 7.65 / −5.56% | 6.21 / 0.52 / +0.76% | 25.80 / 6.90 / −54.02% |
| Lux | 6.67 (4) | 6.67 / 20.33 / −94.84% | 10.55 / 9.71 / −0.54% | 6.67 / 1.39 / +1.86% | 23.24 / 19.40 / −86.24% |
| Shop Homepage | 24.77 (1) | 5.73 / 36.22 / −66.20% | 26.96 / 5.19 / +0.08% | 26.96 / 1.83 / −0.02% | 34.30 / 8.10 / −41.34% |
| SB Admin | 5.80 (2) | 5.80 / 18.73 / −26.53% | 10.55 / 23.12 / −0.94% | 5.80 / 4.22 / −0.09% | 25.51 / 22.25 / −25.67% |

The saved K=8 balanced palette had higher separation than every feasible practical palette on each layout, including the K=16 practical variants. Its worst separation across the ten Math 9B scenarios ranged from 21.88 to 34.30 ΔE00, against 5.73 to 26.96 across the RGB baselines. Greedy repair had lower deviation than the K=8 balanced solution everywhere. On Flatly its RGB deviation of 1.95 even beat the saved K=8 and K=16 minimum-deviation solutions at 3.10 and 2.19, respectively. RGB dark conversion had lower modeled power than the K=8 balanced solution on four layouts. It also used less modeled power than both balanced solutions on Shop Homepage and SB Admin. Every saved minimum-power endpoint used less modeled power in its respective layout than the practical variants. These comparisons use observed full-render estimates.

The K=8 Darkly and K=16 SB Admin Okabe–Ito variants each failed one critical edge, with worst gaps of 0.52 and 4.41 ΔE00. Both passed annotated contrast and were excluded from feasible trade-off comparisons. The source palettes failed 14 annotated contrast contexts in total and met all their critical floors. The storefront can attain zero worst-case separation at its saved minimum-power endpoint because the weakest edge there carries no hard floor. [Detailed measurements](results/baseline_results.csv)

## Certified comparisons within each accepted domain

Known reference vectors strictly dominated 14 of 28 feasible constrained variants. Ten matched a known vector, including both feasible Darkly-8 methods, dark conversion and greedy repair, which returned the same vector on the complete 666-vector front. The remaining four are dark conversion on Shop Homepage and SB Admin at K=8 and K=16. None of the certified Phase 4D sample points dominated those four. All feasible cases linked to a complete Math 10/10B additive cover had a witness within its stated tolerance. The results distinguish each complete additive cover, partial cover, partial certified front and certified sample. [Reference results with state paths and hashes](results/tradeoffs.json)

For example, the exact Darkly-8 front contains a witness with 19.59 more ΔE00 separation and 0.00003236 less encoded modeled mW/pixel than the shared baseline vector, at a cost of 4.50 additional weighted ΔE00 fidelity deviation. Under its original fidelity budget, the same baseline had a best separation gain of 0. On Flatly-16, a recovered medium-tolerance witness improved on constrained dark conversion by 20.47 ΔE00 separation, 0.45 weighted ΔE00 lower deviation and 0.00001156 less encoded modeled mW/pixel. Conversely, under the Shop-16 dark-conversion power budget, the best sampled reference had 7.73 less ΔE00 separation, while the sample contains a solution with 27.76 more separation when matching only the fidelity budget. [Comparable-budget witnesses](results/tradeoffs.csv)

The component differences use native objective units of raw separation ΔE00, mean fidelity ΔE00 and encoded modeled mW/pixel. The nearest-set statistic is the maximum absolute coordinate difference after dividing by the medium tolerances of 1 ΔE00, 0.25 weighted ΔE00 and approximately 0.000112 modeled mW/pixel. Across the 78 baseline–reference comparisons the nearest distance ranged from 0 to 25.78 of these units. The CSV also records the applicable tolerance and coverage count for each set. The exact-front findings concern the encoded candidate-domain objectives. The RGB variants are evaluated as practical transformations with observed costs and feasibility.

## Reproduction and checks

The run used an Apple M1 with Python 3.13.11, Playwright 1.65.3 and Chromium 159.0.8154.6, revision 1255. It used the pinned 1280×960 CSS viewport, device scale 1, headless sRGB rendering and local resources. The methods are deterministic and use no random seed. The completed run took 239.1 seconds from its output-directory timestamp, including the SB Admin interruption and resume, within the 300-second limit. Median baseline calculation times across interfaces were 47–61 ms depending on method and domain, with a maximum of 119 ms. These exclude screenshot and independent evaluation time, which are recorded separately. Saved optimizer results were reused without new solver runs. [Execution receipt](results/receipt.json)

The audit checked computed palette values and preserved body markup, text, element geometry and canvas contents against each stabilized source page. All five original renders matched their accepted archived RGB pixels. All 32 saved renders outside SB Admin matched their archived full-render power and local image pixels. Six SB Admin renders matched as well. Two SB Admin K=8 screenshots differed by 12 pixels apiece near the search control, with a modeled power difference of −3.39×10⁻¹¹ mW/pixel each. Phase 4D also documented a 12-pixel instability near that control in its earlier rendering workflow. Phase 5C reports the fresh measurements alongside the accepted readings and preserves the prior files. [SB Admin audit](results/admin.json) · [Prior rendering notes](../phase4d_real_interfaces/REAL_INTERFACE_GENERALIZATION_REPORT.md)

From the repository root with the existing locked environment, pinned Chromium and local assets, run the commands below. Use the accepted [Bootswatch instructions](../../README.md) and [Phase 4D source acquisition instructions](../phase4d_real_interfaces/REAL_INTERFACE_GENERALIZATION_REPORT.md) if those inputs are absent. The storefront PNGs and their comparison PDF are regenerated locally and excluded from redistribution under the Phase 4D source notes.

```sh
MPLCONFIGDIR=.cache/phase1a/matplotlib PYTHONPATH=src:experiments:. \
  .venv/bin/python -B -m experiments.phase5c_practical_baselines.benchmark \
  --output experiments/phase5c_practical_baselines/reproduction
MPLCONFIGDIR=.cache/phase1a/matplotlib PYTHONPATH=src:experiments:. \
  .venv/bin/python -B -m pytest -q --disable-warnings \
  experiments/phase5c_practical_baselines/test_phase5c.py
```

Use the same output path and add `--resume` to continue from completed interface files within the wall limit. The focused suite passed all five tests. [Flatly renders](results/figures/flatly_visuals.pdf) · [Darkly renders](results/figures/darkly_visuals.pdf) · [Lux renders](results/figures/lux_visuals.pdf) · [Shop Homepage renders, local](results/figures/shop_visuals.pdf) (local only: git-ignored, regenerated by the benchmark, absent from a clone) · [SB Admin renders](results/figures/admin_visuals.pdf)

## Limits

The comparison covers five rendered interfaces, their annotated states and four practical recipes. Inactive controls, unaudited contexts and unsupported color roles limit the interpretation of each feasibility result. The published palette anchors were adapted to these semantic roles. The modeled power changes are historical model estimates, with no new physical power measurements. Separation and contrast findings provide no clinical, human-perception or usability validation for the resulting pages.
