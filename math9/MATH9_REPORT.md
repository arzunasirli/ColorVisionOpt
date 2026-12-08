# Math 9: model sensitivity and robustness

**Status: PASS.** All planned re-evaluations and limited reoptimizations completed in **30.8 s of the 180 s budget**, with every solve certified.

**Base:** accepted main (`f9ea314`). All new work is in `math9/`; accepted artifacts are unchanged.

**What "robustness" means here.** These results show how conclusions respond to **changes of mathematical assumptions**: the CVD simulation model, its severity, and hypothetical power coefficients. They are **not** clinical, perceptual or physical validation. Power is modeled historical Nexus One (PowerTutor) power.

## A. CVD model sensitivity

**Variants** (`cvd_models.py`). Each has normal, protan, deutan and tritan scenarios. Tritan is **always** the accepted Brettel dichromat projection. Machado "tritanomaly" is not treated as equivalent and is not substituted.

| Variant | Protan and deutan model | Interpretation |
| --- | --- | --- |
| M100 (primary) | Machado et al. 2009, severity 100 | The model's dichromatic limit |
| BRETTEL | Brettel 1997, vendored DaltonLens, severity 1 | Dichromacy |
| M80, M50 | Machado severity 80 and 50 (tabulated levels) | **Anomalous trichromacy** |

DaltonLens's linear "severity" blend is not used, because it is not a model of anomalous trichromacy.

**Consistency checks:**
- M100 reproduces the accepted separation of all 24 representatives exactly, and its variant instances reproduce the six accepted instances (separation values and conflicts).
- WCAG contrast does not depend on the CVD model.

### Re-evaluation of the original and 24 representative palettes

Change in worst-case normalized separation against M100, as the median (range) over the six instances:

| Palette | Brettel | M80 | M50 |
| --- | --- | --- | --- |
| Original | 0.000 (−0.093, 0.000) | 0.000 (0.000, +0.178) | 0.000 (0.000, +0.178) |
| Minimum deviation | 0.000 (−0.093, 0.000) | 0.000 (0.000, +0.178) | 0.000 (0.000, +0.178) |
| Balanced | −0.115 (−0.143, +0.019) | +0.071 (+0.015, +0.162) | +0.129 (+0.045, +0.218) |
| Maximum separation | −0.093 (−0.137, +0.013) | +0.018 (−0.009, +0.105) | +0.042 (0.000, +0.164) |
| Minimum power | −0.004 (−0.037, 0.000) | +0.062 (0.000, +0.099) | +0.118 (0.000, +0.171) |

- **Critical separation** (status pairs ≥ 5 ΔE00): **no violation** by any of the 30 palettes under any variant.
- **Rankings** within each instance (the 5 palettes ordered by separation), by Kendall τ-b against M100:
  - **Brettel:** τ = 1.00 on all six instances; the best palette is unchanged.
  - **M80 and M50:** median τ = 1.00, minimum 0.78. The best palette switches from maximum separation to balanced in 2 of 6 instances for each (M80: darkly-8, lux-16; M50: flatly-8, lux-16).
- **Limiting deficiency:** the scenario attaining the minimum shifts. Across 30 palette evaluations, protan limits 14 under M100 and 18 under Brettel; tritan limits 17 under M80 and 24 under M50.
- **Main conclusion unchanged:** balanced and maximum-separation palettes separate far better than the originals under every variant (about 2.2–3.1 against 0.58–0.85).

### Limited reoptimization: model-dependent regret

**Common conditions:** for each representative p and variant v, v-optimal separation is maximized subject to v's hard constraints **and p's own fidelity and power budgets** (F2 ≤ F2(p), F3 ≤ F3(p)). Regret = v-optimum − separation of p under v. All 72 solves are certified OPTIMAL, each reoptimized palette is verified at full precision, and all 24 accepted palettes stay feasible under every variant.

| Palette | Brettel: max regret (relative) | M80: max regret (relative) | M50: median / max regret (relative max) |
| --- | --- | --- | --- |
| Minimum deviation | 0 | 0 | 0 / 0 |
| Balanced | 0.113 (4.2%); zero in 4/6 | 0.047 (1.7%); zero in 4/6 | 0 / 0.215 (7.0%) |
| Maximum separation | 0.053 (2.2%); zero in 5/6 | 0.171 (6.2%); median 0.003 | **0.300 / 0.408 (13.1%)**; nonzero in 6/6 |
| Minimum power | 0 | 0.351 (58.8%), lux-16 only | 0 / 0.260 (40.3%), lux-16 only |

