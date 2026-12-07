# Mathematical formulation (Math 1)

Status: specification only. Nothing here has been implemented or tested, and no experimental result or literature claim is made. Symbols for unverified scientific parameters stay symbolic until their sources are checked. Numbers marked *numerical* are computing conventions, not scientific findings.

## 1. Sets and parameters

| Symbol | Meaning |
| --- | --- |
| `V`, `n = |V|` | semantic color roles |
| `C_i`, `K = max |C_i|` | finite candidate set of role `i`; role restrictions are encoded here |
| `S = {N, P, D, T}` | normal vision, protan, deutan and tritan scenarios |
| `E` (nonempty) | unordered role pairs scored for separation, each listed once with `i < j` |
| `E_cr` | critical pairs |
| `E_W` | contrast contexts (foreground, background, and any other role affecting their rendered colors) |
| `Phi_s` | color transform for scenario `s`; `Phi_N` is the identity. Model and severity for P, D, T: unverified |
| `Delta(·,·)` | perceptual distance. CIEDE2000 is the proposed choice, pending verification |
| `d_ab^s` | `Delta(Phi_s(a), Phi_s(b))`, precomputed |
| `r_ij > 0` | required separation of edge `(i,j)`, used for normalization |
| `tau_ij >= 0` | hard separation floor of a critical pair |
| `rho_e` | required contrast ratio of context `e` |
| `o_i` | original color of role `i` |
| `pi_i >= 0`, `sum pi_i = 1` | fidelity weights |

**Decision variables:** `x_ia in {0,1}`, equal to 1 when role `i` receives color `a in C_i`.

## 2. Objectives

### 2.1 Normalized worst-case separation (maximize)

```
delta_ij^ab = min_{s in S} d_ab^s / r_ij
f1(x)       = min_{(i,j) in E}  sum_a sum_b  delta_ij^ab x_ia x_jb
```

All four scenarios are included. Division by `r_ij` makes a more demanding edge more binding. `f1 >= 1` means every scored edge meets its requirement in every scenario.

For `(i,j)` in both `E` and `E_cr`, `tau_ij` is a hard floor on the unnormalized distance, while `r_ij` only scales the objective.

### 2.2 Fidelity deviation (minimize)

```
f2(x) = sum_i pi_i sum_a Delta(a, o_i) x_ia
```

`f2` is evaluated under normal vision.

### 2.3 Modeled OLED power (minimize)

`f3` is the modeled **average per-pixel power** of the analyzed render. See Section 3.

```
f3(x) = (1/M) [ H + sum_i sum_a h_ia x_ia + sum_{i<j} sum_a sum_b q_ij^ab x_ia x_jb ]
```

`H` is the assignment-independent cost, `h_ia` the cost of pixels that depend only on role `i`, and `q_ij^ab` the cost of pixels blending roles `i` and `j`. All are precomputed sums of per-pixel costs.

## 3. OLED model

### 3.1 Cost source

Per-pixel cost `p(c)` comes from exactly one declared source per experiment:

1. **Verified device-specific model.** Use the published functional form, input encoding, units and coefficients. A linear-channel form, `p(c) = kappa_R R_lin + kappa_G G_lin + kappa_B B_lin`, is only an example; the `kappa` values stay symbolic until verified.
2. **Published discrete color-power lookup table (LUT).** `p(c)` is defined only for listed colors under the stated panel and operating conditions.

LUT rules:

- Do not extrapolate. Do not interpolate or map to the nearest color unless the source itself defines and validates that rule, and then only inside its stated domain.
- If the table reports full-screen power for solid colors, dividing by the panel pixel count assumes spatial additivity and requires any static term to be handled as the source describes. Record this assumption.
- A candidate whose required cost is unlisted is removed from the candidate set of every method in that three-objective experiment. Report the removals.
- An original palette with an unlisted required color has `f3 = unavailable`. Its feasibility, `f1` and `f2` are still reported.

If neither source is verified, `f3` is unresolved. A surrogate, if used, must be named as such, with its own units.

### 3.2 Pixel classes

Partition all `M` pixels of the render into disjoint classes whose counts sum to `M`.

