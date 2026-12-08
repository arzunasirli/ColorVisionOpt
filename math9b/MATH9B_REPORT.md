# Math 9B: CVD ablation, multi-severity robustness, binding, graph and discretization

**Status: PASS.** All four parts completed in **29.9 s of the strict 180 s budget**, including the optional K=16 extension.
- **Part A:** 90 lexicographic optimizations, all certified, and 288 cross-optimality checks, all passed.
- **Parts B and C:** 736 palettes and 360 perturbation evaluations, plus 18 certified reoptimizations.
- **Part D:** discretization comes from accepted Math 8 data with no new solves.

**Base:** accepted main (`f9ea314`), plus the accepted but uncommitted Math 9 CVD models (`math9/cvd_models.py`, used read-only). All new work is in `math9b/`; no accepted artifact was modified.

**What "robust" means here.** These results concern **mathematical robustness to modeling assumptions**: which simulated scenarios enter the objective, model severity, graph definition and discretization. They are not human, clinical or physical validation. CVD is simulated, ΔE00 between simulated colors is a proxy, and power is modeled historical Nexus One (PowerTutor) power.

## Scenario and configuration definitions (`core.py`)

**Ten scenarios:**
- normal;
- protan and deutan under Machado severity 100 (accepted), 80 and 50 (anomalous trichromacy);
- protan and deutan under Brettel dichromacy;
- tritan under the accepted Brettel projection.

Machado "tritanomaly" is not used.

| Configuration | Objective scenarios (worst case over edges × scenarios) |
| --- | --- |
| C1_normal | normal |
| C2_normal_redgreen | normal + Machado 100 protan and deutan |
| C3_accepted | C2 + Brettel tritan (the accepted Math 5 objective) |
| C4_extended | all ten scenarios |
| A0_normal_only_realistic (separate ablation) | normal objective **and** critical-floor constraints evaluated under normal vision only |

**Primary comparison (C1–C4):**
- identical accepted hard constraints: WCAG contrast plus critical floors under the C3 scenarios;
- identical candidate domains;
- **matched budgets** F2 ≤ F2(p) and F3 ≤ F3(p), taken from the accepted representative p (minimum deviation, balanced, maximum separation).

Under C3 the builder reproduces all six accepted instances exactly, including separation values and conflicts.

**Optimization:** the certified lexicographic box solve from Math 7 (maximize separation, then minimize fidelity, then minimize power), with a deadline cap and exact fallbacks.

**Independent verification of every palette:**
- encoded admissibility;
- full-precision separation equal to the certified rank;
- **cross-optimality:** no configuration's palette beats another configuration's certified optimum on that other configuration's own objective (288 of 288 checks pass);
- reduced-instance optimality checked against the exhaustive oracle (tests).

## A. Price of ignoring CVD (K = 8 and 16, three themes)

Medians over six instances; separation is normalized ΔE00 (×10 = raw ΔE00).

| Matched budgets | Configuration | Score under the accepted objective | Score under all 10 scenarios | Fidelity (weighted ΔE00) | Modeled power (mW per pixel) |
| --- | --- | --- | --- | --- | --- |
| Balanced | C1 normal only | 1.145 | 1.086 | 19.52 | 1.67e-4 |
| | C2 + red-green | 2.433 | 2.383 | 19.93 | 1.70e-4 |
| | C3 accepted | **2.604** | 2.500 | 20.43 | 1.70e-4 |
| | C4 extended | 2.566 | **2.500** | 19.42 | 1.70e-4 |
| Max. separation | C1 normal only | 1.327 | 1.226 | 19.63 | 1.83e-4 |
| | C2 + red-green | 2.241 | 2.239 | 21.02 | 6.28e-4 |
| | C3 accepted | **2.728** | 2.689 | 24.34 | 7.93e-4 |
| | C4 extended | 2.728 | **2.689** | 23.65 | 7.93e-4 |

**Loss from ignoring CVD:** the C3 optimum minus the C1 palette's score, both under the accepted objective.
- **Balanced budgets:** median **1.37** (0.71–1.96), about 14 raw ΔE00 or **55%** of attainable worst-case separation.
- **Maximum-separation budgets:** median **1.40** (1.22–1.73), **51%**.
- **Under the extended scenarios** the losses are similar: 1.35 and 1.37.
- **Why:** normal-only palettes look well separated to normal vision but collapse under simulated CVD.

