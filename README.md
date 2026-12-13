# ColorVisionOpt
<!-- FINAL_PROJECT_OVERVIEW -->

**Certified Tri-Objective Pareto Sets for Semantic Interface Palette
Recoloring under Simulated Color-Vision Deficiency and Modeled OLED Power**

Optimization Theory and Applications — Term Project

**Author:** Arzu Nasirli  
**University:** Akdeniz University  
**Department:** Computer Engineering

![Graphical abstract](paper/manuscript/graphical_abstract.png)

## Project Overview

ColorVisionOpt formulates semantic interface palette recoloring as a
discrete multi-objective optimization problem with three competing objectives:

- Maximize worst-case color separation across simulated vision scenarios.
- Minimize deviation from the original interface palette.
- Minimize modeled OLED content power.

The model incorporates annotated contrast requirements and critical-pair
separation constraints.

## Research Methodology

- Semantic role graphs and discrete color candidates.
- Order-preserving integer objective encoding.
- Threshold-based MILP optimization.
- Lexicographic Pareto box enumeration.
- Certified additive epsilon-covers.
- Indexed inheritance lookup.
- Independent CP-SAT certification.
- Baseline and robustness comparisons.

## Main Results

| Metric | Result |
|---|---:|
| Dashboard themes | 3 |
| Optimization instances | 6 |
| Semantic roles | 11 |
| Vision scenarios | 4 |
| Complete encoded Pareto fronts | 4 |
| Certified partial fronts | 2 |
| Certified vectors in adopted fronts | 15,862 |
| Certified epsilon-covers | 18 |
| Largest complete front | 3,990 |
| Coarse representatives for that front | 5 |
| Encoded count compression ratio | 798x |
| Replayed inheritance decisions | 151,764 |
| Replay mismatches | 0 |
| Matched workload speedup | 2.2-6.3x |

### Pareto Front Results

| Theme | K | Stored front size | Status |
|---|---:|---:|---|
| Flatly | 8 | 1,680 | Complete |
| Darkly | 8 | 666 | Complete |
| Lux | 8 | 1,050 | Complete |
| Flatly | 16 | 5,303 | Certified partial |
| Darkly | 16 | 3,990 | Complete |
| Lux | 16 | 3,173 | Certified partial |

## Research Deliverables

- [Final IEEE Paper](paper/manuscript/ColorVisionOpt_Final_Paper.pdf)
- [Graphical Abstract (PDF)](paper/manuscript/graphical_abstract.pdf)
- [Overleaf Source Package](paper/manuscript/ColorVisionOpt_IEEE_Overleaf.zip)
- [Research Facts](paper/FINAL_RESEARCH_FACTS.md)
- [Claim Ledger](paper/evidence/CLAIM_LEDGER.csv)
- [Reproduction Matrix](paper/evidence/REPRODUCTION_MATRIX.md)
- [Supplementary R13 Analysis](research_finalization/R13_REPORT.md)

## Reproducibility

The reference environment uses Python 3.13.11 on macOS 15.1.1
with an Apple M1 processor and 8 GB RAM.

The repository provides pinned environments, experiment scripts,
stored checkpoints, independent certification records and regression tests.

See the [Reproduction Matrix](paper/evidence/REPRODUCTION_MATRIX.md)
for commands, expected results and reproduction limitations.

Environment setup:

    bash research_finalization/setup_scratch_clone.sh

Full enumeration of the larger instances can be computationally expensive.
Some results were obtained through certified checkpoint continuations
rather than complete fresh reruns.

## Scientific Limitations

- Color-vision deficiencies are simulated, not evaluated in a user study.
- OLED power is modeled, not physically measured on optimized palettes.
- Contrast checks cover annotated contexts, not full WCAG conformance.
- Two Pareto fronts remain partial.
- Exactness applies to encoded objectives and the stated finite model.
- Independent solver certification relies on shared input tables.

## Supplementary Analysis

R13 reports additional runtime accounting, exact-front-based HV/IGD+
normalization and stronger partial-front lower bounds derived from
stored research artifacts. These analyses are reported separately from
the historical metric scheme used in the manuscript.

## Historical Development and Reproduction Instructions

<details>
<summary>Expand earlier research phases</summary>

# ColorVisionOpt

Robust Graph-Based Multi-Objective Color Assignment Optimization for Color Vision Deficiency and OLED Energy Efficiency