| Class | Definition | Treatment |
| --- | --- | --- |
| Solid role | exactly the color of one role `i` | adds `p(a)` to `h_ia` |
| Fixed | known color unaffected by assignment (for example, images) | adds `p(observed)` to `H` |
| Blended, one role | role composited with fixed content (alpha, anti-aliasing) | recompose for each candidate; add to `h_ia` |
| Blended, two roles | composite depends on two roles | recompose for each candidate pair; add to `q_ij^ab` |
| Blended, three or more roles, or unrecoverable composite | cannot be recomposed in this model | **approximation:** hold at observed color, add to `H`, report the fraction |
| Unmapped | no verified role or fixed source | **assumption:** hold at observed color, add to `H`, report the fraction |

Set an acceptable limit `u_max` on the combined fraction of the last two classes before experiments. Above it, treat the mapping as inadequate.

If a LUT lacks the color of an assignment-independent pixel, only **partial power over covered pixels** can be reported, with the coverage fraction. Palette differences are then meaningful under additivity, but whole-screen values and percentage savings are not. An unlisted assignment-dependent composite follows the candidate-removal rule (for a pair, forbid that pair). It must not be moved into `H`.

Role coverage is assumed unchanged by recoloring. For several screens or states `t`, use declared weights `omega_t` summing to 1 on the average per-pixel values.

### 3.3 Power and energy

| Quantity | Definition | Unit |
| --- | --- | --- |
| Average pixel power | `f3(x)` | W per pixel |
| Total display power | `P_disp = P_static + N_panel * f3(x)` | W |
| Energy | `E = sum_t P_disp(t) * dt_t` | J or Wh |

`P_disp` as written requires the analyzed render to represent the whole panel; otherwise content outside it must be modeled. `P_static` (symbolic) and any brightness or load dependence come from the source. Energy requires a declared duration and usage profile. A relative change in `f3` is not the same as a relative change in `P_disp` or in device battery life.

## 4. Hard constraints

**One color per role:** `sum_{a in C_i} x_ia = 1` for all `i`.

**Critical separation:**

```
x_ia + x_jb <= 1   for (i,j) in E_cr with min_{s in S} d_ab^s < tau_ij
```

**Contrast:** relative luminance `Y = l_R R_lin + l_G G_lin + l_B B_lin` and ratio `CR = (Y_max + y_0) / (Y_min + y_0)`. The linearization function, `l_R, l_G, l_B`, `y_0` and `rho_e` are to be filled from the verified WCAG specification. For a pair context:

```
x_ia + x_jb <= 1   for (i,j) in E_W with CR(a,b) < rho_ij
```

Use rendered composite colors. If a context depends on more than two roles, forbid each failing tuple with `sum (its x variables) <= tuple size - 1`.

**Role restrictions:** enforced by the domains `C_i`. A locked role has `|C_i| = 1`.

## 5. Numerical conventions

All methods read the same precomputed tables. The following choices are *numerical*.

**Integer objective tables.** With `Q = 10^4`:

```
D_ij^ab = floor(Q * delta_ij^ab)
F2(x)   = sum_i sum_a round(Q * pi_i * Delta(a,o_i)) x_ia
F3(x)   = same expression as f3 with each H, h_ia, q_ij^ab replaced by round(Q * value / (M * p_ref))
F1(x)   = min_{(i,j) in E} D_ij^ab of the chosen colors
```

`p_ref > 0` is a fixed scale recorded with the instance (for example, the largest listed per-pixel cost). **Optimality, dominance and budgets are defined on `F1, F2, F3`.** Also report unrounded `f1, f2, f3`. Differences below the rounding resolution are not meaningful.

**Hard thresholds.** Critical and contrast tests use unrounded double-precision values with no slack and no display rounding. Equality passes.

**Solver tolerances.** Integrality and primal feasibility tolerance at most `1e-6`; absolute and relative MIP gap targets 0. Accept a solution only after:

1. every `x_ia` is within `1e-6` of 0 or 1 and is rounded; and
2. the shared evaluator (Section 9) confirms all constraints and recomputes `F1, F2, F3` exactly.

