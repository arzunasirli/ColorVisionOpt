# Results selection for a 10-page IEEE paper

**Budget assumption:** IEEEtran two-column format, about 8.5 pages of body and about 1.5 pages of references. That leaves room for roughly six tables and four figures. Claim IDs refer to [CLAIM_LEDGER.csv](CLAIM_LEDGER.csv).

## 1. Main-paper evidence

### Tables

| # | Content | Claims | Build from (no new runs) |
| --- | --- | --- | --- |
| T1 | **Instances and problem size.** Themes, roles, K, log₁₀ assignment space, hard conflicts, original worst-case separation and WCAG failures | D01–D03 | `paper/evidence/tables/dataset.csv`, `originals.csv`; `math8/results/instances_report.json` |
| T2 | **Representative palettes per instance.** Original, minimum deviation, maximum separation, minimum modeled power and balanced; separation in raw ΔE00, fidelity in weighted ΔE00, modeled power in µW/pixel (unrounded area approximation and full render in separate columns), change in % | T01, T03, W02 | **Built:** `tables/representative_palettes.csv` / `.tex` (`build_consolidated_tables.py`) |
| T3 | **Certification status (core table).** Per instance and tolerance: set type (complete / ε-cover / partial / sampled), set size, MILP calls, HiGHS status, CP-SAT coverage status and CP-SAT member-nondominance status, kept separate | C02–C04, P02, E01, E02, E04 | **Built:** `tables/certification_status.csv` / `.tex` |
| T4 | **Exact MILP against heuristics.** Optimality rates (per run and best of 10), separation gap, runtime; add NSGA-II median HV and IGD+ as columns, or as a second panel | B01, B03 | `benchmarks/results/summary_best_of_seeds.csv`, `baseline_runs.csv`; `experiments/phase4c_fair_benchmark/results/summary.csv` |
| T5 | **Practical baselines on five layouts:** worst separation / deviation / modeled power change | B04, B05 | `experiments/phase5c_practical_baselines/results/baseline_results.csv` |
| T6 | **Robustness and external evidence.** Price of ignoring CVD (median and %), severity regret, power-coefficient τ, human ρ / Δρ, AndroWatts within-level ρ | R01–R03, V01, V02 | `math9b/results/a_price_of_ignoring_cvd.csv`; `math9/results/cvd_regret.csv`; `external_validation/phase4a/human_summary.csv`, `oled_pooled_summary.csv` |

### Figures

| # | Content | Existing file |
| --- | --- | --- |
| F1 | Method pipeline: render → role graph → certified MILP / ε-enumeration → CP-SAT certification → render audit | New drawing, no new data |
| F2 | Original and optimized dashboards with simulated CVD views (one theme) | `experiments/phase3a/figures/flatly-dashboard-comparison.pdf` or `flatly-8-vision.pdf` |
| F3 | darkly-8: complete 666-vector front with the ε-representatives (fine/medium/coarse) and the 5 ε-grid samples | `math10/figures/darkly8_eps_vs_exact.pdf` |
| F4 | Scalability of the formulations with K (8–64) | `math8/figures/scalability.pdf` |

Optional if space allows: `experiments/phase5c_practical_baselines/results/figures/power_separation.pdf`, or `math10/figures/computational_effort.pdf`.

### Text-only results (one or two sentences each)

- the negative results N01–N03 and N05;
- the automated pipeline: I01, I03, and I04 stated as a *scripted demonstration*;
- external confusion directions (V03);
- the CIEDE2000 reference check (D04).

## 2. Supplementary material

- **Bi-objective (separation–fidelity) Pareto analysis and sensitivity:** floors 3/5/10, area weighting, and tritan model cross-scoring. Sources: `paper/evidence/tables/pareto.csv`, `runtime.csv`, `sensitivity.csv`, `tritan_sensitivity.csv`, `threshold_diagnostics.csv`, and the Phase 2C figures.
- **Full ε-grid tables per instance:** `triobjective/results/math5_summary.md`.
- **Partial fronts:**
  - box enumeration logs and partial-front projections (`math7/figures/partial_fronts_projection.pdf`);
  - aggregation proofs and LP-containment checks (`math7/PROOFS.md`).
- **CVD model and severity sensitivity, binding scenarios, graph perturbation and discretization:** `math9/`, `math9b/` and their figures.
- **Hybrid evolutionary witnesses (N01) and dynamic constraint generation (N02):** `math11/figures/hybrid_comparison.pdf`, `math12/figures/constraint_generation.pdf`.
- **NSGA-II convergence curves:** `experiments/phase4c_fair_benchmark/results/convergence_*.pdf`.
- **Automated interface work:**
  - graph extraction metrics (I02);
  - refinement v1.0 against post-hoc revisions (N04);
  - semantic detection gaps (N07);
  - review-queue sizes.
- **OLED model provenance:**
  - the PowerTutor source check (W01);
  - the excluded alternative models (`oled_model/MATH4B_EVIDENCE.md`).
