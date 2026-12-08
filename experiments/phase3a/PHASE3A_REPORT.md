# Phase 3A · Tri-objective palette evaluation

**Status: PASS.** All 24 frozen Math 5 selections and three original dashboards were rendered at 960 × 540 with the accepted Chromium configuration. The 24 selections matched their accepted role assignments, fidelity, normalized separation and area-weighted modeled power. All passed the eight audited WCAG contrast contexts and six critical separation constraints. The original screenshot hashes and archived mask counts matched. The detailed JSON includes per-edge, per-scenario distances, contrast ratios, pixel counts, and PNG hashes. [CSV](results.csv) · [JSON](results.json)

## Modeled power

PowerTutor estimates historical HTC Nexus One content-dependent display power at brightness 255. Each full-frame value weights every RGB pixel, including blends and antialiasing. The Math 5 approximation uses solid role fractions and holds residual pixel power at the original value. The largest absolute difference was 0.000024984 mW/pixel, within the 0.000055799 mW/pixel held-residual bound. No strict pairwise power ordering reversed among the four selections within any instance.

Sixteen selections had lower modeled content power than their original dashboard. Across all 24 selections, relative modeled change ranged from −98.42% to +343.25%. The percentage denominator is the original content-dependent modeled value, which can be small for Darkly. These values describe a historical device model and this fixture. Physical display power and battery life were outside the evaluation. The four selections per instance are sampled representatives.

| Instance | Minimum-power selection, modeled µW/pixel | Change from original |
| --- | ---: | ---: |
| Flatly / 8 | 0.05608 | −98.05% |
| Flatly / 16 | 0.05287 | −98.16% |
| Darkly / 8 | 0.05757 | −68.82% |
| Darkly / 16 | 0.05442 | −70.53% |
| Lux / 8 | 0.06288 | −97.81% |
| Lux / 16 | 0.04548 | −98.42% |

## Outputs and reproduction

The dashboard and CVD comparison PDFs contain raster screenshots with vector labels. The power and trade-off PDFs use vector plots. The CVD images illustrate simulated scenarios using Machado protan/deutan and Brettel tritan models. Individual perception varies.

- [Dashboards and vision PNGs](renders/)
- [Publication figures](figures/)
- [Historical model provenance](../../oled_model/data/powertutor_source.json)

Run from the repository root with the existing environment and Chromium launch access.

```sh
export PYTHONPATH=src:experiments:experiments/phase3a:.
export MPLCONFIGDIR="$PWD/.cache/phase1a/matplotlib"
.venv/bin/python -B experiments/phase3a/evaluate.py
.venv/bin/python -B experiments/phase3a/figures.py
.venv/bin/python -B -m pytest -q -p no:cacheprovider experiments/phase3a/test_phase3a.py
```

Three focused tests passed for pixel weighting, vision raster geometry, and selection coverage and render receipts.
