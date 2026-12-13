# Publication evidence index

This packet consolidates the accepted Phase 1A–2B results and the later research-finalization phases (R1–R7), whose final adopted results are in [tables/final_results.csv](tables/final_results.csv) and [../FINAL_RESEARCH_FACTS.md](../FINAL_RESEARCH_FACTS.md). It is organized by claim and source so numerical values can be copied into a manuscript with their scope and units intact.

## Tables and figures

The table CSVs preserve input precision. The LaTeX fragments round values for display, use `booktabs`, and are intended for two-column floats inside `IEEEtran`.

| Publication item | Table or figure |
| --- | --- |
| Dataset, graph, and pixel characteristics | [CSV](tables/dataset.csv) · [LaTeX](tables/dataset.tex) |
| Original palette metrics under the primary scenarios and retained proxy | [CSV](tables/originals.csv) · [LaTeX](tables/originals.tex) |
| Original and optimized endpoints | [CSV](tables/endpoints.csv) · [LaTeX](tables/endpoints.tex) |
| Bi-objective sampled fronts and certification | [CSV](tables/pareto.csv) · [LaTeX](tables/pareto.tex) · [Vector PDF](../../figures/generated/phase2c/sampled-pareto.pdf) |
| Paired runtime and certification | [CSV](tables/runtime.csv) · [LaTeX](tables/runtime.tex) · [Vector PDF](../../figures/generated/phase2c/solver-comparison.pdf) |
| Critical floor, fidelity weighting, and tritan-model sensitivity | [Floor and weights CSV](tables/sensitivity.csv) · [LaTeX](tables/sensitivity.tex) · [Tritan CSV](tables/tritan_sensitivity.csv) · [LaTeX](tables/tritan_sensitivity.tex) · [Vector PDF](../../figures/generated/phase2c/sensitivity.pdf) |
| Final adopted results: six exact-front instances and 18 ε-cover configurations | [CSV](tables/final_results.csv) (built by [r7_accounting.py](../../research_finalization/r7_accounting.py)) |
| Original and balanced dashboards | [Metrics CSV](tables/balanced_renders.csv) · [LaTeX](tables/balanced_renders.tex) · [Comparison PDF](../../figures/generated/phase2c/dashboard-comparison.pdf) |
| Six invalid threshold-search subproblems | [CSV](tables/threshold_diagnostics.csv) · [LaTeX](tables/threshold_diagnostics.tex) · [Diagnostic note](DIAGNOSTICS.md) |

## Source map for reported numbers

### Phase 1A · Data, rendering and technical validation