- **Reproduction details:** proofs (`math7/PROOFS.md`, `math10/PROOFS.md`, `math11/PROOFS.md`, `math12/PROOFS.md`), hash manifests, and the test receipts.

## 3. Conflicting numbers, units or unsupported claims to correct

### Units and scales

| ID | Issue | Correction for the paper |
| --- | --- | --- |
| U1 | **Separation appears in two scales.** Normalized separation (raw ΔE00 / 10) is used in `triobjective/`, `benchmarks/`, `math9/` and `math9b/`. Raw ΔE00 is used in Phase 2A, Phase 4D, Phase 5C and `math10/`. For example, flatly-8 maximum separation is 2.700 normalized, which is 27.00 ΔE00. | Report raw ΔE00 everywhere; multiply normalized values by 10. |
| U2 | **Power appears in four unit forms.** mW/pixel in `triobjective/` and `math*/`; µW/pixel in Phase 3A and Phase 5A4 onward; values printed as "µW/px" in the Phase 5A2 and 5A3 reports that are really nW/px (erratum); a "Nexus One screen (mW)" extrapolation to 480 × 800 in `math5_summary.md`. | Use one unit (µW/pixel is the most readable). Never use the screen-mW extrapolation. Cite only corrected 5A2/5A3 values. |
| U3 | **Each palette has two power values:** the encoded area approximation and the full-render value. They differ by up to 2.50·10⁻⁵ (dashboards) and 3.25·10⁻⁵ mW/pixel (Phase 4D). Phase 5C uses full-render values for rendered comparisons and encoded values for certified comparisons. | State in every table which one is used. The optimization claims rest on the encoded value; the % changes rest on the full render. |
| U4 | **"Fidelity" is defined differently.** On the dashboards it is the equal-weight mean over 11 roles. The Phase 5A repair reports a mean ΔE over active roles with weight 1/\|active\|. | Do not compare these across sections; give them different names. |
| U5 | **Measured and modeled power are close together in the text.** AndroWatts values are measured µW rail averages on a Pixel 8; everything else is modeled on the Nexus One. | Keep them in separate sentences and table columns. Never call AndroWatts a validation of our palettes' savings. |

### Numbers that conflict across reports

