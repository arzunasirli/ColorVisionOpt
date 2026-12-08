# Phase 4B · NSGA-II multiobjective benchmark

**ColorVisionOpt · 9 December 2026**  
Base checkpoint `ca31bcdebb1536a6adf064db1a2d0bff505dc6e8`

## Design

The six committed Math 5 instances supply the unchanged 11-role domains, pairwise WCAG and critical-separation conflicts, and encoded objectives. We maximize the worst normalized separation **rank** and minimize encoded fidelity deviation and modeled power. The power objective is the historical HTC Nexus One PowerTutor model at the accepted brightness and area weights. The optimization and metrics use the existing integer encoding.

Each sequential run starts with 100 independently sampled palettes. It uses binary tournaments on rank and crowding, paired uniform crossover with probability 0.9 (a fair role-level exchange mask), and independent per-role mutation with probability 1/11. A mutation samples uniformly among the other candidates for that role. Feasible palettes outrank infeasible palettes, and infeasible palettes are ordered by the number of violated hard conflict rows. Equal-violation infeasible palettes share a layer and can be differentiated by objective-space crowding. Feasible palettes use Pareto dominance. Parents and offspring compete in an elitist merge. Boundary crowding uses nonconstant objectives and remaining selection ties use the seeded generator. No MILP solutions, published fronts or acceptance thresholds are used to initialize or guide the search.

Seeds are 0–9 for each instance, with exactly 10,000 full assignments per run, including initialization, duplicates and infeasible evaluations. Survivor selection, archive maintenance and independent checks consume no assignment budget. The external archive processes every feasible evaluation and retains one witness per unique objective vector with no known dominator in that run. Every published NSGA-II witness was independently checked against the accepted integer oracle and the existing full-precision color, hard-constraint and power validator. When the same assignment recurs, validation uses its previously verified result and checks that the reported objective vector agrees.

## Comparisons

The Math 5 front includes the retained ε-grid vectors and payoff endpoints. For Math 6, we grouped the historically verified retained incumbents across the 25 ε cells by method and seed, then removed duplicates and dominated vectors. The published Math 6 run file provides objective vectors, feasibility, runtime and counts. It does not include candidate assignments for a fresh palette-level check. The cell budgets and tie-breaking differ from unrestricted three-objective search. Grouped Math 6 stochastic runs spend 250,000 evaluations per instance and seed, while a Phase 4B seed spends 10,000. The grouped greedy result uses its recorded trial counts, including partial assignments. Historical runtime is given as recorded for Math 5 and as a sum over cells for Math 6. Single-cell optimality rates do not measure approximation-set quality.

All compared vectors use minimization coordinates `(-F1, F2, F3)`. For each instance, the componentwise envelope of all compared sets, including the accepted certified references, fixes the minimum and range for every method. A zero range is replaced by one. Hypervolume is the volume in those normalized coordinates with the common reference point `(1.1, 1.1, 1.1)`. IGD+ averages the nearest one-sided Euclidean distance from each reference vector. The Darkly-8 reference is the 666-vector complete encoded front confirmed by the accepted follow-up. For the other instances, the primary reference is the nondominated union of all reported sets, including the partial Math 7 certified sets where available. This pooled empirical reference includes the methods being assessed. For Flatly-8 and Lux-8, we also report IGD+ to and exact intersections with the partial certified sets. These intersections measure recovery of known vectors only. The separation rank is ordinal and the normalization is instance-specific, so hypervolume and IGD+ magnitudes are interpreted within each instance.

## Results

**PASS.** All 60 runs found feasible palettes and used the full budget, totaling 600,000 evaluations. The six instance jobs took 121.5 s combined, including witness checks and checkpointing. The initial run saved all comparisons in about 122.6 s from output setup. A singleton marker error interrupted the final figure. The corrected figures were exported from saved tables, with 153.7 s elapsed from output setup through recovery, within the 300 s limit. The searches ran once.

Median and interquartile bounds across 10 seeds. The feasible rate counts feasible evaluations over 10,000 evaluations per seed, including duplicates. Search time excludes the independently timed witness checks.

| Instance | Feasible evals (%) | Unique archive vectors | Search (s) | Witness checks (s) | IGD+ reference size |
| --- | ---: | ---: | ---: | ---: | ---: |
| flatly-8 | 33.2 [32.3, 34.0] | 288.5 [269.8, 290.8] | 0.092 [0.091, 0.095] | 2.05 [1.95, 2.29] | 1453 |
| darkly-8 | 51.3 [50.7, 51.7] | 301.0 [291.2, 323.8] | 0.100 [0.098, 0.109] | 0.90 [0.59, 1.27] | 666 |
| lux-8 | 32.3 [31.7, 34.2] | 263.5 [251.2, 275.5] | 0.081 [0.071, 0.092] | 1.70 [1.24, 1.86] | 937 |
| flatly-16 | 34.3 [33.3, 38.0] | 286.5 [275.8, 308.8] | 0.079 [0.072, 0.085] | 2.11 [1.99, 2.30] | 1018 |
| darkly-16 | 56.4 [54.5, 57.3] | 407.5 [371.2, 429.8] | 0.081 [0.079, 0.098] | 2.57 [2.32, 2.94] | 1273 |
| lux-16 | 33.5 [31.8, 36.9] | 279.5 [248.2, 292.8] | 0.070 [0.069, 0.072] | 1.73 [1.53, 2.00] | 917 |

