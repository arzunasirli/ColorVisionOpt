# Math 5 summary (generated)

**MODELED historical HTC Nexus One content-dependent display power (PowerTutor, commit 6ba2d63f); not measured.** Power is reported at brightness 255 in mW per pixel (area-weighted model with the blended term held at the original render). Nexus One screen values assume the render's color distribution fills the 480×800 screen. Not measured; no energy or battery claims.

Grid: 5x5 epsilon budgets on F2 and F3 between payoff-table extremes; method threshold; payoff cross-check marginal; time limit 20.0 s per call; total runtime 41.7 s. Complete front not claimed.

Rounding bound 1.87e-07 mW/pixel. Unrendered palettes: modeled f3 differences below 2 * (held bound + rounding bound) are not resolvably ordered.

## Solves

| Instance | Cells | OPTIMAL | INFEASIBLE (proven) | Uncertified | Max cell time (s) | Front points (all certified?) | Instance runtime (s) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| flatly-8 | 25 | 17 | 8 | none | 0.06 | 7 (True) | 2.8 |
| flatly-16 | 25 | 17 | 8 | none | 1.11 | 9 (True) | 12.8 |
| darkly-8 | 25 | 20 | 5 | none | 0.04 | 5 (True) | 1.7 |
| darkly-16 | 25 | 20 | 4 | (4,0) FEASIBLE | 0.21 | 4 (True) | 8.3 |
| lux-8 | 25 | 16 | 9 | none | 0.08 | 7 (True) | 1.8 |
| lux-16 | 25 | 15 | 8 | (3,1) FEASIBLE; (4,1) FEASIBLE | 0.61 | 8 (True) | 13.2 |

## flatly-8

Power coefficients (encoded): 0–50278; blended constant 978 (held term 3.042e-05 mW/pixel; bound 5.580e-05); stage-2 weights (w2, w3) = (91704, 40326624); resolution 1.120e-04 mW/pixel.

| Palette | Encoded (F1, F2, F3) | Separation (normalized) | Fidelity (weighted ΔE00) | Power (mW/pixel) | Nexus One screen (mW) |
| --- | --- | --- | --- | --- | --- |
| original (feasible: False) | (27, 0, 92567) | 0.663 | 0.000 | 2.8776e-03 | 1470 |
| **maximum_separation** | (243, 24886284, 25500) | 2.700 | 24.886 | 7.9276e-04 | 669 |
| **minimum_deviation** | (27, 3095214, 94280) | 0.663 | 3.095 | 2.9309e-03 | 1490 |
| **minimum_power** | (28, 43421838, 2576) | 0.676 | 43.422 | 8.0095e-05 | 396 |
| **balanced** | (227, 21608818, 6138) | 2.558 | 21.609 | 1.9080e-04 | 438 |

Pairwise modeled power differences between representatives (unrendered):

| Pair | Δ power (mW/pixel) | Resolvable? |
| --- | --- | --- |
| maximum_separation − minimum_deviation | -2.138e-03 | yes |
| maximum_separation − minimum_power | +7.127e-04 | yes |
| maximum_separation − balanced | +6.020e-04 | yes |
| minimum_deviation − minimum_power | +2.851e-03 | yes |
| minimum_deviation − balanced | +2.740e-03 | yes |
| minimum_power − balanced | -1.107e-04 | NO |

Sampled nondominated points (encoded):

| F1 rank | F2 | F3 | Sep. | Fid. | Power | Sources |
| --- | --- | --- | --- | --- | --- | --- |
| 243 | 24886284 | 25500 | 2.700 | 24.886 | 7.928e-04 | payoff(1, 2, 3) |
| 243 | 26420588 | 19740 | 2.700 | 26.421 | 6.137e-04 | cell(3,1), cell(3,2), cell(3,3), cell(3,4), cell(4,1), cell(4,2), cell(4,3), cell(4,4) |
| 227 | 21608818 | 6138 | 2.558 | 21.609 | 1.908e-04 | cell(2,1), cell(2,2), cell(2,3), cell(2,4) |
| 201 | 12972634 | 62076 | 2.305 | 12.973 | 1.930e-03 | cell(1,3), cell(1,4) |
| 127 | 12372667 | 43954 | 1.669 | 12.373 | 1.366e-03 | cell(1,2) |
| 28 | 43421838 | 2576 | 0.676 | 43.422 | 8.010e-05 | cell(4,0), payoff(3, 1, 2) |
| 27 | 3095214 | 94280 | 0.663 | 3.095 | 2.931e-03 | cell(0,4), payoff(2, 1, 3) |

