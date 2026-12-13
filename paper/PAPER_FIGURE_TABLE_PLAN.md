# Figure and table plan for a 10-page IEEE paper

Status: plan from research phase R7, updated at the final review: all figures (F1–F4), the graphical abstract and all tables (T1–T6) are built; **no manuscript text exists yet** and no table has been compiled (no TeX engine on the host). Builders: `paper/evidence/build_paper_figures.py` (venv, matplotlib) and `paper/evidence/build_paper_tables.py` (standard library); both assert every plotted or tabulated adopted number against its artifact and are covered by `tests/test_paper_figures.py`. Numbers come from [FINAL_RESEARCH_FACTS.md](FINAL_RESEARCH_FACTS.md); claim IDs from [evidence/CLAIM_LEDGER.csv](evidence/CLAIM_LEDGER.csv). It supersedes the figure and table selection in [evidence/PAPER_RESULTS_SELECTION.md](evidence/PAPER_RESULTS_SELECTION.md), which keeps the rationale and the list of conflicting numbers.

**Budget (IEEEtran, two columns, 10 pages including references).** About 8.5 pages of body and 1.5 of references: five tables and four figures at column width, or fewer with two double-column floats. Section titles must describe content, not internal identifiers (no Math, Phase or R numbers).

## Proposed page budget

| Section | Pages | Content |
| --- | ---: | --- |
| Introduction and related work | 1.3 | motivation, gap, contributions |
| Problem formulation | 1.2 | objectives, constraints, encoding |
| Exact and ε-cover methods | 1.6 | box enumeration, CP-SAT certification, ε-covers, indexed lookup |
| Experimental setup | 0.7 | instances, models, hardware, budgets |
| Results | 2.7 | exact fronts, covers, enumerator, baselines |
| Robustness and external evidence | 0.6 | sensitivity, human and measured-power data |
| Limitations and conclusion | 0.4 | guardrails, negative results |
| References | 1.5 | |

## Tables (six; T1–T4 are essential)

| # | Title | Content | Source | Status |
| --- | --- | --- | --- | --- |
| **T1** | Final results for six instances | **The authoritative table.** Exact fronts: size, complete or certified partial, verified count. ε-covers: representatives at three tolerances, raw certificate kind, compression where the front is complete | `evidence/tables/final_results.csv` (Q01, E10, E11) | **Built**: `evidence/tables/t1_final_results.tex` (one row per instance; covers as c / m / f columns) |
| **T2** | Instances and baseline problem size | Themes, roles, K, assignment space, hard conflicts, original worst-case separation and WCAG failures | `evidence/tables/dataset.csv`, `originals.csv` (D01–D03) | Built (CSV and LaTeX) |
| **T3** | Exact reference comparisons | NSGA-II median recovery, HV ratio and IGD+ on the four complete fronts; MILP vs heuristics optimality rates as a second panel; no row for flatly-16 or lux-16 | `research_finalization/r6/nsga2_exact_reference.json`, `r6h/darkly16_comparison.json`, `benchmarks/results/summary_best_of_seeds.csv` (B01, B03, B06, B07) | **Built**: `evidence/tables/t3_exact_reference.tex` (panels a, b; 95-vector footnote) |
| **T4** | Indexed enumerator | Three separate panels: matched end-to-end speedup (6.3×, 4.2×, 2.2×), lookup-only latency, long-run non-solver share; plus validation counts and index memory | `research_finalization/r6e/benchmark.json`, `r6e/validation.json`, `r6f/enumeration.json`, `r6h/enumeration.json` (A01–A04) | **Built**: `evidence/tables/t4_indexed_enumerator.tex` (panels a–c separate; column width) |
| T5 | Representative palettes and practical baselines | Original, minimum deviation, maximum separation, minimum modeled power and balanced; separation (raw ΔE00), fidelity, power (µW/pixel, encoded and full-render in separate columns); practical baselines on five layouts | `evidence/tables/representative_palettes.csv`; `experiments/phase5c_practical_baselines/results/baseline_results.csv` (T03, W02, B04, B05) | Built (CSV and LaTeX for the first part) |
| T6 | Robustness and external evidence | Price of ignoring CVD, severity regret, power-model τ, human ρ and Δρ, AndroWatts within-level ρ, minimum-power sensitivity | `math9b/results/a_price_of_ignoring_cvd.csv`, `math9/results/cvd_regret.csv`, `external_validation/phase4a/*.csv`, `evidence/tables/r3_min_power_sensitivity.csv` (R01–R03, V01, V02, T04) | **Built**: `evidence/tables/t6_robustness.tex` (each number checked against its ledger row) |

Trim T1 for the page limit by keeping per-instance rows (six) and one row of covers per instance with the three tolerances as columns (as in FINAL_RESEARCH_FACTS §6.2); full columns (state hashes, pending, raw statuses) stay in the CSV.

## Figures (four; F1 and F2 are essential)

