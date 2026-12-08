# Math 8: scalability and formulation benchmark

**Status: PASS.**
- **Instances:** K=32 and K=64 instances were generated and verified.
- **Benchmark:** 108 runs over K = 8, 16, 32 and 64, finished in **170.4 s of the strict 300 s budget**. There were no numerical failures and no unverified certificates.
- **Answer:** aggregation does **not** improve runtime scalability here. It strengthens the LP bound in every subproblem, but the pairwise threshold MILP is faster at K ≥ 32. Both threshold formulations scale far better than the marginal MILP.

**Base:** checkpoint `ca31bcd`. All new work is in `math8/`. Accepted K=8 and K=16 artifacts, and Codex's files (including `experiments/phase4b_nsga2/`), are unchanged.

**What the numbers are.** Power is **modeled** historical Nexus One (PowerTutor) power, and CVD separation comes from simulated vision. Neither is a measurement. Statements concern the encoded objectives.

## A. Extended instances (`instances.py`)

**Rule.**
- **Kept unchanged:** the accepted HSL-lightness candidate rule, together with its anchor list as a prefix.
- **Refinement:** each level appends the 0/100 endpoints if absent and the midpoints of consecutive sorted anchors. K=32 uses one level and K=64 two.
- **Colors:** produced and deduplicated exactly as before (byte rounding, stable order, original first).
- **No padding:** if fewer than K unique colors exist, the role keeps its actual count.
- **Unchanged structure:** graph topology, hard-constraint definitions, objective encodings, the Math 5 PowerTutor power encoding (Q = 10⁵) and the Phase 1C color-science functions.

| Instance | Unique candidates per role (min–max) | log₁₀(assignment space) | Hard conflicts | Distinct separation levels |
| --- | --- | --- | --- | --- |
| flatly/darkly/lux-8 (accepted) | 8 | 9.93 | 243–249 | — |
| flatly/darkly/lux-16 (accepted) | 16 | 13.25 | 996–1,015 | — |
| flatly-32 | 31–32 (background, panel, button-text: 31) | 16.52 | 3,866 | 9,180 |
| darkly-32 | 31–32 (button-text: 31) | 16.54 | 3,971 | 9,302 |
| lux-32 | 31–32 (background, panel, text-secondary, button-text: 31) | 16.50 | 3,884 | 9,180 |
| flatly/darkly/lux-64 | 61–64 (surface/text roles 61–62; accents 64) | 19.76–19.77 | 14,969–15,196 | 38,312–38,562 |

The shortfalls come from byte-rounding collisions in the lightness sweep, and for surface roles from the original color coinciding with an anchor color. Exact per-role counts are in `results/instances_report.json`.

**Verification:**
- **Nesting:** every role's first 16 colors equal the accepted K=16 domain.
- **Exact reproduction of the accepted K=16 instance** on that subdomain: fidelity and power coefficients, the power constant, separation values (via levels) and the full conflict set.
- **New candidates:** separation, fidelity and conflicts match an independent full-precision recomputation (`palette_metrics`) on 120 random assignments over K=32 candidates.
- **Determinism:** regenerating gives identical output.
- **Feasibility:** follows from nesting, since every accepted K=16 feasible assignment stays feasible. The benchmark also found certified feasible solutions at every K.

## B. Scalability benchmark (`run_benchmark.py`)

**Shared subproblem:** minimize F2 (fidelity) subject to the hard constraints, F1 ≥ rank(λ), and optionally F3 ≤ ε3. Here λ is a **normalized** worst-case separation threshold, so the same perceptual requirement applies at every K.
- **S1:** λ = 1.0, no power budget.
- **S2:** λ = 2.0 and F3 ≤ F3(original palette): an ε-constrained tri-objective subproblem.
- **S3:** λ = 2.0 and F3 ≤ ⌊F3(original)/2⌋: an ε-constrained tri-objective subproblem.