Phase 2A palettes on the same domains and constraints: 8; dominated by a sampled Math 5 point: 0.

## flatly-16

Power coefficients (encoded): 0–50278; blended constant 978 (held term 3.042e-05 mW/pixel; bound 5.580e-05); stage-2 weights (w2, w3) = (91793, 42186915); resolution 1.120e-04 mW/pixel.

| Palette | Encoded (F1, F2, F3) | Separation (normalized) | Fidelity (weighted ΔE00) | Power (mW/pixel) | Nexus One screen (mW) |
| --- | --- | --- | --- | --- | --- |
| original (feasible: False) | (130, 0, 92567) | 0.663 | 0.000 | 2.8776e-03 | 1470 |
| **maximum_separation** | (1090, 25648997, 25504) | 2.959 | 25.649 | 7.9284e-04 | 669 |
| **minimum_deviation** | (130, 2185849, 94296) | 0.663 | 2.186 | 2.9314e-03 | 1491 |
| **minimum_power** | (136, 44372764, 2503) | 0.676 | 44.373 | 7.7850e-05 | 395 |
| **balanced** | (988, 21453390, 7735) | 2.728 | 21.453 | 2.4052e-04 | 457 |

Pairwise modeled power differences between representatives (unrendered):

| Pair | Δ power (mW/pixel) | Resolvable? |
| --- | --- | --- |
| maximum_separation − minimum_deviation | -2.139e-03 | yes |
| maximum_separation − minimum_power | +7.150e-04 | yes |
| maximum_separation − balanced | +5.523e-04 | yes |
| minimum_deviation − minimum_power | +2.854e-03 | yes |
| minimum_deviation − balanced | +2.691e-03 | yes |
| minimum_power − balanced | -1.627e-04 | yes |

Sampled nondominated points (encoded):

| F1 rank | F2 | F3 | Sep. | Fid. | Power | Sources |
| --- | --- | --- | --- | --- | --- | --- |
| 1090 | 25648997 | 25504 | 2.959 | 25.649 | 7.928e-04 | payoff(1, 2, 3) |
| 1090 | 27183301 | 19744 | 2.959 | 27.183 | 6.138e-04 | cell(3,1), cell(3,2), cell(3,3), cell(3,4), cell(4,1), cell(4,2), cell(4,3), cell(4,4) |
| 1055 | 21114225 | 27992 | 2.887 | 21.114 | 8.702e-04 | cell(2,2), cell(2,3), cell(2,4) |
| 988 | 21453390 | 7735 | 2.728 | 21.453 | 2.405e-04 | cell(2,1) |
| 931 | 12302547 | 74612 | 2.608 | 12.303 | 2.319e-03 | cell(1,4) |
| 890 | 12601220 | 70113 | 2.528 | 12.601 | 2.180e-03 | cell(1,3) |
| 549 | 12544878 | 44724 | 1.741 | 12.545 | 1.390e-03 | cell(1,2) |
| 136 | 44372764 | 2503 | 0.676 | 44.373 | 7.785e-05 | cell(4,0), payoff(3, 1, 2) |
| 130 | 2185849 | 94296 | 0.663 | 2.186 | 2.931e-03 | cell(0,4), payoff(2, 1, 3) |

Phase 2A palettes on the same domains and constraints: 8; dominated by a sampled Math 5 point: 0.

## darkly-8

Power coefficients (encoded): 0–50278; blended constant 532 (held term 1.655e-05 mW/pixel; bound 5.580e-05); stage-2 weights (w2, w3) = (12789, 25941611); resolution 1.120e-04 mW/pixel.

