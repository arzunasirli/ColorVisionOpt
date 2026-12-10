# Math 12: certified dynamic conflict-constraint generation

**Status: PASS (negative result).**
- **Correct:** the outer-loop constraint generation is proved (`PROOFS.md`) and validated exactly against an exhaustive oracle and the accepted formulation.
- **Not useful for runtime:** it gives **no meaningful runtime benefit**. The full pairwise MILP certifies all 27 benchmark subproblems in a median of 0.02–0.25 s. Dynamic generation needs far more MILP calls, has heavy runtime tails, and fails to certify 11 runs within the 15 s budget.
- **Its only clear advantage** is a 10–20× smaller peak model, which is not a runtime advantage.

**Base:** Math 11 was committed first, as `631e8d9` (`math11/` only, pushed and in sync). All new work is in `math12/`; accepted phases and Codex's files are unchanged.

**Scope.** This is a problem-specific application of established outer-loop row generation. SciPy offers no lazy-constraint callback, so the loop re-solves rebuilt models. No new algorithm is claimed. Results concern encoded objectives under simulated CVD and a historical single-device power model.

## 1. Method (`cg.py`; proofs in `PROOFS.md`)

**Subproblem** (Math 8): minimize F2 subject to F1 ≥ λ, F3 ≤ ε₃ and all conflicts. The conflicts are hard WCAG and critical-separation pairs plus threshold pairs with D < λ.

**Loop:**
1. **Start** from the predeclared **empty conflict subset**: assignment and budget rows only.
2. **Solve** the restricted model.
3. **Check** the incumbent by direct lookup against the **complete** original conflict set, independent of the model's rows.
4. **Add rows** for every violated conflict:
   - **Variant A:** the violated pairwise rows.
   - **Variant B:** the aggregated rows x_ic + Σ_{d∈N_ij(c)} x_jd ≤ 1, in both directions, for each violated pair.
5. **Stop** when the incumbent satisfies every conflict:
   - it is **certified optimal** only if the restricted solve's dual bound closes the gap and full-precision verification passes;
   - if a restricted model is proven infeasible, the original problem is certified infeasible.

**Proved:**
- added rows are valid (aggregated rows via Math 7 Proposition 1);
- restricted models give valid lower bounds;
- global optimality and infeasibility certification hold;
- termination is finite (each iteration adds a new violated row, and there are finitely many);
- deadline-safe behavior: no incumbent violating an omitted row is ever certified, and no uncertified result is reported as infeasible.

## 2. Validation

- **Synthetic (exhaustive):** 30 instances × 3 levels × 2 budgets × both variants match the oracle exactly, with every returned assignment among the true optima.
  - The predeclared adversarial cases all occur: a first restricted optimum that is infeasible in the original, several omitted rows violated in one iteration, infeasible originals, and multiple optimal assignments.
  - A development check of 480 runs also matched.
- **Row validity:** aggregated rows are satisfied by every original-feasible integer point.
- **Independent check:** the violation check agrees with the oracle's feasibility and threshold evaluation on every assignment.
- **Deadline:** an expired deadline returns UNKNOWN with no incumbent.
- **Reduced real instances** (flatly, darkly, lux, 3 candidates per role; three level/budget settings): both variants match the oracle.
- **Benchmark agreement:** every certified value agrees across all four formulations and with the Math 8 certified optimum for the same subproblem.

## 3. Benchmark (predeclared; strict 300 s, used 245.8 s)

**Settings:**
- **Instances and subproblems:** the Math 8 instances; K=32 and K=64 primary, K=16 control. Three themes × subproblems S1–S3, for 27 subproblems.
- **Formulations:** full pairwise, full aggregated, dynamic A and dynamic B.
- **Solver settings:** identical HiGHS settings (presolve on, zero gaps); per-call limit 10 s.
- **Budget:** per (subproblem, formulation) 15 s end to end, including model building, every rebuild and re-solve, and constraint checking.
- **Execution:** sequential, with incremental JSONL checkpoints.

