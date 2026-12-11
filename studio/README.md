# ColorVisionOpt Studio — Research Explorer, Live Engine, Review and Export (stages A to C)

The **research pages** (overview, visual comparison, Pareto explorer, research results and certificates) show precomputed, accepted evidence.
The **live-engine pages** (interface analyzer and optimization lab) run the accepted release-patch pipeline locally on bundled examples or uploaded HTML and CSS,
one job at a time. The optimization lab also carries the semantic review, bound approvals and verified export described below.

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

1. **Upload and Analyze** (`#/optimization`): choose a bundled example or local files, then click *Analyze interface*. The analysis step shows:
   - the full-page render in four vision modes;
   - the extracted colour-role graph;
   - roles, relations, contrast contexts and review items;
   - every unsupported, fixed or flagged element, and any blocked requests.
2. **Configure and Optimize:** choose a strategy for the analysed interface (no re-upload; the new job reuses the analysed source), then click *Run optimization*.
   - **Objective order:** minimum design deviation, or separation first.
   - **Semantic policy:** F5 or strict P.
   - **Role budget:** 8–256.
   - **Grouping:** safe role grouping on or off.

   The result shows the engine status, solver certification, original and optimized renders in four vision modes, objective values and three power
   quantities kept apart (engine full render, worker-recomputed original full render, encoded integer). It also shows contrast, semantic and structural
   checks, and the read-only review groups, design approvals and unsupported contexts. Readiness always comes from the engine; a first result is *Not ready to apply* until its review items, design approvals and unsupported-context
   acknowledgements are resolved as described under "Semantic review and approvals".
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

## Semantic review and approvals

On a finished optimization result the Review step shows the engine's review groups (category, evidence, affected roles, proposed constraint, original
robust separation) and lets you decide at three levels. An item decision overrides its group decision, which overrides its category decision, and every
disagreement is reported with the winning level:

| Decision | Effect |
| --- | --- |
| Accept (enforceable item) | Becomes a hard separation relation in the next optimization. If the relations cannot all be met the result is `INFEASIBLE`; nothing is relaxed. |
| Accept (acknowledgement-only item, e.g. mixed-paint selection or translucent paint) | Recorded as an acknowledgement; no constraint is added. The table labels each group as *Hard relation* or *Acknowledgement only*. |
| Reject | Removes the item from the queue. |
| Defer | Keeps the item pending, which blocks readiness. |
| No decision | Pending; nothing is decided for you. |

The workflow has three explicit steps, each a new engine job bound to the one you are viewing (a "parent"):

1. **Re-optimize with these decisions.** The engine applies the decisions through a real re-solve. Decisions bind to the source and the review groups.
2. **Submit approvals and verify.** On the result that now matters, tick each opacity or other design change you approve (none is pre-selected) and the
   acknowledgement of the unsupported contexts, then submit. Approvals bind to the source, the result fingerprint, the review groups and the configuration
   (objective order, policy, role budget and grouping). Review decisions are carried over unchanged from the parent.
3. **Export.** When the engine reports `ready_to_apply` and its independent fresh-page verification has passed, the verified CSS can be downloaded.

The engine rejects stale or invalid approvals (unknown identifiers, values other than accept, reject or defer, a changed source or result, or a
membership change in a group), and the Studio additionally rejects approvals made under a different configuration. A rejected approval is reported and
blocks readiness; it is never applied silently. Changing decisions or configuration produces a different result that needs new approvals.

## Verified export

- `GET /api/jobs/<id>/export/css` returns the engine's `override.css` only when, **on the server**, the engine's own result file reports `ready_to_apply`,
  the independent verification passed, the configuration binding matches and the file's SHA-256 equals the verified hash. Otherwise it returns
  409 with the reasons; query parameters, headers and path variants cannot change this. Response headers carry the result fingerprint, source hash
  and CSS hash.
- `GET /api/jobs/<id>/export/report` returns a JSON diagnostic report for any finished optimization result. It lists the objectives, configuration, solver
  status, verification scope, review and approval state, fingerprints, unsupported contexts and limitations. It is labelled
  `DIAGNOSTIC REPORT ONLY - NOT APPLICATION-READY` unless the same server-side readiness check passes.
- The CSS is not applied to your files by the Studio; download it and review it first.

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
- **Job artefacts stay out of Git:** `studio/runtime/` (uploads, renders, generated CSS, logs) is ignored by `studio/.gitignore`.
- **Supplied HTML is never served back:** only generated PNG renders (strict name allowlist) and JSON summaries are served.

## Navigation

| Section | Content | Kind |
| --- | --- | --- |
| Overview | Problem, objectives, constraints, four evidence figures, the workflow in one list | stored results |
| Optimization | One step-by-step workspace: Upload → Analyze → Configure → Optimize → Compare → Review → Verify → Export | **live engine** |
| Comparison | Stored original and optimized dashboards for the six research instances, four vision modes | stored results |
| Pareto Explorer | Exact, sampled and ε-cover sets with axis selection, bounded zoom, keyboard inspection and tolerance selector | stored results |
| Research evidence (secondary link) | Key findings, results and negative findings, sensitivity and external evidence, certificates | stored results |

Main sources: `paper/evidence/CLAIM_LEDGER.csv`, `experiments/phase3a/` (renders), `math7/state/`, `math10/state/`, `math10b/state/`,
`triobjective/results/math5_results.json`, `math13/results/`, `math13b/results/`, `benchmarks/`, `math8/`, `math9/`, `math9b/`,
`experiments/phase4c_fair_benchmark/`, `experiments/phase5c_practical_baselines/`, `external_validation/phase4a/`.
Older addresses (`#/lab`, `#/analyze`, `#/results`, `#/certificates`) redirect to the new sections.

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

Screenshots are not captured by default; set `STUDIO_SHOTS=1` to write them to `studio/screenshots/`.

```sh
PLAYWRIGHT_BROWSERS_PATH="$PWD/.cache/phase1a/chromium" .venv/bin/python -B studio/tests/test_live.py    # about 4 minutes, real engine jobs
PLAYWRIGHT_BROWSERS_PATH="$PWD/.cache/phase1a/chromium" .venv/bin/python -B studio/tests/test_review.py  # about 5 minutes, review/approval/export
PLAYWRIGHT_BROWSERS_PATH="$PWD/.cache/phase1a/chromium" .venv/bin/python -B studio/tests/test_final.py   # navigation, stale views, bounded zoom, keyboard, step flow, filters
```

`test_review.py` runs the whole review workflow on real jobs and compares against each job's `engine_result.json`. It checks:
- decision precedence, conflict reporting and reject/defer behaviour;
- that accepted items appear as compiled constraints and rejected or deferred items do not;
- stale, invalid and configuration-mismatched approvals, partial design approvals and acknowledgements;
- direct and tampered export requests;
- that exported CSS is byte-identical to the engine's file and reproduces the approved render pixel for pixel in a fresh page;
- genuine infeasibility on the controlled fixture `studio/fixtures/crowded-status-board/`.

The live tests run real jobs through the UI and API. They check:
- that displayed metrics match each job's `engine_result.json`;
- invalid inputs, cross-origin and non-JSON requests, path traversal, busy refusal, cancellation and a real timeout;
- blocked (abstained, review-required) and incomplete-load workflows;
- that every result shows *Not ready to apply*;
- console errors and mobile layout.

## Scope

Simulated color-vision deficiency, not human outcomes. Modeled power for a historical device, not measured. Certificates refer to the encoded candidate-domain problem. The studio makes no claim of energy savings, accessibility benefit, WCAG conformance or universal optimality.
