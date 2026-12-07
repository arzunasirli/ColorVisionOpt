# Data and provenance

Phase 1A uses the official Bootswatch 5.3.8 CSS for Flatly, Darkly, and Lux. [The source manifest](bootswatch-5.3.8.json) records the npm archive, upstream revision, MIT license, and checksums. [The dashboard](../experiments/dashboard.html) is a constructed fixture with fixed example labels and chart values. Its rendered screenshots and measured pixel counts are computed observations.

| Location | Intended contents | Required provenance |
| --- | --- | --- |
| `data/raw/bootswatch-5.3.8/` | Verified release CSS files and MIT license text | Tracked source manifest |
| `data/derived/phase1a/` | Three original screenshots, six diagnostic masks, `color_roles.csv`, `pixel_areas.csv`, and `provenance.json` | Actual browser version, rendering settings, fixture and input hashes, and analysis code hashes |
| `data/simulated/` | Synthetic fixtures, simulated CVD colors, and any simulated measurements | Generator or model, configuration, seed where applicable, and links to any source inputs |

Browser probes read eleven opaque colors from Bootstrap components, utilities, and palette variables. The fixture uses Bootstrap's dark color mode for Darkly and light mode for Flatly and Lux. Secondary text uses each theme's opaque `--bs-gray-600` token. The information state and chart series share a theme color and have separate role identifiers.

Each 960 × 540 screenshot has two aligned diagnostic recolorings. A solid pixel must match the same role in both masks and the role's original RGB in the screenshot. A pixel changed between masks without an exact role match is classified as blended. All remaining pixels are unmapped. Both residuals are reported against the full 518,400-pixel viewport and receive no fractional role allocation.

These counts describe one static layout, one viewport, and the reference browser and host font. Antialiasing, rounding, CSS opacity, or other rendering effects can change the residuals. RGB quantization can mask small blends, so the classifier is preliminary and relies on the fixture's declared paints. Remote requests, including theme font imports, are blocked. Repeatability is scoped to the pinned browser and host rendering environment. Generated data directories are ignored by Git. Follow the root README to regenerate them.

## Phase 1B graph instances

`data/derived/phase1b/` contains three theme graphs and six instances. `instances.json` lists table filenames, keys, and scenario names. Each theme graph records the original opaque sRGB colors, screen coverage, separation edges, and foreground-background contrast contexts. The separation graph compares the four labeled status categories with each other and compares the status dots and chart bars with their panel. The contrast mapping uses the actual text, font sizes, and backgrounds in the audited fixture. The chart bars carry values without a visible text equivalent, so they use the 3:1 non-text criterion. The status labels convey the dot meanings in text, and the buttons are identifiable by their labels and context. Focus states and overall WCAG conformance are outside this static assessment. [WCAG 2.2](https://www.w3.org/TR/2024/REC-WCAG22-20241212/) · [W3C non-text contrast guidance](https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html)

All candidates use opaque 8-bit sRGB. Starting with the original as `c00`, vary HSL lightness through fixed ordered anchors and preserve the original hue and saturation before quantization. Text and surface roles allow black and white anchors. Accent roles use interior anchors. Deduplicate rounded RGB values while keeping their first occurrence. The eight-color set is a prefix of the sixteen-color set. `provenance.json` records the anchors, the experimental status-pair floor of 5 ΔE00, the separation normalization of 10 ΔE00, and the equal fidelity weights of 1/11.

| File | Contents and keys |
| --- | --- |
| `candidates.csv` and `fidelity.csv` | Theme, candidate count, role, and candidate ID. Fidelity is the CIEDE2000 deviation from the original under normal vision. |
| `pairwise_distances.csv` | Theme, candidate count, separation edge, scenario, and ordered pair of candidate IDs in the graph's left/right order. |
| `contrast_incompatibilities.csv` | Theme, candidate count, contrast context, and foreground/background candidate IDs. A row means the unrounded ratio falls below that context's minimum. |
| `original_metrics.json` | Per-edge distances, per-context contrast ratios, and the worst cases for all three original palettes. |
| `gamut_clipping.json` | Raw excursions before clipping, by theme, scenario, and original or candidate set. Counts include repeated colors across separate roles. A separate count excludes excursions of at most `1e-6` in encoded sRGB. |
| `provenance.json` | Approved sources, input and code hashes, installed versions, transform choices, and experimental parameters. |

Normal vision is identity. For CVD, Colorspacious converts `sRGB1+CVD` to `sRGB1` by decoding, applying the severity-100 matrix in linear light, and encoding. We clip the encoded result to the display gamut before converting to D65 CIELAB. The tritan result is the severity-100 tritanomaly proxy. Simulated distances describe this model and fixture and require human validation for accessibility claims. [Colorspacious tutorial](https://colorspacious.readthedocs.io/en/latest/tutorial.html) · [Machado et al.](https://lume.ufrgs.br/bitstream/handle/10183/27630/000751721.pdf) · [Sharma et al. reference cases](https://www.hajim.rochester.edu/ece/sites/gsharma/ciede2000/)

The graph preserves the Phase 1A solid-role fractions and reports blended and unmapped pixels separately. A future panel-specific power-cost table can join to `candidates.csv` on `srgb_hex`. Panel costs and whole-frame power are unresolved.
