# R13: final reviewer evidence check (second independent review, verdict MINOR REVISION)

**Scope.** Evidence check only. The manuscript, graphical abstract, stored checkpoints, certificates and integrity manifests were not modified. No NSGA-II, MILP or CP-SAT optimization was rerun, and no Git operation was performed. The only solver calls are about 7,400 small LP feasibility checks (HiGHS via SciPy) for the optional supported-point count. New files: `research_finalization/r13/*.py` (five read-only analysis scripts), their JSON outputs, and this report.
**Integrity after the run:** `MAIN_CLAIMS_ARTIFACTS.sha256` 80/80 OK and `accepted_inputs.sha256` 70/70 OK.

**Headline.** Both major findings can be answered from stored data. M1: recomputed with exact-front ideal and nadir points in unrounded physical units, the darkly-16 hypervolume ratio is **98.2 %** (historically 97.7 %), and **no** exact vector lies outside the box (historically 95). All qualitative conclusions are unchanged. M2: per-instance slot wall times were stored for every K = 16 campaign, so **measured** per-front totals exist. This is stronger than the upper bounds the reviewer asked for. Of the 16 minor findings: 5 are genuine text errors or inconsistencies (m1, m4, m6, m11, m12), 7 are documentation gaps, 1 is a disclosed inconsistency (m5), 1 is presentation (m15), 1 is writing style (m14), and **1 is a reviewer error (m7: 10^19.8 is correct)**.

---

## 1. Priority 1: HV and IGD+ recomputed against the complete exact fronts

**Data sufficiency: yes.** Every stored vector carries a witness assignment, and the decoding is lossless or bounded:
- **Separation:** f1 = Λ[F1] is exact (rank decoding, no rounding).
- **Fidelity:** f2 = Σ wᵢ ΔE00(cᵢ, oᵢ), from the unrounded `data/derived/phase1c/fidelity.csv`.
- **Power:** f3 = H + Σ αᵢ s u(cᵢ), from the pinned PowerTutor functions. This is **modeled** area-weighted content power in µW/pixel. It is **not** measured.

Every witness was re-evaluated against the instance tables and had to reproduce its stored encoded vector exactly. Every unrounded value had to lie within δ2 and δ3 of its encoded value. Both checks passed for all 4 fronts, 40 NSGA-II archives, 12 covers and 4 grid samples.

**Recomputed scheme (X).**
- **Coordinates:** minimization coordinates (−f1, f2, f3) in unrounded units.
- **Normalization:** (y − ideal) / (nadir − ideal), using the ideal and nadir of **each complete exact front**.
- **Reference point:** common r = (1.1, 1.1, 1.1).
- **IGD+ reference:** the complete exact front in the same coordinates.
- **Degenerate ranges:** handled (denominator 1, flagged), but none occurred.
- **Points outside the box** (any coordinate ≥ 1.1): counted.
- **Pipeline check:** the historical scheme (H) was recomputed with the same code and reproduces Table III(a) exactly (99.3 / 91.2 / 88.8 / 97.7 %, IGD+ 0.0026 / 0.0153 / 0.0163 / 0.0051).

### 1a. NSGA-II (10 seeds, 10,000 evaluations, stored final archives): historical vs recomputed

| Instance | Exact | Historical HV ratio, median [min–max] (rank coords, run-history envelope) | Historical IGD+ | **Recomputed HV ratio** [min–max] (physical, exact ideal/nadir) | **Recomputed IGD+** | Exact vectors outside box (hist → new) | Archive vectors outside box (new) |
|---|---:|---|---:|---|---:|---|---:|
| darkly-8 | 666 | 99.3 % [97.1–99.6] | 0.0026 | **99.2 % [96.9–99.5]** | **0.0027** | 0 → 0 | 0 |
| flatly-8 | 1,680 | 91.2 % [88.9–93.1] | 0.0153 | **91.8 % [89.7–93.7]** | **0.0147** | 0 → 0 | 0 |
| lux-8 | 1,050 | 88.8 % [86.5–89.4] | 0.0163 | **87.5 % [84.2–88.4]** | **0.0173** | 0 → 0 | 0 |
| darkly-16 | 3,990 | 97.7 % [94.0–98.8] | 0.0051 | **98.2 % [94.2–99.0]** | **0.0047** | **95 → 0** | 0 |

