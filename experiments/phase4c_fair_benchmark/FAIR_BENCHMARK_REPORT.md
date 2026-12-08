# Phase 4C · Matched-budget multiobjective comparison

**ColorVisionOpt · 9 December 2026**

## Benchmark

The three methods solve the same unrestricted encoded tri-objective problem on the same Flatly, Darkly and Lux instances (K = 8 and 16). We maximize the encoded separation rank and minimize encoded fidelity deviation and historical Nexus One PowerTutor modeled power. WCAG and critical-separation conflicts are unchanged. Each method receives 10,000 complete assignments per seed, including initialization, restarts, duplicates and infeasible assignments. Seeds 0–9 are reused across methods. There are no ε budgets, MILP calls or per-instance parameter choices in any search.

[Design fixed before execution](DESIGN.md) defines the three algorithms. Local search takes the first one-role move that reduces the conflict count, or at equal conflict count strictly improves the current vector in Pareto order. It restarts uniformly after scanning all one-role moves without an acceptance. Every evaluated feasible vector can enter the external archive, including rejected local moves. The common archive keeps one witness per nondominated objective vector from the entire evaluated prefix. The first witness is retained for duplicate objective vectors.

Phase 4B had only final archives. We replayed its unchanged NSGA-II implementation for trajectories and checked the replayed final vectors, candidate witnesses and evaluation counts against the accepted artifacts. All archived witnesses at all milestones were independently checked in the encoded model. The check cache only avoids repeated verification of identical witnesses. It does not reduce an algorithm’s evaluation count.

## References and metrics

All methods use the accepted Phase 4B instance-specific transforms and ranges on `(-F1_rank, F2_encoded, F3_encoded)`, with normalized hypervolume measured against (1.1, 1.1, 1.1). The transform is fixed before searching. Points at or beyond a reference coordinate add zero hypervolume. IGD+ uses the unclipped normalized coordinates. Darkly-8 uses the complete 666-vector encoded Pareto front. Each other IGD+ reference is the nondominated union of every method’s final archives across seeds, the accepted Math 5 MILP samples and the Math 7 partial certified set where available. The same reference is used at all six milestones. We additionally record overlap and IGD+ against the partial Flatly-8 and Lux-8 sets. Pooled reference nondominance is empirical and the reference contains output from the evaluated methods.

An empty feasible archive has HV = 0, archive size = 0, and undefined IGD+. Tables of IGD+ summarize seeds with defined distances and record their count. The rate of feasible evaluations counts duplicates. Search time includes full-assignment evaluation and shared tracing, while common archive processing and independent witness checks are reported separately. Intermediate search times are taken before the next evaluation batch begins, after the preceding batch’s search work. NSGA-II also maintains its internal Phase 4B archive during search. These timings reflect the existing batched evaluator and the local search’s single-assignment calls on this host. The comparison controls assignment evaluations rather than wall time. MILP samples and the complete or partial certified sets serve as references with separate computational budgets.

## Results

**PASS.** All 180 runs completed, totaling 1,800,000 evaluations and 1,080 recorded checkpoints in **61.19 s** of the 300 s budget. Every seed reached a feasible archive by 10,000 evaluations. All 60 NSGA-II replays matched Phase 4B’s final archives, witnesses and accounting. Independent checks covered 38,276 distinct instance–palette witnesses.

### Final approximation quality

Cells give median normalized HV / median IGD+ across ten seeds at 10,000 evaluations. Darkly-8 is the only complete encoded reference. The last column counts reference vectors.

| Instance | NSGA-II | Uniform random | Restart local | IGD+ reference |
| --- | ---: | ---: | ---: | ---: |
| flatly-8 | 0.914 / 0.0143 | 0.490 / 0.2094 | 0.814 / 0.0535 | 1456 empirical |
| darkly-8 | 1.193 / 0.0026 | 0.556 / 0.2487 | 1.029 / 0.0799 | 666 complete |
| lux-8 | 0.862 / 0.0159 | 0.458 / 0.2143 | 0.751 / 0.0644 | 942 empirical |
| flatly-16 | 0.849 / 0.0238 | 0.440 / 0.2382 | 0.685 / 0.0952 | 1043 empirical |
| darkly-16 | 1.181 / 0.0042 | 0.515 / 0.2853 | 0.866 / 0.1314 | 1271 empirical |
| lux-16 | 0.845 / 0.0334 | 0.467 / 0.2261 | 0.708 / 0.1000 | 933 empirical |

NSGA-II had the highest median HV and lowest median IGD+ on all six instances at 10,000 evaluations. At 100 evaluations, restart local led median HV on five instances. Darkly-16 instead favored uniform random at that early checkpoint. Restart local had a feasible archive in 51/60 runs at 100 evaluations, compared with 34/60 for each of the other methods. NSGA-II led median HV on all six by 2,500 evaluations. Early IGD+ comparisons are conditional on having an archive.

**Darkly-8 exact recovery.** NSGA-II recovered a median of **198.5 of 666 vectors (29.8%)**, with quartiles **188.25–225**, versus **1** (quartiles 0–2, max 11) for restart local and **0 in every seed** for uniform random. The accepted Math 5 sample contains five exact front vectors, and the complete encoded front has normalized HV 1.201. At 10,000 evaluations, NSGA-II’s median HV was 99.3% of that volume. Volume coverage and exact vector recovery answer different questions.

