# Math 5: three-objective optimization (historical PowerTutor Nexus One model)

**Label every result:** *modeled historical HTC Nexus One content-dependent display power (PowerTutor, commit 6ba2d63f)*. The power values are model outputs, not measurements. They support no claim of real energy or battery savings, and none about modern OLED accuracy. Complete Pareto coverage is not claimed.

## Commands

From the repository root:

```sh
PYTHONPATH=src .venv/bin/python -B -m triobjective.run_math5        # about 42 s on the M1
python3 -B triobjective/summarize_math5.py
PYTHONPATH=src .venv/bin/python -B -m unittest triobjective.math5_tests -v
```

## What was reused (read-only)

- **`experiments/run_phase2a.py`:** `load_cases` loads the six corrected Phase 1C instances and checks their rank encodings. `validate` independently re-checks separation, fidelity and the hard constraints at full precision.
- **`solver_prototype/milp_prototype.py`:** the payoff table and two-stage ε-constraint. The grid uses threshold search; the payoff table is cross-checked with the marginal MILP.
- **`oled_model/powertutor_model.py` (Math 4C):** the PowerTutor Nexus One model, with brightness s = 255.

## Encoding

| Objective | Encoding | Unit |
| --- | --- | --- |
| F1 (max) | Exact separation rank, unchanged | Rank over distinct normalized ΔE00 values |
| F2 (min) | Existing fidelity encoding, unchanged | 10^6 per weighted ΔE00 |
| F3 (min) | `sum_i round(Q·alpha_i·s·u(c_i)/p_ref) + round(Q·H/p_ref)` | Q = 10^5 units of p_ref = 3.10868e-3 mW/pixel |

- **Power coefficients:** they replace the zero placeholders. Per-candidate values run from 0 to 50,278 (the background role at white). Each theme's blended constant is 532–998.
- **Rounding:** the bound is 1.87e-7 mW/pixel.
- **Instances:** the generated three-objective instances are in `instances/`. Their roles, fidelity, edges and conflicts are byte-identical to Phase 1C (tested).

## Sampling

1. Compute the three lexicographic payoff endpoints with the orders (1,2,3), (2,1,3) and (3,1,2). All 18 are certified by threshold search and agree with the marginal-MILP cross-check.
2. Lay a 5×5 grid of budgets on F2 and F3, evenly spaced in integers between the payoff extremes.
3. In each cell, maximize F1, then minimize `G = R3·F2 + R2·F3` subject to F1 ≥ z*.
4. Verify every assignment independently, deduplicate by encoded vector, and remove dominated vectors.

## Certification versus full render

- **Certified** means Pareto-optimal for the *encoded* model: both ε stages, or all lexicographic steps, are OPTIMAL.
- **Full-render power** of the selected palettes is still pending. `results/math5_selected_palettes.json` is exported for Phase 2B to render.
- **Resolution:** for unrendered palettes, modeled power differences below `2·(beta·p_ref + rounding)` = 1.12e-4 mW/pixel are **not resolvably ordered**. The summary flags each such pair.

## Selection rules

| Representative | Rule |
| --- | --- |
| minimum_power | Payoff row (3,1,2): min F3, then max F1, then min F2 |
| maximum_separation | Payoff row (1,2,3) |
| minimum_deviation | Payoff row (2,1,3) |
| balanced | Certified front point nearest the ideal point. Uses unrounded normalized separation, weighted ΔE00 and modeled mW/pixel, each scaled by its range over certified front points; ties broken by encoded vector. |

## Outputs

`results/math5_results.json` holds the full record:
- payoff rows and their cross-check;
- every grid cell, with status, stage bounds, gaps, call counts, raw solver statuses, runtime and notes;
- the fronts, the representatives and the Phase 2A comparison;
- the secondary lookup-table check.

The other outputs are `results/math5_summary.md` and `results/math5_selected_palettes.json`.

## Limitations

- **Numerical issues in HiGHS:** 3 of 150 cells are uncertified.
  - In darkly-16, one threshold solve returned a solution with an empty role. It was rejected as `NUMERICAL_FAILURE`, so stage 1 is bounded at ranks [131, 161].
  - In lux-16, two stage-2 solves reported optimal with a dual bound that contradicts the verified incumbent.
  - The Math 3B safeguards refused to certify all three; none of them contributes an uncertified front point.
  - The likely cause is the stage-2 weight scale: (R3, R2) ≈ (9e4, 4e7), so objective coefficients reach about 1e12.
- **Small grid:** a 5×5 grid samples the front sparsely, and the fronts have 4–9 points.
- **Model scope:** power is a historical single-device model.
- **Approximation:** the area-weighted approximation holds blended pixels at the original render. Ordering is resolvable only above the stated bound until the palettes are rendered.
- **Lookup-table experiment not run:** in all six instances, five roles have no candidate among the 29 published colors, so it is structurally infeasible on the existing domains. Constraints were not relaxed, and new lookup-table domains would need new candidate generation, which is out of scope.