Under scheme X, the absolute median HV and exact HV are 1.200 / 1.209 (darkly-8), 0.928 / 1.010 (flatly-8), 0.839 / 0.959 (lux-8) and 1.205 / 1.228 (darkly-16). Exact recovery does not depend on normalization: 29.8 / 2.5 / 5.1 / 1.1 %.

**Reference-point sensitivity (median HV ratio, scheme X):**

| r | darkly-8 | flatly-8 | lux-8 | darkly-16 |
|---|---:|---:|---:|---:|
| 1.01 | 99.2 % | 90.8 % | 86.3 % | 98.1 % |
| 1.1 | 99.2 % | 91.8 % | 87.5 % | 98.2 % |
| 1.5 | 99.4 % | 94.7 % | 91.0 % | 98.3 % |

**Answer to M1.** The 97.7 % was an artifact neither of the box nor of the rank spacing. Under the problem-defined normalization it becomes 98.2 %, with every exact vector inside the box. The ordering of instances is unchanged, and so is the "high HV, low recovery" conclusion.

### 1b. ε-covers and the ε-constraint grid (scheme X, all against the complete exact fronts)

| Instance | Coarse: reps, HV ratio, IGD+ | Medium | Fine | 5×5 grid sample: points on exact front, HV ratio, IGD+ |
|---|---|---|---|---|
| darkly-8 | 5, 78.5 %, 0.157 | 7, 78.9 %, 0.156 | 25, 95.5 %, 0.027 | 5/5, 83.4 % (hist. 83.7 %), 0.062 |
| flatly-8 | 42, 91.6 %, 0.023 | 72, 96.6 %, 0.018 | 137, 98.6 %, 0.008 | 7/7, 85.4 %, 0.052 |
| lux-8 | 33, 93.8 %, 0.019 | 61, 95.6 %, 0.012 | 124, 98.8 %, 0.005 | 7/7, 78.8 %, 0.105 |
| darkly-16 | 5, 87.1 %, 0.077 | 7, 90.5 %, 0.073 | 39, 97.6 %, 0.017 | 4/4, 87.2 %, 0.060 |

The §VI-D cover statements still hold when the pooled empirical references (1,456 / 942) are replaced by the exact fronts:
- **Fine covers beat NSGA-II on flatly-8:** HV 98.6 % vs 91.8 %, IGD+ 0.008 vs 0.015.
- **Fine covers beat NSGA-II on lux-8:** HV 98.8 % vs 87.5 %, IGD+ 0.005 vs 0.017.
- **The 5-vector coarse darkly-8 cover is far worse in IGD+:** 0.157 vs 0.003.

### 1c. Side observation (not a reviewer item; relevant to likely viva question 7)

In unrounded units, 2 / 2 / 4 / 97 of the darkly-8 / flatly-8 / lux-8 / darkly-16 exact encoded Pareto vectors are dominated by another front member:
- **Mechanism:** the dominator has an encoded power exactly 1 unit higher but a lower unrounded power, by at most 3.5 × 10⁻⁵ µW (< δ3).
- **Interpretation:** this is a concrete instance of the already-disclosed limitation "encoded completeness is not raw completeness". It is not an error.

### 1d. Limitations of this analysis
- HV and IGD+ remain normalization-dependent density measures, and r is a convention.
- Power is modeled.
- flatly-16 and lux-16 have no complete front, so no metric was computed for them.

Script: `research_finalization/r13/r13_metrics.py` → `r13_metrics.json`.

