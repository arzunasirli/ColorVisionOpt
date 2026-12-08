# Math 6: comparative optimization benchmark

Base: Git checkpoint `ba742b47`. All new code and outputs are in `benchmarks/`, and the Math 5 and Phase 2C artifacts are unchanged.

**What the numbers are.**
- Power values are **numerical model predictions**: modeled historical HTC Nexus One content-dependent display power (PowerTutor), in mW per pixel at brightness 255. They are not physical measurements and support no energy or battery claims.
- Separation and fidelity are computed from the project's color-science pipeline (CIEDE2000 on simulated CVD colors), not from user studies.
- No global Pareto completeness is claimed.

## 1. The three uncertified Math 5 cells

`resolve_uncertified.py` re-solved each cell with the **same** ε subproblem: the same objectives, stage-2 weights, budgets, constraints and domains. It tried 8 strategies:
- formulation: threshold search or the marginal MILP;
- HiGHS presolve: on or off;
- exact integer coefficient reduction: on or off.

The reduction divides the objective by the GCD of its integer coefficients. For rows over binary variables only, it divides by the row GCD and rounds the limits inward. A test verifies on every integer point that both steps are exact.

Every returned assignment was validated independently with `triobjective.run_math5.verify`.

| Cell | Math 5 status | Certified result (z*, G*) | Certified by | Not certified by |
| --- | --- | --- | --- | --- |
| darkly-16 (4,0) | FEASIBLE: the stage-1 search stopped at bounds [131, 161] after a solve was rejected (empty role); stage 2 then returned the vector (140, 26638802, 2077) | **(140, 709706538164)** | threshold with presolve off; marginal with presolve on or off | threshold with presolve on, with or without reduction |
| lux-16 (3,1) | FEASIBLE: stage-2 bound contradicted the incumbent | **(1112, 3133109856526)** | threshold or marginal with **presolve off** | every strategy with presolve on |
| lux-16 (4,1) | Same as (3,1) | **(1112, 3133109856526)** | Same as (3,1) | Same as (3,1) |

**All three are resolved, and every certifying strategy agrees.**

- **Observed association, not a proven cause:** every failure occurred with HiGHS presolve on, and every presolve-off run certified the cell. The marginal MILP also certified darkly-16 with presolve on. We did not trace HiGHS internals, so no internal root cause is claimed. Exact coefficient reduction made no observable difference in these runs.
- **All three cells:** the certified optimum equals the vector Math 5 had already returned for that cell. Only the certificate was missing.
  - darkly-16: Math 5's stage-1 incumbent was 131, but stage 2 had already reached rank 140.
- **Math 5 correction overlay** (`math5_overlay.py`, `results/math5_correction_overlay.{json,md}`): all three vectors were already certified points of the committed Math 5 fronts, through other sources. For darkly-16 this is the (3,1,2) payoff endpoint; for lux-16, six other certified cells.
  - The corrections change no sampled nondominated set.
  - **None of the 24 frozen representative selections** used by Phase 3A changes.
  - No downstream update is required.
  - *(This corrects an earlier version of this report, which said the darkly-16 point improved on Math 5.)*

Raw output is in `results/uncertified_resolution.json`.

## 2. Methods on identical subproblems

**Subproblem:** each of the 150 Math 5 grid cells (6 instances × 5 × 5 budgets) defines one lexicographic ε subproblem:
- maximize F1, the separation rank;
- then minimize `G = w2·F2 + w3·F3` with the Math 5 weights;
- subject to one candidate per role (unchanged domains), every pairwise WCAG and critical-separation conflict, F2 ≤ ε2 and F3 ≤ ε3.