Each comparison cell gives **normalized hypervolume / IGD+**. Stochastic entries are medians across seeds, with quartiles and best/worst values in the summary file. A higher hypervolume and a lower IGD+ indicate better performance on their respective metrics.

| Instance | NSGA-II | Math 5 sampled | Math 6 local | Math 6 random | Math 6 greedy | Math 7 reference set |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| flatly-8 | 0.914 / 0.0143 | 0.859 / 0.0451 | 0.864 / 0.0400 | 0.479 / 0.2234 | 0.574 / 0.1352 | 0.931 / 0.0140 (partial) |
| darkly-8 | 1.193 / 0.0026 | 1.005 / 0.0612 | 1.005 / 0.0612 | 0.523 / 0.2574 | 0.657 / 0.1300 | 1.201 / 0.0000 (complete) |
| lux-8 | 0.862 / 0.0160 | 0.760 / 0.1023 | 0.814 / 0.0701 | 0.455 / 0.1972 | 0.645 / 0.1383 | 0.923 / 0.0164 (partial) |
| flatly-16 | 0.849 / 0.0242 | 0.845 / 0.0701 | 0.863 / 0.0520 | 0.418 / 0.2385 | 0.561 / 0.1614 | — |
| darkly-16 | 1.181 / 0.0042 | 1.032 / 0.0640 | 1.033 / 0.0636 | 0.463 / 0.3667 | 0.628 / 0.1767 | — |
| lux-16 | 0.845 / 0.0333 | 0.862 / 0.0654 | 0.858 / 0.0652 | 0.403 / 0.2671 | 0.646 / 0.1399 | — |

**Darkly-8.** The NSGA-II median recovered **198.5/666 exact vectors (29.8%)**, with interquartile bounds 188.2–225.0 and a range of 135–269. Median normalized hypervolume was **99.3%** of the complete front's volume. The Math 5 sample recovered 5 exact vectors and the median grouped Math 6 local run recovered 4. The 301-vector median NSGA-II archive includes vectors that are dominated on the complete front.

**Partial references.** The median archive matched 24.5 of 1,175 Flatly-8 certified vectors and 36 of 714 Lux-8 certified vectors. Median IGD+ to those certified subsets was 0.0127 and 0.0177, respectively. These counts do not estimate full recovery. For the K=16 instances no certified front set is available beyond the accepted sampled vectors.

**Trade-offs.** NSGA-II had lower median IGD+ than Math 5 and each grouped Math 6 method on all six references. Its median hypervolume fell below grouped local search for Flatly-16 and Lux-16, and below the Math 5 sample for Lux-16. The lower IGD+ with lower hypervolume is consistent with broader proximity to the pooled set without recovering all volume-contributing regions. The small exact recovery fraction despite high Darkly-8 hypervolume shows why both measures matter. The single-host timings include run-to-run variation and witness cache reuse across seeds. They do not establish a like-for-like runtime advantage over a solver with certificates or over historical grid jobs with different work.

Six focused tests passed. They exercised constrained sorting with tied vectors, crowding on constant axes, skyline filtering against brute force, known HV and IGD+ cases, exact small-instance budget and feasibility agreement with the oracle, and figure output for singleton series. No historical experiment or Pareto enumeration was rerun.

## Reproduction

Run from the repository root in the existing environment. Use an empty output directory for a fresh benchmark.

```sh
OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OMP_NUM_THREADS=1 \
  MPLCONFIGDIR=.cache/phase1a/matplotlib PYTHONPATH=src:. \
  .venv/bin/python -B -m experiments.phase4b_nsga2.benchmark \
  --output experiments/phase4b_nsga2/reproduction

OPENBLAS_NUM_THREADS=1 PYTHONPATH=src:. .venv/bin/python -B -m pytest -q \
  experiments/phase4b_nsga2/test_phase4b.py
```

[Run receipt and input digests](results/receipt.json) · [NSGA-II run CSV](results/nsga2_runs.csv) · [All comparison rows](results/comparison_runs.csv) · [Summary statistics](results/summary.csv) · [Reference vectors and scales](results/references.json) · [Quality figure (PDF)](results/approximation_quality.pdf) · [Darkly-8 recovery figure (PDF)](results/darkly8_recovery.pdf)