A rejected solution gives status `NUMERICAL_FAILURE`. Solver-reported objective values are never used as results.

## 6. Exact formulations

Both formulations are retained and must agree.

### 6.1 Marginal-variable MILP

For `(i,j) in E` and any pair with a nonzero `q` term, add `y_ij^ab >= 0`:

```
sum_b y_ij^ab = x_ia                     for all a in C_i
sum_a y_ij^ab = x_jb                     for all b in C_j
z <= sum_a sum_b D_ij^ab y_ij^ab         for all (i,j) in E
maximize z
```

subject also to Section 4. For binary `x`, the marginals force `y_ij^ab = x_ia x_jb`, so `y` stays continuous and the model is exact. Pairwise power is linear as `q_ij^ab y_ij^ab`.

### 6.2 Threshold feasibility

Let `Lambda` be the sorted distinct values of `D_ij^ab`. For `lambda in Lambda`, add

```
x_ia + x_jb <= 1   for (i,j) in E with D_ij^ab < lambda
```

to the hard constraints. `F1(x) >= lambda` if and only if these hold, so the optimum `z*` is the largest feasible level, found by binary search. This needs no `y` unless pairwise power terms enter a budget or objective, in which case add Section 6.1's `y` for those pairs only.

## 7. Solver status, bounds and gaps

| Normalized status | Meaning | Handling |
| --- | --- | --- |
| `OPTIMAL` | incumbent verified and bound closes the gap | certified |
| `FEASIBLE` | verified incumbent, optimality unproved (for example, time limit) | report incumbent, bound, gap |
| `INFEASIBLE` | solver proved no solution exists | report; never relax silently |
| `UNKNOWN` | no incumbent and no proof | report bound if any; **not** infeasibility |
| `ERROR` / `NUMERICAL_FAILURE` | crash, unexpected status (including unbounded), or rejected solution | exclude from results; investigate |

Record the raw solver status, solver and version, options, time limit and runtime.

**Binary search.** A verified solution at `lambda` raises the lower bound to its `F1`. `INFEASIBLE` lowers the upper bound to the largest level below `lambda`. `UNKNOWN` or an error changes neither: stop, or retry with more time, and report `[L, U]`. The result is `OPTIMAL` only when `L = U`. If the lowest level is proven infeasible, the hard constraints plus budgets are infeasible.

**Bounds and gaps.** A valid initial separation upper bound is `min_{(i,j) in E} max_{a,b} D_ij^ab`.

```
Maximization (stage 1):  L = incumbent F1, U = largest level not above the solver bound
    gap_abs = U - L,        gap_rel = gap_abs / max(|U|, 1)
Minimization (stage 2):  U = incumbent value, L = solver bound rounded up to an integer
    gap_abs = U - L,        gap_rel = gap_abs / max(|U|, 1)
```

Round MILP bounds with a `1e-6` guard so floating-point noise does not cross an integer. Gaps are undefined (null) without an incumbent. Each gap belongs to one scalar subproblem and says nothing about completeness of the Pareto front.

**Infeasible instances.** Report which constraint family first causes infeasibility when families are added in the order domains, contrast, critical separation, budgets. Any relaxed instance is a new, separately labeled experiment.

## 8. Epsilon-constraint method

1. Build a payoff table from lexicographic solves, one with each objective first, under the hard constraints. Set `R_k` to the range of `F_k` in the table, or 1 if the range is zero.
2. Choose an integer grid of budgets `(eps2, eps3)` over those ranges, including an effectively unbounded value for each.
3. **Stage 1:** maximize `F1` subject to `F2 <= eps2`, `F3 <= eps3` (either formulation), obtaining `z*`.
4. **Stage 2:** keep both budgets, require `F1 >= z*` by the Section 6.2 conflicts, and minimize the integer secondary objective `G = R3*F2 + R2*F3`.
5. Remove duplicate and dominated points.

`G` is strictly increasing in both `F2` and `F3` because `R2, R3 > 0`.