| Method | Initialization | Search and stopping | Constraint handling |
| --- | --- | --- | --- |
| Exact MILP (reference) | none | Two-stage ε-constraint (Math 5), with the three cells above from §1 | Exact; certified |
| Random search | none | E = 10,000 uniform samples (one uniform candidate per role) | Infeasible samples are discarded and still count toward the budget |
| Local search | uniform random assignment | First-improvement 1-swap hill climbing with random neighbor order; random restart at a local optimum; stops at E = 10,000 evaluations | Searches on the penalty key `(V, −F1, G)` with `V = violated conflicts + budget excess / payoff range`; returns only the best fully feasible assignment |
| Greedy | none | Fixed role order; each role takes the candidate with the best partial key; no backtracking; one deterministic run (89 or 177 evaluations, for 8 or 16 candidates) | Partial key: conflicts with assigned roles, plus the budget excess of the partial cost and minimum remaining costs; may end infeasible |

- **Seeds:** the stochastic methods use 10 fixed seeds (0–9) with `random.Random(seed)`.
- **Evaluation budget:** counted in full-assignment evaluations, not wall time.
- **Verification:** each reported solution is re-verified independently. The run aborts if a baseline beats a certified optimum or claims feasibility in a proven-infeasible cell; neither happened.

## 3. Results

These cover the 108 certified subproblems: 105 from Math 5 plus 3 from §1. Values are mean ± standard deviation over runs that found a feasible solution, unless stated otherwise. The separation gap is the certified optimum minus the found value, in normalized ΔE00. "Optimal" means the run reached the certified optimum of both stages exactly.

| Method | Runs | Feasible | Optimal | Rank gap | Separation gap (max) | Fidelity ΔE00 | Modeled power (mW/pixel) | Runtime (s) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Exact MILP | 108 | 100% | 100% | 0 | 0 (0) | — | — | 0.201 mean per subproblem |
| Local search | 1080 | 98.6% | **47.1% of runs** (509 / 1080) | 19.8 ± 36.3 | 0.056 ± 0.086 (0.603) | 15.80 ± 10.17 | 5.11e-4 | 0.093 |
| Random search | 1080 | 68.6% | 0% | 267.6 ± 228.0 | 0.896 ± 0.415 (2.671) | 20.83 ± 9.26 | 7.56e-4 | 0.111 |
| Greedy | 108 | 74.1% | 0% | 178.7 ± 145.6 | 0.531 ± 0.211 (0.886) | 13.67 ± 6.84 | 2.86e-4 | 0.0012 |

**Best of 10 seeds per subproblem** (`results/summary_best_of_seeds.csv`):

| Method | Subproblems with a feasible best | Optimal best | Best separation gap, mean (max) |
| --- | --- | --- | --- |
| Local search | 108 / 108 | **86 / 108 (79.6% of subproblems)** | 0.015 (0.231) |
| Random search | 86 / 108 | 0 / 108 | 0.627 (1.961) |

**Per instance** (`results/summary_by_instance.csv`), local search optimal rate:

| Instance | Optimal rate |
| --- | --- |
| darkly-8 | 87.5% |
| darkly-16 | 61.9% |
| lux-8 | 51.2% |
| flatly-8 | 43.5% |
| flatly-16 | 15.3% |
| lux-16 | 12.9% |

With 16 candidates per role (16¹¹ assignments), the heuristics fall further behind.

**Proven-infeasible subproblems** (42 cells, 882 baseline runs): no baseline claimed a feasible solution. That is consistent, but heuristics cannot *prove* infeasibility; only the MILP does.

### Interpretation

- **Exact MILP:** the only method that certifies optimality, and the only one that proves infeasibility. Its mean runtime per subproblem (0.20 s; the maximum is the 4–5 s presolve-off re-solves) is comparable to a 10,000-evaluation heuristic run.
- **Local search:** the strongest baseline, and it often **matches** the exact optimum. Two different rates measure this:
  - **Per run:** 509 of 1,080 individual runs (47.1%) reached the certified optimum of both stages.
  - **Per subproblem, best of 10 seeds:** in 86 of 108 subproblems (79.6%), at least one of the 10 seeds reached it.
  - Its separation gaps are small (mean 0.056 per run, 0.015 for the best seed).
  - What it lacks is a certificate: a heuristic can't tell whether it has reached the optimum.
