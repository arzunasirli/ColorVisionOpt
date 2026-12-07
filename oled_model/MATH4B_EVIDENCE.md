# Math 4B: OLED evidence recovery

Date: 2026-12-07. Only the listed sources and their official pages were consulted, with one fetch each. Math 4 results, coefficients and acceptance thresholds are unchanged.

## 1. Source audit

| Source | Accessed | Device and scope | Numerical evidence available to us | Usable? |
| --- | --- | --- | --- | --- |
| Lee and Song 2020, *Energies* 13:2425 (CC BY 4.0) | Typeset PDF and HTML | Samsung Galaxy Note Edge, **whole phone**, Monsoon tool, 29 full-screen colors | Table 2 (μW per pixel) | Yes; already used. Verified against the PDF (below). |
| Dong, Choi and Zhong, DAC 2009 (yecl.org PDF) | Full text (PDF) | 4D Systems μOLED-32028 QVGA **module**, measured through its USB current and voltage (close to panel level, including the driver); 16-bit 5-6-5 color | Model form `P = C + Σ f(R)+h(G)+k(B)`, linear in linear RGB. Values only in plotted Figure 3, not tabulated. Pixel model: 1% mean error on 300 GUI images. | No: no tabulated numbers, a different device and a different color depth. |
| Dong 2013 dissertation, Chapters 7 and 8 | Full text (Math 4) | μOLED module, Nokia N85, Nexus One, Galaxy S | Same model form, linear-fit R² > 0.95 reported. Coefficients only in figures. | No: no tabulated numbers, and not the Note Edge. |
| "Fully Automated OLED Display Power Modeling", *Pervasive and Mobile Computing* 2018 | DOI reached only an Elsevier redirect stub | Unknown | None obtained | No: not accessible here. |
| "3 Channel Dependency-Based Power Model for Mobile AMOLED Displays", DAC 2017 | ACM returned HTTP 403 | Unknown | None obtained | No: not accessible here. |
| DisplayPower2k (InterDigital) | Landing page | Three OLED **TVs** (SONY KD-55AF9, LG 42C2, LG 65E6V); wattmeter (Voltcraft Energy Logger 4000F); 648 images; 96 uniform-color images with measured CIE Yxy | Dataset available only by email under a limited evaluation license (no redistribution without approval). The page states no units or panel-versus-device scope. | No for this deadline: needs an access request and license review, and covers TVs, not phones. |
| Chesterman et al., *J. Display Technol.* 12(6):616–625 (2016) | Abstract only (subscription) | 55-inch WRGB AMOLED TV, 1920×1080 | No numbers in the abstract | No: full text not accessible here, and a WRGB TV architecture. |

No accessible source provides tabulated, device-specific coefficients or a reproducible implementation for an arbitrary-sRGB model that applies to a mobile OLED. **No alternative model is implemented.**

## 2. Lee and Song Table 2: verification against the typeset PDF

- **Method:** text was extracted from the PDF content streams. Each CSV row was matched as the exact string `index label (R, G, B) value` followed immediately by the next row's index.
- **Result: 29 of 29 rows match digit for digit**, including the label "While (25%)".
- **Unit:** the header glyph is the character `m` set in the math font PazoMath-Italic, which is how that font set typesets μ. It agrees with the HTML "μW".
- **Remaining risk:** this was machine extraction, not a visual check by a person.

## 3. Area-weighted additivity on mixed-color screens

Area-weighted costs assume that full-screen per-pixel costs add up over the screen area, `P = C + Σ_pixels dP(c)`.

| Evidence | What it supports | Limits |
| --- | --- | --- |
| Dong 2009 and 2013 | On the μOLED module, a pixel-additive model predicted the power of 300 GUI images with 1% mean absolute error. | A different device. The error is on total module power. |
| Lee and Song §5.4, Tables 6–7 | On the Note Edge, predicted versus measured power for their GUI differed by 0.15–4.33% (averages 1.35–2.15%). | The paper states no formula, denominator or number of configurations. The quantity is whole-phone power, whose color-independent part is large. A small relative error in total power does **not** show that the color-dependent part is accurate. |

**Conclusion:** spatial additivity is a reasonable working assumption, supported for one module and weakly for the Note Edge. It is not verified for color-dependent power alone.

