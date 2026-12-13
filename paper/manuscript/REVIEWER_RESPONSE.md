# R12 reviewer-response matrix

Response to the independent academic review of the final ColorVisionOpt manuscript (course grade 92/100, research grade 83/100, no critical issues).
Every change uses stored evidence only. No experiment, solver run or model change was made.
Statuses: RESOLVED · PARTIALLY RESOLVED · ALREADY ADDRESSED · NOT APPLICABLE · DEFERRED.
A finding that is only disclosed as a limitation is never marked RESOLVED.

## Major findings

| ID | Status | Manuscript change (main.tex) | Evidence | Remaining limitation |
|---|---|---|---|---|
| M1 Balanced palette and budgets | RESOLVED | §VI-E defines the three endpoints as lexicographic optima with their orders. It defines *balanced* as the point nearest the range-scaled ideal point among the 4–9 certified points of the 5×5 ε-grid with its endpoints (ties by encoded vector), "a rule on this sample, not on the exact front, and not a preference optimum". The Phase 4D rule for the two templates is stated (encoded objectives, up to eight sampled points; SB Admin K=8 balanced = max-separation endpoint). §VII defines matched budgets F₂ ≤ F₂(p), F₃ ≤ F₃(p). The timing statement is limited to what Git history supports. Table IV caption: "from certified samples". | `triobjective/run_math5.py:263-277` and stored `balanced_rule`; `experiments/phase4d_real_interfaces/benchmark.py:66-73`; `math9b/run_math9b.py:7`. Commit dates: rule 2026-12-07; renders 12-08; robustness 12-09; baselines 12-10. | Git cannot show that the rule predates the sampling run itself (same commit), and the paper says so. |
| M2 Practical baselines | RESOLVED | §V names the five layouts (three Bootswatch dashboards, Shop Homepage and SB Admin from Start Bootstrap, 1280×960) and says that only sampled certified points exist for the templates. §VI-E gives a per-layout comparison: balanced K=8 23.24–25.80 on dashboards, 34.30 Shop, 25.51 SB Admin; practical ≤ 26.96 (Shop) and ≤ 12.40 elsewhere. It explains why 34.30 is outside Table IV and gives the 28-variant breakdown 14 / 10 / 4, with the 4 stated as "status unknown". | `experiments/phase5c_practical_baselines/results/baseline_results.csv`, `tradeoffs.csv`; ledger B04, B05 | The nondominance status of the four dark-conversion template variants stays unknown, because no exact template fronts exist. |
| M3 Encoding resolution | PARTIALLY RESOLVED | §III-D adds a paragraph separating encoding precision, the held-pixel approximation bound (not physical accuracy) and the ~1 ΔE₀₀ just-noticeable difference. It states that front sizes, recovery and compression are counts at encoded resolution. §IV-D gives the tolerance rationale and no longer claims the tolerances were "fixed before the experiments". §VI-B gives the coarse tolerances as fractions of the darkly-16 ranges (8.8 %, 1.4 %, 29.4 %; 95 % of the front ≤ 0.2 µW). §VI-D qualifies recovery and says the improvement margin was not quantified. Abstract: "798×, a count ratio at encoded resolution". | `math10/MATH10_REPORT.md` §2; `math10/eps_pareto.py:26-34`; fractions computed from the stored front via `build_paper_figures.check_front_and_covers` | Not computed, by instruction (no uncomputed metrics): number of vectors distinct at 1 ΔE₀₀ / 0.01 µW, and the NSGA-II additive ε-indicator. |
| M4 Modeling gaps | PARTIALLY RESOLVED | §III-A: "candidates differ in lightness only". §III-B: why f₂ is a mean while f₁ is max–min. §VIII: no surface-separation edge, no per-role fidelity cap, lightness-only candidates. It names the visible consequences in the showcased palette (background = panel = #000000; success → #ccfff2 at mean deviation 5.42) as modeling choices, not optimization errors. Future work lists these constraints. | `triobjective/results/math5_selected_palettes.json` (darkly-16 balanced); `data/derived/phase1c/graphs/darkly.json` (11 edges: 6 status pairs + 5 mark-on-panel) | Disclosed only. The model was intentionally not changed. |
| M5 NSGA-II reproducibility | RESOLVED | §V lists population 100, 10,000 evaluations, seeds 0–9, random initialization, binary tournament (rank, crowding), uniform crossover 0.9, per-role reset mutation 1/11, (μ+λ) survival, violation-first constraint handling, the unbounded nondominated archive, and the statement that budgets are not compute-matched. Table III adds median archive sizes, seed ranges and a footnote defining scheme A (−F₁ rank, F₂, F₃; offset and range of the stored approximation sets; reference (1.1,1.1,1.1); HV can exceed 1; IGD⁺ against the exact front). §VI-D defines scheme B (same offsets and ranges, separation in ΔE₀₀; IGD⁺ against a pooled empirical reference of 1,456 / 942 vectors) and explains 0.914 vs 0.928. | `experiments/phase4b_nsga2/nsga2.py`, `quality.py`, `benchmark.py:163-215`; `experiments/phase4c_fair_benchmark/results/*_reference.json`; `math10/eps_pareto.py:178-205`; `research_finalization/r6/nsga2_exact_reference.json`; `r6h/darkly16_comparison.json` | Compute is still unmatched (disclosed). |
| M6 Literature | RESOLVED | §II-C adds Dächert–Klamroth 2015 (linear bound), Klamroth–Lacour–Vanderpooten 2015, Tamby–Vanderpooten 2021, Boland–Charkhgard–Savelsbergh 2016 and Sayın 2000, and contrasts them with the quadratic Theorem 1 bound without claiming superiority ("we did not test these methods"). §I adds Ehrgott 2005 for unsupported points. §III-E adds Edmonds–Fulkerson 1970 (bottleneck objectives) and Aardal et al. 2007 (frequency assignment analogue). Conclusion: linear-bound methods as future work. | Crossref records for all DOIs; Open Library ISBN record for Ehrgott; rows added to `paper/SOURCE_VERIFICATION.csv` | Ehrgott's edition number is not confirmed by either record, so it is not stated. |

## Minor findings

| ID | Status | Change | Remaining |
|---|---|---|---|
| m1 Rank indexing | RESOLVED | Λ = (λ₀ < … < λ_{L−1}), rank(λ_k) = k (ranks start at 0, as in the stored tables, e.g. darkly-16 ranks 0–2559). "F₁ ≥ 1 (with ranks from 0)" is now non-trivial. | — |
| m2 λ notation | RESOLVED | Integer level renamed ℓ in eq. (threshold) and the binary search; λ_k now denotes distance values only. | — |
| m3 Continuation counts | RESOLVED | "four campaigns for flatly-16 and lux-16, and three plus a CP-SAT recovery run for darkly-16", with each budget pooled over instances (887.7–1,793.2 s per campaign). | — |
| m4 Grid size | RESOLVED | Table III(b) and §VI-D: "feasible cells of a 5×5 budget grid per instance (150 cells, 42 infeasible)"; the darkly-8 sentence names its 25 cells and the normalization. | — |
| m5 Marginal formulation | RESOLVED | Defined in §VIII: pair variables y = x·x with marginal constraints and a continuous max–min variable. | — |
| m6 Role detection and attribution | RESOLVED | §III-B: dashboard roles are declared by the constructed fixture, and the two-recoloring pixel rule is given. §VIII: the failed automatic extraction concerns other frameworks and was not used for the dashboards. | Pixel-attribution correctness is described, not re-audited. |
| m7 Conclusion wording | RESOLVED | "complete encoded Pareto sets could be computed and certified for four of the six dashboard instances; for the other two, certified partial fronts and complete certified ε-covers were obtained." | — |
| m8 Statistics | PARTIALLY RESOLVED | Table III adds median archive sizes and min–max seed ranges for recovery and HV ratio, computed from the stored per-seed runs. §V says timings are single runs and explains why per-front totals are not reported (pooled continuation budgets). | No IQR column (space); no per-front total wall time exists in the stored evidence. |
| m9 Weighted ΔE₀₀ / "certified" | RESOLVED | f₂ unit defined as "weighted ΔE₀₀" = equal weights 1/n. §IV-F: "certified" always refers to one named check (attainment, nondominance, completeness, ε-coverage) with OPTIMAL/INFEASIBLE status. | — |
| m10 CIEDE2000 at large ΔE | PARTIALLY RESOLVED | §VIII states the calibration limit and that §VII checks it only in part. | Disclosed only. |
| m11 Figure readability and spelling | RESOLVED | Fig. 3 rebuilt: the 6.5 pt in-figure suptitle is removed (it duplicated the caption), title 9 pt, legend 7.5 pt, axes 8–8.5 pt, ΔE$_{00}$ subscripts. Fig. 1 and the graphical abstract now use "color". Data, sizes and layout are unchanged. | Fig. 1 body text remains 6.4 pt (not flagged). |
| m12 Bibliography | PARTIALLY RESOLVED | Added pages for Zhang 2010 (105–114) and Laumanns 2002 (263–282). Ishibuchi 2015 now has the Part II book title, editors, LNCS series and Springer, Cham. Geddes 2025 has pp. 1–17. Kirlik 2025 and Kawakita 2025 were re-checked against Crossref. | **LNCS volume for Ishibuchi 2015 not verified** (Crossref has no volume; Springer and DBLP pages were not retrievable), so it is left out. Geddes "Art. no. 90" is not in Crossref but was kept from the earlier entry. |
| m13 Power perturbation | RESOLVED | §VII describes the 48 hypothetical scenarios (one-at-a-time ±10/±20 %, 16 sign corners at ±10/±20 %) × 6 instances = 288, ranking of five palettes per instance, "a sensitivity check, not a confidence interval". | Remains weak evidence by nature. |

## Optional remarks

| Remark | Status | Note |
|---|---|---|
| Speedup prominence in abstract | NOT APPLICABLE | Kept: the abstract already states matched end-to-end speedups and the replay check. |
| Heavy hedging | PARTIALLY RESOLVED | Removed the repeated scope sentence from the conclusion and condensed several repeated statements. Scope statements in the abstract, §VIII and the graphical-abstract footer are kept. |

## Graphical abstract (layout, renders, colors, graph and data unchanged)

| Finding | Status | Change |
|---|---|---|
| "rendered in stage 1" | RESOLVED | Now "rendered in panel 1". |
| 13.86 vs 6.21 confusion | RESOLVED | Crop labels now read "danger ↔ warning pair only, deutan sim.: …"; the headline reads "worst-case separation over all 11 edges × (normal + 3 simulated CVD types), ΔE₀₀". |
| "colour" spelling | RESOLVED | "colors" throughout (title, graph caption, constraint line, front legend). |
| Showcase exposes M4 (merged panels, washed-out success) | PARTIALLY RESOLVED | Disclosed in §VIII of the paper. The graphical abstract itself is unchanged (no redesign requested). |
| Text density | DEFERRED | Would require a redesign. |

## Items the reviewer marked [C]

| Item | Status | Note |
|---|---|---|
| Cause of inconsistent HiGHS stage-3 INFEASIBLE results | DEFERRED | The stored evidence reports them as observed and not re-diagnosed (`paper/evidence/PAPER_RESULTS_SELECTION.md` H4). No speculation was added. |
| Was the balanced rule fixed in advance? | RESOLVED | See M1. |
| Pixel attribution behind αᵢ | RESOLVED (described) | See m6. |
| NSGA-II and HV settings | RESOLVED | See M5. |
| Five layouts and 28 variants | RESOLVED | See M2. |
| Reproduction of continuation fronts | ALREADY ADDRESSED | Already disclosed in §V and §VIII. |

## Validation

- Project tests: `pytest tests` gave 67 passed. This includes the regression checks behind F2, F3 and the graphical abstract (3,990 vectors, 798/570/102.3×, pending counts, archive overlap).
- `paper/evidence/MAIN_CLAIMS_ARTIFACTS.sha256` (80 files) and `accepted_inputs.sha256` (70 files): all OK, so no result or certificate changed.
- Figure regeneration re-ran every stored-data assertion in `build_paper_figures.py`.
- R12b (page fit): the first Overleaf compile gave 11 pages (refs [39]–[40] on page 11). 21 passages were condensed (≈1,200 source characters, est. ≈14 column lines plus a shorter full-width Fig. 1 caption). A broken `\ref{sec:robust}` in Limitations was fixed; it came from an escaping error in an editing script. No result, equation, limitation or reference was removed.
- **Not yet verified: the compiled PDF and its page count.** No TeX engine is available locally, so compile on Overleaf (pdfLaTeX + BibTeX) and confirm ≤ 10 pages.