| Palette | Encoded (F1, F2, F3) | Separation (normalized) | Fidelity (weighted ΔE00) | Power (mW/pixel) | Nexus One screen (mW) |
| --- | --- | --- | --- | --- | --- |
| original (feasible: False) | (21, 0, 5940) | 0.621 | 0.000 | 1.8464e-04 | 436 |
| **maximum_separation** | (257, 15541022, 14937) | 2.608 | 15.541 | 4.6434e-04 | 543 |
| **minimum_deviation** | (21, 521546, 5959) | 0.621 | 0.522 | 1.8524e-04 | 436 |
| **minimum_power** | (24, 26463157, 2148) | 0.654 | 26.463 | 6.6782e-05 | 391 |
| **balanced** | (255, 6898013, 2789) | 2.580 | 6.898 | 8.6683e-05 | 398 |

Pairwise modeled power differences between representatives (unrendered):

| Pair | Δ power (mW/pixel) | Resolvable? |
| --- | --- | --- |
| maximum_separation − minimum_deviation | +2.791e-04 | yes |
| maximum_separation − minimum_power | +3.976e-04 | yes |
| maximum_separation − balanced | +3.777e-04 | yes |
| minimum_deviation − minimum_power | +1.185e-04 | yes |
| minimum_deviation − balanced | +9.855e-05 | NO |
| minimum_power − balanced | -1.990e-05 | NO |

Sampled nondominated points (encoded):

| F1 rank | F2 | F3 | Sep. | Fid. | Power | Sources |
| --- | --- | --- | --- | --- | --- | --- |
| 257 | 15541022 | 14937 | 2.608 | 15.541 | 4.643e-04 | payoff(1, 2, 3) |
| 257 | 18055793 | 10287 | 2.608 | 18.056 | 3.198e-04 | cell(3,3), cell(3,4), cell(4,3), cell(4,4) |
| 255 | 6898013 | 2789 | 2.580 | 6.898 | 8.668e-05 | cell(1,1), cell(1,2), cell(1,3), cell(1,4), cell(2,1), cell(2,2), cell(2,3), cell(2,4), cell(3,1), cell(3,2), cell(4,1), cell(4,2) |
| 24 | 26463157 | 2148 | 0.654 | 26.463 | 6.678e-05 | cell(4,0), payoff(3, 1, 2) |
| 21 | 521546 | 5959 | 0.621 | 0.522 | 1.852e-04 | cell(0,2), cell(0,3), cell(0,4), payoff(2, 1, 3) |

Phase 2A palettes on the same domains and constraints: 6; dominated by a sampled Math 5 point: 0.

## darkly-16

Power coefficients (encoded): 0–50278; blended constant 532 (held term 1.655e-05 mW/pixel; bound 5.580e-05); stage-2 weights (w2, w3) = (24488, 27624244); resolution 1.120e-04 mW/pixel.

| Palette | Encoded (F1, F2, F3) | Separation (normalized) | Fidelity (weighted ΔE00) | Power (mW/pixel) | Nexus One screen (mW) |
| --- | --- | --- | --- | --- | --- |
| original (feasible: False) | (121, 0, 5940) | 0.621 | 0.000 | 1.8464e-04 | 436 |
| **maximum_separation** | (1105, 28145790, 26565) | 2.792 | 28.146 | 8.2580e-04 | 682 |
| **minimum_deviation** | (121, 521546, 5959) | 0.621 | 0.522 | 1.8524e-04 | 436 |
| **minimum_power** | (140, 26638802, 2077) | 0.676 | 26.639 | 6.4605e-05 | 390 |
| **balanced** | (1073, 5416095, 4009) | 2.709 | 5.416 | 1.2466e-04 | 413 |

Pairwise modeled power differences between representatives (unrendered):

| Pair | Δ power (mW/pixel) | Resolvable? |
| --- | --- | --- |
| maximum_separation − minimum_deviation | +6.406e-04 | yes |
| maximum_separation − minimum_power | +7.612e-04 | yes |
| maximum_separation − balanced | +7.011e-04 | yes |
| minimum_deviation − minimum_power | +1.206e-04 | yes |
| minimum_deviation − balanced | +6.057e-05 | NO |
| minimum_power − balanced | -6.006e-05 | NO |

Sampled nondominated points (encoded):

