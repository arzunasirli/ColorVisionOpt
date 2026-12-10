# Phase 5A · Automated semantic color graph extraction

**PASS_WITH_BLOCKERS.** The CLI extracted inspectable proposals and produced three certified K=8 palettes in **18.72 seconds** for the final reference suite. The storefront required one explicit human-supplied separation edge. All three palettes passed the contrast contexts compiled from their graphs. All three still failed at least one accepted reference contrast context, so they require review before use.

## What was extracted

Playwright records the initial visible DOM, paint values, inherited backgrounds, candidate CSS declarations and custom-property references, semantic and ARIA signals, and element geometry. Nodes group paint occurrences by component context, role evidence and style signature. Matching RGB values alone cannot merge nodes. The JSON records source paths, paint property, role evidence and flags. Background composites with unsupported layers and occlusion concerns remain ambiguous. The runtime does not activate geometric adjacency as a separation objective. Canvas, image and SVG interior paint remain fixed. [Frozen rules](RULES.md)

The comparison used the accepted Flatly dashboard and the two Phase 4D upstream layouts. It expanded each annotated role to visible extracted paint atoms by applying a temporary marker to the reference selectors and observing the computed styles. An atom is an element path and CSS property. Maximum-weight one-to-one matching uses atom-set Jaccard overlap with a 0.5 cutoff. Other overlaps reveal split and merged roles. The metrics compare deduplicated mapped separation pairs and directional contrast triples including the required ratio. Unmatched proposals count against precision. The prior annotations define this comparison scope and can omit valid observed relationships.

| Interface | Role P / R / F1 | Separation P / R / F1 | Contrast P / R / F1 | Solid-pixel coverage | Extraction |
| --- | --- | --- | --- | ---: | ---: |
| Flatly dashboard | .73 / 1.00 / .85 | .88 / .64 / .74 | .50 / .57 / .53 | 98.21% | 0.079 s |
| Shop Homepage | .47 / .90 / .62 | undefined / .00 / .00 | .38 / .63 / .48 | 79.24% | 0.088 s |
| SB Admin | .33 / 1.00 / .50 | .86 / .55 / .67 | .15 / .38 / .21 | 81.78% | 0.157 s |

The extractor found 15, 19 and 39 paint nodes respectively, including 0, 5 and 13 fixed nodes. Dashboard, shop and admin had 2, 1 and 4 split reference roles. Admin also had one merged proposal. The storefront's rating marks supplied no supported visible paint atoms. Admin had 16 ambiguous adjacency proposals and four ambiguous contrast contexts. Image, SVG and canvas warnings were emitted for nine storefront and 20 admin elements. No separation precision is defined for the storefront's empty automatic proposal set.

## Corrected graph and optimization

The automatic storefront graph abstained because no supported separation edge was present. [One manually reviewed edge](shop_review.json) connects the existing sale-badge and product-surface proposals. It raises storefront separation precision/recall to 1.00/0.20 under the reference. The badge overlays a fixed placeholder image, so this edge describes a semantic distinction. It does not assert local image contrast. The dashboard and admin runs used no hand corrections.

The solver uses the existing K=8 threshold MILP, separation first, then fidelity and modeled power. Active variables are the supported separation endpoints and their linked contrast roles. This reduces the optimization's solid-pixel coverage to **98.21%, 13.68% and 9.18%** respectively. The other measured paint roles stay fixed. The accepted points in the last column reuse the previous maximum-separation endpoints without rerunning them.

| Interface | Optimized-graph worst ΔE00 | Reference worst ΔE00, before → after | Accepted manual endpoint ΔE00 | Reference WCAG failures, before → after | Reference critical failures after |
| --- | ---: | ---: | ---: | ---: | ---: |
| Flatly dashboard | 33.80 | 6.63 → 7.48 | 27.00 | 4 → 1 | 0 |
| Shop Homepage, corrected | 100.00 | 24.77 → 24.77 | 34.30 | 1 → 1 | 0 |
| SB Admin | 24.50 | 5.80 → 7.40 | 25.51 | 2 → 4 | 0 |

The dashboard still misses chart-tick contrast. The storefront still misses rating-star contrast. SB Admin's palette fails all four state-card body labels in the reference audit. Review should explicitly bind those text paints to the status backgrounds before retesting. The large storefront score comes from optimizing one pair and has a different graph scope from the full reference score. A certified solve establishes the encoded result for its supplied constraints. The original markup, visible text, geometry and canvas hashes were preserved. Full-render power is reported as a historical Nexus One PowerTutor estimate. The estimated power for the optimized SB Admin page increased.

## Reproduction and boundaries

Use the existing locked environment and Chromium. Phase 4D runtime assets are local and can be acquired using its accepted acquisition command. From the repository root:

```sh
.venv/bin/python -B -m experiments.phase4d_real_interfaces.acquire
OPENBLAS_NUM_THREADS=1 MPLCONFIGDIR=.cache/phase1a/matplotlib PYTHONPATH=src:experiments:. \
  .venv/bin/python -B -m experiments.phase5a_graph_extraction.benchmark \
  --reference-suite --corrections experiments/phase5a_graph_extraction/shop_review.json \
  --output experiments/phase5a_graph_extraction/reproduction
.venv/bin/python -B -m experiments.phase5a_graph_extraction.summarize \
  experiments/phase5a_graph_extraction/reproduction
MPLCONFIGDIR=.cache/phase1a/matplotlib PYTHONPATH=src:experiments:. \
  .venv/bin/python -B -m pytest -q experiments/phase5a_graph_extraction/test_phase5a.py
```

For a local input, replace the reference-suite arguments with `--input path/to/index.html` or a directory containing `index.html`. Use an output directory outside the input project. Network and cross-project requests are blocked. An optional corrections JSON can use `edit_nodes`, `merge`, `add_edges`, `add_contexts`, `drop_edges` and `drop_contexts`. Drop entries use zero-based indices in the exported lists. Corrections produce a separate `graph_corrected.json` and leave the automatic graph intact. CSS override selectors refer to the captured DOM order.

Five focused tests passed. A separate constructed local project smoke fixture also produced a certified result through the public directory CLI. The storefront screenshots remain local under the accepted Phase 4D placeholder redistribution restriction. This limited initial-viewport analysis leaves gradient, inline SVG, canvas, pseudo-elements, complex overlap, and interaction analysis for review. It establishes no full-interface accessibility, usability or physical power claims.

[Comparison CSV](results/comparison.csv) · [Complete run receipt](results/receipt.json) · [Dashboard graph](results/dashboard/graph.pdf) · [Storefront graph](results/shop/graph.pdf) · [Admin graph](results/admin/graph.pdf)
