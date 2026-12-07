# Experimental setup for the evidence packet

## Hardware and software

The reference host is a MacBook Pro `MacBookPro17,1` with an Apple M1, 8 GB of RAM, macOS 15.1.1 build 24B91, and Darwin 24.1.0 arm64. The project uses native CPython 3.13.11 and Apple clang 16.0.0 for the DaltonLens adapter. Builds and MILP calls use the CPU. Chromium rendering uses `--disable-gpu` and forced sRGB. [Phase 1A provenance](../../data/derived/phase1a/provenance.json) · [Phase 2A runtime environment](../../results/generated/phase2a/provenance.json)

| Package or component | Reference version |
| --- | --- |
| NumPy / SciPy / bundled HiGHS | 2.2.6 / 1.15.3 / 1.8.0 |
| Colorspacious / colour-science | 1.1.2 / 0.4.7 |
| pandas / NetworkX | 2.2.3 / 3.4.2 |
| Matplotlib / Pillow | 3.10.3 / 12.1.1 |
| Playwright Python / embedded driver | 1.65.3 / 1.65.2 |
| Chromium Headless Shell | 159.0.8154.6 revision 1255 |
| pytest | 8.4.2 |

The dependency lock records all 23 packages. The version of HiGHS is also identified in the [solver notes](../../solver_prototype/README.md#solver-settings-verified-against-scipy-1153-bundled-highs-180). [Lock file](../../requirements-phase1a.lock) · [Browser provenance](../../data/derived/phase1a/provenance.json)

## Inputs and vision metrics

The three official Bootswatch 5.3.8 CSS files supply the initial colors. The monitoring dashboard is a constructed fixture. Chromium rendered opaque, role-specific colors from the theme tokens at 960 × 540 CSS pixels and scale 1. Darkly used Bootstrap dark mode. Flatly and Lux used light mode. Arial, US English, UTC, reduced motion, and blocked external page requests fixed the render conditions. Solid-role masks disambiguated roles sharing an RGB value. Every theme had 509,095 solid pixels, 9,305 blended pixels, and zero unmapped pixels. Phase 2B's area weighting divides each role's solid occupancy by the total solid occupancy. [Asset manifest](../../data/bootswatch-5.3.8.json) · [Fixture](../../experiments/dashboard.html) · [Browser and theme provenance](../../data/derived/phase1a/provenance.json) · [Pixel table](../../data/derived/phase1a/pixel_areas.csv)

Candidate generation is deterministic. Each role's original is `c00`. The nested sets use prescribed HSL lightness anchors, preserve hue and saturation prior to quantization, then deduplicate the 8-bit colors. The graph has 11 roles, 11 separation edges, six critical status pairs and eight WCAG contrast contexts. Normal vision is the identity. Protan and deutan use Machado severity 100. From Phase 1C forward, the primary tritan scenario uses full-dichromacy Brettel with pinned DaltonLens, sRGB white, and the Smith–Pokorny LMS model. The historical Machado endpoint remains a tritanomaly proxy. Simulated sRGB is clipped before conversion to D65 CIELAB, and distances use CIEDE2000. WCAG ratios use the untransformed opaque colors. [Phase 1B provenance](../../data/derived/phase1b/provenance.json) · [Phase 1C provenance](../../data/derived/phase1c/provenance.json) · [Graph example](../../data/derived/phase1c/graphs/flatly.json)

## Experimental controls and certification

The baseline hard critical-pair floor is 5 ΔE00. The normalized separation score divides raw separation by 10 ΔE00. Fidelity uses normal-vision ΔE00 and equal weights of 1/11 in the baseline. Separation coefficients reaching the prototype are exact ordinal ranks of full-precision normalized values. Per-role weighted fidelity is rounded to units of 10⁻⁶ ΔE00. The maximum assignment-level rounding error from 11 contributions is 5.5 × 10⁻⁶ weighted ΔE00. Hard contrast and critical-pair tests use unrounded values. Code, coefficients and independent palette checks are linked in the [evidence index](README.md).

| Phase | Time limit and sample |
| --- | --- |
| 1C | 20 seconds per solver call for combined feasibility and endpoint solves. |
| 2A | 12 evenly spaced integer fidelity caps per instance, including both endpoint costs. Each paired threshold/marginal ε-constraint call receives the same requested three seconds. Method order alternates by budget index. Runtimes include setup. |
| 2B | Three seconds per attempted ε-constraint call. Each of five one-factor configurations uses the minimum-deviation endpoint, maximum-separation endpoint, and a configuration-relative midpoint cap. Numerical failures trigger a recorded presolve-disabled retry. The marginal method is the final fallback when needed. |

Theme, graph, candidate construction, WCAG contexts, geometry, level order and run order are deterministic. No project RNG or explicit HiGHS random seed was set in these accepted experiments. Report ratios and certifications with their candidate size, budget and model. The timed comparisons are one execution per matched subproblem on the reference host. Solver certificates apply to the integer encoding. All Phase 2A and 2B reporting is bi-objective with power disabled. [Phase 1C instances](../../data/derived/phase1c/instances.json) · [Phase 2A analysis](../../results/generated/phase2a/analysis.json) · [Phase 2B sensitivity](../../results/generated/phase2b/sensitivity.json)

## Figures

The vector chart PDFs have a 7.16-inch page width and embedded Arial fonts at approximately 9–10 points. Color and marker shape or line style distinguish plotted series. The dashboard comparison embeds the accepted PNGs unchanged in content, at 3.00 inches wide per image, giving 320 pixels per inch from the native 960-pixel width. Its labels are vector text. Use the original and balanced renders for the before/after panel, and cite the archived conditions rather than inferring perceptual or physical OLED outcomes. [IEEE graphics size guidance](https://journals.ieeeauthorcenter.ieee.org/create-your-ieee-journal-article/create-graphics-for-your-article/resolution-and-size/) · [IEEE file and font guidance](https://journals.ieeeauthorcenter.ieee.org/create-your-ieee-journal-article/create-graphics-for-your-article/file-formatting/) · [Accepted render audit](../../results/generated/phase2a/render_validation.json)
