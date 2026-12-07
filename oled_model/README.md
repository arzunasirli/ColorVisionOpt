# OLED color-power model (Math 4)

This folder holds the evidence-based color-power costs for the third objective in [`references/MATHEMATICAL_FORMULATION.md`](../references/MATHEMATICAL_FORMULATION.md) §3.

**Status: the RGB regression is not adequate.** The published lookup table, restricted to its 29 colors, is the primary cost source. The regression may be used only as a clearly labeled exploratory surrogate.

> **Math 4C.** The PowerTutor Nexus One model (`powertutor_model.py`) is admissible as a *historical, device-specific benchmark* for arbitrary sRGB colors and full renders. See [`MATH4C_POWERTUTOR.md`](MATH4C_POWERTUTOR.md). Tests: `.venv/bin/python -B -m unittest discover -s oled_model -p "powertutor_tests.py" -v`.

> **Math 4B corrections.** All Math 4 results, coefficients and acceptance thresholds below are unchanged. See [`MATH4B_EVIDENCE.md`](MATH4B_EVIDENCE.md).
> 1. **RMSE is not an error bound.** LOCO RMSE (0.025 μW per pixel) is the root-mean-square of 28 held-out residuals. The largest observed LOCO error (0.057) is not a guaranteed bound either. No guaranteed ± bound exists for unseen colors, and none should be quoted.
> 2. **The held-pixel bound is valid only under the regression.** For modeled values, every sRGB color lies in [0, dP(white)]. Under the lookup table, blended pixels usually take unlisted colors, so the bound of 0.00352 μW per pixel holds only under an explicit, unverified assumption: that no color exceeds the published white. Use `held_pixel_bound` instead.
> 3. **Table 2 is verified** against the typeset PDF: 29 of 29 rows match, and the unit is μW.

| File | Contents |
| --- | --- |
| `data/lee_song_2020_table2.csv` | Published measurements, transcribed as printed |
| `data/lee_song_2020_table2.provenance.json` | Source, license, measurement conditions, gaps and transcription check |
| `oled_power.py` | Standard-library runtime: lookup table, color transforms, model, objective, error bounds, integer scaling |
| `fit_models.py` | Model fitting and leave-one-color-out validation (needs numpy and scipy) |
| `results/model_selection.json`, `results/model_selection.md` | Generated results |
| `oled_tests.py` | Tests |

## Commands

From the repository root:

```sh
.venv/bin/python -B oled_model/fit_models.py
.venv/bin/python -B -m unittest discover -s oled_model -p "oled_tests.py" -v
```

## Source evidence

**Lee and Song (2020)**, *Energies* 13(10):2425, doi:10.3390/en13102425, CC BY 4.0. Section 3.3 and Table 2.
- **What was measured:** a Monsoon power tool measured the power of the **entire smartphone**, a Samsung Galaxy Note Edge, with the whole display filled with one of 29 colors (black included). This is not isolated panel power.
- **Per-pixel values:** each is the full-screen value divided by the screen's pixel count. Units are printed as μW.
- **Not stated:** brightness, voltage, display mode, repetitions, averaging, uncertainty, pixel count and the raw full-screen values.
- **No separate baseline:** black is one of the 29 colors; no display-off or idle measurement is reported.
- **No fitted coefficients:** the paper's own model is the table lookup.
- **Internal inconsistency:** the text says white uses 2.6 times the power of green, but Table 2 gives 2.52.

**Dong (2013)**, Rice University dissertation, *Energy accounting and optimization for mobile systems*, Chapters 7 and 8.
- **Model form:** `P = C + sum_i [f(R_i) + h(G_i) + k(B_i)]`, with C the static non-pixel power, measured on a black screen.
- **Linearity:** component power is nonlinear in sRGB level but linear in gamma-decoded (linear) RGB. The linear fits reached R² above 0.95 for three phones (§7.4.2, §8.3.1).
- **Devices:** a 4D Systems μOLED-32028 module (5-6-5 bit RGB), Nokia N85, Nexus One and Galaxy S.
- **Coefficients:** shown only as plotted figures, never tabulated. Dong notes that red/green power ratios differ between devices.