| F1 rank | F2 | F3 | Sep. | Fid. | Power | Sources |
| --- | --- | --- | --- | --- | --- | --- |
| 1105 | 28145790 | 26565 | 2.792 | 28.146 | 8.258e-04 | cell(4,4), payoff(1, 2, 3) |
| 1073 | 5416095 | 4009 | 2.709 | 5.416 | 1.247e-04 | cell(1,1), cell(1,2), cell(1,3), cell(1,4), cell(2,1), cell(2,2), cell(2,3), cell(2,4), cell(3,1), cell(3,2), cell(3,3), cell(3,4), cell(4,1), cell(4,2), cell(4,3) |
| 140 | 26638802 | 2077 | 0.676 | 26.639 | 6.461e-05 | cell(4,0), payoff(3, 1, 2) |
| 121 | 521546 | 5959 | 0.621 | 0.522 | 1.852e-04 | cell(0,1), cell(0,2), cell(0,3), cell(0,4), payoff(2, 1, 3) |

Phase 2A palettes on the same domains and constraints: 4; dominated by a sampled Math 5 point: 0.

## lux-8

Power coefficients (encoded): 0–50278; blended constant 998 (held term 3.102e-05 mW/pixel; bound 5.580e-05); stage-2 weights (w2, w3) = (91387, 38565945); resolution 1.120e-04 mW/pixel.

| Palette | Encoded (F1, F2, F3) | Separation (normalized) | Fidelity (weighted ΔE00) | Power (mW/pixel) | Nexus One screen (mW) |
| --- | --- | --- | --- | --- | --- |
| original (feasible: False) | (41, 0, 92397) | 0.667 | 0.000 | 2.8723e-03 | 1468 |
| **maximum_separation** | (249, 23799705, 25525) | 2.540 | 23.800 | 7.9346e-04 | 670 |
| **minimum_deviation** | (41, 1390185, 94149) | 0.667 | 1.390 | 2.9268e-03 | 1489 |
| **minimum_power** | (31, 39956130, 2762) | 0.579 | 39.956 | 8.5855e-05 | 398 |
| **balanced** | (227, 19398194, 13085) | 2.324 | 19.398 | 4.0672e-04 | 521 |

Pairwise modeled power differences between representatives (unrendered):

| Pair | Δ power (mW/pixel) | Resolvable? |
| --- | --- | --- |
| maximum_separation − minimum_deviation | -2.133e-03 | yes |
| maximum_separation − minimum_power | +7.076e-04 | yes |
| maximum_separation − balanced | +3.867e-04 | yes |
| minimum_deviation − minimum_power | +2.841e-03 | yes |
| minimum_deviation − balanced | +2.520e-03 | yes |
| minimum_power − balanced | -3.209e-04 | yes |

Sampled nondominated points (encoded):

| F1 rank | F2 | F3 | Sep. | Fid. | Power | Sources |
| --- | --- | --- | --- | --- | --- | --- |
| 249 | 23799705 | 25525 | 2.540 | 23.800 | 7.935e-04 | payoff(1, 2, 3) |
| 249 | 26910789 | 15938 | 2.540 | 26.911 | 4.954e-04 | cell(3,1), cell(3,2), cell(3,3), cell(3,4), cell(4,1), cell(4,2), cell(4,3), cell(4,4) |
| 227 | 19398194 | 13085 | 2.324 | 19.398 | 4.067e-04 | cell(2,1), cell(2,2), cell(2,3), cell(2,4) |
| 207 | 10227482 | 72040 | 2.147 | 10.227 | 2.239e-03 | cell(1,4) |
| 201 | 10464359 | 69356 | 1.986 | 10.464 | 2.156e-03 | cell(1,3) |
| 41 | 1390185 | 94149 | 0.667 | 1.390 | 2.927e-03 | cell(0,4), payoff(2, 1, 3) |
| 31 | 39956130 | 2762 | 0.579 | 39.956 | 8.585e-05 | cell(4,0), payoff(3, 1, 2) |

Phase 2A palettes on the same domains and constraints: 7; dominated by a sampled Math 5 point: 0.

## lux-16

Power coefficients (encoded): 0–50278; blended constant 998 (held term 3.102e-05 mW/pixel; bound 5.580e-05); stage-2 weights (w2, w3) = (91892, 42165722); resolution 1.120e-04 mW/pixel.