### Feasibility, archive size and search runtime

Entries are medians [first quartile, third quartile] at 10,000 evaluations. The summary CSV includes HV, IGD+, counts and timing quartiles at every milestone.

| Instance | Method | Feasible evaluations (%) | Unique nondominated vectors | Search time (s) |
| --- | --- | ---: | ---: | ---: |
| flatly-8 | NSGA-II | 33.2 [32.3, 34.0] | 288.5 [269.8, 290.8] | 0.070 [0.069, 0.071] |
| flatly-8 | Random | 0.7 [0.7, 0.8] | 19.0 [17.5, 20.0] | 0.011 [0.010, 0.013] |
| flatly-8 | Local | 32.3 [30.0, 34.5] | 106.0 [98.2, 121.0] | 0.662 [0.661, 0.670] |
| darkly-8 | NSGA-II | 51.3 [50.7, 51.7] | 301.0 [291.2, 323.8] | 0.076 [0.075, 0.077] |
| darkly-8 | Random | 0.9 [0.8, 0.9] | 10.0 [9.2, 11.0] | 0.010 [0.010, 0.011] |
| darkly-8 | Local | 39.6 [38.9, 40.2] | 51.0 [47.5, 54.2] | 0.723 [0.713, 0.747] |
| lux-8 | NSGA-II | 32.3 [31.7, 34.2] | 263.5 [251.2, 275.5] | 0.071 [0.069, 0.071] |
| lux-8 | Random | 0.7 [0.7, 0.8] | 21.0 [18.2, 23.0] | 0.012 [0.011, 0.013] |
| lux-8 | Local | 36.5 [35.5, 36.9] | 101.0 [89.2, 126.8] | 0.695 [0.687, 0.770] |
| flatly-16 | NSGA-II | 34.3 [33.3, 38.0] | 286.5 [275.8, 308.8] | 0.073 [0.072, 0.077] |
| flatly-16 | Random | 0.7 [0.7, 0.7] | 18.5 [17.2, 19.8] | 0.011 [0.011, 0.011] |
| flatly-16 | Local | 37.8 [34.5, 39.9] | 116.5 [109.5, 130.8] | 0.762 [0.679, 0.874] |
| darkly-16 | NSGA-II | 56.4 [54.5, 57.3] | 407.5 [371.2, 429.8] | 0.085 [0.080, 0.088] |
| darkly-16 | Random | 0.7 [0.7, 0.8] | 10.5 [7.0, 12.0] | 0.011 [0.011, 0.012] |
| darkly-16 | Local | 42.9 [41.4, 43.8] | 48.5 [42.2, 60.8] | 0.786 [0.737, 0.798] |
| lux-16 | NSGA-II | 33.5 [31.8, 36.9] | 279.5 [248.2, 292.8] | 0.075 [0.073, 0.078] |
| lux-16 | Random | 0.6 [0.6, 0.7] | 18.5 [14.2, 20.0] | 0.011 [0.011, 0.011] |
| lux-16 | Local | 41.3 [38.9, 42.3] | 121.0 [109.8, 133.2] | 0.690 [0.687, 0.693] |

Uniform random had the shortest search time but the lowest final approximation quality. Restart local evaluated a higher feasible fraction than NSGA-II on Lux-8, Flatly-16 and Lux-16 while producing smaller and lower-HV final archives. Feasible evaluation rate alone does not measure the coverage of a trade-off surface.

### Limitations

The comparison covers this fixed restart strategy, accepted NSGA-II settings and six related palette instances. It does not establish performance for other local-search variants, evaluation budgets or instances. IGD+ depends on the reference and normalization. Five references are empirical, and the fixed hypervolume reference box gives zero volume to vectors on or beyond its faces (355 vector appearances across 90 checkpoints). Such vectors remain in the archives and in IGD+ calculations. Exact vector recovery is measured only for Darkly-8. Timing reflects this implementation and host. All separation, cost and power findings concern the encoded objectives.

Six focused tests passed. They checked strict local acceptance, restart behavior, duplicate and infeasible accounting, first-witness retention, undefined IGD+ for empty archives, hypervolume reference-box handling, deterministic checkpoint behavior, and small-instance agreement with the integer oracle.

## Reproduction

From the repository root, use the existing locked environment and an empty result directory.

```sh
OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OMP_NUM_THREADS=1 \
  MPLCONFIGDIR=.cache/phase1a/matplotlib PYTHONPATH=src:. \
  .venv/bin/python -B -m experiments.phase4c_fair_benchmark.benchmark \
  --output experiments/phase4c_fair_benchmark/reproduction

OPENBLAS_NUM_THREADS=1 PYTHONPATH=src:. .venv/bin/python -B -m pytest -q \
  experiments/phase4c_fair_benchmark/test_phase4c.py
```

[Run receipt](results/receipt.json) · [All scored checkpoints](results/checkpoints.csv) · [Median and IQR summaries](results/summary.csv) · [Hypervolume convergence (PDF)](results/convergence_hypervolume.pdf) · [IGD+ convergence (PDF)](results/convergence_igd_plus.pdf). The same result directory contains one JSONL file per instance with the 30 completed runs, each run’s six encoded archives and witness candidate indices in the accepted Math 5 role/domain order, and one JSON file per instance with the reference vectors and normalization.
