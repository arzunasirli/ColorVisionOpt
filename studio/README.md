# ColorVisionOpt Studio — Research Explorer (stage A)

A local, read-only explorer for the accepted research evidence. Every displayed value is precomputed. No optimization, upload, approval or export runs in this stage.

## Start

From the repository root, using only the Python standard library:

```sh
python3 -B studio/prepare_data.py   # deterministic; regenerates studio/web/data/ from accepted artifacts
python3 studio/server.py            # then open http://127.0.0.1:8765/
```

`studio/web/data/` is already generated, so the first step is needed only after the accepted artifacts change. `--port` selects another port. The server binds to 127.0.0.1 only.

## Sections

| Section | Content | Main sources |
| --- | --- | --- |
| Overview | Problem, objectives, constraints, contributions, 12 key ledger findings | `paper/evidence/CLAIM_LEDGER.csv` |
| Visual comparison | Theme, K, palette and vision selectors; stored renders of the original and the optimized palette; swatches; metrics with encoded, area-approximation and full-render power kept separate | `experiments/phase3a/results.json`, `experiments/phase3a/renders/`, `paper/evidence/tables/representative_palettes.csv` |
| Pareto explorer | Exact (complete or partial), sampled and additive ε-cover sets; axis selection; zoom and pan; tolerance selector; point inspector with palette assignment | `math7/state/`, `math10/state/`, `math10b/state/`, `triobjective/results/math5_results.json`, `math13b/results/inputs.json` |
| Research results | Exact MILP vs heuristics, scalability, evolutionary search, practical baselines, sensitivity, external evidence, negative findings | `benchmarks/`, `math8/`, `experiments/phase4c_fair_benchmark/`, `experiments/phase5c_practical_baselines/`, `math9/`, `math9b/`, `external_validation/phase4a/`, `paper/evidence/NEGATIVE_RESULTS.md` |
| Certificates | Independent CP-SAT checks; the complete Darkly K = 8 set; 13 certified covers plus 2 partial covers; coverage and member nondominance kept separate | `math13/results/`, `math13b/results/`, `paper/evidence/tables/certification_status.csv` |

## Data integrity

- `prepare_data.py` re-evaluates every one of the 3,625 Pareto-set points from the accepted instance tables, and aborts if any recomputed encoded vector differs from the stored one.
- Every render's SHA-256 is checked against `experiments/phase3a/results.json`.
- `studio/web/data/manifest.json` records the SHA-256 of every input file read.

**Units and conversions:**
- Separation is raw ΔE00 (`levels_raw[rank]`) and fidelity is F2 / 10⁶.
- Pareto-explorer power is the encoded area approximation, F3 · p_ref / Q, converted to µW/pixel.
- Unrounded area-approximation power and full-render power exist only for the rendered representative palettes. They are shown only there; nothing is fabricated for other points.

## Architecture

```
studio/
  prepare_data.py      accepted artifacts -> studio/web/data/*.json (read-only, deterministic)
  server.py            static server; /renders/ maps read-only to experiments/phase3a/renders; /api/ reserved (501)
  web/index.html, css/studio.css
  web/js/util.js       data access (single fetch boundary), formatting, HTML helpers
  web/js/plot.js       SVG scatter (zoom, pan, hover, select), line chart, dot plot
  web/js/views/*.js    one module per section
  tests/test_studio.py browser checks (Playwright from the project env)
  screenshots/         desktop and mobile captures written by the tests
```

The later Python backend should be added behind `/api/` in `server.py`, with `getJSON` in `web/js/util.js` as the client boundary.

## Tests

```sh
PLAYWRIGHT_BROWSERS_PATH="$PWD/.cache/phase1a/chromium" .venv/bin/python -B studio/tests/test_studio.py
```

The tests use the existing project environment and Chromium; nothing new is installed. They check:
- that the server delivers the stored renders unchanged, and that its read-only and path restrictions hold;
- every selector;
- all 96 comparison combinations;
- that plot point counts match the checkpoints;
- that the selected point's objectives, palette and full-render power match the source artifacts;
- zoom, pan and hover;
- missing-data handling;
- console errors and failed requests;
- mobile overflow.

Screenshots are written to `studio/screenshots/`.

## Scope

Simulated color-vision deficiency, not human outcomes. Modeled power for a historical device, not measured. Certificates refer to the encoded candidate-domain problem. The studio makes no claim of energy savings, accessibility benefit, WCAG conformance or universal optimality.