| Palette | Encoded (F1, F2, F3) | Separation (normalized) | Fidelity (weighted ΔE00) | Power (mW/pixel) | Nexus One screen (mW) |
| --- | --- | --- | --- | --- | --- |
| original (feasible: False) | (160, 0, 92397) | 0.667 | 0.000 | 2.8723e-03 | 1468 |
| **maximum_separation** | (1112, 19279581, 64149) | 2.757 | 19.280 | 1.9942e-03 | 1131 |
| **minimum_deviation** | (160, 1390185, 94149) | 0.667 | 1.390 | 2.9268e-03 | 1489 |
| **minimum_power** | (15, 43555907, 2257) | 0.214 | 43.556 | 7.0183e-05 | 392 |
| **balanced** | (1053, 21468242, 4792) | 2.629 | 21.468 | 1.4894e-04 | 422 |

Pairwise modeled power differences between representatives (unrendered):

| Pair | Δ power (mW/pixel) | Resolvable? |
| --- | --- | --- |
| maximum_separation − minimum_deviation | -9.326e-04 | yes |
| maximum_separation − minimum_power | +1.924e-03 | yes |
| maximum_separation − balanced | +1.845e-03 | yes |
| minimum_deviation − minimum_power | +2.857e-03 | yes |
| minimum_deviation − balanced | +2.778e-03 | yes |
| minimum_power − balanced | -7.876e-05 | NO |

Sampled nondominated points (encoded):

| F1 rank | F2 | F3 | Sep. | Fid. | Power | Sources |
| --- | --- | --- | --- | --- | --- | --- |
| 1112 | 19279581 | 64149 | 2.757 | 19.280 | 1.994e-03 | payoff(1, 2, 3) |
| 1112 | 22081935 | 27963 | 2.757 | 22.082 | 8.692e-04 | cell(2,2), cell(2,3), cell(2,4) |
| 1112 | 25175754 | 19439 | 2.757 | 25.176 | 6.043e-04 | cell(3,1), cell(3,2), cell(3,3), cell(3,4), cell(4,1), cell(4,2), cell(4,3), cell(4,4) |
| 1053 | 21468242 | 4792 | 2.629 | 21.468 | 1.489e-04 | cell(2,1) |
| 994 | 11405974 | 69818 | 2.506 | 11.406 | 2.170e-03 | cell(1,3), cell(1,4) |
| 533 | 11681104 | 44960 | 1.450 | 11.681 | 1.398e-03 | cell(1,2) |
| 160 | 1390185 | 94149 | 0.667 | 1.390 | 2.927e-03 | cell(0,4), payoff(2, 1, 3) |
| 15 | 43555907 | 2257 | 0.214 | 43.556 | 7.018e-05 | cell(4,0), payoff(3, 1, 2) |

Phase 2A palettes on the same domains and constraints: 8; dominated by a sampled Math 5 point: 0.

## Secondary: restricted Lee & Song lookup table

- darkly-16: STRUCTURALLY_INFEASIBLE (empty restricted domains); not solved, not relaxed; roles without any LUT candidate: success, danger, warning, info, chart-series; originals in LUT: 1/11.
- darkly-8: STRUCTURALLY_INFEASIBLE (empty restricted domains); not solved, not relaxed; roles without any LUT candidate: success, danger, warning, info, chart-series; originals in LUT: 1/11.
- flatly-16: STRUCTURALLY_INFEASIBLE (empty restricted domains); not solved, not relaxed; roles without any LUT candidate: success, danger, warning, info, chart-series; originals in LUT: 2/11.
- flatly-8: STRUCTURALLY_INFEASIBLE (empty restricted domains); not solved, not relaxed; roles without any LUT candidate: success, danger, warning, info, chart-series; originals in LUT: 2/11.
- lux-16: STRUCTURALLY_INFEASIBLE (empty restricted domains); not solved, not relaxed; roles without any LUT candidate: success, danger, warning, info, chart-series; originals in LUT: 2/11.
- lux-8: STRUCTURALLY_INFEASIBLE (empty restricted domains); not solved, not relaxed; roles without any LUT candidate: success, danger, warning, info, chart-series; originals in LUT: 2/11.