**Conclusion:** neither source gives directly usable coefficients for the Note Edge. No coefficient here is taken from Dong.

The table was transcribed twice, independently, from the article HTML, and both copies agree. Neither has yet been checked by a person against the typeset PDF.

## Black baseline versus color-dependent power

The published black value, 0.067256 μW per pixel, is **whole-phone power at a black screen divided by the pixel count**. It includes everything the phone consumed, not only the display's static power.

Every cost used for optimization is the color-dependent part:

```
dP(c) = P(c) - P(black)
```

`dP(black) = 0`. The baseline is assignment-independent and is excluded from `f3`.

## Diagnostic: the published data are not channel-additive

Dong's model predicts that each mixture equals the sum of its single-channel increments, `dP(mixture) = sum of dP(single channels)`. The published values do not follow this:

| Mixture | Measured dP ÷ sum of channel dP |
| --- | --- |
| Cyan and yellow | 1.34–2.02 |
| Magenta | 1.05–1.22 |
| White, 100% | 1.07 |
| White, 75% | 0.57 |
| White, 50% | 0.10 |
| White, 25% | 0.11 |

Gray (127,127,127) costs only 0.006 μW per pixel more than black. Green at 25% is printed above Green at 50%.

The reasons cannot be determined from the paper. Whole-phone measurement, unreported display processing and unreported measurement noise are all possible. See `results/model_selection.md` for the full table.

## Models and leave-one-color-out validation

- **Validation:** leave one color out, over the 28 non-black colors. Black stays in every training set as the baseline anchor.
- **Fitting:** nonnegative least squares.
- **Units:** μW per pixel, whole phone.
- **Order agreement:** the fraction of color pairs ranked the same way as in the published values. It counts tied predictions as disagreements.

| Model | Params | MAE | RMSE | R² | Max error | Order agreement |
| --- | --- | --- | --- | --- | --- | --- |
| Baseline: black only | 0 | 0.0624 | 0.0813 | −1.43 | 0.197 | 0.00 |
| Baseline: training mean | 1 | 0.0420 | 0.0541 | −0.08 | 0.141 | 0.00 |
| Baseline: luminance Y | 1 | 0.0393 | 0.0485 | 0.14 | 0.105 | 0.67 |
| Baseline: (R+G+B)/255 | 1 | 0.0241 | 0.0335 | 0.59 | 0.087 | 0.71 |
| Raw sRGB, fixed baseline | 3 | 0.0210 | 0.0309 | 0.65 | 0.087 | 0.80 |
| Linear RGB, fixed baseline | 3 | 0.0220 | 0.0266 | 0.74 | 0.058 | 0.79 |
| Raw sRGB, free intercept | 4 | 0.0214 | 0.0314 | 0.64 | 0.089 | 0.80 |
| **Linear RGB, free intercept** | 4 | 0.0202 | **0.0249** | **0.77** | 0.057 | 0.79 |
| Power law, γ fitted (1.70) | 4 | 0.0215 | 0.0284 | 0.70 | 0.078 | 0.79 |

**Selection rule** (fixed in `fit_models.py` before cross-validation was run):
1. Take the candidate with the lowest LOCO RMSE.
2. Prefer a candidate with fewer parameters if its RMSE is within 5% of the best.
3. The selected model is adequate only if LOCO R² ≥ 0.90 **and** maximum error ≤ 0.02 μW per pixel.

**Result:** `linear_rgb_free` is selected. The 3-parameter `linear_rgb` is 6.5% worse in RMSE, outside the 5% margin. It is **not adequate**: R² = 0.77 and maximum error 0.057 μW per pixel (White 75%).

Linear RGB beats raw sRGB, which agrees in direction with Dong. All RGB regressions still miss the grays, which they overpredict, and the cyan colors, which they underpredict.

**Selected regression (exploratory surrogate only), linear RGB via the sRGB EOTF:**