| Reported evidence | Authoritative source and lookup |
| --- | --- |
| Apple M1, 8 GB, macOS 15.1.1 arm64, CPython 3.13.11, 23 locked packages and direct version pins | The render provenance records the runtime, and the dependency lock gives all pins. The [setup note](EXPERIMENTAL_SETUP.md#hardware-and-software) records the hardware inspection and distinguishes Playwright from its embedded driver. [Render provenance](../../data/derived/phase1a/provenance.json) · [Lock file](../../requirements-phase1a.lock) |
| Bootswatch 5.3.8, Flatly/Darkly/Lux, MIT release checksums | Look up each theme CSS and the license in the [source manifest](../../data/bootswatch-5.3.8.json). |
| Chromium 159.0.8154.6 revision 1255, 960 × 540 viewport, scale 1, dark mode for Darkly, light mode for Flatly/Lux, three original PNGs and six masks | Browser settings, modes, and PNG hashes are in `browser` and `themes`. Phase 1C replays whether each PNG matches the accepted Phase 1A bytes. [Render provenance](../../data/derived/phase1a/provenance.json) · [Replay audit](../../data/derived/phase1c/dashboard_audit.json) |
| 33 color rows, 11 roles per theme, 518,400 pixels, 509,095 solid, 9,305 blended, zero unmapped per screenshot | Group the CSVs by `theme` and, for pixels, by `classification`. [Color roles](../../data/derived/phase1a/color_roles.csv) · [Pixel areas](../../data/derived/phase1a/pixel_areas.csv) |
| Binary MILP optimum (1, 0, 1), objective 9, gap 0. Reference PNG 4 × 2 with role counts 3 and 2, blended count 2, unmapped count 1 | These are known-answer assertions in the [technical tests](../../tests/test_phase1a.py). |

### Phase 1B · Color metrics and graph construction

| Reported evidence | Authoritative source and lookup |
| --- | --- |
| Three graphs, six instances, 8/16 candidates per role, 792 candidate and fidelity rows, 42,240 primary distances | Use `instances[].candidate_rows` and `pairwise_distance_rows`, or count the CSV rows. The candidate count is the sum of records over both nested sizes and all roles. [Instances](../../data/derived/phase1b/instances.json) · [Candidates](../../data/derived/phase1b/candidates.csv) · [Fidelity](../../data/derived/phase1b/fidelity.csv) · [Distances](../../data/derived/phase1b/pairwise_distances.csv) |
| Normal identity, severity 100 Machado endpoints, clipping at [0, 1] and the 10⁻⁶ reporting tolerance, D65 CIELAB, CIEDE2000, 5 ΔE00 critical floor, 10 ΔE00 normalization and equal 1/11 weights | Use `vision`, `metrics` and `experimental_parameters`. [Provenance](../../data/derived/phase1b/provenance.json) · [Gamut counts](../../data/derived/phase1b/gamut_clipping.json) |
| All 34 Sharma cases and maximum absolute error 4.95 × 10⁻⁵ ΔE00. Unrounded contrast decisions at 3:1 and 4.5:1 | Reference source and hash, asserted rounding tolerance, and independently recomputed error. [Reference manifest](../../data/phase1b-sources.json) · [Metric tests](../../tests/test_color_metrics.py) · [Phase 2C audit](audit.json) |
| Original-palette per-scenario minima, zero fidelity deviation, no 5 ΔE00 floor violations, and 4/3/4 contrast failures involving subtitles, status labels, chart ticks and two chart-bar failures | Use `minimum_delta_e2000_by_scenario`, `status_pairs_below_floor` and the per-context `contrast` arrays. Phase 1B's `tritanopia` key is the Machado proxy. [Phase 1B originals](../../data/derived/phase1b/original_metrics.json) |

### Phase 1C · Corrected instances and endpoint feasibility

| Reported evidence | Authoritative source and lookup |
| --- | --- |
| Brettel correction, pinned DaltonLens revision, Unlicense, linear sRGB projection, 216 swatches within one RGB code value of the upstream byte API | [Scientific provenance](../../data/derived/phase1c/provenance.json) · [Byte API regression](../../tests/test_phase1c.py) · [Brettel clipping statistics](../../data/derived/phase1c/gamut_clipping.json) |
| Six feasible corrected instances with original and optimized separation and fidelity values, optimal solver stages and zero violations for the 12 optimized palettes | Use `instances[].feasibility`, `original` and `optimized`. The [endpoints table](tables/endpoints.csv) was cross-checked against this file and Phase 2A. [Phase 1C results](../../data/derived/phase1c/instances.json) |
| 11 live roles, eight contrast contexts, 9,305 blended and zero unmapped per theme, same-RGB ambiguity and nine byte-identical browser replays | Use `themes[].contrast_context_observations`, `shared_original_rgb_groups`, and `replayed_pngs_match_phase1a`. [Dashboard audit](../../data/derived/phase1c/dashboard_audit.json) |
| 42,240 corrected distances, 10,560 sensitivity-only distances, 10⁻⁶ weighted ΔE00 per-role rounding and exact separation ranks | [Primary distances](../../data/derived/phase1c/pairwise_distances.csv) · [Proxy distances](../../data/derived/phase1c/sensitivity_distances.csv) · [Instance encoding](../../data/derived/phase1c/instances.json) |

### Phase 2A · Bi-objective Pareto analysis

| Reported evidence | Authoritative source and lookup |
| --- | --- |
| 12 caps per instance, 72 paired budgets and 144 method runs, 41 retained points, 72 certified budget winners | Count by `instance`, `budget_index` and `method`. The JSON preserves separate encoded and unrounded nondominance filters. [Solver run CSV](../../results/generated/phase2a/solver_runs.csv) · [Sampled front](../../results/generated/phase2a/sampled_front.csv) · [Encoded front](../../results/generated/phase2a/encoded_front.csv) · [Analysis JSON](../../results/generated/phase2a/analysis.json) |
| Three seconds requested per method/cap. Threshold certified 66/72 at a median of 0.074 s and marginal certified 48/72 at a median of 1.127 s. The marginal method resolved all six rejected threshold searches. | Use the full unfiltered `runs` array for medians and `stage1.notes` for stops. [Run data](../../results/generated/phase2a/solver_runs.csv) · [Stage details](../../results/generated/phase2a/analysis.json) · [Runtime table](tables/runtime.csv) |
| All per-instance Pareto counts and reported endpoint coordinates. The 5.5 × 10⁻⁶ theoretical and 1.51 × 10⁻⁶ observed fidelity encoding error in weighted ΔE00. | [Sampled front](../../results/generated/phase2a/sampled_front.csv) · [Endpoint table](tables/endpoints.csv) · [Phase 2C audit](audit.json) |
| 12 renders including nine optimized and three originals. Zero failed contrast contexts for optimized renders and 4/3/4 failures for originals. Balanced palette coordinates | See `selected_16_candidate_palettes` and per-render `failed_contexts` and `contrast`. [Selected palettes](../../results/generated/phase2a/analysis.json) · [Render manifest](../../results/generated/phase2a/render_validation.json) · [Render files](../../results/generated/phase2a/renders) |

### Phase 2B · Sensitivity and diagnostics

| Reported evidence | Authoritative source and lookup |
| --- | --- |
| 30 feasible configurations, 90 encoded-certified points, 94 attempts, 10.30 s summed ε-attempt runtime and zero active hard violations | Use `cases`, `points[].winner`, and `points[].attempts` for counts and runtime. The runtime sum excludes separately logged feasibility solves. [Sensitivity JSON](../../results/generated/phase2b/sensitivity.json) · [Point CSV](../../results/generated/phase2b/sensitivity.csv) · [Phase 2C audit](audit.json) |
| Effects of floors 3/5/10, area weighting and Brettel/Machado cross-scoring, including Flatly-16 at encoded cap 13,917,423 and 26.08 versus 25.28 ΔE00 under Brettel scoring | Use `variant`, `point`, `encoded_cap`, `brettel_separation_delta_e2000`, `equal_fidelity_delta_e2000`, and `area_fidelity_delta_e2000`. [Point CSV](../../results/generated/phase2b/sensitivity.csv) · [Floor and weights table](tables/sensitivity.csv) · [Tritan table](tables/tritan_sensitivity.csv) |
| Six presolve-on status-0 vectors, eight one-color equalities with activity zero, presolve-off status 2 and six certified full-budget recoveries | Each case records options, raw statuses, vectors, row residuals and bounds, plus the accepted marginal comparison. [Threshold diagnostics JSON](../../results/generated/phase2b/threshold_diagnostics.json) · [Diagnostic note](DIAGNOSTICS.md) |

## Research finalization (R1–R7)

These records post-date the accepted Phase 1A–2B packet. They add evidence and do not change any accepted result or hashed file.

| Item | Content |
| --- | --- |
| [R1 report](../../research_finalization/R1_REPORT.md) · [results](../../research_finalization/results/results.json) · [table](tables/r1_additional_verification.csv) | Independent CP-SAT verification of the 296 representatives added by Math 10B recovery (claim C06): attainability and nondominance of individual vectors. The 3,289 historical records of C04 are unchanged; at that stage 3,289 + 296 = 3,585 records (3,183 unique pairs; superseded by claim Q01; [count script](../../research_finalization/count_unique_vectors.py)). |
| [R2 report](../../research_finalization/R2_REPORT.md) · [R2B report](../../research_finalization/R2B_REPORT.md) · `research_finalization/r2_receipts/` | Fresh reproduction of the matrix in a clean clone, one receipt per command, with the status of all 18 rows and the confirmed defects. |
| [REPRODUCTION_MATRIX.md](REPRODUCTION_MATRIX.md) | Commands, invariants and the actual status of each row. It separates fresh execution, checkpoint continuation and stored-result verification. |
| [external_validation/ACQUISITION.md](../../external_validation/ACQUISITION.md) | Where the four third-party archives come from, their hashes, and why they must not be redistributed. |
| [R5 report](../../research_finalization/R5_REPORT.md) · [certificates](../../research_finalization/r5/certificates/certificates.json) · [table](tables/r5_medium_cover_certification.csv) | The flatly-16 and lux-16 medium ε-covers, completed and independently certified (claim E07): +108 and +115 representatives, each attained and nondominated, with encoded and raw exact-ε coverage certificates. Adopted checkpoints are in `research_finalization/r5/state/`. Records at that stage: 3,808 (3,363 unique instance–vector pairs); final totals are in claim Q01. |
| [R3 report](../../research_finalization/R3_REPORT.md) · [results](../../research_finalization/r3/results.json) · [table](tables/r3_min_power_sensitivity.csv) | Minimum-power tie-break analysis (claim T04): at exactly minimum encoded power the separation is already maximal (lux-16 2.14 ΔE00); a 6-unit power budget raises it to 12.6–17.5 ΔE00. The 6 units are an arbitrary sensitivity budget (the encoding's rounding bound), not a physical threshold; the power model's resolution is far coarser. |
| [R4 report](../../research_finalization/R4_REPORT.md) · [R6 report](../../research_finalization/R6_REPORT.md) · [table](tables/r6_exact_front_completeness.csv) · [NSGA-II table](tables/r6_nsga2_exact_reference.csv) | flatly-8 (1,680 vectors) and lux-8 (1,050) exact encoded fronts: +841 independently verified vectors over the accepted sets (R4) and CP-SAT global completeness certificates (R6, claim E08); NSGA-II compared with the complete fronts from stored runs (B06). Checkpoints are in `research_finalization/r4/state/`; the historical MILP checkpoints are unchanged. Records at that stage: 4,649 (4,046 unique instance–vector pairs), superseded by the totals in claim Q01. |

| [R6A](../../research_finalization/R6A_REPORT.md) · [certificates](../../research_finalization/r6a/certificates_final.json) | The three K = 16 fine ε-covers (39, 549, 473 representatives), enumerated from empty state and certified: encoded coverage, refined raw coverage (claim E09), all representatives verified. |
| [R6B](../../research_finalization/R6B_REPORT.md) · [R6C](../../research_finalization/R6C_REPORT.md) · [R6F](../../research_finalization/R6F_REPORT.md) · [R6G](../../research_finalization/R6G_REPORT.md) · [R6H](../../research_finalization/R6H_REPORT.md) · [R6I](../../research_finalization/R6I_REPORT.md) | K = 16 exact enumeration in bounded continuations with independent certification: darkly-16 complete (3,990; claim P04), flatly-16 (5,303) and lux-16 (3,173) certified partial with verified counterexamples (claim P05); CP-SAT box recovery (claim S02); R6I closes the last 460 individual certificates after a failed first attempt and one approved rerun. Superseded continuation states stay on disk and are not summed. |
| [R6E](../../research_finalization/R6E_REPORT.md) · [validation](../../research_finalization/r6e/validation.json) · [benchmark](../../research_finalization/r6e/benchmark.json) | Indexed inheritance lookup for the box enumerator: 0 mismatches over 151,764 replayed decisions, matched end-to-end speedups 6.3× / 4.2× / 2.2×, lookup-only latency gains reported separately (claims A01–A04). The R6D bottleneck analysis has no stored artifact; only the R6E report cites its figures. |
| [r7_accounting.py](../../research_finalization/r7_accounting.py) · [accounting.json](../../research_finalization/r7/accounting.json) · [final_results.csv](tables/final_results.csv) | R7: every adopted count recomputed from stored artifacts: 15,862 certified exact-front vectors, 18 ε-covers, 17,797 verification records, 16,734 unique instance–vector pairs (claims Q01, E10, E11). |
| [../FINAL_RESEARCH_FACTS.md](../FINAL_RESEARCH_FACTS.md) · [../PAPER_FIGURE_TABLE_PLAN.md](../PAPER_FIGURE_TABLE_PLAN.md) · [../LITERATURE_INVENTORY.md](../LITERATURE_INVENTORY.md) | Authoritative manuscript inputs (R7). |

Nondominance of a stored vector (C04, C06, E07, E08, P04, P05) is not ε-coverage of the feasible set (E02, E03, E07, E09) and not completeness of a front (C03, E08, P04). Complete encoded Pareto fronts exist for darkly-8, flatly-8, lux-8 and darkly-16; flatly-16 and lux-16 are certified partial fronts. Completeness here is in encoded units, not raw objectives.

## Tests, preservation and reproduction

The historical phase reports recorded 14, 35, 41, 45 and 49 project tests respectively for Phase 1A, 1B, 1C, 2A and 2B. The corresponding tests remain in [tests/](../../tests). Historical pytest output and timings were reported in chat. Separate repository receipts for those invocations are unavailable. The [Phase 2C test receipt](test_receipt.json) captures a fresh run of the five unchanged suites.

The accepted Phase 1A–1B, Phase 1A–1C, Phase 1A–2A and Phase 1A–2B output sets contain 23, 41, 63 and 70 files respectively, counting the associated plots and rendered PNGs. The [input hash manifest](accepted_inputs.sha256) lists the 70 Phase 1A–2B artifacts. The [audit note](AUDIT.md) records the comparisons and remaining verification limits.

Run from the repository root using the existing lock and accepted outputs.

```sh
MPLCONFIGDIR="$PWD/.cache/phase1a/matplotlib" .venv/bin/python -B paper/evidence/build_tables.py
MPLCONFIGDIR="$PWD/.cache/phase1a/matplotlib" .venv/bin/python -B paper/evidence/build_figures.py
.venv/bin/python -B paper/evidence/run_tests.py
LC_ALL=C shasum -a 256 -c paper/evidence/accepted_inputs.sha256
```

Use normal Chromium launch access for the test command. The old phase commands remain in the [project README](../../README.md). The [experimental setup](EXPERIMENTAL_SETUP.md) records the software, solver settings, figure sizes, and study limits.