- **Dichromat model choice** (Machado 100 against Brettel) matters little: regret is at most 4.2%.
- **Assumed severity** matters more: at M50, a palette optimized for the dichromatic limit loses up to 13% of attainable separation.
- **It cuts both ways:** maximum-separation palettes reoptimized for M50 and then re-evaluated under M100 are worse than the accepted ones in all six instances (by 0.09–0.68 normalized). Optimizing for one severity does not protect another.
- **Large relative values** for minimum power come from one instance (lux-16), where the separation itself is small.

## B. Hypothetical PowerTutor coefficient sensitivity

**Scenarios, fixed before running (49):**
- the nominal coefficients;
- one-at-a-time ±10% and ±20% on C_R, C_G, C_B and the modulation term M;
- all 16 sign corners at ±10% and at ±20%.

The nominal historical model remains the primary objective. **These are hypothetical perturbations, not confidence intervals or measured device uncertainty.**

**Admissibility:** every scenario has positive coefficients and M ≤ 9/Σ(1/C_k). That is the exact condition for the per-pixel power to be nonnegative and convex on the RGB cube; the largest M reaches only 21% of this limit. White stays the maximum-power color in all 49.

**Rankings**, from exact full-render evaluation of the Phase 3A renders (original plus the four representatives):
- **Order unchanged** in all 6 × 48 perturbed cases (τ = 1.00).
- **No sign flip** against the original palette.
- **The minimum-power palette** never changes.

**Magnitudes:**
- Absolute modeled power moves by up to ±12.9% (±10% corners) and ±25.7% (±20% corners).
- **Changes relative to the original** are far more stable. For balanced and minimum-power palettes they vary by at most about 2 percentage points at ±20%; for example, lux-16 balanced is −95.6% nominal, range −95.9 to −95.3.
- The largest spread is for darkly maximum separation, which *raises* modeled power: darkly-16 +343% nominal, range +319 to +368; darkly-8 +160%, range +148 to +172. The original there is very dark, so the percentage base is small.

**Representative solutions:**
- **Balanced** (re-selection rule applied to the stored Math 5 front with perturbed power, 294 cases): never changes, and no front point becomes dominated.
- **Minimum power** (96 certified lexicographic re-solves, ±20% corners): a different assignment is returned in 30 cases, but **every difference is 0–2 encoded units** (at most 0.083% of modeled power). That is below the 6-unit rounding bound of the encoding, so these are ties at the model's resolution, not material changes.
- Maximum-separation and minimum-deviation palettes are lexicographic in F1 and F2 first, so power perturbations could only change their tie-breaks. They were not re-solved.

## Deliverables

| Path | Contents |
| --- | --- |
| `cvd_models.py`, `brettel_pd_adapter.c` | CVD variants; the adapter includes the unmodified vendored DaltonLens |
| `run_math9.py` | Budgeted experiment |
| `make_figures.py` | Figures |
| `math9_tests.py` | Tests |
| `results/cvd_{evaluation,rankings,regret}.csv` | Part A |
| `results/oled_{full_render_power,rankings,balanced_reselection,min_power_reoptimization}.csv`, `oled_admissibility.json` | Part B |
| `results/meta.json` | Budget, stage timings, input hashes |
| `figures/cvd_model_sensitivity.{pdf,png}`, `oled_coefficient_sensitivity.{pdf,png}` | Figures |

**Reproduce:**

```sh
PYTHONPATH=src .venv/bin/python -B -m math9.run_math9
PYTHONPATH=src .venv/bin/python -B -m unittest math9.math9_tests -v
```

## Tests

`math9_tests.py`: **8 of 8 pass.**
- **Brettel adapter:** matches the accepted tritan projection, and the upstream DaltonLens byte output for protan, deutan and tritan (within 1 level).
- **Machado:** severity 0 is the identity.
- **Variants:** M100 reproduces the accepted instances, and the tritan scenario is identical across variants.
- **Admissibility:** the condition is checked, including a violating case that goes negative.
- **Power:** the scenarios are fixed at 49, and the nominal coefficients are reproduced exactly.
- **Results:** completeness, nonnegative regret, budget and input hashes.

## Limitations

- **Simulation models only:** the Machado and Brettel models are approximations. Agreement between them does not show that either predicts what people with color vision deficiency perceive, and no user data was used.
- **Severity coverage:** only 50, 80 and 100, for protan and deutan. Tritan severity and tritan model choice were not varied.
- **Separation measure:** ΔE00 on simulated colors is a modeling proxy.
- **Narrow reoptimization:** regret is computed per representative under that palette's own budgets, not over full Pareto sets.
- **Power perturbations:** they preserve the model's quadratic form. They say nothing about model-form error, other panels, brightness behavior or modern devices.