```
P = 0.082337 + 0.033440 R + 0.047449 G + 0.102569 B
```

Its fitted intercept is 0.015 μW per pixel **above** the measured black value. So it is not a physical baseline, and `dP` is taken relative to the model's own black. The physically anchored `linear_rgb` uses `dP = 0.043633 R + 0.057642 G + 0.112762 B` (LOCO RMSE 0.0266). Full-precision values are in `results/model_selection.json`.

## Cost sources for the optimizer

1. **Primary: the published lookup table** (`lut_delta_power`).
   - Defined only for the 29 published colors, with no interpolation, nearest-color mapping or extrapolation.
   - A three-objective experiment using it must restrict every assignment-dependent color to those 29 colors.
   - Other colors return `None`, and Math 1 §3.1 applies: candidates are removed, and pixels not covered are reported as partial coverage.
2. **Exploratory: the regression surrogate** (`model_delta_power`). This works for any 8-bit sRGB color. Results that use it must be labeled as surrogate estimates, with LOCO RMSE 0.025 and maximum error 0.057 μW per pixel.

## Area-weighted interface objective

Over the M pixels of the analyzed render:

```
f3(x) = sum_i alpha_i * dP(c_i(x)) + sum_{fixed pixels p} dP(c_p)/M + sum_{held pixels p} dP(c_p^obs)/M
```

- `alpha_i` is the fraction of solid pixels of role i.
- Fixed pixels are assignment-independent.
- Held pixels are blended or unmapped pixels kept at their observed color.

The unit is μW per pixel of whole-phone color-dependent power.

Scaling to the phone needs the Note Edge pixel count, which the paper does not state, and the assumption that the render covers the whole screen. Under those conditions, `N_panel * f3` estimates the color-dependent part of whole-phone power. It is not panel power and not battery life.

## Error bound for the 1.79% held pixels

The 1.79% figure was supplied with the task; I have not checked it. Every held pixel's modeled `dP` lies in [0, dP_max], so holding those pixels at their observed color changes `f3` by at most `0.0179 * dP_max`:

| Cost source | dP_max | Bound |
| --- | --- | --- |
| Lookup table | white, 0.196634 | 0.00352 μW per pixel |
| Regression | 0.183458 | 0.00328 μW per pixel |

This bounds the modeled value only. Model and measurement error are separate and much larger: LOCO RMSE is 0.025 μW per pixel.

## Integer coefficients

Following Math 1 §5:

```
F3_int = sum_i round(Q * alpha_i * dP(c_i) / p_ref) + round(Q * fixed / p_ref) + round(Q * held / p_ref)
```

- **Scale:** `Q = 10^4`, with `p_ref` the largest `dP` in the candidate set, recorded with the instance. For the lookup table, `p_ref = 0.196634`.
- **Rounding error:** each rounded term is off by at most `p_ref / (2Q)`. With `n` role terms plus 2 constant terms:

```
|p_ref/Q * F3_int - f3| <= (n + 2) * p_ref / (2Q)
```

- **Example:** for n = 15 and the lookup-table scale, the bound is 1.67e-4 μW per pixel, about 0.7% of the regression's LOCO RMSE. Two palettes whose true `f3` differs by more than twice this bound keep their order after rounding.

## Limitations

- **One phone, whole-device data:** all data come from one phone, measured as a whole device, under unreported brightness and settings. Results do not transfer to other panels or devices.
- **Unreported per-pixel derivation:** the per-pixel values depend on a pixel count the paper does not report. Their consistency cannot be checked.
- **No uncertainty:** the published values have no reported uncertainty, and some (gray scale, Green 25%/50%) look physically doubtful. They are reproduced as printed and not corrected.
- **Cross-validation scope:** it uses one device's 29 published values. It is not independent device validation.
- **Fitted parameters:** the regression's sRGB EOTF and the fitted γ are modeling choices. Dong supports linear-RGB linearity for other devices, not for the Note Edge.
- **No energy or battery claims:** nothing here supports claims of energy or battery-life savings.
