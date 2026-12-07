# MILP solver prototype (Math 3)

A minimal prototype of the exact methods in [`references/MATHEMATICAL_FORMULATION.md`](../references/MATHEMATICAL_FORMULATION.md). It uses `scipy.optimize.milp` (HiGHS) and is cross-checked against the enumeration oracle in [`verification/`](../verification/README.md). It is a prototype, not the production package. It does not implement CVD simulation, WCAG, rendering or OLED formulas; every table is an input. All fixtures are synthetic.

| File | Contents |
| --- | --- |
| `milp_prototype.py` | Model builders, SciPy backend, status and gap handling, ε-constraint, payoff table, command-line tool |
| `prototype_tests.py` | Tests (`unittest`); the SciPy tests are skipped when SciPy is missing |

## Requirements and tests

- Python 3.10 or later.
- SciPy (the project lock pins `scipy==1.15.3`) only for real solves. SciPy is imported only inside `scipy_backend`.
- The oracle is loaded read-only from `../verification/enumeration_oracle.py`.

From the repository root:

```sh
python -B -m unittest discover -s solver_prototype -p "prototype_tests.py" -v
python -B solver_prototype/milp_prototype.py verification/fixtures/tie_instance.json --method threshold
```

## Input

The input is the oracle's JSON contract (integer tables), parsed by the oracle's own parser. Budgets `eps2` and `eps3` and the weights `w2` and `w3` are integers.

## Formulations

- **Shared rows:**
  - one candidate per role;
  - each conflict tuple bounded by its size minus 1;
  - `F2 <= eps2`;
  - `F3 - power_constant <= eps3 - power_constant`.
- **Marginal MILP** (`maximize_separation_marginal`):
  - binary `x`, plus continuous `y` in [0, 1] for each edge (and each pair-power pair when F3 enters);
  - row and column marginals;
  - `z <= sum D y` per edge, maximizing `z`;
  - `z` is bounded by the smallest and largest table value.
- **Threshold search** (`maximize_separation_threshold`):
  - at level λ, forbid `x_ia + x_jb <= 1` for every edge entry below λ;
  - binary search over the distinct table values not above `min_e max D_e`;
  - a verified solution raises the lower bound to its evaluated F1;
  - `INFEASIBLE` lowers the upper bound;
  - `UNKNOWN`, `ERROR` or `NUMERICAL_FAILURE` stops the search, and `[L, U]` is reported.
- **Stage 2** (`minimize_cost`): minimize `G = w2*F2 + w3*F3` subject to the budgets and threshold conflicts for `F1 >= z`. This is used for both methods.
- **`epsilon_constraint`:** returns `certified=True` only if both stages are `OPTIMAL`.
- **`payoff_table` and `range_weights`:** use the oracle's orders `(1,2,3)`, `(2,1,3)` and `(3,1,2)`, and weights `(w2, w3) = (R3, R2)` with a zero range replaced by 1.

## Status, bounds and gaps

| Status | Condition |
| --- | --- |
| `OPTIMAL` | Verified incumbent and a bound that closes the integer gap |
| `FEASIBLE` | Verified incumbent; gap open, or the search stopped early |
| `INFEASIBLE` | Proven by the solver (raw status 2), or the lowest separation level is infeasible |
| `UNKNOWN` | No incumbent, no proof: a limit was reached or the time budget was exhausted |
| `ERROR` | Exception, unbounded or other status, or an optimal status without a vector |
| `NUMERICAL_FAILURE` | A selected `x` is more than `1e-6` from 0 or 1, a role does not have exactly one candidate, or the rounded assignment violates a model constraint |

How each solve is handled:
- **Verification:** every returned `x` is decoded and checked, and its objectives are re-evaluated from the tables. Solver objective values are only compared and noted, never reported.
- **Bounds:** HiGHS `mip_dual_bound` is rounded with a `1e-6` guard. For the separation objective it is snapped down to the largest separation level at or below it. A bound contradicting a verified incumbent is ignored and noted.
- **Fallback bounds:** `min_e max D_e` for separation and the sum of per-role minima for cost.
- **Gaps:** `gap_abs` is computed on the integer objective, and `gap_rel = gap_abs / max(|reference|, 1)`. The reference is the upper bound U when maximizing and the incumbent when minimizing.
- **Time limit:** `time_limit` is a total for the whole call, not per solve.

Robustness rules (Math 3B):
- A solution vector with any NaN or ±inf entry is `NUMERICAL_FAILURE`.
- Non-finite solver bounds or objective values are discarded and noted.
- In threshold search, a verified solution that refutes an earlier `INFEASIBLE` level stops the search. All solver infeasibility results are then discarded, so the upper bound falls back to the static bound.
- An `INFEASIBLE` result in a later lexicographic step or in stage 2 contradicts the previous step's verified incumbent:
  - a payoff row becomes `ERROR`;
  - an ε-constraint result keeps the stage-1 incumbent as `FEASIBLE`, uncertified.

## Solver settings (verified against SciPy 1.15.3, bundled HiGHS 1.8.0)

`scipy.optimize.milp` recognizes `disp`, `presolve`, `time_limit`, `node_limit` and `mip_rel_gap`, and passes any other option to HiGHS verbatim with a `RuntimeWarning`. The prototype sets the following options:

| Option | Value | HiGHS default |
| --- | --- | --- |
| `mip_rel_gap` | 0 | 1e-4 |
| `mip_abs_gap` (verbatim) | 0 | 1e-6 |
| `mip_feasibility_tolerance` (verbatim) | 1e-6 | 1e-6 |
| `primal_feasibility_tolerance` (verbatim) | 1e-7 | 1e-7 |

Only SciPy's verbatim-option notice is suppressed. A test checks each option name with HiGHS's `getOptionValue`.

SciPy maps HiGHS `kModelError` (2) and `kInfeasible` (8) both to status 2. The prototype accepts status 2 as an infeasibility proof only when the message shows HiGHS status 8; otherwise it is `ERROR`.

## Measured runtime (Apple M1, 8 GB; median of 5 runs)

Synthetic instance: 6 roles × 10 candidates (10^6 assignments), 9 edges, 1 pair-power term and 1 conflict. Each run is one ε-constraint call with weights (1, 1) and no budgets.

| Method | Median (range) | Solves | Result |
| --- | --- | --- | --- |
| Oracle enumeration | 5.08 s (5.07–5.12) | — | z* = 4, G* = 14 |
| Threshold search + stage 2 | 0.024 s (0.024–0.041) | 4 + 1 | matches oracle, certified |
| Marginal MILP + stage 2 | 1.37 s (1.24–1.58) | 1 + 1 | matches oracle, certified |

Pinning `mip_abs_gap = 0` made no measurable difference: 0.025 s and 1.30 s with HiGHS defaults.

## Limitations

- Only one optimal assignment is returned per solve. Ties are checked against the oracle's tied set.
- The marginal model has `|E| K^2` continuous variables. The threshold conflicts add up to `|E| K^2` rows per level.
- In the time-limit probes, the marginal model returned only the static bound, and wall-clock time exceeded very short limits; a 0.02 s limit took about 0.1 s.
- The runtimes come from one synthetic instance. They are not a benchmark of real interface graphs.