**Loss from ignoring tritan** (C3 against C2, under C3): median 0.09 and 0.38, but up to **0.82** and **1.33**. Red-green robustness alone is not sufficient.

**Cost and benefit of multi-severity robustness (C4 against C3):**
- **Cost**, measured as accepted-objective score given up: median 0 and 0, at most 0.126 (balanced) and 0.075 (maximum separation).
- **Benefit**, measured as extended-objective score gained: median 0 and 0, at most 0.101 and 0.053.
- **Verdict:** in these instances the accepted objective is already nearly robust to severity and dichromat-model changes. The extended objective changes the result in only a minority of cases.

**Minimum-deviation budgets** are too tight to leave a choice: every configuration returns the same palette (difference 0). This is reported, not hidden.

**Trade-offs:** at matched budgets, the accepted configuration's palettes deviate more from the original than normal-only palettes, comparing C3 with C1 on the same instance. The median increase is 0.89 weighted ΔE00 for balanced budgets (range 0–2.45) and 3.67 for maximum-separation budgets (range 0.36–23.9). Both stay within the same fidelity budget. Where the maximum-separation budget allows, they also use more modeled power, because they choose lighter colors.

**Critical-separation violations** under the common ten-scenario evaluation: **none** for any configuration, including C1.

**Separate realistic ablation (A0):**
- It drops the CVD-specific critical floors, but in every case it returned the **same palettes as C1**, with **zero** critical violations even under the extended scenarios.
- Reason: at these budgets, maximizing normal-vision separation already places status colors more than 5 ΔE00 apart in every simulated scenario.
- **Conclusion:** the floors add no protection *in these runs*. The damage from ignoring CVD lies in the objective (the 51–55% separation loss), not in floor violations.

**Is severity 100 the worst case?** Not always. Over 90 palettes:
- **protan:** the lowest separation was under **Brettel** for 81 palettes and Machado 100 for 9;
- **deutan:** Machado 100 for 73, Brettel for 12, **Machado 50 for 4** and Machado 80 for 1.

## B. Scenario-binding analysis (C3 objective, 736 certified or accepted palettes)

**Palettes:** 6 originals, the 24 accepted representatives, 40 certified Math 5 front witnesses, and all 666 points of the complete Math 7 darkly-8 front.

**Rules:**
- **Ties:** a term is binding if its value is within 10⁻⁹ of the minimum. No palette had a tied minimum (every binding set has exactly one edge and scenario).
- **Objective binding versus constraint tightness:** these are reported separately. The minimum-slack thresholds were fixed in advance: a critical floor is tight below 0.5 ΔE00, and WCAG contrast is tight below 5% above the required ratio.

| Palette type | n | Tritan binding | Red-green-only score minus full score, median (max) | Critical floor tight | Contrast tight |
| --- | --- | --- | --- | --- | --- |
| Original | 6 | **67%** | 0.723 (0.764) | 0 | 6 (originals already fail WCAG) |
| Min. deviation | 6 | 67% | 0.723 (0.764) | 0 | 0 |
| Balanced | 6 | **0%** | 0 (0) | 0 | 1 |
| Max. separation | 6 | 17% | 0 (0.032) | 0 | 0 |
| Min. power | 6 | 17% | 0 (0.023) | 1 | 0 |
| Math 5 front witnesses | 40 | 25% | 0 (0.764) | 1 | 7 |
| Math 7 darkly-8 complete front | 666 | 39% | 0 (0.864) | 34 | 0 |

- **By theme:** tritan binds 39% of darkly palettes, 35% of flatly and 4% of lux. Lux is dominated by Machado protan (18 of 25).
- **Most frequent binding edges:** status-success-info (272), status-danger-warning (212) and status-success-warning (140), then danger-on-panel (53).
- **Tritan influence:**
  - for originals and minimum-deviation palettes, tritan alone sets the score, and red-green-only scoring overstates separation by about 0.72;
  - optimized balanced palettes are never tritan-limited;
  - across the complete darkly-8 front, tritan binds 39% of points, by up to 0.86.
- **Hard constraints:** the tightest critical-floor slack seen is 0.08 ΔE00 (on a darkly-8 front point). The tightest contrast contexts are chart ticks and the page subtitle.

## C. Graph sensitivity (deliberate perturbations, not measured uncertainty)

**Phase 2B already covered:** critical floor values (3 and 10 ΔE00), fidelity weights and the tritan model proxy.