- **Random search:** often fails to find any feasible palette under the tight WCAG and critical-separation conflicts.
- **Greedy:** very fast but myopic. It ends infeasible in about a quarter of subproblems and never reaches the optimum.
- **Fidelity and power columns:** these are **not** a ranking. The subproblem is lexicographic (separation first), so a baseline that settles for lower separation can show lower fidelity deviation or modeled power without being better. Those columns describe the solutions found, and only under identical ε budgets.

## 4. Deliverables

| Path | Contents |
| --- | --- |
| `backends.py` | Configured HiGHS backends (presolve flag, exact coefficient reduction) for the existing solver's `backend=` hook |
| `common.py` | Loading of the Math 5 instances (rebuilt and checked byte-identical to the committed instances) |
| `resolve_uncertified.py` | Objective 1 |
| `math5_overlay.py` | Math 5 correction overlay. It first reproduces the committed fronts and the 24 selections, then applies the three certified cells. No solver is run. |
| `baselines.py` | Evaluator, random search, greedy and local search |
| `run_benchmark.py` | Objectives 2–3; raw and summary outputs |
| `make_figures.py` | Figures (PDF and PNG) |
| `benchmark_tests.py` | Tests |
| `results/` | `uncertified_resolution.json`, `math5_correction_overlay.{json,md}`, `baseline_runs.csv` (3,150 runs), `summary_by_instance.csv`, `summary_best_of_seeds.csv`, `infeasible_cell_check.json`, `baseline_meta.json` |
| `figures/` | `feasibility_and_optimality_rates`, `separation_gap_distribution`, `runtime_per_subproblem` |

**Reproduce** from the repository root:

```sh
PYTHONPATH=src .venv/bin/python -B -m benchmarks.resolve_uncertified        # about 2 min
PYTHONPATH=src .venv/bin/python -B -m benchmarks.math5_overlay              # seconds; no solver calls
PYTHONPATH=src .venv/bin/python -B -m benchmarks.run_benchmark              # about 5.5 min
MPLCONFIGDIR=.cache/phase1a/matplotlib .venv/bin/python -B benchmarks/make_figures.py
PYTHONPATH=src .venv/bin/python -B -m unittest benchmarks.benchmark_tests -v
```

## 5. Tests

`benchmark_tests.py`: **9 of 9 pass.** They cover:
- exactness of the coefficient reduction on every integer point of random models (cost, threshold and separation models);
- agreement of every backend configuration × formulation with the enumeration oracle;
- agreement of the evaluator with the oracle (objectives, feasibility, distinct violated conflicts);
- baselines returning only feasible solutions and never beating the oracle optimum;
- local search reaching the oracle optimum on small instances, and being reproducible by seed;
- greedy being deterministic;
- the stored resolution points being re-verified and the certified strategies agreeing;
- the benchmark outputs being consistent;
- the rebuilt Math 5 instances matching the committed ones.

The Math 5 regression suite (`triobjective.math5_tests`) still passes, 11 of 11.

## 6. Limitations

- **Unequal compute measures:** heuristics are budgeted in evaluations and the MILP in wall time, so runtimes are reported side by side, not as an equal-effort comparison.
- **Fixed budget and simple heuristics:** E = 10,000 is one fixed budget, and the heuristics are deliberately plain. Tuned metaheuristics such as NSGA-II remain out of scope.
- **Sampled references:** the references are the 5×5 sampled Math 5 subproblems, not a complete Pareto front.
- **Math 5 certificates:** the three cells are now certified in the overlay (§1). The fronts and selections are unchanged, and Math 5 itself was not modified.
- **Presolve dependence:** this is an empirical observation on these three cells, not a diagnosed solver defect. A presolve-off retry for uncertified cells is a suggestion for future runs; it was not applied to accepted artifacts.