| K | Formulation | Certified | End-to-end median (max) | Total end-to-end | MILP calls, median (max) | Rows: initial → final (median) | Peak nonzeros (median) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 16 | full pairwise | 9/9 | 0.020 (0.04) s | 0.2 s | 1 | 1,763 | 3,854 |
| 16 | full aggregated | 9/9 | 0.023 (0.06) s | 0.3 s | 1 | 440 | 3,982 |
| 16 | dynamic A | 7/9 | 0.21 (15.0) s | 40.7 s | 29 (128) | 12 → 94 | 516 |
| 16 | dynamic B | 9/9 | 0.039 (1.41) s | 2.5 s | 5 (19) | 12 → 42 | 641 |
| 32 | full pairwise | 9/9 | 0.066 (1.54) s | 2.2 s | 1 | 6,814 | 14,302 |
| 32 | full aggregated | 9/9 | 0.089 (0.65) s | 1.5 s | 1 | 883 | 13,935 |
| 32 | dynamic A | 6/9 | 1.65 (15.0) s | 50.6 s | 55 (205) | 12 → 188 | 1,054 |
| 32 | dynamic B | 9/9 | 0.13 (11.2) s | 17.5 s | 6 (34) | 12 → 56 | 1,403 |
| 64 | full pairwise | 9/9 | 0.25 (1.75) s | 3.9 s | 1 | 26,826 | 55,006 |
| 64 | full aggregated | 9/9 | 0.37 (3.91) s | 8.8 s | 1 | 1,743 | 51,787 |
| 64 | dynamic A | 5/9 | 6.16 (15.0) s | 73.8 s | 153 (211) | 12 → 616 | 2,588 |
| 64 | dynamic B | 7/9 | 0.24 (15.3) s | 42.8 s | 11 (47) | 12 → 90 | 3,711 |

**Paired comparison against the full pairwise MILP** (end-to-end time on the same subproblem, certified runs only):

| K | Dynamic A: faster / median ratio | Dynamic B: faster / median ratio (range) | Full aggregated: faster / median ratio |
| --- | --- | --- | --- |
| 16 | 0 of 7 / 7.7× | 3 of 9 / 2.3× (0.84–32×) | 1 of 9 / 1.2× |
| 32 | 1 of 6 / 8.9× | 3 of 9 / 2.5× (0.02–64×) | 1 of 9 / 1.7× |
| 64 | 1 of 5 / 5.4× | **5 of 7 / 0.90×** (0.36–43×) | 1 of 9 / 2.2× |

**Uncertified runs:** 11, all dynamic (9 A, 2 B), and **all UNKNOWN at the 15 s deadline**. None were numerical failures. They are concentrated in S2 and S3, the power-budgeted subproblems, where each restricted MILP is harder and many iterations are needed.

**Accounting:**
- **Constraint checking is negligible:** ≤ 0.023 s in total per K.
- **Repeated MILP solves dominate:** solver time is over 98% of dynamic runtime.
- **Budget overruns:** one dynamic B run took 15.34 s, because a final call overran the remaining budget slightly.
- **Warm-up outlier:** the 1.54 s flatly-32 S1 full-pairwise run is the first solve of the benchmark.

## 4. Conclusion

**Dynamic generation does not pay off here:**
- **Variant A** is clearly worse: 5–9× slower in median and 9 timeouts.
- **Variant B** is competitive only in median at K=64 (ratio 0.90, faster on 5 of 7 certified subproblems). It has extreme tails, up to 43× slower, and 2 timeouts. Its total K=64 time is 42.8 s against 3.9 s for the full pairwise model.
- **Why:** HiGHS presolve already solves the full pairwise model at or near the root, so starting from no conflicts mostly buys many re-solves.
- **Model size:** the smaller peak model (10–20× fewer nonzeros) could matter only under much tighter memory than this benchmark needed. At K=64 the full model has ≈55,000 nonzeros, and Math 8 measured an 858 MB process peak.

As instructed, the negative result is reported and no further tuning was attempted.

## Deliverables

| Path | Contents |
| --- | --- |
| `PROOFS.md` | Formulation, proofs and predeclared settings |
| `cg.py` | Constraint-generation loop |
| `run_benchmark.py` | Benchmark |
| `math12_tests.py` | Tests |
| `make_figure.py`, `figures/constraint_generation.{pdf,svg}` | Comparison figure |
| `results/runs.jsonl`, `runs.csv`, `meta.json`, `run_log.txt` | Raw results |

**Reproduce:**

```sh
PYTHONPATH=src .venv/bin/python -B -m math12.run_benchmark
PYTHONPATH=src .venv/bin/python -B -m unittest math12.math12_tests -v
MPLCONFIGDIR=.cache/phase1a/matplotlib .venv/bin/python -B math12/make_figure.py
```

## Tests

`math12_tests.py`: **6 of 6 pass.**
- both variants match the oracle, with all adversarial cases present;
- aggregated rows are valid on every original-feasible point;
- an expired deadline never certifies;
- the violation check matches the oracle;
- reduced real instances match the oracle;
- stored certified values agree across formulations and with Math 8, within budget.

## Limitations

- **One solver:** only HiGHS through SciPy, without callbacks. A callback-based lazy-constraint implementation in another solver could behave differently; that was not tested.
- **One starting subset:** only the empty conflict subset was used, as predeclared. Other initial subsets, such as hard conflicts only, were not tried, to avoid post-hoc tuning.
- **Single runs:** timings are from one run on one M1 machine, with 9 subproblems per K.