## 4. Do dimensionless proxies rank colors like the published values?

The script is `evidence_4b.py`, with results in `results/math4b_proxy_check.json`. The metric is the fraction of the 378 pairs of non-black colors ranked the same way as in Table 2.

| Proxy | Status | Order agreement |
| --- | --- | --- |
| Uniform linear RGB, (R+G+B)/3 | Parameter-free | 0.738 |
| Raw channel sum | Parameter-free | 0.733 |
| Relative luminance Y | Parameter-free | 0.680 |
| Linear RGB with weights (0.204, 0.269, 0.527) from the Math 4 fit | In-sample | 0.796 |

On this device, a proxy misorders about a quarter of color pairs. A proxy is therefore not a stand-in for measured power. It is admissible only as a separately labeled sensitivity analysis.

## 5. Recommended approach: restricted lookup-table experiment

1. **Cost source:** the published Table 2 deltas (`lut_delta_power`), reported as "published whole-phone per-pixel estimates, Samsung Galaxy Note Edge, conditions partly unreported". Never describe them as panel power or battery life.
2. **Candidate domains:** in every three-objective run, each role whose pixels enter `f3` takes candidates only from the 29 published colors (`lut_colors()`). There is no interpolation or nearest-color mapping.
3. **Colors that can't be restricted:**
   - Assignment-independent pixels (images, fixed chrome) don't affect the optimization. If their colors are unlisted, report `f3` over the covered pixels together with the coverage fraction (Math 1 §3.2).
   - Blended or anti-aliased pixels (1.79%, as supplied) are excluded from `f3` under the lookup table and reported as uncovered. No numerical bound is claimed: `held_pixel_bound("lut", ...)` returns `None` unless you explicitly accept the assumption that no color exceeds the published white.
4. **Feasibility check first:** WCAG contrast and CVD separation within a 29-color domain (7 hues × 4 intensities, plus black) may make some interface graphs infeasible. Phase 1B should test feasibility on each graph before any experiment, and report infeasibility rather than relaxing it.
5. **Optional sensitivity analysis** (only if time allows): rerun the same graphs with arbitrary-sRGB candidates and `emission_proxy` under at least two declared weight vectors (uniform, and the in-sample anchored weights). Report it as a "relative emission proxy (dimensionless)". Never convert it to watts, and compare only conclusions about rankings and Pareto shape.
6. **Integer coefficients:** as in Math 4, with `p_ref = 0.196634` μW per pixel (white minus black) and `Q = 10^4`.

## 6. Corrections to Math 4 statements

- **RMSE is not a ± bound.** LOCO RMSE (0.025 μW per pixel) is the root-mean-square of 28 held-out residuals. The largest observed LOCO error (0.057) is an observed maximum, not a guarantee. No guaranteed error bound exists for unseen colors. The Math 4 summary that said "±0.025" was wrong.
- **The held-pixel bound depends on the cost source.**
  - Under the regression, the bound `fraction × dP_model(white)` holds for every sRGB color, because nonnegative coefficients put every modeled `dP` in [0, dP(white)]. It bounds modeled values only.
  - Under the lookup table, it does **not** hold for unlisted colors: the table defines nothing there, and blends are usually unlisted. The value 0.00352 μW per pixel holds only under the stated, unverified assumption.

## 7. Tests added

The `Math4B` class in `oled_tests.py` checks:
- the regression's held-pixel bound on a grid of sRGB colors (18³ points);
- that the lookup-table bound returns `None` unless the assumption is explicitly accepted;
- the 29-color domain;
- the proxy's range, monotonicity and weight validation;
- that the proxy check reproduces;
- that the Math 4 selection, thresholds and coefficients are unchanged.

## 8. Limitations

- **One phone:** all usable numbers come from one phone, measured as a whole device, with brightness and settings unreported.
- **Inaccessible sources:** I could not read the 2018 and 2017 papers. They may contain usable models, but this was not checked.
- **DisplayPower2k:** it needs an access request and license review. It measures TVs, so even with access it would not settle mobile-phone costs.
- **Restricted domain:** limiting the experiment to 29 colors reduces the design space and may make some graphs infeasible.