University Optimization Theory and Applications term project. Submission deadline is **December 13, 2026**. See [PROJECT_SPEC.md](PROJECT_SPEC.md) for the research design and [ROADMAP.md](ROADMAP.md) for phase acceptance criteria.

## Research status (computational phase closed)

Final adopted results, all in encoded objectives, with their evidence in [paper/evidence/](paper/evidence/README.md):

- **Exact Pareto fronts, six instances, 15,862 individually certified vectors.** Complete and independently certified: flatly-8 (1,680), darkly-8 (666), lux-8 (1,050) and darkly-16 (3,990). Certified partial (lower bounds, verified counterexamples preserved): flatly-16 (5,303) and lux-16 (3,173).
- **18 of 18 additive ε-cover configurations complete and coverage-certified** (14 standard raw certificates, four refined double-precision certificates).
- **Indexed inheritance lookup** for the exact box enumerator, validated with 0 mismatches over 151,764 replayed decisions, with matched end-to-end speedups of 6.3×, 4.2× and 2.2×.

The authoritative table is [paper/evidence/tables/final_results.csv](paper/evidence/tables/final_results.csv); the manuscript inputs are [paper/FINAL_RESEARCH_FACTS.md](paper/FINAL_RESEARCH_FACTS.md) and [paper/PAPER_FIGURE_TABLE_PLAN.md](paper/PAPER_FIGURE_TABLE_PLAN.md). Modeled OLED power is not measured energy, simulated CVD is not clinical or human perceptual validation, and annotated contrast checks are not full WCAG conformance. Experiments after the accepted Phase 1A–5 set were independently certified but not reproduced from scratch; see the status vocabulary in the reproduction matrix.

Recompute and check every adopted count from the stored artifacts (standard library only, no solver, about a minute):

```sh
python3 research_finalization/r7_accounting.py --check
```

## Reproduce from a clean clone

Run reproduction experiments in a scratch clone, never in this working tree: several accepted checkpoints are hash-pinned and
some commands resume from them and rewrite them in place (`math7.run_part_a enumerate`, `math10.run_math10`, `math10b.recover`).
A write guard (`math7/pin_guard.py`) enforces this: in this repository those commands exit before solving, and every
enumerator checkpoint save refuses to overwrite a git-tracked or hash-manifest-listed file. Scratch clones made by the script
below carry the marker `.git/cvo-scratch-clone` and are unaffected; `CVO_ALLOW_PINNED_WRITE=1` is a deliberate override.

```sh
research_finalization/setup_scratch_clone.sh "$HOME/cvo-scratch" --with-browser   # finds CPython 3.13 on PATH; add --include-working-tree for uncommitted files
cd "$HOME/cvo-scratch"
python3 external_validation/fetch_raw.py                                           # only for the external validation (about 350 MB; see external_validation/ACQUISITION.md)
```

The CP-SAT environment used for certification is separate from the project environment (`math13/.venv`, ortools 9.15.6755, from `math13/requirements-math13.lock`); `setup_scratch_clone.sh` creates both. The research-finalization drivers write into their own `research_finalization/r*/` directories, so run them only in a scratch clone.

The Bootswatch theme sources are git-ignored and are **not** fetched by the script. Before running `pytest tests` in a clean clone, fetch them once (needs access to the npm registry): `PYTHONPATH=src:experiments:. .venv/bin/python experiments/acquire_themes.py`. Without it the renderer integration test in `tests/test_phase1a.py` fails (48 of 49 tests pass).

The script also fetches the Sharma CIEDE2000 reference file (git-ignored, SHA-256 pinned in `data/phase1b-sources.json`) that
`tests/test_color_metrics.py` needs, and verifies the accepted hash manifests. Per-experiment commands, expected invariants and
the reproduction status of every row are in [paper/evidence/REPRODUCTION_MATRIX.md](paper/evidence/REPRODUCTION_MATRIX.md); the
evidence index is [paper/evidence/README.md](paper/evidence/README.md).

## Reproduce Phase 1A

Run from the repository root with CPython 3.13 on your `PATH`. The reference host runs CPython 3.13.11 on macOS 15.1.1 arm64. Installation needs access to PyPI, Chromium downloads, and the npm registry. The render and tests run offline after setup.

```sh
python3.13 -m venv .venv
.venv/bin/python -m pip --disable-pip-version-check install --require-hashes --only-binary=:all: -r requirements-phase1a.lock
.venv/bin/python -m pip --disable-pip-version-check check
PLAYWRIGHT_BROWSERS_PATH="$PWD/.cache/phase1a/chromium" .venv/bin/python -m playwright install --only-shell chromium
.venv/bin/python experiments/acquire_themes.py
.venv/bin/python experiments/render_themes.py
PYTHONPATH=src MPLCONFIGDIR="$PWD/.cache/phase1a/matplotlib" .venv/bin/python -m pytest -q
```