| # | Title | What it must show | Source | Status |
| --- | --- | --- | --- | --- |
| **F1** | Method pipeline | Rendered interface → role graph → candidate sets → tri-objective MILP → box enumeration with indexed inheritance → CP-SAT certification (attainability, nondominance, global query, ε-coverage) → render audit | New drawing, no new data | **Built**: `evidence/figures/f1_method_pipeline.{pdf,png}` |
| **F2** | Exact front and ε-covers on darkly-16 | The 3,990-vector complete front (projection of separation against power, color by fidelity) with the 5, 7 and 39 representatives overlaid; annotation of 798× / 570× / 102.3×; same panel for darkly-8 (666 vectors) to show the 5.99× growth | `research_finalization/r6g/state/darkly-16.r6g.json`, `r6a/state/darkly-16-fine.json`, `math10/state/darkly-16-*.json`, `math7/state/darkly-8.followup.json`; model: `math10/figures/darkly8_eps_vs_exact.pdf` | **Built**: `paper/evidence/figures/f2_exact_front_and_covers.{pdf,png}` by `paper/evidence/build_paper_figures.py` (asserts front size, nondominance, on-front representatives and full ε-coverage before plotting; `tests/test_paper_figures.py`) |
| F3 | Progress of K = 16 enumeration | Vectors found and pending boxes per continuation for the three K = 16 instances: darkly-16 reaching zero pending (complete), flatly-16 and lux-16 with pending not falling and certified-partial labels | `research_finalization/r6{b,c,f,h}/enumeration.json` | **Built**: `paper/evidence/figures/f3_k16_progress.{pdf,png}` (same script); darkly-16 annotated with its 6 UNRESOLVED boxes after the third run; no extrapolation |
| F4 | Original and optimized dashboards under simulated CVD | One theme: original, balanced, with normal, protan, deutan and tritan views | `experiments/phase3a/figures/flatly-dashboard-comparison.pdf` or `flatly-8-vision.pdf` | Exists |

Optional if space allows: `math8/figures/scalability.pdf` (K = 8 to 64 formulation scalability), `experiments/phase5c_practical_baselines/results/figures/power_separation.pdf`, a bar chart of the three indexed-enumerator speed statements.

Figures that should **not** be used: any plot that extrapolates the sizes of flatly-16 or lux-16, any recovery percentage against them, or a single combined "speedup" bar mixing matched, lookup-only and unmatched numbers.

## Text-only results (one or two sentences each)
The negative results N01–N03, N05 and P05; CP-SAT recovery of the specific MILP-failed boxes (S02) without a solver ranking; the R6I process note belongs in the artifact appendix, not the body; external confusion directions (V03); the CIEDE2000 reference check (D04).

## Graphical abstract

**Built** as `evidence/figures/graphical_abstract.{pdf,png}` (redesigned at final review; supersedes the narrative below): (1) actual darkly original and certified balanced darkly-16 renders under normal vision and simulated deuteranopia (6.21 → 27.09 ΔE00, 0 contrast/critical failures, modeled power −33%); (2) role graph (schematic), the three objectives with directions, and MILP box enumeration with CP-SAT as certifier and alternative box solver; (3) headline tiles 3,990 exact vectors, 798× coarse compression, 18/18 certified covers, 4/6 complete encoded fronts; limitations footer. Every number is read from or asserted against `experiments/phase3a/results.json`, `representative_palettes.csv` and `final_results.csv`.

### Narrative

**Strongest visual story: "From one palette to the whole trade-off space, with a proof of what was not missed."** Three left-to-right panels sharing one color-coded vocabulary (blue = exact certified, orange = ε-representative, gray = heuristic):

1. **Problem.** A dashboard under normal and simulated CVD views, with the three competing objectives named: separation, fidelity, modeled OLED power.
2. **Exact trade-off space.** The darkly-16 complete front (3,990 certified vectors) as a point cloud, 5 / 7 / 39 ε-representatives highlighted with the "798× / 570× / 102×" compression callouts, and the NSGA-II archive in gray recovering 1.1% of the exact vectors. A small badge: "complete — certified by an independent solver".
3. **Honest limits.** The flatly-16 and lux-16 clouds drawn open-ended with a "certified partial — lower bound" badge, and a footer stating "encoded objectives · simulated CVD · modeled power".

Reasons: it shows the three contributions at a glance (exactness, compression, certification), uses only stored data, and encodes the guardrails visually. Alternatives considered and ranked lower: a pipeline-only graphic (too generic), a speedup bar chart (matched speedups are easy to over-read), and a before/after dashboard (strong visually but does not show the research contribution).

## Production checklist (before writing starts)
- ~~Plot F2 and F3 from stored states~~ done (no hash manifest line: PDF/PNG bytes depend on the matplotlib build; the builder's assertions and tests guard the content instead).
- Compile the LaTeX tables in the IEEE template (still blocked: no TeX engine on the host; the tests check structure only).
- Use raw ΔE00 and µW/pixel everywhere; state in each table whether power is encoded or full-render.
- Name the raw certificate kind (standard or refined) and the set type (complete or certified partial) in every table that lists a cover or a front.