---

## 2. Priority 2: computational cost recovered from stored data

Sources:
- K = 8: cumulative checkpoint `stats`.
- K = 16: the per-instance `slots[].used_s` of each campaign. Within each campaign the slot sums match the campaign wall time: R6B 887.5 vs 887.7 s, R6C 1,785.3 vs 1,785.9 s, R6F 1,791.9 vs 1,793.2 s, R6H 1,745.0 vs 1,746.4 s.
- Box solves per campaign add up to the final state counts.

Key to the labels:
- **M** = measured wall time.
- **S** = summed per-box solver time (a lower bound on wall time).
- **UB** = valid upper bound.

| Front | Box solves | Processed boxes (incl. inherited) | Solver calls | Enumeration time | Global query | Notes |
|---|---:|---:|---:|---|---:|---|
| darkly-8 | 1,074 | 7,784 | 11,239 MILP | S 50.8 s. Wall: **UB 529 s** (R2B fresh rerun of flatly-8 + darkly-8 + follow-up = 767.1 s M, minus flatly-8's 237.8 s S); follow-up 1.4 s M | **1.12 s** M (1.89 s incl. negative control) | The original Math 7 run did not record per-instance wall time |
| flatly-8 | 2,955 | 28,908 | 32,857 MILP | S 409.0 s. Wall: continuations **278.0 s M** (R2B 90.1 + R4 187.9). Math 7 part ≤ 900 s cap (S 250.8) → **total ≤ 1,178 s UB** | 3.36 s M | 2 MILP-UNRESOLVED boxes; completeness rests on the global query |
| lux-8 | 1,838 | 14,065 | 20,952 MILP | S 479.1 s. Wall: continuations **200.7 s M** (90.7 + 110.0). Math 7 part ≤ 900 s (S 325.4) → **total ≤ 1,101 s UB** | 1.99 s M | 6 UNRESOLVED |
| darkly-16 | 5,842 | 160,306 | 73,626 (MILP + 8 CP-SAT boxes) | **1,591.3 s M** (R6B 293.0 + R6C 663.5 + R6F 634.8) + **158.2 s M** CP-SAT recovery = **1,749.5 s** | 46.9 s M | Complete |
| flatly-16 | 8,476 | 208,920 | 76,908 (MILP, then CP-SAT in R6H) | **2,608.8 s M** (292.0 + 561.4 + 707.8 + 1,047.6 CP-SAT) | n/a (counterexample) | Partial: 697 pending at stop |
| lux-16 | 5,097 | 85,370 | 49,808 (MILP, then CP-SAT) | **2,009.5 s M** (302.5 + 560.4 + 449.3 + 697.4 CP-SAT) | n/a | Partial: 657 pending |

**Per-vector certification time** (CP-SAT attainment + nondominance, summed over stored records):

| Instance | Records | Time |
|---|---:|---:|
| flatly-8 | 505 | 17.3 s |
| lux-8 | 336 | 11.2 s |
| darkly-16 | 3,950 | 454.2 s |
| flatly-16 | 5,137 | 1,193.6 s |
| lux-16 | 2,999 | 596.0 s |

darkly-8 (Math 13): attainment of 666 vectors 9.2 s, nondominance 6.3 s.

**Not recoverable:** the per-instance wall time of the original Math 7 K = 8 run. Only ≈ 1,170 s pooled wall time against 626 s solver time is recorded (`math7/MATH7_REPORT.md`). Bounds are given instead, and no value was invented.

**Caveat for the paper:** call counts mix backends. A CP-SAT box costs about 3 calls, a MILP box about 13. Call counts should therefore not be compared across the R6H boundary.

Script: `r13/r13_cost.py` → `r13_cost.json`.

---

## 3. Response matrix

Classes: **ERR** = genuine error in the text · **GAP** = documentation gap (data exist) · **DISC** = disclosed limitation or inconsistency · **OPT** = optional · **REV** = reviewer claim not supported by the evidence.

### Major findings

| ID | Verdict | Evidence | Recommended action |
|---|---|---|---|
| **M1** HV/IGD+ normalized by run history | Valid methodological point (disclosed, not an error). Recomputed offline: conclusions unchanged; 97.7 % → 98.2 %; 95 → 0 exact vectors outside the box | §1 above; `r13_metrics.json`. Historical values reproduced exactly | Replace Table III(a) HV and IGD+ with scheme X and state the historical numbers once in the footnote (not silently). Rewrite the §VI-D cover comparison against the exact fronts (drops the pooled-reference explanation). Abstract: "median hypervolume … 98.2 % of the exact value (exact-front ideal/nadir normalization)" |
| **M2** Main-algorithm cost missing | GAP. Measured per-front wall times exist for all K = 16 fronts. K = 8 has measured continuations plus upper bounds. darkly-8 global query 1.12 s | §2 above; `r13_cost.json`; `math13/results/math13_results.json` (`darkly8.completeness_check.runtime_s`) | Replace "Per-front totals are therefore not reported" with a 4–5 line cost statement (box solves, calls, wall time), and add "1.12 s for darkly-8" to §VI-A |

### Minor findings

| ID | Verdict | Evidence | Recommended action |
|---|---|---|---|
| **m1** "certified" used in the solver sense | **ERR** (terminology). The HiGHS stages are accepted on solver OPTIMAL status plus independent re-evaluation, which is not a CP-SAT check. Occurrences: §IV-A l.150; Alg. 1 caption; l.193 "no solver variant certifies"; l.210 "maximal certified boxes"; l.397 (3×) | `math7/pareto_boxes.py` (status CERTIFIED = HiGHS OPTIMAL + evaluator); `r6f/enumeration.json` (5 inconsistent stage-3 INFEASIBLE results) | Replace with "solved (to proven optimality)" or "solved boxes". Rename Alg. 1 "Lexicographic box enumeration". Net length 0 |
| **m2** Lower bounds weaker than shown | **Confirmed.** The ledger union is 5,303 + 485 = **5,788** and 3,173 + 387 = **3,560**. Every extra vector has explicit `attained` and `nondominated_proven` record fields, except 5 + 4 that rest on Math 13 stored-set checks (also 0 dominated, 0 uncertified). The union is mutually nondominated (0 dominated members). Beyond the ledger, the Math 13 grid front adds 2 (flatly-16) and 1 (lux-16) CP-SAT-proven nondominated vectors (5,790 / 3,561) | `r13_bounds.json`; `r7/accounting.json` (`unique_pairs_by_instance`) | Abstract, Table I and §VI-A: "stored partial fronts of 5,303 and 3,173 vectors; with the other certified vectors, \|N\| ≥ 5,788 and ≥ 3,560". Keep the ledger-backed numbers; 5,790 / 3,561 would first need a ledger row |
| **m3** Are grid points and balanced palettes Pareto? | GAP; **no error**. Grid cells are **not** lexicographic: stage 1 maximizes F1, then stage 2 minimizes R3·F2 + R2·F3 with strictly positive integer weights. A dominator would lie in the same box, so every optimal cell result is Pareto (same argument as Lemma 1). All 40 sampled points were proven nondominated by CP-SAT (Math 13). On the four complete fronts, sampled points on the front: 5/5, 7/7, 7/7, 4/4. **darkly-16 balanced (1073, 5,416,095, 4,009) is on the complete front.** "5 of 666" holds because darkly-8's 20 feasible cells yield only 4 distinct vectors (5 with endpoints). 3 HiGHS-uncertified cells (darkly-16 ×1, lux-16 ×2) were CP-SAT certified with identical vectors | `solver_prototype/milp_prototype.py:710-726`; `triobjective/run_math5.py:192-196`; `math13_results.json` `main[].front`; `r13_bounds.json` | One sentence in §VI-D or §VI-E: the cell rule, Pareto by the Lemma 1 argument, CP-SAT-proven, and all sampled points on the four complete fronts are exact members |
| **m4** Two renders | **ERR.** §V says the practical baselines were "applied to five layouts rendered at 1280×960". In fact the **three dashboards were rendered at 960×540** (54 Phase 5C dashboard renders, all 960×540; full-render power identical to Phase 3A) with the **same αᵢ and H** as the main model (`common.instance`). Only Shop Homepage and SB Admin are 1280×960, with their own area weights. 23.24–25.80 ΔE00 depends on palette colors only | Image headers of `phase5c_practical_baselines/results/renders/*`; `phase5c/benchmark.py:55-74` | §V: "…to the three dashboards (the 960×540 renders and αᵢ above) and two Start Bootstrap templates rendered at 1280×960 with their own area weights" |
| **m5** Balanced rule differs | **DISC**, confirmed. Dashboards use range-scaled unrounded objectives; templates use range-scaled **encoded** objectives (including the F1 rank) | `triobjective/run_math5.py:261-277`; `experiments/phase4d_real_interfaces/benchmark.py:66-73` | Already disclosed. Optional: drop "on encoded objectives" detail if space is needed. Harmonizing would need template recomputation (not done) |
| **m6** Overloaded notation | **ERR** (presentation). s = scenario (eq. 2), brightness (eqs. 5, 6, 8), s* (§IV-C). u = power (eq. 6) and a vector (§III-F). "(z₂−1, b₃)" reads as an interval (Lemma 2). Table IV "Dev. (ΔE00)" vs "weighted ΔE00" | `main.tex` l.92, 98–104, 132, 160, 198, 367 | Brightness → β; s* → ℓ* (it is a rank level); "y dominates y′"; "the child box with bounds (z₂−1, b₃)"; Table IV "Dev. (w. ΔE00)" |
| **m7** 64¹¹ ≈ 10^19.9 | **REV (reviewer error).** At K = 64 the deduplicated domains have **61–64 distinct candidates per role** (byte-rounding collisions). The assignment spaces are 5.71–5.90 × 10¹⁹ = **10^19.76–19.77**, so "about 10^19.8" is correct. 64¹¹ would overstate it | `math8/results/instances_report.json`; `math8/MATH8_REPORT.md` table | **No change.** Optional clarification: "(about 10^19.8 assignments; 61–64 distinct candidates per role)". Explain in the response letter |
| **m8** Statistics under-specified | GAP. Stored 95 % percentile-bootstrap CIs (5,000 replicates; participants resampled by cohort): ρ 0.641 [0.627, 0.651]; shifts +0.055 [+0.025, +0.079], +0.037 [+0.019, +0.057], −0.125 [−0.137, −0.109]. All exclude 0 | `external_validation/phase4a/human_summary.csv`; `EMPIRICAL_EVALUATION_REPORT.md` l.75 | Add "95 % bootstrap CI" and the three shift intervals (about 1 line) |
| **m9** NSGA-II budget | Valid; **GAP**. Median exact recovery is still rising steeply at the budget: darkly-16 0 % (≤ 2,500 evals) → 0.35 % (5,000) → 1.1 % (10,000); darkly-8 11.9 → 29.8 %; flatly-8 0.45 → 2.5 %; lux-8 1.5 → 5.1 % | `r13_nsga2_milestones.json` (stored Phase 4C milestones) | Add "at this budget; recovery was still rising (darkly-16: 0.35 % at 5,000 evaluations)" to §VI-D. Soften "while" comparisons to budget-specific statements |
| **m10** Why exact MILP? | Valid; **GAP**. Exhaustive enumeration means 8.6 × 10⁹ assignments at K = 8 and 1.8 × 10¹³ at K = 16. The role graph (E ∪ E_W, identical in all themes) has **exact treewidth 4**: the four status roles plus the panel form a K₅. f1 involves only 6 of 11 roles. So a tree-decomposition multiobjective DP is a credible alternative that was **not tested** | Exact subset-DP treewidth computed on `data/derived/phase1c/graphs/*.json` (this report) | One sentence in §III-E or §IV; do not claim superiority. Answer the professor's question 3 with these numbers |
| **m11** Separating-point example | **ERR** (under-specified). x = ½ violates an aggregated row only if \|N_ij(a)\| = 2, i.e. both candidates of j conflict with a | Arithmetic: ½ + \|N\|·½ ≤ 1 ⇔ \|N\| ≤ 1 | "…two candidates per role, both candidates of j in conflict with a, and x = ½ everywhere…" |
| **m12** Indexed lookup complexity | **ERR** (imprecise). A lookup costs one bisection (R1), then an O(\|P\|) vectorized mask over distinct certified vectors, then one bisection per candidate. Inserting a new distinct vector is O(\|P\|) (array insert). It is linear in \|P\| (≤ 5,303), not in the number of finished boxes (≤ 208,920) | `research_finalization/r6e_indexed.py:76-107` | Add "linear in the number of distinct vectors \|P\| (vectorized), instead of in the number of finished boxes" (half a line) |
| **m13** Role graph only in repository | GAP. E = the six pairs among {success, danger, warning, info} (= E_cr, floor 5) + five mark-on-panel edges (four status roles and the chart series vs panel). E_W = 8 contexts on 5 role pairs: text-primary/background 3, text-secondary/background 4.5, text-primary/panel 3 and 4.5, text-secondary/panel 4.5 (2×), button-text/button-background 4.5, chart-series/panel 3. Identical across themes | `data/derived/phase1c/graphs/{flatly,darkly,lux}.json` | Add a 2–3 line description in §III-A. Anchor sequences can stay in the repository |
| **m14** Writing (hedging, jargon) | Style; partially valid. Each named phrase occurs once: "not a claim of global novelty" (l.76), "neither role implies a solver ranking" (l.222), the repository-history sentence (l.379), "adopted", "preserved a feasible vector", "live roles", "candidate-domain variants", "claim ledger"; "held-pixel" ×2 | `grep` of `main.tex` | Delete the three hedges (frees about 3 lines for M2). Replace the jargon with plain wording. Rename "Unsuccessful Optimization Strategies" → "Negative results" |
| **m15** Figures and layout | Fig. 2 (K = 16 progress): **confirmed**, the dashed line runs through the "flatly-16 / lux-16 (certified partial)" legend text. Fig. 3 (fronts): **confirmed**, power axes end near 0.47 and 0.85 µW. Fig. 1 font 6.4 pt (known). Alg. 1 wraps and `\path` gaps: **plausible from the source** (lines 7, 8, 11, 15 are the longest `\State` lines; four `\path{}` items in justified text) but **not verifiable locally** (no TeX or poppler; the stored PDF predates the current `main.tex`) | `paper/evidence/figures/f3_k16_progress_column.png`, `f2_exact_front_and_covers.png` | Move the Fig. 2 legend (e.g. into the lower panel's empty area) and regenerate. Fig. 3: shared x-limits or "(power axes differ)" in the caption. Shorten Alg. 1 lines. Replace the path list with "lock files and a setup script in the repository" |
| **m16** CP-SAT citation | Valid. [8] is the 2-page CP 2023 invited-talk abstract | `references.bib` `perron2023` | Add an OR-Tools CP-SAT software entry (Perron & Didier, Google OR-Tools v9.15, developers.google.com/optimization). **Verify the release year and author list before adding; not checked here** |

### Optional items

| Item | Status | Evidence |
|---|---|---|
| Supported points | **Computed.** Only 88/666 (13.2 %), 116/1,680 (6.9 %), 84/1,050 (8.0 %) and 209/3,990 (5.2 %) are supported. 87–95 % of each complete front cannot be reached by any strictly positive weighted sum | `r13/r13_supported.py`. LP feasibility with weights ≥ 10⁻⁶ on range-normalized encoded coordinates; numerical (HiGHS LP tolerances) |
| ε-cover inheritance keeps coverage | Reviewer verified; add one clause | `math10/eps_pareto.py` (`EpsEnumerator` inherits the Math 7 inheritance) |
| Proof logging; exhaustive K = 8 enumeration | Out of scope (new runs) | — |
| Shorter title | Editorial | — |

---

## 4. Minimal prioritized correction plan (all are text and figure edits; no result changes except the M1 normalization)

**P0: factual or terminology errors and reviewer-mandated items**
1. **m4** render sentence in §V (+0.5 line).
2. **m1** "certified" → "solved" in 6 places; Alg. 1 caption (±0).
3. **M2** cost statement replacing "Per-front totals are therefore not reported", plus darkly-8 1.12 s (+4–5 lines).
4. **m2** "\|N\| ≥ 5,788 / 3,560" in the abstract, Table I and §VI-A (±0).
5. **m3** grid-rule sentence (+1.5 lines).
6. **m6** notation: β, ℓ*, y/y′, "child box", Table IV unit (±0).

**P1: strongly recommended**

7. **M1** switch Table III(a) and the §VI-D cover comparison to scheme X, with the historical numbers stated once in the footnote. Removes the "95 outside the box" caveat and the pooled-reference sentence (−2 lines). Abstract: 97.7 % → 98.2 %.
8. **m8** CIs (+1 line).
9. **m9** "at this budget; still rising" (+0.5).
10. **m11** and **m12** (+1 line total).
11. **m13** (+2 lines).
12. **m16** (+1 bibliography line, after verification).

**P2: if space allows**

13. **m14** delete three hedges and the jargon (−3 lines).
14. **m15**: regenerate Fig. 2 and Fig. 3, shorten Alg. 1, shorten the reproducibility paths (−2 lines).
15. **m10** sentence (+1.5).
16. Supported-point sentence in §I or §VI-A (+1).

**No change:** **m7** (reviewer error; explain in the response letter).

**Page budget.** Additions ≈ +14–16 column lines; offsets ≈ −7 (m14, paths, the M1 footnote and pooled-reference text). The remaining ≈ 8 lines must come from tightening (for example the Table II footnote, the §VII perturbation sentence, a shorter title). **The page count cannot be verified here** (no TeX engine). Compile on Overleaf after editing and confirm ≤ 10 pages.

**Downstream files to update if the numbers change (P0.4, P1.7):**
- `paper/evidence/CLAIM_LEDGER.csv` (B03, B06, B07, E06, P03, P05, Q01 wording)
- `paper/FINAL_RESEARCH_FACTS.md` §6.1, §7.1
- `research_finalization/r7_accounting.py` (doc scan)
- `paper/evidence/build_paper_tables.py`
- the regression tests that pin these values
- `paper/manuscript/REVIEWER_RESPONSE.md` (add an R13 section)

The new metrics would need a ledger row pointing to `research_finalization/r13/r13_metrics.json`.

---

## 5. Reproduce

```
PYTHONPATH=src:. .venv/bin/python -B research_finalization/r13/r13_metrics.py          # M1  (~7 s)
PYTHONPATH=src:. .venv/bin/python -B research_finalization/r13/r13_cost.py             # M2
PYTHONPATH=src:. .venv/bin/python -B research_finalization/r13/r13_bounds.py           # m2, m3
PYTHONPATH=src:. .venv/bin/python -B research_finalization/r13/r13_nsga2_milestones.py # m9
PYTHONPATH=src:. .venv/bin/python -B research_finalization/r13/r13_supported.py        # optional (~36 s, LP only)
```

All five read stored artifacts only and write only their own JSON beside the script.