The lock records the resolved direct and transitive dependencies with wheel hashes for the reference environment. The MILP test maximizes a three-item conflict problem and checks the unique solution and objective against enumeration. The image test uses a constructed 4 × 2 PNG case with known solid, blended, and unmapped counts. The integration test renders all three official themes.

To use an already downloaded npm archive, pass `--archive /path/to/bootswatch-5.3.8.tgz` to `experiments/acquire_themes.py`. The same integrity checks apply. To rerender independently on the same host, pass `--output /path/to/second-run` to `experiments/render_themes.py` and compare files with `diff -rq`. See [data/README.md](data/README.md) for output paths and measurement limits.

On the reference macOS host, the managed command sandbox denies Chromium's Mach service registration. Run the renderer and its integration test from a regular terminal or a command session with browser launch access.

## Reproduce Phase 1B

Use the existing Phase 1A environment and rendered exports. Fetch the published reference data once for the regression tests, which check its SHA-256 against the source manifest.

```sh
mkdir -p data/raw/references
curl -fL https://www.hajim.rochester.edu/ece/sites/gsharma/ciede2000/dataNprograms/ciede2000testdata.txt -o data/raw/references/ciede2000testdata.txt
PYTHONPATH=src MPLCONFIGDIR="$PWD/.cache/phase1a/matplotlib" .venv/bin/python experiments/build_phase1b.py
PYTHONPATH=src MPLCONFIGDIR="$PWD/.cache/phase1a/matplotlib" .venv/bin/python -m pytest -q tests
```

