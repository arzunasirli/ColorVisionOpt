# Math 4C: PowerTutor Nexus One OLED model, validated as a historical benchmark

Date: 2026-12-07. Math 4, Math 4B and the restricted lookup-table results are unchanged.

**Decision: ADMISSIBLE as a historical, device-specific benchmark model** for the third objective, labeled as *modeled content-dependent display power of an HTC Nexus One (PowerTutor model, 2010–2013)*. It is not a measurement, not a model of modern panels, and not evidence of real energy or battery savings.

## 1. Sources and pinning

- **Code:** PowerTutor, https://github.com/msg555/PowerTutor, commit `6ba2d63f97bfdc9abf4b9ff54d6ae3fea7f6ef68` (2013-04-23). The SHA-256 of all six relevant files is recorded in `data/powertutor_source.json`.
- **License:** GPL-3.0-or-later (pinned [upstream LICENCE](https://github.com/msg555/PowerTutor/blob/6ba2d63f97bfdc9abf4b9ff54d6ae3fea7f6ef68/LICENCE) and source headers). This project uses only the numerical constants and the mathematical form, with attribution. `powertutor_model.py` is an independent implementation, and no source text is copied.
- **Publication:** L. Zhang, *Power, Performance Modeling and Optimization for Mobile System and Applications*, PhD dissertation, University of Michigan, 2013, §2.2.4 and §2.5.1. PDF SHA-256 `8189f100…5042f`.

## 2. Coefficients checked against the source

| Constant | Value | Location |
| --- | --- | --- |
| C_R, C_G, C_B | 3.0647e-6, 4.4799e-6, 6.4045e-6 | `PassionConstants.java:61-62` |
| Modulation M | 1.7582e-6 | `PassionConstants.java:67-68` |
| Base power | 365 mW ("incorporates all the constant component in the model") | `PassionConstants.java:57-58` |

All five values in the task statement match the pinned source exactly.

The dissertation does **not** print the coefficients; they exist only in the code. Its sampling figures do agree with them:
- **Worst-case σ:** it reports "approximately 298mW" for a half-white, half-black screen. The code coefficients give (P_white − P_black)/4 = 1193.7/4 = 298.4 mW.
- **500-sample σ:** it reports 13.4 mW; the code coefficients give 13.35 mW.

## 3. Equation, encoding, units and brightness

For 8-bit framebuffer codes r, g, b and a brightness setting s in 0–255:

```
u(r,g,b) = C_R (r/255)^2 + C_G (g/255)^2 + C_B (b/255)^2 - M ((r+g+b)/765)^2     [mW per pixel per brightness step]
P_screen = 365 mW + s * sum over pixels of u
```

- **Input encoding:** raw framebuffer codes, which are sRGB-encoded values. No gamma decoding is applied; the quadratic acts on the codes. The framebuffer layout is 32-bit RGBX.
- **Brightness:** total content power scales linearly with s. The paper states this as linear in brightness.
- **Units:** mW. The same file gives a maximum power of 2800 mW.
- **Black-screen subtraction:** the dissertation characterized the display with black-screen power subtracted from whole-phone Monsoon FTA22D measurements.
- **Fallback:** if the framebuffer can't be read, the code uses `365 + 1.2217 s`, which ignores content. That fallback is not used here.
- **Model properties (tested):**
  - u ≥ 0 everywhere, because M/3 is smaller than the smallest channel coefficient.
  - u is convex, with its maximum at white: u(white) = 1.21909e-5, or 3.10868e-3 mW per pixel at s = 255.
  - The modulation term makes u slightly non-monotonic: u(1,255,255) < u(0,255,255).

## 4. Java and native implementations

Both use the same per-pixel expression and the same channel byte order. Java's `readInt` is big-endian, giving r, g, b from bytes 0, 1, 2; native reads `buf[4x..4x+2]`.

They differ only in **sampling**:
- **Java:** 500 pixels spread uniformly over W×H, with an unseeded RNG.
- **Native:** 500 pixels over `smem_len/12` pixels with `srand(555)`. That is one third of the mapped framebuffer; for a double-buffered 480×800 frame, about two thirds of the visible screen.

This project evaluates **every pixel exactly**, so neither implementation's sampling error applies.

## 5. Published experimental validation (Zhang 2013) and its limits

- **Setup:** an N1 running a logger and an exerciser. The benchmarks were 5 default wallpapers and 3 application screenshots, each shown for 2 minutes at 10%, 50% and 100% brightness. Logger CPU overhead was excluded.
- **Result:** maximum error under 8% and average under 4% (Figure 2.11a). An independent-subpixel model, Dong's form, gave 19% error on the N1. Zhang attributes the difference to "manufacturers intentionally dimming impure colors" (speculative).
- **Limits:**
  - Eight images is a small set.
  - The error denominator is not fully specified.
  - It is one device, from around 2010.
  - The measurement was whole-phone with black subtracted, not an isolated panel.
  - The validation was done by the model's authors, so it is not independent.

## 6. Evaluation on the project's colors and renders

The script is `evaluate_powertutor.py`; results are in `results/powertutor_evaluation.{json,md}`. Inputs from Codex's Phase 1A, 1C and 2A were read without modification and checksummed. Values are modeled mW per pixel at s = 255.

- **Original colors and all Phase 1C candidates:** 3 themes × 264 candidate rows, every one evaluable because the model covers all sRGB. Candidate costs span 0 to 3.109e-3 (black to white).
- **Full renders (960×540 = 518,400 pixels), including the 1.795% anti-aliased pixels:**

| Theme | Full original render | Role term | Blended term (as rendered) | Blended bound |
| --- | --- | --- | --- | --- |
| flatly | 2.8776e-3 | 2.8472e-3 | 3.04e-5 | 5.58e-5 |
| darkly | 1.8464e-4 | 1.6809e-4 | 1.66e-5 | 5.58e-5 |
| lux | 2.8723e-3 | 2.8413e-3 | 3.10e-5 | 5.58e-5 |

- **Area-weighted approximation against exact full renders** of the 12 Phase 2A palettes. The approximation holds blended pixels at the original render's colors:
  - All 12 lie within the bound.
  - Maximum |error|: 4.3e-6 (flatly), 7.4e-6 (darkly) and 1.69e-5 (lux), which are 8%, 13% and 30% of the bound.
  - The original palettes reproduce exactly (|error| < 1e-18).
- **Illustrative Nexus One screen power** (modeled, assuming the render's color distribution fills the 480×800 screen at s = 255): flatly original 1470 mW against 671 mW for maximum separation; darkly 436 mW against 416 mW for balanced. These are model outputs only, **not savings claims**.

## 7. Integer scaling and bounds

- **Area-weighted costs:** `F3_int = sum_i round(Q * alpha_i * s * u(c_i) / p_ref) + round(Q * H / p_ref)`.
  - `p_ref = s * u(white)`, which is 3.10868e-3 mW per pixel at s = 255.
  - `H` is the blended term as rendered.
- **Choosing Q:** Q is the smallest power of ten whose rounding bound, `(n+1) p_ref / (2Q)`, is at most 1% of the blended bound `beta * p_ref`. With n = 11 roles and beta = 0.01795, that is **Q = 10^5**, giving a rounding bound of 1.87e-7 mW per pixel. Q = 10^4 (1.87e-6) was rejected, because it exceeds real palette differences such as flatly minimum-deviation against balanced, which differ by about 3e-7.
- **Blended-pixel bound:** `beta * s * u(white)` = 5.58e-5 mW per pixel at s = 255. It is valid for **every** color, because u lies in [0, u(white)] over the whole RGB cube. It bounds the modeled value only.
- **Resolution:** modeled f3 differences between unrendered palettes smaller than about 2 × (5.58e-5 + 1.9e-7) can't be resolved, given the blended-pixel approximation.

## 8. Tests

`powertutor_tests.py`, 14 tests:
- **Provenance:** the constants match the pinned record.
- **Known answers:** values match exact rational arithmetic derived from the source's integer form.
- **Java/native equivalence:** the expression matches the Java order of operations on 5,000 random colors, and the byte-order decoding matches.
- **Source cross-checks:** the `getMaxPower` formula is consistent, and the dissertation's 298 mW and 13.4 mW figures are reproduced.
- **Model properties:** nonnegativity, the white maximum, the documented non-monotonicity, and brightness scaling and validation.
- **Blended-pixel bound:** holds for random observed and recolored colors.
- **Full renders:** results reproduce, and all render bounds hold.

The existing `oled_tests.py` (19 tests) still passes.

## 9. Admissibility and conditions

**Admissible as a benchmark** because:
- the constants are pinned to exact source lines and agree with the published sampling figures;
- the equation is consistent between Java and native code and with the dissertation;
- the published validation is device-specific;
- it covers every sRGB color and supports exact full-render and area-weighted costs.

**Conditions for use:**
1. Label every result as "modeled, PowerTutor Nexus One (historical)". State the brightness setting or report brightness-normalized units.
2. Never compare its numbers with the Lee and Song phone data or describe a mismatch as validation or invalidation. The devices differ.
3. Make no claim of universal or modern OLED accuracy, measured savings, or battery life.
4. Keep the restricted lookup-table experiment (Math 4B) as the measured-data alternative. Report the two as different evidence types.
5. Report palette differences in f3 smaller than the stated resolution as not resolvable.

**Limitations:**
- The coefficients are unpublished outside the code.
- Validation rests on 8 images from the authors themselves.
- The quadratic form operates on sRGB codes.
- PenTile subpixel layout and panel aging are not modeled.
- The 960×540 renders are not Nexus One screens, so scaling to its 480×800 screen assumes the same color distribution.
