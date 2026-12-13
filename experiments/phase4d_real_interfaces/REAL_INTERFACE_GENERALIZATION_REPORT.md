# Phase 4D · Real interface diversity and generalization

**ColorVisionOpt · 9 December 2026**  
Base checkpoint `f0316b41378b33811777a0c6fc776fc75dba7366`

## Source layouts and scope

The experiment used Start Bootstrap’s Shop Homepage 5.0.6 and SB Admin 7.0.7, selected and pinned before solving. Both are publicly published MIT demonstration templates with sample content and a shared Bootstrap design system. The storefront contains a masthead and a repeated catalog of products, prices, sale badges, rating icons and purchase controls. The administration page has a fixed navigation shell, a four-card state panel, charts and a table. The source markup stays intact, with startup scripts and dependencies served from local hash-pinned copies. [Shop Homepage source](https://github.com/StartBootstrap/startbootstrap-shop-homepage/tree/fb3a49020b840cdbcb0a588fdbda8fc019710a6f) · [SB Admin source](https://github.com/StartBootstrap/startbootstrap-sb-admin/tree/adde34b9616b9840c4da756323131f59ac445090) · [License and asset inventory](sources/inventory.json)

The browser automatically extracts opaque role paints from annotated selectors and checks that all matched elements have the expected computed values. The annotations specify role meaning, editable CSS properties, separation edges and foreground/background relationships. The storefront uses ten roles, five separation edges and eight contrast contexts. SB Admin uses 13 roles, 11 separation edges and 12 contrast contexts. Critical pairs differ across the pages. For the storefront they represent visually distinct product cues. In SB Admin they represent all six pairs of differently colored state cards. The palette compiler operates on these per-interface lists.

The measurement separates solid role pixels, changed mixed pixels and unmapped pixels using the two-mask procedure. A 1280 × 960 viewport covers the visible desktop state without scrolling. The contrast audit samples the annotated selectors, including matching elements off screen. It uses their computed foreground and composited CSS backgrounds. Unannotated contrast pairs, content over photographic imagery, hover, focus, dynamic states and other viewport sizes are outside the audit. Two explicitly modeled translucent paints are the storefront subtitle and the SB Admin state-card footer overlay. Other translucent paint and anti-aliasing enter the residual. The chart canvas and fixed image pixels remain in the render. The pipeline preserves them and does not treat their internal colors as candidate roles. Fixed-color SVG fills and unannotated gradients are outside the role compiler. Inherited `currentColor` graphics can change together with their annotated text or icon role. [WCAG 2.2](https://www.w3.org/TR/WCAG22/)

## Optimization and independent checks

The existing threshold MILP solves the exact encoded problem for each endpoint or sampled epsilon cell. The three objectives use the minimum scenario/edge separation rank, equal-weighted CIEDE2000 deviation, and area-weighted PowerTutor modeled content-dependent power. The only new layer compiles a variable-size role graph to the accepted solver contract. The hue/saturation-preserving HSL anchors are unchanged. Unary exclusions from a contrast context with a fixed color are represented by conflicts against every candidate of another role, preserving the full declared candidate sets. The [predeclared design](DESIGN.md) gives endpoint tie-breaks, epsilon fractions, and balance selection from the certified sampled set. Such a selection carries only the certificates of its underlying sampled solves.

Every reported optimized palette is checked independently against the encoded oracle, full-precision separation and contrast, and the fidelity and power rounding bounds. The render audit verifies role RGBs again, verifies the annotated WCAG contexts on the rendered DOM, and compares hashes of body markup, visible text, element geometry and canvas data to the upstream baseline. Four primary scenarios determine the optimization. The additional accepted Math 9B scenarios are supplementary robustness checks. The simulated views illustrate model outputs under these settings.

Full-render power is the historical HTC Nexus One PowerTutor model at brightness 255, applied to all viewport pixels including images, canvas, blended edges, and unmapped regions. The solver approximation holds the original residual contribution fixed. Its error is reported against the full-render evaluation for every palette. The figures and values describe a device-specific model. This experiment neither measures OLED energy consumption nor tests usability with people.

## Results

**PASS.** Four instances completed sequentially in **33.29 s** of the 300 s optimization cap. All 12 endpoint calls were certified. Of 20 epsilon cells, 18 produced certified solutions. The storefront’s 25%-fidelity/25%-power cell was certified infeasible at both candidate counts. No timeout or certification failure occurred. The 16 optimized selections passed independent encoded and rendered checks.

Each palette cell gives **raw worst-case ΔE00 / weighted design deviation ΔE00 / full-render modeled power change** from the original viewport. Power changes use the rendered pixel histogram.

| Interface | K | Original worst ΔE00 | Min. deviation | Max. separation | Min. modeled power | Balanced |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Shop Homepage | 8 | 24.77 | 26.96 / 1.68 / -0.02% | 34.30 / 2.62 / -0.04% | 0.00 / 41.28 / -68.01% | 34.30 / 8.10 / -41.34% |
| SB Admin | 8 | 5.80 | 5.80 / 2.79 / -0.77% | 25.51 / 22.25 / -25.67% | 4.69 / 35.34 / -30.06% | 25.51 / 22.25 / -25.67% |
| Shop Homepage | 16 | 24.77 | 26.96 / 1.68 / -0.02% | 35.50 / 3.51 / -0.05% | 0.00 / 39.83 / -68.15% | 35.50 / 9.90 / -42.95% |
| SB Admin | 16 | 5.80 | 5.80 / 2.79 / -0.77% | 27.69 / 23.35 / -21.61% | 1.49 / 38.01 / -30.18% | 22.95 / 10.22 / -14.98% |

The storefront original failed the annotated rating-star contrast context. SB Admin’s original failed the warning-card label and link contexts. All optimized selections passed the annotated contrast contexts and primary critical floors. No selected palette fell below a critical floor in the extended Math 9B scenarios. SB Admin’s maximum-separation endpoint still lost 0.47 ΔE00 at K = 8 and 0.70 at K = 16 when the scenario set expanded. Every scenario minimum is in the raw results.

The storefront’s minimum-modeled-power palettes collapsed a separation edge to 0 ΔE00 at both candidate counts. That edge has no hard floor. SB Admin’s minimum-power palettes similarly traded away separation. SB Admin’s balanced K = 8 selection coincided with its maximum-separation endpoint. At K = 16 it selected a lower-deviation point from a different sampled set. The rule scales against the sampled set of each instance, so the balanced selections do not form a common preference ranking across candidate counts.

| Interface | Original solid-role pixels | Blended pixels | Unmapped pixels | Optimization time at K = 8 / 16 |
| --- | ---: | ---: | ---: | ---: |
| Shop Homepage | 73.75% | 17,976 | 304,594 | 1.23 s / 9.97 s |
| SB Admin | 23.14% | 40,770 | 903,721 | 3.05 s / 19.01 s |

The annotated role sets cover very different fractions of the displayed pages. The maximum absolute discrepancy between the area approximation and the full-render model was **3.25 × 10⁻⁵ mW/pixel**. The measurements include unmanaged pixels and do not estimate how much unmanaged content could be changed by a different annotation scheme.

Chromium 159.0.8154.6 (Playwright 1.65.3) reproduced the original source pixels when the page was reopened. The admin mask preparation showed a 12-pixel difference around the search button after removing diagnostic paints, with identical DOM, geometry and canvas signatures. The original pixels were retained for the coefficient baseline. An initial optimized render audit caught a Bootstrap footer declaration overriding the requested paint. The corrected paint precedence passed the audit and reproduced the original pixel counts used by the solver. All final dashboards were rendered from the saved certified palettes without another optimization run.

Seven focused tests passed. They cover paint extraction, contrast compositing, pixel accounting, the balanced selection rule, both graph topologies, nested candidate sets, and reproduction of encoded metrics from the saved palettes. The checked render bundle contains 18 normal screenshots and 54 simulated views.

## Generalization and limits

The role compiler, graph encoding, objective tables, solver interface, palette rendering and verification generalized to two additional upstream layouts without modifying accepted code. Semantic equivalence, critical relationships and the relevant contrast contexts still require annotation. Both templates come from one author and framework. Their default desktop states and sample content do not establish how the pipeline works on arbitrary websites, complete WCAG audits or interactive workflows. The two coverage rates also show why a solid-role model should be checked against the full render.

[Shop palette comparison](results/figures/shop_palette_comparison.pdf) (local only: git-ignored, regenerated by the benchmark, absent from a clone) · [Admin palette comparison](results/figures/admin_palette_comparison.pdf) · [Shop simulated views](results/figures/shop_vision_comparison.pdf) (local only, git-ignored) · [Admin simulated views](results/figures/admin_vision_comparison.pdf)

## Reproduction

From the repository root, reuse the locked environment and existing Chromium browser. The acquisition step fetches only missing, original runtime assets and checks their digests.

```sh
.venv/bin/python -B -m experiments.phase4d_real_interfaces.acquire
OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OMP_NUM_THREADS=1 \
  MPLCONFIGDIR=.cache/phase1a/matplotlib PYTHONPATH=src:experiments:. \
  .venv/bin/python -B -m experiments.phase4d_real_interfaces.benchmark \
  --output experiments/phase4d_real_interfaces/reproduction
MPLCONFIGDIR=.cache/phase1a/matplotlib PYTHONPATH=src:experiments:. \
  .venv/bin/python -B -m pytest -q experiments/phase4d_real_interfaces/test_phase4d.py
```

Use `--render-existing` with a completed output directory to recreate the render exports from its saved solves.

[Instance and runtime receipt](results/receipt.json) · [Original role paints and pixel counts](results/original_observations.json) · [Palette summary CSV](results/summary.csv) · [Detailed render evaluations](results/render_results.json) · [Separation and modeled power comparison](results/figures/separation_power_comparison.pdf)

The storefront screenshot and screenshot-based figure links resolve after local reproduction. Those assets remain local under the [source redistribution notes](sources/SOURCE_NOTES.md).
