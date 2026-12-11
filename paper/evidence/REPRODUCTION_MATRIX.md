# Reproduction matrix for the selected main-paper experiments

All commands run from the repository root. Full command strings, including environment variables, are in the `reproduction_command` column of [CLAIM_LEDGER.csv](CLAIM_LEDGER.csv).

## Environments

| Name | Setup |
| --- | --- |
| **Project env** | `python3.13 -m venv .venv && .venv/bin/python -m pip install --require-hashes --only-binary=:all: -r requirements-phase1a.lock`. It provides SciPy 1.15.3 (HiGHS) and Playwright 1.65.3. |
| **Browser** | `PLAYWRIGHT_BROWSERS_PATH="$PWD/.cache/phase1a/chromium" .venv/bin/python -m playwright install --only-shell chromium` (Chromium 159.0.8154.6, revision 1255) |
| **CP-SAT env** | `/opt/homebrew/bin/python3.13 -m venv math13/.venv && math13/.venv/bin/pip install -r math13/requirements-math13.lock` (ortools 9.15.6755), kept isolated from the project env |

**Reference hardware:** Apple M1, 8 GB, macOS 15.1.1, CPython 3.13.11. Runtimes and the solver's choice among tied optima may differ on other machines. The invariants below are the values that must reproduce.

## Status vocabulary

| Status | Meaning |
| --- | --- |
| **Pending** | No fresh-environment reproduction has been performed. |
| **Same-env rerun recorded** | An earlier rerun in the original environment matched. This is not a fresh-environment reproduction. |
| **Integrity only** | The stored outputs match [MAIN_CLAIMS_ARTIFACTS.sha256](MAIN_CLAIMS_ARTIFACTS.sha256), which was checked on 2026-12-11. Hash agreement shows that the files are unchanged. It does not reproduce an experiment. |

**Fresh-environment reproduction is pending for every experiment below.**

## Matrix