**New here, predeclared:**
- removing each of the 11 edges, one at a time;
- making all edges critical (floor 5 on accent-on-panel edges);
- making no edges critical.

**Re-evaluation** (30 palettes × 13 perturbations):
- **Removing an edge** never lowers a score, and raises it only when the removed edge was binding (by at most 0.76).
- **All edges critical:** this makes **one accepted minimum-power palette infeasible** (an accent-on-panel pair below 5 ΔE00). Every optimized representative's score is unchanged.
- **No edges critical:** no score changes.
- **Originals** are infeasible under every graph, because they already violate WCAG; that is not an effect of the perturbation.

**Limited reoptimization** (K=8; balanced and maximum separation; binding-edge removal, all critical, none critical; 18 certified solves):
- **17 of 18 return the same palette.**
- **The exception** is flatly-8 maximum separation with its binding edge (info-on-panel) removed. The new palette scores 3.08 on the reduced graph but only **1.06** on the full graph, against the accepted 2.70. Dropping a binding edge lets the optimizer sacrifice exactly that pair, so **graph definition matters for binding edges**.

## D. Discretization (Math 8, matched constraints, certified optima)

Minimum fidelity deviation (weighted ΔE00) at matched separation and power requirements:

| Theme | S1: K8 → K64 | S2: K8 → K64 | S3: K8 → K64 |
| --- | --- | --- | --- |
| Flatly | 3.49 → 1.93 (−44.8%) | 7.94 → 3.79 (−52.2%) | 15.13 → 12.19 (−19.4%) |
| Darkly | 0.92 → 0.61 (−33.4%) | 3.16 → 2.44 (−22.9%) | 5.88 → 5.15 (−12.5%) |
| Lux | 1.93 → 1.71 (−11.5%) | 8.46 → 5.81 (−31.4%) | 17.75 → 14.05 (−20.8%) |

- **Monotone:** every sequence is nonincreasing, as nesting requires.
- **Diminishing returns:** improvements usually shrink. From K=32 to K=64 they are 2–12%, against up to 34% from K=8 to K=16.
- **Not uniform:** darkly S1 and lux S1 show no change at all until K=32 or K=64.
- **Scope:** these are improvements in the encoded discrete optimum only. **No continuous optimality or continuous discretization error bound is claimed.**

## Deliverables

| Path | Contents |
| --- | --- |
| `core.py` | Scenarios, configurations, instance builder, full-precision evaluation |
| `run_math9b.py` | Budgeted experiment |
| `make_figures.py` | Figures |
| `math9b_tests.py` | Tests |
| `results/a_price_of_ignoring_cvd.csv`, `a_optimality_crosschecks.csv` | Part A |
| `results/b_scenario_binding.csv` | Part B |
| `results/c_graph_perturbation_{evaluation,reoptimization}.csv` | Part C |
| `results/d_discretization.csv` | Part D |
| `results/meta.json` | Budget, stage timings, input hashes |
| `figures/price_of_ignoring_cvd.{pdf,png}`, `figures/discretization.{pdf,png}` | Figures |

**Reproduce:**

```sh
PYTHONPATH=src .venv/bin/python -B -m math9b.run_math9b
PYTHONPATH=src .venv/bin/python -B -m unittest math9b.math9b_tests -v
```

## Tests

`math9b_tests.py`: **7 of 7 pass.**
- **Builder:** reproduces the accepted instances under C3.
- **Scenarios:** consistent with the Math 9 models.
- **Constraint subsets:** the normal-only critical conflicts are a subset of the accepted ones.
- **Oracle:** the configured objectives (C1 and C4) match the exhaustive oracle on reduced real instances.
- **Part A:** fully certified and cross-checked.
- **Part B:** binding terms attain the minimum.
- **Part D:** monotonicity, plus the budget and input hashes.

## Limitations

- **Simulation only:** all CVD scenarios are simulation models. Agreement or disagreement between them is not evidence about real observers, and no human data was used.
- **Small coverage:** six instances (K=8 and 16) and three budget types. These are descriptive results, not statistical generalizations.
- **Matched budgets** come from the accepted representatives. Other budgets could show larger costs or benefits of multi-severity robustness.
- **Graph perturbations** are deliberate and predeclared, not estimates of uncertainty in the graph design. Reoptimization covered only K=8 and two representatives.
- **Discretization** is reported only in encoded objectives; no continuous bound is claimed.
