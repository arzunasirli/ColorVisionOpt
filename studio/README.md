# ColorVisionOpt Studio — Research Explorer and Live Engine (stages A and B)

The **research pages** (overview, visual comparison, Pareto explorer, research results and certificates) show precomputed, accepted evidence.
The **live-engine pages** (interface analyzer and optimization lab) run the accepted release-patch pipeline locally on bundled examples or uploaded HTML and CSS,
one job at a time. Approval mutations and CSS export are not part of these stages.

## Start

From the repository root, using only the Python standard library:

```sh
python3 -B studio/prepare_data.py   # deterministic; regenerates studio/web/data/ from accepted artifacts
python3 studio/server.py            # then open http://127.0.0.1:8765/
```

`studio/web/data/` is already generated, so the first step is needed only after the accepted artifacts change. `--port` selects another port. The server binds to 127.0.0.1 only.

The live engine also needs the project environment (`.venv`, with Playwright, SciPy and HiGHS) and the pinned Chromium in `.cache/phase1a/chromium`,
both created by the main project setup (see the repository README). The server itself still uses only the standard library; it starts each job in
`.venv/bin/python` (override with `STUDIO_ENGINE_PYTHON`). The bundled examples are already in `studio/examples/`. To rebuild them from the
accepted, checksum-verified sources, run:

```sh
PYTHONPATH=src:experiments:. .venv/bin/python -B studio/prepare_examples.py
```

## Live engine usage

1. **Interface analyzer** (`#/analyze`): choose a bundled example or local files, then click *Analyze interface*. The analyzer shows:
   - the full-page render in four vision modes;
   - the extracted colour-role graph;
   - roles, relations, contrast contexts and review items;
   - every unsupported, fixed or flagged element, and any blocked requests.
2. **Optimization lab** (`#/lab`): choose a source and a strategy, then click *Run optimization*.
   - **Objective order:** minimum design deviation, or separation first.
   - **Semantic policy:** F5 or strict P.
   - **Role budget:** 8–256.
   - **Grouping:** safe role grouping on or off.

   The result shows the engine status, solver certification, original and optimized renders in four vision modes, objective values and three power
   quantities kept apart (engine full render, worker-recomputed original full render, encoded integer). It also shows contrast, semantic and structural
   checks, and the read-only review groups, design approvals and unsupported contexts. Readiness always comes from the engine. Because no approvals
   are submitted in this stage, every result is *Not ready to apply*.
3. Minimum-power and balanced selections stay in the precomputed Pareto explorer, because the live engine does not implement them.

**Outcomes shown explicitly:**

| Outcome | Meaning |
| --- | --- |
| `ANALYZED` | Analysis finished |
| `CONVERGED_NO_DETECTED_VIOLATIONS` | Solve converged with no detected violations |
| `REVIEW_REQUIRED` | The engine needs a review decision before going further |
| `INFEASIBLE` | The constraints cannot all be met; nothing is relaxed |
| `ABSTAINED` | The engine declined to optimize, for example because the role budget was exceeded |
| `RESOURCE_LIMIT` | The analyzer's preflight limits or the memory limit were exceeded |
| `INCOMPLETE_LOAD` | A referenced file was missing, or an external request or script error occurred |
| `TIMEOUT` | The wall-clock limit was reached |
| `CANCELLED` | The job was stopped by the user |
| `INTERNAL_ERROR` | The worker failed; its traceback is kept in the job folder |
| `INVALID_INPUT` (HTTP 400) and `BUSY` (HTTP 409) | Refusals at submission |

## Safety and isolation

- **Server:** bound to 127.0.0.1. POST requests must be same-origin JSON of at most 3 MB.
- **Uploads:** one HTML file plus CSS files, flat names, UTF-8, at most 8 files and 2 MB in total. Archives and other file types are refused.
- **Per-job folders:** each job has its own folder in `studio/runtime/jobs/<id>/` (git-ignored); the 30 most recent jobs are kept.
- **Isolated worker:** each job runs in its own process group, with `RLIMIT_CPU`, `RLIMIT_FSIZE` and `RLIMIT_NOFILE` limits. A watchdog kills the
  whole group at 180 s wall clock or 3 GB resident memory. The engine itself receives a 120 s deadline and applies its own analyzer limits
  (15,000 elements, 30,000 px scroll height).
- **No network access for supplied pages:** the page loads in Chromium under an origin that serves only the job's input folder, and every other
  request is blocked and reported. External web-font requests are the one tolerated case, as in the accepted loaders: the page then uses local
  fallback fonts, and the block is reported.
- **Supplied HTML is never served back:** only generated PNG renders (strict name allowlist) and JSON summaries are served.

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

Live engine: `jobs.py` (validation, one-job lock, process-group worker, watchdog), `engine/worker.py` (runs `experiments.phase5a7_release_patch.repair8.repair_page`
with `verify_page`, never the older unbound `repair7`/`api.refine_html` path), `web/js/live.js`, `web/js/views/analyze.js`, `web/js/views/lab.js`.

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

```sh
PLAYWRIGHT_BROWSERS_PATH="$PWD/.cache/phase1a/chromium" .venv/bin/python -B studio/tests/test_live.py    # about 4 minutes, real engine jobs
```

The live tests run real jobs through the UI and API. They check:
- that displayed metrics match each job's `engine_result.json`;
- invalid inputs, cross-origin and non-JSON requests, path traversal, busy refusal, cancellation and a real timeout;
- blocked (abstained, review-required) and incomplete-load workflows;
- that every result shows *Not ready to apply*;
- console errors and mobile layout.

## Scope

Simulated color-vision deficiency, not human outcomes. Modeled power for a historical device, not measured. Certificates refer to the encoded candidate-domain problem. The studio makes no claim of energy savings, accessibility benefit, WCAG conformance or universal optimality.