**Settings:**
- three themes × four K × three subproblems × three formulations;
- each run gets an LP relaxation and a MILP solve with identical HiGHS settings (presolve on, zero gaps);
- each call is limited to min(10 s, remaining budget);
- runs are sequential, with incremental JSONL checkpointing and progress printed after each instance;
- K=64 was attempted under the pre-stated rule: every K=32 threshold run finished, the process peak RSS was 858 MB, and budget remained.

**Verification of every incumbent:**
- an oracle evaluation of the encoded objectives and constraints;
- a full-precision recomputation of contrast, critical separation, the separation rank and the fidelity error bound.

**Agreement:** formulations agree on every certified value.

### Medians per K

| K | Formulation | Variables | Constraints | Nonzeros | Build (s) | LP gap to optimum | MILP time, median (max) | Certified (verified) | Uncertified |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 8 | marginal | 793 | 441–448 | 2.9k–3.0k | 0.004 | 0.635 | 0.126 (0.69) | 9/9 | 0 |
| 8 | pairwise | 88 | 307–488 | 0.7k–1.1k | 0.002 | 0.693 | 0.004 (0.01) | 9/9 | 0 |
| 8 | aggregated | 88 | 168–230 | 0.8k–1.2k | 0.007 | **0.042** | 0.005 (0.01) | 9/9 | 0 |
| 16 | marginal | 2,993 | 1,370–1,390 | 11k | 0.017 | 0.634 | 0.512 (2.80) | 9/9 | 0 |
| 16 | pairwise | 176 | 1,261–1,898 | 2.7k–4.1k | 0.011 | 0.786 | 0.014 (0.04) | 9/9 | 0 |
| 16 | aggregated | 176 | 361–456 | 2.9k–4.2k | 0.028 | **0.054** | 0.015 (0.03) | 9/9 | 0 |
| 32 | marginal | ≈11.5k | ≈4.6k | 42k–43k | 0.068 | 0.605 | 3.12 (10.06) | 6/9 | 3 FEASIBLE (timed out with a verified incumbent) |
| 32 | pairwise | ≈350 | 4,974–7,237 | 10k–15k | 0.047 | 0.769 | **0.039** (0.16) | 9/9 | 0 |
| 32 | aggregated | ≈350 | 746–921 | 10k–15k | 0.106 | **0.124** | 0.060 (0.61) | 9/9 | 0 |
| 64 | marginal | ≈45k | ≈16.5k | 164k–166k | 0.311 | 0.596 | 10.15 (10.24) | 3/9 | **5 TIMEOUT** (no incumbent), 1 FEASIBLE |
| 64 | pairwise | ≈690 | 19,474–28,700 | 40k–59k | 0.192 | 0.881 | **0.188** (2.08) | 9/9 | 0 |
| 64 | aggregated | ≈690 | 1,471–1,806 | 38k–55k | 0.414 | **0.231** | 0.387 (4.50) | 9/9 | 0 |

**Column notes:**
- **LP gap:** (optimum − LP value) / optimum, under the shared F2 objective, as the median over subproblems with a certified optimum.
- **Nodes:** branch-and-bound nodes were 0–1 for both threshold formulations at every K, against 0–102 for the marginal MILP. SciPy gives no node count for timed-out runs.

**Memory:**
- **Python model construction** (tracemalloc peak): ≤ 19.4 MB, for marginal at K=64.
- **Whole process** peak RSS: 858 MB. That is a process-wide high-water mark covering all runs, so per-formulation HiGHS memory was not measured separately.

**Statuses** were kept separate: 99 OPTIMAL, 4 FEASIBLE (verified, gap open at the limit), 5 TIMEOUT and 0 NUMERICAL_FAILURE, ERROR or NOT_RUN. Every subproblem was feasible, and no uncertified run was interpreted as infeasible.

### Paired aggregated against pairwise (same subproblem)

