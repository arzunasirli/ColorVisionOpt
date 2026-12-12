# Results selection for a 10-page IEEE paper

**Budget assumption:** IEEEtran two-column format, about 8.5 pages of body and about 1.5 pages of references. That leaves room for roughly six tables and four figures. Claim IDs refer to [CLAIM_LEDGER.csv](CLAIM_LEDGER.csv) (64 claims). The final figure and table selection, with a section-by-section page budget, is [../PAPER_FIGURE_TABLE_PLAN.md](../PAPER_FIGURE_TABLE_PLAN.md); the authoritative facts for the manuscript are [../FINAL_RESEARCH_FACTS.md](../FINAL_RESEARCH_FACTS.md). This file keeps the selection rationale and the corrections list.

## 1. Main-paper evidence

### Tables

| # | Content | Claims | Build from (no new runs) |
| --- | --- | --- | --- |
| T1 | **Instances and problem size.** Themes, roles, K, log₁₀ assignment space, hard conflicts, original worst-case separation and WCAG failures | D01–D03 | `paper/evidence/tables/dataset.csv`, `originals.csv`; `math8/results/instances_report.json` |
| T2 | **Representative palettes per instance.** Original, minimum deviation, maximum separation, minimum modeled power and balanced; separation in raw ΔE00, fidelity in weighted ΔE00, modeled power in µW/pixel (unrounded area approximation and full render in separate columns), change in % | T01, T03, W02 | **Built:** `tables/representative_palettes.csv` / `.tex` (`build_consolidated_tables.py`) |
| T3 | **Final results (core table).** All six exact-front instances (size, complete or certified partial, verified count) and all 18 ε-cover configurations (representatives, raw certificate kind, compression where the exact front is complete) in one table | P04, P05, E08, E10, E11, Q01 | **Built:** `tables/final_results.csv` (`research_finalization/r7_accounting.py`). The earlier `tables/certification_status.csv` / `.tex` keeps the accepted-phase state and is historical |
| T4 | **Exact MILP against heuristics.** Optimality rates (per run and best of 10), separation gap, runtime; add NSGA-II median HV and IGD+ as columns, or as a second panel | B01, B03 | `benchmarks/results/summary_best_of_seeds.csv`, `baseline_runs.csv`; `experiments/phase4c_fair_benchmark/results/summary.csv` |
| T5 | **Practical baselines on five layouts:** worst separation / deviation / modeled power change | B04, B05 | `experiments/phase5c_practical_baselines/results/baseline_results.csv` |
| T6 | **Robustness and external evidence.** Price of ignoring CVD (median and %), severity regret, power-coefficient τ, human ρ / Δρ, AndroWatts within-level ρ | R01–R03, V01, V02 | `math9b/results/a_price_of_ignoring_cvd.csv`; `math9/results/cvd_regret.csv`; `external_validation/phase4a/human_summary.csv`, `oled_pooled_summary.csv` |

### Figures

| # | Content | Existing file |
| --- | --- | --- |
| F1 | Method pipeline: render → role graph → certified MILP / ε-enumeration → CP-SAT certification → render audit | New drawing, no new data |
| F2 | Original and optimized dashboards with simulated CVD views (one theme) | `experiments/phase3a/figures/flatly-dashboard-comparison.pdf` or `flatly-8-vision.pdf` |
| F3 | darkly-8: complete 666-vector front with the ε-representatives (fine/medium/coarse) and the 5 ε-grid samples | `math10/figures/darkly8_eps_vs_exact.pdf` (a darkly-16 counterpart with the 3,990-vector front would need a new plot from stored states; see the figure plan) |
| F4 | Scalability of the formulations with K (8–64) | `math8/figures/scalability.pdf` |

Optional if space allows: `experiments/phase5c_practical_baselines/results/figures/power_separation.pdf`, or `math10/figures/computational_effort.pdf`.

### Text-only results (one or two sentences each)