| ID | Issue | Correction |
| --- | --- | --- |
| H1 | **Hypervolume normalizations differ.** The darkly-8 complete-front HV is 1.201 in Phase 4C (encoded transform) and 1.209 in `math10/` (physical units). The NSGA-II median is 1.193 against 1.199. The 5 × 5 grid's HV ratio is 0.837 in `math7/` and about 0.834 (1.008 / 1.209) in `math10/`. | Choose one normalization per table and state it. Do not mix values across tables. |
| H2 | **IGD+ empirical reference sizes differ:** flatly-8 has 1,453 vectors in Phase 4B and 1,456 in 4C; lux-8 has 937 and 942. | Cite the Phase 4C references only, and label them pooled empirical. |
| H3 | **Status of the three ε-cells HiGHS left uncertified.** `math5_summary.md` lists them as uncertified; Math 6 certified them (HiGHS, presolve off) and Math 13 independently (CP-SAT). | Report: 147/150 certified in the original run; all 150 resolved; values unchanged. |
| H4 | **Cause of the unresolved ε-boxes.** `math10/MATH10_REPORT.md` blames numerical failures; Math 10B shows deadline truncation. The 16 unresolved Math 7 boxes (flatly-8, lux-8) are still attributed to numerical failures and were not re-diagnosed. | Use the Math 10B explanation for the ε-boxes. Report the Math 7 cause as observed, not diagnosed. |
| H5 | **Limitation superseded.** Math 13 §7 says the Math 10 coverage of flatly-8, lux-8 and darkly-16 was not re-certified. Math 13B later certified all 13 completed covers. Math 10B also says no independent solver was available. | Cite Math 13B as the certification. Drop the superseded limitations. |
| H6 | **Compression is rounded up:** "27–133×" in the `math10/` headline against 26.6× in its table. | Use 26.6×–133×. |
| H7 | **Two local-search optimality rates:** 47.1% per run and 79.6% best of 10 seeds. | Always name the denominator. |
| H8 | **"Balanced" depends on the sampled set.** The selection rule is instance-specific, and SB Admin balanced at K = 8 equals its maximum-separation endpoint. | Define "balanced" as a rule on the certified sampled set, not as a preference optimum. |
| H9 | **The Phase 5A storefront separation of "100.00 ΔE00"** is an artifact of a one-edge graph. | Do not report it. |
| H10 | **Optimality after domain expansion is overclaimed** in the Phase 5A3 formulation (erratum). | Claim monotonicity only for pure candidate expansion with an otherwise identical model. |
| H11 | **Two tritan scenarios.** Phase 1B used a Machado tritanomaly proxy; Brettel tritan is primary from Phase 1C on. | Use Brettel as the primary tritan model. Mention the proxy only in the sensitivity material. |
| H12 | **Scope of the 3,289 nondominance checks.** C04 covers the partial exact sets (flatly-8, lux-8), the darkly-8 set and the 15 *original* ε-enumeration checkpoints, and that count is unchanged. The 296 members added by recovery (38 + 37 coarse, 117 + 104 medium) were checked in research phase R1 (C06): 296/296 attained and proven nondominated. **Closed**, with the scope kept explicit. | Report C04 and C06 as separate records: 3,289 + 296 = 3,585 verification records (3,183 unique instance–vector pairs). Say that nondominance is not ε-coverage (E02, E03) and not completeness. |
| H13 | **Coverage is not nondominance.** The 13/13 CP-SAT certificates show that every feasible vector is ε-covered; they do not show that each representative is nondominated. | Keep the two certificate types in separate columns and sentences (T3 does). |
| H14 | **Severity regret.** The largest relative regret is not the 13.1% headline for maximum-separation palettes: the lux-16 minimum-power palette reaches 58.8% (3.51 ΔE00) because its separation is small. That small separation is the strict-minimum endpoint: it is not a tie-break artifact, and 6 more encoded power units (below the power model's resolution) give 12.62 ΔE00 [T04]. | Quote both values, or scope the statement to the maximum-separation palettes (R02). Do not present the minimum-power palette as a recommended design. |
| H15 | **Exact-front completeness.** flatly-8 (1,680) and lux-8 (1,050) are complete in encoded units [E08], certified by the CP-SAT global query, while their MILP checkpoints list unresolved boxes. The NSGA-II recovery rates on the three complete fronts are 29.8%, 2.5% and 5.1% [B06]. | State that completeness is encoded and CP-SAT-certified; do not call the MILP checkpoint complete; keep encoded-optimality, raw-unit coverage and Pareto completeness distinct. |

### Claims the evidence does not support (avoid them)

- Energy, battery or physical power savings, or any statement about modern OLED panels.
- Accessibility, WCAG conformance, usability or benefit for people with CVD. The evidence covers simulated CVD and annotated contexts only.
- "Pareto front" or "complete" for any instance other than darkly-8, and for the partial sets of flatly-8 and lux-8.
- A new general-purpose algorithm. The reports explicitly claim only problem-specific adaptations.
- Human review of the approval workflow; it was scripted [I04].
- Held-out generalization for the post-hoc graph-refinement revisions and the release patch, which used regression pages.
- Generalization to arbitrary websites. The evidence covers three themes, two templates from one author, and a few pinned pages.
- Validated perceptual meaning of the ε tolerances or the 5 ΔE00 floor.

## 4. Remaining blockers before writing

1. **Fresh-environment reproduction is pending for every selected experiment** (see [REPRODUCTION_MATRIX.md](REPRODUCTION_MATRIX.md)). `ROADMAP.md` requires it before submission on December 13, 2026. [MAIN_CLAIMS_ARTIFACTS.sha256](MAIN_CLAIMS_ARTIFACTS.sha256) (77 files) checks only that the stored outputs are unchanged. It is not a reproduction. Reproduction statuses are in the matrix; hash-only verification is never counted as reproduction.
2. **The LaTeX tables have not been checked in the IEEE template,** because the host has no TeX engine. This includes the new `representative_palettes.tex` and `certification_status.tex`; the certification table is wide and will probably need trimming to fit.
3. **The prior-work reference list is not yet assembled.** `references/` contains only the formulation note. The primary sources named in the reports (Machado 2009, Brettel 1997, Sharma, PowerTutor/Zhang 2013, Regan 1994, the OSF and AndroWatts deposits, WCAG 2.2) still need verified citations.
4. **Closed (research phase R1): the recovered ε-cover members now have an independent nondominance check** (H12, C06). It covers individual vectors only. The two medium covers that were partial at that time were completed and certified in research phase R5 (E07). The exact fronts of flatly-8 and lux-8 are complete in research phases R4 and R6 (E08).
5. **The README and audit notes cover only the bi-objective stage.** The new files are listed in §5 but not yet linked from `README.md`.

## 5. Evidence package files

| File | Purpose |
| --- | --- |
| [CLAIM_LEDGER.csv](CLAIM_LEDGER.csv) | 48 claims with sources, fields, executable commands, status and limitations |
| [RESEARCH_SUMMARY.md](RESEARCH_SUMMARY.md) | Consolidated academic summary |
| [NEGATIVE_RESULTS.md](NEGATIVE_RESULTS.md) | Compact table of negative and limiting findings |
| [REPRODUCTION_MATRIX.md](REPRODUCTION_MATRIX.md) | Commands, dependencies, data, invariants and reproduction status |
| [MAIN_CLAIMS_ARTIFACTS.sha256](MAIN_CLAIMS_ARTIFACTS.sha256) | Integrity manifest of the main-paper evidence files |
| `tables/representative_palettes.{csv,tex}`, `tables/certification_status.{csv,tex}` | Consolidated tables T2 and T3 |
| [build_consolidated_tables.py](build_consolidated_tables.py) | Rebuilds T2 and T3 from stored results; no solver calls |