| K | Aggregated faster | Time ratio aggregated / pairwise, median (range) | Aggregated LP strictly stronger | Total MILP time (pairwise / aggregated / marginal) |
| --- | --- | --- | --- | --- |
| 8 | 1 of 9 | 1.12 (0.97–1.29) | 9 of 9 | 0.05 / 0.06 / 1.85 s |
| 16 | 4 of 9 | 1.12 (0.80–1.40) | 9 of 9 | 0.15 / 0.15 / 8.75 s |
| 32 | 1 of 9 | 1.57 (0.99–3.88) | 9 of 9 | 0.57 / 1.27 / 43.8 s |
| 64 | 0 of 9 | 2.09 (1.15–4.34) | 9 of 9 | 3.94 / 9.01 / 72.3 s (marginal capped by timeouts) |

## Does aggregation improve scalability?

**Runtime: no, in this benchmark. This is a negative result.**
- **Rows and bounds:** aggregation cuts the constraint count by 44–54% at K=8, 71–76% at K=16, 85–88% at K=32 and 92–94% at K=64. It also gives a much stronger LP relaxation. At K=64 the median LP gap is 0.23, against 0.88 for pairwise, and it is stronger in all 36 subproblems.
- **Nonzeros:** the matrix nonzero count is about the same, because aggregation merges rows rather than removing coefficients.
- **Runtime:** HiGHS already closes the pairwise model at the root node (0–1 nodes) at every K. The stronger bound therefore buys nothing, while the denser aggregated rows cost more per LP and presolve pass. The pairwise model was faster in 9 of 9 subproblems at K=64, by a median of 2.1×.
- **Scope:** this concerns these instances and this solver. Aggregation could matter where branch-and-bound must actually branch, for example under other solvers or presolve settings, or with harder budgets. That was not tested here.
- **Certification value:** aggregation has demonstrated value elsewhere. It certified a box that failed every other exact variant (Math 7 follow-up).

**Marginal MILP:** it scales clearly worse. At K=64 it has ≈45k variables, and median time reaches the 10 s limit. Certification falls from 9/9 at K ≤ 16 to 6/9 at K=32 and 3/9 at K=64.

## Deliverables

| Path | Contents |
| --- | --- |
| `instances.py` | Nested K=32 and K=64 generation with checks |
| `instances/*.json` | Six new instances, with levels and per-role hex domains |
| `run_benchmark.py` | Budgeted, checkpointed benchmark |
| `math8_tests.py` | Tests |
| `make_figures.py`, `figures/scalability.{pdf,svg}` | Vector figure |
| `results/instances_report.json` | Per-role unique counts, assignment space, conflicts, levels |
| `results/benchmark_runs.{jsonl,csv}`, `benchmark_meta.json`, `benchmark_log.txt` | Raw runs, budget and K=64 decision, progress log |

**Reproduce:**

```sh
PYTHONPATH=src .venv/bin/python -B -m math8.instances 32 64
PYTHONPATH=src .venv/bin/python -B -m math8.run_benchmark
PYTHONPATH=src .venv/bin/python -B -m unittest math8.math8_tests -v
```

## Tests

`math8_tests.py`: **4 of 4 pass.**
- **Extension:** nesting, determinism, no duplicates, exact agreement with the accepted K=16 instance.
- **New coefficients:** agreement with full-precision recomputation for K=32 candidates beyond 16.
- **Formulations:** all three ε-constrained formulations match the exhaustive oracle on small instances, including infeasible budgets.
- **Stored results:** budget, call limits, agreement between formulations, verification of every certificate, and no verified value better than a certified optimum.

## Limitations and blockers

- **Small test set:** each K has 9 subproblems from three themes, and the time limit is 10 s. These are not statistically general performance claims, and runtimes come from a single run on one M1 machine.
- **Memory:** per-solve HiGHS memory is not isolated; only the process high-water mark and Python model-construction peaks are reported.
- **One solver:** only HiGHS through SciPy was used, with presolve on. Conclusions about aggregation may differ for other solvers or settings.
- **Domain sizes:** K=32 and K=64 reach fewer than K unique colors for some roles, as reported. The nominal K is a target, not a guarantee.
- **Scientific scope:** no Pareto enumeration was done in this phase. Completeness and optimality concern the encoded objectives, separation is CVD-simulated, and power is a historical single-device model.
