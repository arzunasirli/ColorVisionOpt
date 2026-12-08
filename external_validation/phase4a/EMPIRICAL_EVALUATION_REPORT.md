# Phase 4A · External empirical evaluation

**ColorVisionOpt · 9 December 2026**

Normal CIEDE2000 distances agreed most strongly with the color-typical cohort’s judgments. Machado protan and deutan distances had positive median paired differences in the screened color-atypical cohort. In AndroWatts, the fixed PowerTutor RGB summary closely tracked Pixel 8 display-rail rankings within reported brightness levels. Both findings apply to the respective external tasks and measurement conditions.

## A · Nominal RGB and human dissimilarity

The OSF matrices use the same 93 RGB hex codes on both axes and store dissimilarity on a 0–7 scale, with larger values meaning more dissimilar. The source task used 0–7 directly for the typical cohort and −4 to +4 excluding zero for the atypical cohort, with the same direction. Each matrix cell is a processed participant–pair response and can aggregate repeated ratings. The source used a double pass, and the available raw atypical exports contain repeated scores for the same stimulus pairs. These exports also contain duplicate records. The processed matrices do not retain the pass counts per cell. Matrix symmetry, including missingness, was verified before retaining one triangle. We dropped 1,448 typical and 236 atypical observed self-pairs, kept zeros, and left missing pairs missing. The primary samples contain 66,712 typical and 20,280 atypical nonself participant–pair cells. [Source experiment and methods](https://pmc.ncbi.nlm.nih.gov/articles/PMC11926686/) · [OSF deposit](https://osf.io/9xwr2/)

The anomalous matrix has 158 distinct nonself pairs against the source’s 81-pair atypical design. Its bytes match two other processed copies. We searched 1,365 raw session CSVs using the deposited aliases and compared its pair set with 539 compatible atypical session exports. The signed PsychoJS RGB triples map to the deposited hex labels by truncating `(channel + 1) × 127.5`. No alias matched a raw file or its contents. The best single-session overlap was nine pairs, with zero exact mean-score matches at that overlap. The underlying session composition is unresolved. The primary atypical analysis excludes the matrix and the sensitivity analysis includes it unchanged. This changes median ρ by at most 0.0025 and median paired Δρ by at most 0.0022 across the four predictors.

We assumed nominal encoded sRGB for the hex labels, applied the repository’s Machado severity-100 protan/deutan and Brettel tritan simulations, and used its clipped sRGB → D65 CIELAB → CIEDE2000 path. Of 93 colors, 18 protan, 10 deutan and 13 tritan outputs needed clipping. For each participant we correlated distance ranks and dissimilarity ranks with midranks for ties. We excluded participants with fewer than three usable pairs or constant ranks if present. No primary exclusion met those conditions. Raw reaction times were used only to detect duplicate exports during the anomaly audit.

| Cohort | Predictor | Median ρ (95% CI) | Median paired Δρ vs normal (95% CI) |
| --- | --- | ---: | ---: |
| Typical (426) | Normal | 0.641 [0.627, 0.651] | Reference |
| | Machado protan | 0.464 [0.449, 0.472] | −0.176 [−0.182, −0.171] |
| | Machado deutan | 0.470 [0.457, 0.481] | −0.167 [−0.173, −0.158] |
| | Brettel tritan | 0.547 [0.539, 0.564] | −0.080 [−0.085, −0.073] |
| Screened atypical (256) | Normal | 0.623 [0.606, 0.645] | Reference |
| | Machado protan | 0.669 [0.647, 0.684] | +0.055 [+0.025, +0.079] |
| | Machado deutan | 0.672 [0.646, 0.687] | +0.037 [+0.019, +0.057] |
| | Brettel tritan | 0.489 [0.473, 0.502] | −0.125 [−0.137, −0.109] |

The paired statistic is the median of participant-wise differences. In the screened atypical cohort, 155 of 256 participants had positive protan differences, 160 had positive deutan differences and 25 had positive tritan differences. These predictors are evaluated on nominal inputs shown on participants’ own displays. Screening mainly targeted red–green deficiency and provides no individual subtype labels. The rank results cannot identify individual subtypes, establish CVD thresholds, or certify dashboard usability.

[Participant distributions (PDF)](human_perception.pdf) · [Summary CSV](human_summary.csv) · [Histogram CSV](human_distributions.csv)

## B · AndroWatts physical OLED evidence

The source paper describes Google Pixel 8 G9BQD tests with hardware ODPM probes downstream of the battery, which can cover more than one component per rail. We selected its reported display rail, `Display_ENERGY_AVG_UWS`, and kept the separately reported `L22M_DISP` rail out of the outcome. The supplied Perfetto parser reads cumulative energy in µW·s (µJ). It divides its weighted sample-energy increments by polling seconds to emit the matched average column in µW. The cumulative `Display_ENERGY_UW` column retains energy units despite its name. The brightness value is an ordered device setting with unknown conversion to luminance. The paper lists 1–100. The deposit includes eight level-zero scenarios, so we report a separate sensitivity. [AndroWatts archive](https://doi.org/10.5281/zenodo.14314943) · [Measurement paper](https://zenodo.org/records/15224281)

RGB columns are mean screenshot code values from mixed workloads. They summarize a screenshot acquired after the trace and cannot recover the displayed pixel distribution or its changes during the run. We computed the historical Nexus One PowerTutor content term on those three means, with no intercept, screen area or model fitting. For the pooled analysis, we compared that score, the recorded device level alone, and the score multiplied by the recorded level divided by 100. This multiplier encodes a fixed linear ranking hypothesis and makes no photometric or cross-device wattage conversion.

The primary range contains **992** scenarios. The exact-brightness analysis retained **96** of 100 levels with at least five scenarios, covering **977** scenarios. The equally weighted mean within-level ρ was **0.945** (95% CI **[0.905, 0.948]**), with median **0.969** and zero negative level correlations. Pair concordance averaged **0.940**, counting prediction ties as half and ignoring outcome ties. Brightness alone is constant within each exact stratum, giving undefined ρ and concordance 0.500.

| Pooled predictor | ρ at levels 1–100 (95% CI) | ρ including level zero |
| --- | ---: | ---: |
| Brightness alone | 0.727 [0.689, 0.760] | 0.697 |
| RGB content summary alone | 0.629 [0.582, 0.673] | 0.631 |
| Brightness × RGB content summary | 0.995 [0.994, 0.995] | 0.960 |

The pooled paired difference between the combined score and brightness alone was **+0.268 [0.235, 0.305]**. The content term alone ranked worse than brightness alone in the pooled comparison. Including zero makes the combined score tie those eight scenarios and reduces pooled agreement. The exact-level content comparison remains similar (mean ρ **0.946**). The high correlations concern the ordering of one device’s rail readings across these workloads. Absolute power agreement, per-pixel performance and energy savings remain unevaluated.

[OLED rankings (PDF)](oled_rankings.pdf) · [Per-level CSV](oled_by_brightness.csv) · [Pooled CSV](oled_pooled_summary.csv)

## C · Local confusion directions

We compared the reported major axes with the least-sensitive directions of the simulated chromaticity maps. Around each published u′v′ center we formed central differences with a step of 0.0001 along each axis. We converted the offsets via CIE xyY/XYZ to nominal encoded sRGB under D65, evaluated the existing simulator, and mapped the output to u′v′. The least-sensitive right singular vector of the local Jacobian gives the input direction. The mapping uses equal luminance of 12.3 cd/m² against a nominal 100 cd/m² white. This constructed reference represents an isoluminant slice, not the experiment’s luminance noise or original monitor. All evaluated perturbations stayed in gamut before and after simulation. Using 7.6 and 17.0 cd/m² or halving the finite-difference step shifted predictions by less than 0.01°. Errors are acute axial angles modulo 180°. We summarized errors by the median per person, grouping the tritanope’s two eyes within one person, then took group medians. We excluded 15 normal-observer ellipses from this specified dichromat-direction comparison. [Original Regan study](https://doi.org/10.1016/0042-6989(94)90203-8) · [Ellipse transcription](https://grkmyldz148.github.io/color-perception-datasets/datasets/regan_1994_cvd_ellipses.html)

| Source classification | People | Ellipses | Median participant axial error |
| --- | ---: | ---: | ---: |
| Protanopia | 1 | 3 | 1.96° |
| Protanomaly | 4 | 12 | 2.10° |
| Deuteranopia | 2 | 5 | 3.29° |
| Deuteranomaly | 13 | 38 | 2.82° |
| Acquired tritanopia | 1 | 6 | 1.06° |

The deuteranomaly group includes a participant whose median error was 40.28°. The tritan comparison describes one acquired case and supports no population inference. The result concerns local directions in the chosen coordinate plane. It does not test ellipse sizes, individual severity, or global perceptual distances.

[Axial error ranges (PDF)](confusion_directions.pdf) · [Summary CSV](confusion_summary.csv)

## Reproduction and checks

From repository root, use the existing environment and verified local archives.

```sh
MPLCONFIGDIR=/tmp/colorvisionopt-phase4a-mpl PYTHONHASHSEED=0 PYTHONPATH=src:. \
  .venv/bin/python external_validation/phase4a/analyze.py
MPLCONFIGDIR=/tmp/colorvisionopt-phase4a-mpl PYTHONPATH=src:. \
  .venv/bin/python -m pytest -q external_validation/phase4a/test_phase4a.py
```

The run used Python 3.13.11, NumPy 2.2.6, SciPy 1.15.3, colour-science 0.4.7, Colorspacious 1.1.2 and Matplotlib 3.10.3. The 95% intervals use 5,000 percentile bootstrap replicates. A resamples participants separately by cohort (seeds 20261209 and 20261210), using the same participant draws for the scenario and baseline. B resamples scenarios within each fixed brightness level for the mean of stratum correlations and resamples scenarios together for pooled correlations (seed 20261211). A constant-rank stratum in an individual bootstrap draw contributes no correlation to that draw. The intervals are descriptive and do not adjust for multiple comparisons. The five focused Phase 4A checks passed. The run emitted dependency deprecation warnings from Matplotlib’s parser. No model was fitted or tuned.

[Machine-readable results](empirical_results.json) · [Input provenance and checksums](../dataset_inventory.json)