[The data guide](data/README.md#phase-1b-graph-instances) describes the Phase 1B tables and assumptions. The builder reads the existing Phase 1A exports and writes a separate `data/derived/phase1b/` directory. Use `--output` to compare a repeat run.

## Reproduce Phase 1C

Use the existing environment, the accepted Phase 1A and 1B artifacts, and `clang`. The Brettel adapter builds against the vendored Unlicense DaltonLens source on first use. Run the dashboard audit and full test suite with Chromium launch access.

```sh
PYTHONPATH=src MPLCONFIGDIR="$PWD/.cache/phase1a/matplotlib" .venv/bin/python -B -m experiments.run_phase1c
PYTHONPATH=src MPLCONFIGDIR="$PWD/.cache/phase1a/matplotlib" .venv/bin/python -B experiments/audit_phase1c.py
PYTHONPATH=src MPLCONFIGDIR="$PWD/.cache/phase1a/matplotlib" .venv/bin/python -B -m pytest -q tests
```

`data/derived/phase1c/instances.json` reports the originals and both optimized endpoints, solver status, and combined feasibility. The primary scenarios are normal vision, Machado protanopia and deuteranopia at severity 100, and Brettel tritanopia at full dichromacy. The old Machado tritan endpoint appears in `sensitivity_distances.csv` and sensitivity summaries only. The Brettel adapter uses DaltonLens's two projection half-planes, Smith–Pokorny LMS and sRGB white. It keeps floating-point output before gamut clipping and CIELAB conversion. [Brettel et al.](https://doi.org/10.1364/JOSAA.14.002647) · [Pinned DaltonLens source](https://github.com/DaltonLens/libDaltonLens/tree/1a01fc1bf8d8dd419af8343b80b05e98ba50a75d)

The existing solver receives full-precision contrast and critical-floor failures as incompatibilities. Integer separation ranks preserve the full-precision ordering. Fidelity costs are rounded per role to units of `1e-6` weighted ΔE00 for the prototype, then reevaluated at full precision. The exported zero power fields are disabled interface placeholders for this two-objective diagnostic. `dashboard_audit.json` records DOM paint and contrast-context checks, shared RGB groups, and screenshot/mask replay verification.

## Reproduce Phase 2A

Use the accepted Phase 1C exports and existing lock. Run the renderer and full test suite in a terminal with Chromium launch access.

```sh
PYTHONPATH=src MPLCONFIGDIR="$PWD/.cache/phase1a/matplotlib" .venv/bin/python -B -m experiments.run_phase2a
PYTHONPATH=src MPLCONFIGDIR="$PWD/.cache/phase1a/matplotlib" .venv/bin/python -B experiments/render_phase2a.py
MPLCONFIGDIR="$PWD/.cache/phase1a/matplotlib" .venv/bin/python -B experiments/plot_phase2a.py
PYTHONPATH=src MPLCONFIGDIR="$PWD/.cache/phase1a/matplotlib" .venv/bin/python -B -m pytest -q tests
```

Each instance uses 12 equally spaced integer fidelity caps between its accepted endpoint costs, inclusive. Both formulations receive the same cap and a requested three-second total limit per ε-constraint call. Run order alternates within each instance. Reported wall time includes model setup. The best verified lexicographic result at each cap enters the sample, with certification preferred on encoded ties. The analysis filters duplicates and dominated points separately in encoded and unrounded objective space. The front is sampled. Power is disabled throughout.

Solver certificates concern exact separation ranks and integer fidelity costs. The analysis rebuilds each returned stage and final palette from its candidate hex colors and independently recomputes distance, fidelity and hard constraints. The 11 rounded role contributions bound the fidelity encoding error by `5.5e-6` weighted ΔE00 per assignment. The render comparison uses the 16-candidate fronts and picks the balanced sample closest to the ideal point after scaling each objective by its endpoint range. Browser checks use live foreground and background paints and test each visible chart tick.

Results are in `results/generated/phase2a/`, including raw paired runs, sampled fronts, selected palettes, screenshots and browser contrast checks. Vector PDFs and 300 dpi PNG plots are in `figures/generated/phase2a/`.

## Reproduce Phase 2B

Use the accepted Phase 1C and 2A outputs, the existing lock, and the pinned compiler-backed Brettel adapter.

```sh
PYTHONPATH=src MPLCONFIGDIR="$PWD/.cache/phase1a/matplotlib" .venv/bin/python -B -m experiments.diagnose_phase2b
PYTHONPATH=src MPLCONFIGDIR="$PWD/.cache/phase1a/matplotlib" .venv/bin/python -B -m experiments.run_phase2b
MPLCONFIGDIR="$PWD/.cache/phase1a/matplotlib" .venv/bin/python -B -m experiments.plot_phase2b
PYTHONPATH=src MPLCONFIGDIR="$PWD/.cache/phase1a/matplotlib" .venv/bin/python -B -m pytest -q tests/test_phase2b.py
```

`threshold_diagnostics.json` reconstructs each recorded rank and fidelity cap using the accepted matrices. It records original Phase 2A states, replay options, raw SciPy statuses and vectors, row residuals, and prototype decisions. A presolve-disabled replay changes only that option. The targeted subproblems have a zero feasibility objective, so their raw objective and dual bound do not measure separation. The full-budget recovery is listed separately and checked against the accepted marginal objectives. These observations isolate a presolve-dependent symptom in the locked environment. The internal HiGHS root cause remains open.

The sensitivity study uses both candidate counts for each of the three themes. The baseline uses a 5 ΔE00 critical floor, equal fidelity weights, and Brettel tritanopia. Four variants change one factor each: floor 3, floor 10, solid-pixel area weighting, or Machado tritanomaly as the tritan proxy. Area weights normalize the assigned solid pixels across roles, leaving blended pixels outside the weighting denominator. The WCAG contexts and thresholds match Phase 1C. Power is disabled.

For each configuration, solve the minimum-deviation endpoint, the maximum-separation endpoint, and an intermediate cap halfway between their encoded fidelity costs. Each cap applies to that configuration's cost scale. A threshold search with rejected vectors is retried with presolve off, followed by the marginal method if certification is still open. Each attempt receives three seconds. Certificates apply to encoded costs and separation ranks. Full-precision checks recompute all returned palettes, including both tritan models and both weightings for cross-comparisons. The figures show sampled points and the matched endpoint comparisons. The weighting and tritan panels and the trade-off plot use 16 candidates for readability.

Machine-readable outputs are in `results/generated/phase2b/`. Vector PDFs and 300 dpi PNGs are in `figures/generated/phase2b/`.

## Repository layout

| Path | Purpose |
| --- | --- |
| `src/colorvisionopt/` | Importable research code |
| `data/` | Data provenance, acquisition, and generated inputs |
| `tests/` | Smoke test and later regression tests |
| `experiments/` | Experiment configurations and entry points |
| `results/` | Run manifests and reproducible result tables |
| `figures/` | Paper figures and graphical abstract |
| `paper/` | IEEE manuscript sources |
| `references/` | Verified bibliography and model provenance |


</details>