- the negative results N01–N03 and N05, and the K = 16 non-completion for flatly-16 and lux-16 (P05);
- the indexed inheritance lookup (A01–A04), whose matched speedups and lookup-only latency are stated separately;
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
| H12 | **Scope of the 3,289 nondominance checks.** C04 covers the partial exact sets (flatly-8, lux-8), the darkly-8 set and the 15 *original* ε-enumeration checkpoints, and that count is unchanged. The 296 members added by recovery (38 + 37 coarse, 117 + 104 medium) were checked in research phase R1 (C06): 296/296 attained and proven nondominated. **Closed**, with the scope kept explicit. The intermediate totals (3,585, 3,808, 4,649) are superseded by the final ones: 17,797 verification records and 16,734 unique instance–vector pairs [Q01]. | Report C04 and C06 as separate records and quote the final totals from Q01. Say that nondominance is not ε-coverage (E02, E03) and not completeness. |
| H13 | **Coverage is not nondominance.** The 13/13 CP-SAT certificates of the Math 13B run (18/18 covers in the final record, E10) show that every feasible vector is ε-covered; they do not show that each representative is nondominated. | Keep the two certificate types in separate columns and sentences (T3 does). |
| H14 | **Severity regret.** The largest relative regret is not the 13.1% headline for maximum-separation palettes: the lux-16 minimum-power palette reaches 58.8% (3.51 ΔE00) because its separation is small. That small separation is the strict-minimum endpoint: it is not a tie-break artifact, and 6 more encoded power units (below the power model's resolution) give 12.62 ΔE00 [T04]. | Quote both values, or scope the statement to the maximum-separation palettes (R02). Do not present the minimum-power palette as a recommended design. |
| H15 | **Exact-front completeness.** flatly-8 (1,680), lux-8 (1,050) and darkly-16 (3,990) are complete in encoded units [E08, P04], certified by the CP-SAT global query, while the MILP checkpoints of flatly-8 and lux-8 list unresolved boxes. The NSGA-II recovery rates on the four complete fronts are 29.8% (darkly-8), 2.5%, 5.1% and 1.1% (darkly-16) [B06, B07]. | State that completeness is encoded and CP-SAT-certified; do not call a MILP checkpoint complete; keep encoded-optimality, raw-unit coverage and Pareto completeness distinct. |
| H16 | **Certified partial fronts.** flatly-16 (5,303) and lux-16 (3,173) are lower bounds with verified counterexamples [P05]. | Never call them Pareto fronts, never quote a recovery percentage against them, never extrapolate a final size. |
| H17 | **Three speed numbers.** Matched end-to-end speedups (6.3×, 4.2×, 2.2×), lookup-only latency gains (about 3,000–5,100× by median) and long-run non-solver shares (0.7–2.5%) answer different questions [A02–A04]. | Report them in separate sentences; never present the lookup ratio or the short-workload speedup as a long-run speed guarantee. R6F (MILP) and R6H (CP-SAT) are not a solver comparison. |
| H18 | **Raw coverage certificate kinds.** 14 covers carry the standard raw certificate; four (lux-16 medium and the three K = 16 fine covers) carry the refined double-precision certificate [E10]. | Name the kind in every table and state that the refined one is not arbitrary precision. |

### Claims the evidence does not support (avoid them)

- Energy, battery or physical power savings, or any statement about modern OLED panels.
- Accessibility, WCAG conformance, usability or benefit for people with CVD. The evidence covers simulated CVD and annotated contexts only.
- "Pareto front" or "complete" for any instance other than darkly-8, flatly-8, lux-8 and darkly-16, and for the certified partial sets of flatly-16 and lux-16.
- Exact-recovery percentages against the incomplete flatly-16 and lux-16 fronts, minimum-cardinality ε-covers, or raw-objective completeness (all completeness here is in encoded units).
- A general claim that CP-SAT beats MILP, or that the indexed enumerator speeds up long runs by a stated factor.
- A new general-purpose algorithm. The reports explicitly claim only problem-specific adaptations (including the indexed inheritance lookup for this box enumerator).
- Human review of the approval workflow; it was scripted [I04].
- Held-out generalization for the post-hoc graph-refinement revisions and the release patch, which used regression pages.
- Generalization to arbitrary websites. The evidence covers three themes, two templates from one author, and a few pinned pages.
- Validated perceptual meaning of the ε tolerances or the 5 ΔE00 floor.

## 4. Remaining blockers before writing

1. **Fresh-environment reproduction is incomplete for the K = 16 work.** The R2B matrix rows 1–18 passed in a scratch clone for the accepted experiments. The R3–R6I results were **independently certified** (CP-SAT, per-vector and global queries) but were produced by continuation runs on copies of earlier checkpoints, and **none was reproduced from scratch**; each K = 16 run is also deadline-dependent. See [REPRODUCTION_MATRIX.md](REPRODUCTION_MATRIX.md). `ROADMAP.md` requires reproduction before submission on December 13, 2026. Hash manifests ([MAIN_CLAIMS_ARTIFACTS.sha256](MAIN_CLAIMS_ARTIFACTS.sha256), 77 files; [accepted_inputs.sha256](accepted_inputs.sha256), 70 files) verify only that the accepted outputs are unchanged.
2. **The LaTeX tables have not been checked in the IEEE template,** because the host has no TeX engine. The new consolidated table exists only as CSV; its LaTeX version is not built.
3. **The prior-work reference list is not assembled.** [../LITERATURE_INVENTORY.md](../LITERATURE_INVENTORY.md) lists what the repository verifies and flags missing bibliographic information.
4. **The dedicated bottleneck-analysis report (R6D) has no stored artifact.** Its figures are available only as the values quoted in the R6E report. Either cite the matched R6E measurement alone or recreate the profile.
5. **No figure exists yet for the K = 16 results** (front-size growth, ε-cover compression on darkly-16, partial-front progress). They can be drawn from stored states; see the figure plan.

## 5. Evidence package files

| File | Purpose |
| --- | --- |
| [CLAIM_LEDGER.csv](CLAIM_LEDGER.csv) | 64 claims with sources, fields, executable commands, status and limitations |
| [RESEARCH_SUMMARY.md](RESEARCH_SUMMARY.md) | Consolidated academic summary |
| [NEGATIVE_RESULTS.md](NEGATIVE_RESULTS.md) | Compact table of negative and limiting findings |
| [REPRODUCTION_MATRIX.md](REPRODUCTION_MATRIX.md) | Commands, dependencies, data, invariants and reproduction status |
| [MAIN_CLAIMS_ARTIFACTS.sha256](MAIN_CLAIMS_ARTIFACTS.sha256) | Integrity manifest of the main-paper evidence files |
| `tables/representative_palettes.{csv,tex}`, `tables/certification_status.{csv,tex}` | Consolidated table T2 and the accepted-phase certification table (historical state) |
| `tables/final_results.csv` | Final adopted results: six exact fronts and 18 ε-covers (T3) |
| [../FINAL_RESEARCH_FACTS.md](../FINAL_RESEARCH_FACTS.md), [../PAPER_FIGURE_TABLE_PLAN.md](../PAPER_FIGURE_TABLE_PLAN.md), [../LITERATURE_INVENTORY.md](../LITERATURE_INVENTORY.md) | Authoritative paper inputs prepared in research phase R7 |
| [../../research_finalization/r7_accounting.py](../../research_finalization/r7_accounting.py) | Recomputes every adopted count from the stored artifacts and scans these documents for stale statements |
| [build_consolidated_tables.py](build_consolidated_tables.py) | Rebuilds T2 and T3 from stored results; no solver calls |