| # | Experiment (claims) | Command (short form) | Dependencies | Required data | Expected invariant results | Status |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Dashboard fixture rendering (D01) | `experiments/acquire_themes.py`; `experiments/render_themes.py` | Project env, browser | Bootswatch 5.3.8 CSS, checksums in `data/bootswatch-5.3.8.json` | 518,400 px per screenshot = 509,095 solid + 9,305 blended + 0 unmapped; PNG hashes equal `data/derived/phase1a/provenance.json` | Same-env rerun recorded (nine byte-identical replays); fresh env pending |
| 2 | Color metrics, corrected instances, original palettes (D02–D04) | `-m experiments.run_phase1c`; `pytest tests/test_color_metrics.py` | Project env | Outputs of row 1; Sharma table (`data/phase1b-sources.json`) | Original worst-case separation 6.63 / 6.21 / 6.67 ΔE00; WCAG failures 4/3/4; Sharma 34/34, max error 4.95e-5 | Same-env rerun recorded (`test_receipt.json`); fresh env pending |
| 3 | Tri-objective ε-constraint sampling (T01) | `-m triobjective.run_math5` (~42 s) | Project env | `triobjective/instances/*.json` | Per instance: OPTIMAL / INFEASIBLE / uncertified cells as in `tables/certification_status.csv`; 40 front points; representative vectors as in `tables/representative_palettes.csv` | Pending |
| 4 | Resolution of the three uncertified ε-cells (T02) | `-m benchmarks.resolve_uncertified` (~2 min) | Project env | Row 3 outputs | darkly-16: z* = 140, G* = 709,706,538,164; lux-16: z* = 1,112, G* = 3,133,109,856,526 | Pending |
| 5 | Rendering of the representative palettes (T03, W02) | `experiments/phase3a/evaluate.py`; then `python3 -B paper/evidence/build_consolidated_tables.py` | Project env, browser | Row 3 outputs; original renders | 24 selections: 0 WCAG and 0 critical failures; \|full render − area approximation\| ≤ 0.0558 µW/pixel; minimum-power change −68.82% to −98.42% | Table build run 2026-12-11 (reads stored files only); rendering pending |
| 6 | Exact Pareto enumeration (P01–P03) | `-m math7.run_part_a validate \| enumerate \| compare`; `math7/followup_darkly8.py` | Project env | Instances; resumes from `math7/state/` | Oracle set equality (72 validation runs); darkly-8: 666 points with 0 pending and 0 unresolved; flatly-8 1,175 and lux-8 714 (partial) | Pending (enumeration is resumable and budget-dependent) |
| 7 | Additive ε-covers and their recovery (E01, E04, E05) | `-m math10.run_math10`; `-m math10b.recover` | Project env | Instances; `math10/state/`, `math10b/state/` | Complete covers and sizes as in `tables/certification_status.csv`; 0 of 666 darkly-8 vectors uncovered | Pending (partial runs are deadline-dependent) |
| 8 | Independent CP-SAT certification of results (C01–C05, T02) | `PYTHONPATH=. math13/.venv/bin/python -B -m math13.run_math13` (~240 s) | CP-SAT env | Rows 3 and 6–7 checkpoints (hashes in `meta.inputs_sha256`) | 626 checks / 0 mismatches; 18/18 payoff rows; darkly-8 complete (666); 3,289/3,289 nondominated | Same-env rerun recorded (two full runs, identical verdicts); fresh env pending |
| 9 | Independent CP-SAT ε-coverage certification (E02, E03) | `-m math13b.extract_inputs` (project env), then `math13/.venv/bin/python -B -m math13b.coverage` (~12 s) | Project env, CP-SAT env | `math10/state/`, `math10b/state/`, instances | 13/13 encoded and 13/13 raw exact-ε certified; 5/5 controls and 2/2 partial covers give counterexamples | Pending |
| 10 | Formulation scalability (S01, D02) | `-m math8.instances 32 64`; `-m math8.run_benchmark` (~170 s) | Project env | Accepted K=8/16 instances | K=64 pairwise 9/9 certified; marginal 3/9; formulations agree on every certified value | Pending |
| 11 | Exact MILP against heuristics (B01, B02) | `-m benchmarks.run_benchmark` (~5.5 min) | Project env | Row 3 outputs | Local search: 509/1,080 runs and 86/108 best-of-seed optimal; random and greedy: 0 optimal; 0 false feasibility claims (seeds 0–9) | Pending |
| 12 | Matched-budget NSGA-II comparison (B03) | `-m experiments.phase4c_fair_benchmark.benchmark --output …/reproduction` (~61 s) | Project env | Instances; darkly-8 complete front | Best median HV and IGD+ on 6/6 instances; darkly-8 median exact recovery 198.5 | Same-env replay recorded (60 NSGA-II replays matched the earlier archives); fresh env pending |
| 13 | Practical baselines (B04, B05) | `-m experiments.phase5c_practical_baselines.benchmark --output …/reproduction` (~240 s) | Project env, browser | Bootswatch and Start Bootstrap sources (row 16 acquisition); saved certified palettes | Balanced K=8 separation highest on 5/5 layouts; 14/28 dominated | Pending (SB Admin has a known 12-pixel render instability) |
| 14 | Robustness to CVD and power models (R01–R04, N06) | `-m math9b.run_math9b` (~30 s); `-m math9.run_math9` (~31 s) | Project env | Instances; accepted representatives | Median loss 13.72 / 14.00 ΔE00; regret ≤ 4.2% (Brettel); τ = 1.00 in 288 perturbation cases | Pending |
| 15 | External empirical evaluation (V01–V03) | `external_validation/phase4a/analyze.py` | Project env | OSF dissimilarity deposit, AndroWatts Zenodo archive, Regan 1994 ellipse transcription; checksums in `external_validation/dataset_inventory.json` | ρ 0.641 typical / normal; within-level ρ 0.945; axial errors 1.06°–3.29° (bootstrap seeds fixed) | Pending |
| 16 | Additional real templates (I01, N05) | `-m experiments.phase4d_real_interfaces.acquire`; `… .benchmark --output …/reproduction` (~33 s of solving) | Project env, browser | Start Bootstrap sources, hash-pinned | 12/12 endpoints certified; 18/20 cells solved, 2 infeasible | Pending |
| 17 | Final repair pipeline and approval gate (I03, I04, N07) | `experiments/phase5a7_final_release/fetch_sources.py`; `-m experiments.phase5a7_final_release.run EMPTY_DIR` (~210 s); `-m experiments.phase5a7_release_patch.run EMPTY_DIR` (~125 s) | Project env, browser | Pinned upstream pages (fetched locally, not redistributed) | 0 new violations in 10/10 runs; 0/10 ready without approvals; ready = true only in run 3 on 2/2 pages | Pending |
| 18 | Algorithmic negative results (N01, N02) | `-m math11.run_math11` (~199 s); `-m math12.run_benchmark` (~246 s) | Project env | Instances; Phase 4C NSGA-II archives (for N01) | Identical certified covers; 6/7 runs slower end to end; full pairwise 27/27 certified | Pending |

**Known command defect outside the main claims:** `README.md` line 78 calls `-m experiments.plot_phase2b.py`. A module name should not end in `.py`. This affects only the supplementary bi-objective figures.