**Certification.** A point is labeled Pareto-optimal only if stage 1 certifies `z*` as optimal **and** stage 2 certifies `G` as optimal. Then any dominating assignment would satisfy the budgets and either exceed `z*` or attain a smaller `G`, which is impossible. Otherwise label the point "incumbent, nondominated among observed solutions". A finite grid gives a **sampled** front. Completeness is claimed only when checked by full enumeration.

## 9. Shared feasibility evaluator

Original, random, greedy, local-search, solver and any NSGA-II palettes pass through the same evaluator, which works from assigned colors and does not trust solver variables. It returns:

- exactly one color per role;
- domain membership;
- every contrast and critical-separation violation, with its signed margin;
- budget satisfaction when a budget applies;
- `F1, F2, F3` and unrounded values (`f3` may be unavailable);
- overall hard-feasibility flag.

Method rules:

- **Original palette:** evaluate as given, even if outside the candidate domains. Report domain violations separately from contrast and separation violations. Decide before experiments whether `o_i` is added to `C_i`.
- **Random:** sample each role uniformly from `C_i` and reject infeasible samples; no repair. Rejections consume budget.
- **Greedy and local search:** penalties may guide the search, but only evaluator-feasible palettes count. A dead end is a method failure, not proof of infeasibility.

Infeasible palettes never enter a Pareto set or a "best objective" comparison; report their violations.

## 10. Verification and comparisons

### 10.1 Exhaustive enumeration tests

On instances with `prod_i |C_i| <= 10^6` (*numerical* cap), enumerate all assignments and require:

1. same feasible/infeasible verdict from enumeration, MILP and threshold search;
2. identical `z*` from all three, with and without budgets;
3. identical optimal stage-2 value `G`;
4. every certified point belongs to the enumerated Pareto set;
5. `y_ij^ab = x_ia x_jb` within tolerance at MILP solutions.

Include fixtures for: an infeasible instance; values exactly at `tau` and `rho`; a budget met with equality; a tie in `z*` where stage 1 alone can return a dominated solution; a two-role blend; and a missing LUT entry. Synthetic fixtures are labeled simulated.

### 10.2 Equal-budget baseline comparison

- Same instances, candidate sets, constraints, tables, budgets `(eps2, eps3)` and evaluator.
- Same machine, thread count and wall-clock limit `T_b` (set after a pilot). Shared precomputation is excluded for all methods. Also record evaluation counts.
- Stochastic methods use the same declared seed list; report feasibility rate, median, spread and best. Deterministic greedy may finish early and is reported as such.
- Compare on the stage-1 scalar problem, then on `G` among solutions reaching the same `F1`. Heuristic gaps use the certified optimum, or else the best valid bound, labeled accordingly.
- Exact runs used only to certify reference values may take longer and must be reported separately.

**NSGA-II is optional.** Add it only if the core experiment runs and a pilot justifies it, under the same evaluator and budget. Its output is not certified Pareto-optimal.

## 11. Complexity

There are up to `K^n` assignments. The marginal MILP has at most `nK` binaries, `|E| K^2` continuous variables for scored edges, and `n + 2K|E| + |E|` core constraints, plus conflicts and any extra pairs for power blends. Threshold search solves `O(log |Lambda|)` feasibility problems.

**NP-hardness applies to the generalized problem with arbitrary pairwise coefficients `D_ij^ab`.** Reduce graph 3-coloring: give every vertex the same three abstract candidates and set `D = 1` for different candidates, `0` for equal ones. The graph is 3-colorable if and only if `F1 >= 1` is attainable. This does **not** establish hardness for the restricted family whose coefficients come from actual colors, a particular CVD model and a particular distance formula. Model size is not a runtime prediction.

## 12. Assumptions and limitations

- CVD simulation is approximate; full-severity dichromacy would not represent all anomalous trichromacy.
- Distances between simulated colors are a modeling proxy for discriminability.
- Contrast constraints do not establish full WCAG conformance or usability.
- `f1` ignores non-minimum edges; `f2` can hide one large role change.
- Optimality is relative to the candidate sets, tables and model.
- Without a user study or instrument measurements, conclusions cover computed separation and modeled power only.
