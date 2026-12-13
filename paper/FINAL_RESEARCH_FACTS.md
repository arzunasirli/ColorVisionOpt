# Final research facts for the manuscript

Status: frozen at research phase R7. Every number below is taken from stored machine-readable artifacts and was cross-checked by `research_finalization/r7_accounting.py --check`. Bracketed IDs refer to [paper/evidence/CLAIM_LEDGER.csv](evidence/CLAIM_LEDGER.csv) (64 claims). Paths are relative to the repository root. Use this file as the single source of numbers; where an older report disagrees, this file and the ledger win.

**Scope in one paragraph.** All optimization results are in **encoded objectives** (integer separation rank, fidelity and power with stated rounding bounds). Completeness is encoded Pareto completeness, not raw-objective completeness. Power is a **modeled** historical single-device OLED model, not measured energy. CVD is **simulated**, not clinical or human perceptual validation. Contrast checks cover **annotated contexts**, not WCAG conformance.

---

## 1. Research motivation and questions

**Motivation.** Interface palettes are chosen for appearance, yet color-vision deficiency is common and dark themes also change the power drawn by emissive displays. Recoloring a real interface touches many coupled constraints at once: roles must stay distinguishable under several vision models, contrast contexts must hold, the result should stay close to the designer's intent, and on an OLED panel color choice changes modeled content power. Heuristic recoloring gives no statement about what the best attainable trade-offs are. *(No prevalence statistic is stated here: the repository holds no verified citation for one. See the literature inventory before adding any.)*

**Research questions.**

1. **RQ1 (formulation).** Can semantic palette recoloring be stated as a tri-objective discrete optimization problem (worst-case simulated-CVD separation, fidelity to the original palette, modeled OLED content power) with hard contrast and critical-separation constraints, so that candidate palettes can be compared on a common, auditable footing?
2. **RQ2 (exactness).** Can the exact Pareto set of such instances be computed and *certified* by a second, independent solver, and how far does this scale with the number of candidate colors per role?
3. **RQ3 (summaries).** When the exact set is large, can a small additive ε-cover with a certified coverage guarantee summarize it, and how strong is the compression?
4. **RQ4 (comparison).** How do exact results compare with heuristic, evolutionary and practical recoloring baselines?
5. **RQ5 (robustness and grounding).** How sensitive are conclusions to the CVD model, severity, power model and encoding choices, and how do the modeling choices relate to independent human and measured-power data?

## 2. Actual scientific contributions

Stated at the strength the evidence supports. **No new general-purpose algorithm is claimed**; every method is a problem-specific adaptation of established techniques.

1. **A tri-objective graph formulation of semantic palette recoloring** over six instances (three dashboards × K ∈ {8, 16} candidates for 11 roles) [D01–D03, T01].
2. **Exact Pareto sets with independent certification.** Four complete encoded fronts (darkly-8 666, flatly-8 1,680, lux-8 1,050, darkly-16 3,990) and two certified partial fronts (flatly-16 ≥ 5,303, lux-16 ≥ 3,173): 15,862 individually certified vectors [C03, E08, P04, P05, Q01].
3. **Certified additive ε-covers for all 18 instance–tolerance configurations**, with 14 standard and four refined raw coverage certificates, and strong compression where the exact front is known (up to 798× on darkly-16) [E02, E07, E09, E10, E11].
4. **An indexed inheritance lookup for the exact box enumerator** that preserves its results (0 mismatches over 151,764 replayed decisions) and removes its non-solver bottleneck (matched end-to-end 6.3×, 4.2×, 2.2×) [A01–A04].
5. **A CP-SAT lexicographic box solver used for recovery** of boxes the MILP stack left unresolved, with no claim of general solver superiority [S02].
6. **Quantified comparisons and robustness**: against exact references, heuristics, NSGA-II and practical recoloring; the cost of ignoring CVD; sensitivity to the CVD and power models; agreement with independent human and measured-power data [R01–R04, B01–B07, V01–V03].
7. **Negative results reported with the positive ones** (Section 11).

## 3. Mathematical problem formulation

Source: `references/MATHEMATICAL_FORMULATION.md` (specification), `solver_prototype/`, `triobjective/`, `math7/PROOFS.md`, `math10/PROOFS.md`.

**Sets.** Roles V (n = 11); finite candidate set C_i per role with K = max |C_i| ∈ {8, 16}; scenarios S = {normal, protan, deutan, tritan}; scored role pairs E (11 separation edges); critical pairs E_cr (six status pairs); contrast contexts E_W (eight). The original color of role i is listed first in C_i.

**Variables.** x_ia ∈ {0, 1}: role i receives color a ∈ C_i, with Σ_a x_ia = 1.

**Objectives.**

| | Direction | Definition |
| --- | --- | --- |
| f1 separation | maximize | min over scored pairs (i, j) ∈ E of min over scenarios s of ΔE00(Φ_s(c_i), Φ_s(c_j)); ΔE00 is CIEDE2000, Φ_N the identity, Φ_P and Φ_D Machado (severity 100), Φ_T Brettel (full dichromacy) |
| f2 fidelity | minimize | Σ_i π_i ΔE00(c_i, o_i) under normal vision, π_i = 1/11 |
| f3 modeled power | minimize | area-weighted per-pixel content power of the rendered dashboard under the pinned PowerTutor Nexus One model at brightness 255 |

**Hard constraints.** One color per role; WCAG contrast ratios on eight annotated contexts (relative-luminance ratio ≥ 3:1 or 4.5:1 as annotated, unrounded double precision); a 5 ΔE00 floor for critical status pairs in every scenario. Incompatible color pairs are forbidden by clauses x_ia + x_jb ≤ 1.

**Encoding.** All methods read the same precomputed integer tables. Separation: the exact ordinal rank of the full-precision value among all pairwise distances (F1; no rounding error). Fidelity: per-role weighted ΔE00 rounded to 10⁻⁶, giving an error ≤ 5.5 × 10⁻⁶ weighted ΔE00 per palette. Power: integer F3 with Q = 10⁵ levels over the reference per-pixel power, one encoded unit = 3.1087 × 10⁻⁸ mW/pixel, error ≤ 1.87 × 10⁻⁴ µW/pixel per palette. **Optimality, dominance and budgets are defined on (F1, F2, F3).** **All** blended pixels (9,305 of 518,400 per theme, 1.795%; 0 unmapped) are held at their observed color, including one- and two-role blends; this is a stronger simplification than the specification's recomposition of one- and two-role blends (`references/MATHEMATICAL_FORMULATION.md` §3.2). Its effect on modeled power is bounded by 0.01795 × p(white) = 0.0558 µW/pixel per palette (`oled_model/powertutor_model.py::held_pixel_bound`), which is why the fine ε3 equals this value and why encoded (area-weighted) and full-render power are reported in separate columns.

**Implemented model (use these equations in the manuscript; they describe the final code, not the initial specification).** Sources: `triobjective/run_math5.py` (`theme_power_inputs`, `build_model`), `solver_prototype/milp_prototype.py`, `math7/pareto_boxes.py`, `math13/cpsat_model.py`.

- Assignment: x_ia ∈ {0, 1}, Σ_{a ∈ C_i} x_ia = 1 for every role i (n = 11).
- Pairwise separation: d(a, b) = min_{s ∈ {N, P, D, T}} ΔE00(Φ_s(a), Φ_s(b)). Λ is the sorted list of distinct d-values over scored edges and candidate pairs. **F1(x) = min_{(i,j) ∈ E} rank_Λ d(c_i, c_j)** (maximize); f1 = Λ[F1] in ΔE00. The specification's edge normalization r_ij equals 10 on every edge, so it does not change ranks or the ΔE00 values reported.
- Fidelity: **F2(x) = Σ_i round(10⁶ · ΔE00(c_i, o_i) / 11)** (minimize); f2 = Σ_i ΔE00(c_i, o_i) / 11.
- Power: **F3(x) = Σ_i round(Q α_i s u(c_i) / p_ref) + round(Q H / p_ref)** (minimize), with Q = 10⁵, s = 255, u the PowerTutor per-pixel unit power, p_ref = s · u(white), α_i the solid-pixel fraction of role i, and H = s · ū(original render) − Σ_i α_i s u(o_i), the held blended-pixel term. There are **no pairwise (two-role) power terms**.
- Hard constraints: x_ia + x_jb ≤ 1 for every annotated contrast context (i, j) whose WCAG ratio for (a, b) is below 3:1 or 4.5:1, and for every critical pair with d(a, b) < 5 ΔE00.
- Threshold form: F1(x) ≥ λ ⟺ x_ia + x_jb ≤ 1 for every scored edge (i, j) and pair (a, b) with rank_Λ d(a, b) < λ.
- Box subproblem P(b2, b3): lexicographic max F1, then min F2, then min F3, subject to F2 ≤ b2 and F3 ≤ b3 (three certified stages; CP-SAT `lex_order((1, 2, 3), eps2=b2, eps3=b3)` solves the same problem).

Departures from `references/MATHEMATICAL_FORMULATION.md`: F1 is an exact rank, not ⌊Q·δ⌋; fidelity uses 10⁶ and power Q = 10⁵, not Q = 10⁴; blended pixels are held (no q_ij terms, see above); the exact enumeration and ε-covers use the three-stage lexicographic order, not the specification's weighted stage-2 objective G = R3·F2 + R2·F3.

**Pareto notions kept distinct.**
- *Encoded optimality / nondominance* of a vector: exact for the integer model.
- *Encoded Pareto completeness* of a set: no feasible assignment exists whose encoded vector is not weakly dominated by a set member.
- *Raw-unit ε-coverage*: additive coverage in unrounded physical units. Encoded completeness is not raw-objective completeness.

## 4. Methods

### 4.1 Exact MILP
Threshold-feasibility MILP: for each distinct pairwise level λ add pairwise conflict rows x_ia + x_jb ≤ 1 for pairs whose minimum scenario distance is below λ; F1 ≥ λ if and only if they hold; binary search over λ. Fidelity and power enter as integer budget rows. A marginal-variable formulation is retained as an agreeing alternative; aggregated conflict rows tighten the LP bound without reducing solve time [S01]. HiGHS 1.8.0 via SciPy 1.15.3. A solution is accepted only after an independent evaluator recomputes all constraints and (F1, F2, F3) exactly [T01, C01, P01].

### 4.2 CP-SAT certification
OR-Tools CP-SAT 9.15.6755 is used. The CP-SAT models (`math13/cpsat_model.py`) are written independently of the HiGHS MILP models (`solver_prototype/milp_prototype.py`): no model-building or solver code is shared. Both stacks do share their **inputs and checking utilities**: the same precomputed integer instance tables (F1 ranks, F2 and F3 coefficients, conflict pairs), parsed by `verification/enumeration_oracle.py` (`parse_instance`/`load_instance`), and that module's `evaluate` (and, for CP-SAT, `dominates`). CP-SAT acceptance additionally requires agreement with a second evaluator, `independent_evaluate`, that recomputes feasibility and (F1, F2, F3) from the raw instance JSON. Certification is therefore independent with respect to the optimization model and solver, not with respect to the encoded tables, whose errors would affect both stacks. Only OPTIMAL (or INFEASIBLE for feasibility questions) counts as certified. Four checks are used:
1. **Attainability** — a stored vector is the exact lexicographic optimum of a bounded subproblem.
2. **Nondominance** — a dominator search over the full feasible set is INFEASIBLE.
3. **Global completeness query** (`find_uncovered`) — for every stored vector p it requires F1 ≥ p1 + 1 or F2 ≤ p2 − 1 or F3 ≤ p3 − 1; INFEASIBLE proves that no feasible vector escapes weak domination by the set. It is paired with a leave-one-out negative control.
4. **ε-coverage** — a search for a feasible assignment not ε-covered by any representative, INFEASIBLE meaning covered (encoded and raw variants).

### 4.3 Exact Pareto enumeration by boxes
A box is a pair of inclusive bounds (b2, b3) on fidelity and power. Per box, a lexicographic solve maximizes F1, then minimizes F2, then minimizes F3, with an independent evaluator inside every solve; the optimum is an exact Pareto vector and its two child boxes tighten the fidelity or the power bound below the vector's value. Soundness holds for every returned vector; the set is complete when no box is pending or unresolved, at most (|N| + 1)² boxes [P01]. Failed or truncated boxes are retried with aggregated rows and presolve-off variants; a box that no variant certifies is UNRESOLVED and blocks the MILP completeness flag, which is a historical label kept separate from the independent certificate.

### 4.4 CP-SAT recovery
For boxes the MILP stack left UNRESOLVED, the math13 CP-SAT model `lex_order((1, 2, 3), eps2=b2, eps3=b3)` is solved under the **original** bounds: maximize F1, minimize F2 at that F1, minimize F3 at both. All three stages must be OPTIMAL and the vector must pass `verify_assignment`; a box is infeasible only if stage 1 of the original bounded problem is proven INFEASIBLE. Results: six darkly-16 boxes and one lux-16 box recovered [S02]. This is a recovery tool; no solver ranking is claimed.

### 4.5 Additive ε-cover enumeration
Same box machinery with tolerances (ε1 on separation, ε2 on fidelity, ε3 on power): a representative may stand for every vector within the tolerance. Tolerances fixed before the experiments [E05]:

| Level | ε1 separation (ΔE00) | ε2 fidelity (ΔE00) | ε3 power (µW/pixel) |
| --- | ---: | ---: | ---: |
| fine | 0.5 | 0.10 | 0.0558 |
| medium | 1.0 | 0.25 | 0.1120 |
| coarse | 2.0 | 0.50 | 0.2239 |

Each representative is an exact Pareto vector (soundness theorem); a completed run ε-covers the whole feasible set; after interruption every uncovered vector lies in a pending box [E01]. Covers are **not claimed to have minimum cardinality**.

**Raw coverage certificates.** The *standard* certificate subtracts worst-case rounding slack, so it can return false-positive counterexamples. The *refined* certificate evaluates each returned assignment with two evaluators and an unrounded **double-precision** check and excludes it only when a representative raw-covers it with a strict margin (< −10⁻¹²); CP-SAT is then asked again, and INFEASIBLE with k excluded assignments certifies coverage. It uses double precision with safety margins, **not arbitrary-precision arithmetic**.

### 4.6 Indexed inheritance acceleration (A01–A04)
**Where the time went.** The frozen enumerator found an inheritable result for each popped box by a linear scan over all finished boxes. On matched 50-solve workloads the original spent 82% / 76% / 55% of its wall time outside the solver (darkly-16, flatly-16, lux-16). The R6E report cites an earlier (R6C-era) bottleneck measurement of 79% / 67% / 50% for the same instances. **That earlier analysis (R6D) has no stored report or machine-readable artifact in the repository**; only the R6E-reported matched measurement is available as evidence.

**Safe inheritance (mathematical justification).** Let a finished box B′ = (b2′, b3′) with b2′ ≥ b2 and b3′ ≥ b3, so the feasible region of the new box B ⊆ B′. The box problem is a lexicographic optimum over region(B).
- *Infeasible superset (R1).* If B′ is INFEASIBLE then region(B) ⊆ region(B′) is empty, so B is INFEASIBLE.
- *Certified superset (R2).* If B′ is CERTIFIED with vector v = (v1, v2, v3) and v lies inside B (v2 ≤ b2 and v3 ≤ b3), then v is feasible for B. Any competitor in region(B) is also in region(B′), so v is still lexicographically optimal there, and B is CERTIFIED with the same v. If v lies outside B, nothing is inferred: **a geometric superset alone certifies nothing.**
- UNRESOLVED records are never sources and are never indexed.

**Maximal-box staircase indexing.** If B″ ⊆ B′ with equal status (and equal vector), B″ can never provide an inference that B′ cannot, so only maximal boxes are kept. Infeasible maximal boxes form a staircase (b2 increasing, b3 decreasing), so the R1 query is one bisection. Certified maximal boxes form one staircase **per distinct vector**; the distinct vectors are held in numpy arrays in lexicographic order, a single vectorized mask selects candidates whose vector lies inside the query box, and the box inherits if some candidate's staircase contains it. Inherited records are indexed too, as in the original scan.

**Validation.**
- 0 mismatches over **151,764** replayed historical pop decisions (darkly-16 62,222; flatly-16 52,384; lux-16 37,158) from the stored R6C checkpoints, comparing status and vector, not the source box.
- 2,700 randomly sampled decisions agree with the original linear rule; final-state differentials over 1,294 / 1,444 / 1,343 unfinished boxes show no difference.
- **Reduced-instance exhaustive-oracle validation**: 30 seeds × (exhaustive-oracle solver, tiny-MILP solver) — both enumerators' complete fronts equal the oracle; 30 tie-heavy runs and an infeasible instance also agree.
- Brute-force comparison of the staircase on 300 random sets; adversarial cases (boundary equality, unbounded coordinates, duplicates, overlaps, injected UNRESOLVED boxes).
- **Checkpoint compatibility**: the saved state is identical in format; a run interrupted after three solves resumes original → indexed, indexed → original and indexed → indexed with identical results.

**Speed, three separate statements.**

| Statement | Result | Scope |
| --- | --- | --- |
| **Matched end-to-end** (50 box solves, identical results) | **6.3× / 4.2× / 2.2×** (darkly / flatly / lux-16): 44.4 → 7.05 s, 40.0 → 9.6 s, 25.3 → 11.6 s | Short workloads from the heads of the pending queues; **not** a long-run guarantee |
| **Lookup only** (no solver, same 600 boxes) | median 24.9 ms → 4.9 µs, 20.5 ms → 4.3 µs, 14.7 ms → 5.0 µs (5,119× / 4,813× / 2,945× by median; means 2,831× / 3,148× / 2,044×) | Micro-benchmark; not an end-to-end speedup |
| **Long-run non-solver overhead** | 1.7% / 1.6% / 0.7% (R6F), 2.5% / 1.1% (R6H, flatly / lux) | **Unmatched** continuation runs: different start states, box difficulty and slice lengths |

**Memory.** Index memory 0.78 / 0.75 / 0.90 MB; index build 0.04–0.09 s; inserts about 1 µs on average (maximum 116–686 µs for a new distinct vector); checkpoint reload 0.043–0.055 s against 0.008–0.010 s; benchmark peak RSS 247 MB; long-run peak RSS 464 MB (R6F) and 462 MB (R6H) as vector sets grew.

## 5. Experimental setup and datasets

- **Hardware and software.** Apple M1, 8 GB, macOS 15.1.1, CPython 3.13.11; NumPy 2.2.6, SciPy 1.15.3 (HiGHS 1.8.0), OR-Tools CP-SAT 9.15.6755 (isolated environment), Chromium 159.0.8154.6, Playwright 1.65.3. Locks: `requirements-phase1a.lock`, `math13/requirements-math13.lock`. Setup record: `paper/evidence/EXPERIMENTAL_SETUP.md`.
- **Interfaces.** Three Bootswatch 5.3.8 dashboards (Flatly, Darkly, Lux), 960 × 540, Chromium rendering, 11 live roles, 518,400 pixels per screenshot = 509,095 solid + 9,305 blended + 0 unmapped. Original palettes fail 4 / 3 / 4 annotated WCAG contexts; worst-case separation 6.63 / 6.21 / 6.67 ΔE00 [D01–D03].
- **Instances.** Six (three themes × K ∈ {8, 16}); assignment spaces 10^9.93 (K = 8) to 10^13.25 (K = 16) [D02]. Scalability study to K = 64 (≈ 10^19.8) [S01].
- **Colorimetry.** Machado 2009 (protan, deutan, severity 100), Brettel 1997 tritan via pinned DaltonLens, D65 CIELAB, CIEDE2000 validated on all 34 Sharma test cases (max error 4.95 × 10⁻⁵) [D04].
- **Power model.** PowerTutor HTC Nexus One model at pinned commit `6ba2d63f…`, coefficients verified against the source [W01]. Not a measurement; not a model of modern panels.
- **Third-party data** (analysis only, never optimization inputs): OSF human dissimilarity deposit (93 colors; typical n = 426, atypical n = 256), AndroWatts Pixel 8 display-rail measurements, Regan–Reffin–Mollon confusion ellipses; hashes and licenses in `external_validation/dataset_inventory.json`.
- **Additional interfaces.** Two Start Bootstrap templates and a few pinned external pages for the automated pipeline [I01–I04].
- **Run budgets.** Bounded, deadline-driven runs; budgets stated per phase in the reports (K = 16 continuations 887.7 s, 1,785.9 s, 1,793.2 s, 1,746.4 s; certification 240–900 s). Budgets were never extended automatically.

## 6. Final quantitative results

### 6.1 Exact Pareto fronts (six instances)

| Instance | Vectors | Status | Verified | Evidence |
| --- | ---: | --- | ---: | --- |
| flatly-8 | 1,680 | **complete**, independently certified | 1,680 | E08 |
| darkly-8 | 666 | **complete**, independently certified | 666 | C03 |
| lux-8 | 1,050 | **complete**, independently certified | 1,050 | E08 |
| flatly-16 | 5,303 | **certified partial** (lower bound) | 5,303 | P05 |
| darkly-16 | 3,990 | **complete**, independently certified | 3,990 | P04 |
| lux-16 | 3,173 | **certified partial** (lower bound) | 3,173 | P05 |
| **Total** | **15,862** | | **15,862** | Q01 |

- Complete fronts: global `find_uncovered` INFEASIBLE (flatly-8 3.36 s, lux-8 1.99 s, darkly-16 46.9 s) with attained, mutually nondominated vectors; negative controls (dropped vector, leave-one-out 4/4) return verified counterexamples.
- **Preserved counterexamples** for the incomplete fronts: flatly-16 (F1 rank 130, F2 13,896,312, F3 31,118; 697 pending boxes); lux-16 (279, 13,743,594, 59,254; 657 pending). Earlier counterexamples are in `research_finalization/r6{b,c,f}/certificates.json`.
- The partial counts are **lower bounds, not estimates**. Pending boxes are not estimates of missing vectors. Pending counts did not fall across continuations (flatly 372 → 444 → 692 → 697; lux 262 → 343 → 439 → 657), and discovery rates fell slot to slot.
- Darkly front growth: 666 (K = 8) → 3,990 (K = 16), 5.99×. No growth ratio is given for flatly or lux.
- The checkpoint MILP flags (`complete`) are historical labels and are kept separate: flatly-8 and lux-8 MILP checkpoints still list 2 and 6 unresolved boxes; completeness rests on the CP-SAT global query.

### 6.2 Additive ε-covers (18 configurations, all complete and coverage-certified)

Representatives (coarse / medium / fine):

| Instance | Coarse | Medium | Fine | Raw certificate kind (coarse / medium / fine) |
| --- | ---: | ---: | ---: | --- |
| flatly-8 | 42 | 72 | 137 | standard / standard / standard |
| darkly-8 | 5 | 7 | 25 | standard / standard / standard |
| lux-8 | 33 | 61 | 124 | standard / standard / standard |
| flatly-16 | 102 | 291 | 549 | standard / standard / **refined** (26 exclusions) |
| darkly-16 | 5 | 7 | 39 | standard / standard / **refined** (2 exclusions) |
| lux-16 | 78 | 264 | 473 | standard / **refined** (1 exclusion) / **refined** (19 exclusions) |

**14 standard and four refined raw certificates**; encoded coverage is certified by CP-SAT for all 18; 0 pending and 0 unresolved boxes in all 18. Individual attainment and nondominance of every representative is verified (Q01). Leave-one-out and corrupted-witness controls behave as required [E03, E09].

**Compression (exact vectors ÷ representatives; only where the exact front is complete)** [E11]:

| | Coarse | Medium | Fine |
| --- | ---: | ---: | ---: |
| darkly-16 (3,990) | **798×** | **570×** | **102.3×** |
| darkly-8 (666) | 133.2× | 95.1× | 26.6× |
| flatly-8 (1,680) | 40.0× | 23.3× | 12.3× |
| lux-8 (1,050) | 31.8× | 17.2× | 8.5× |

All 5, 7 and 39 darkly-16 representatives lie on the exact front. K = 16 flatly and lux ratios are **not** reported (incomplete fronts). Compression is a count ratio and implies neither minimal covers nor recovery of exact vectors.

### 6.3 CP-SAT recovery and solver outcomes (S02)
Six darkly-16 UNRESOLVED boxes: five MILP stage-3 INFEASIBLE outcomes (solver inconsistencies — their F1/F2 optima were consistent with the CP-SAT result) and one numerical failure; all CERTIFIED by CP-SAT, one new vector (1001, 4,177,283, 4,561), 8 box solves, 331 + 5 inherited boxes, pending 0, unresolved 0. Lux-16 box (18,841,445, 68,130): 73.4 s over 31 MILP calls without proof; CP-SAT CERTIFIED in 0.4 s. **Not a solver comparison**: R6F (MILP) and R6H (CP-SAT) differ in start state, box difficulty and slice lengths, and a 51 s probe could not compare backends on later boxes.

### 6.4 Evidence accounting (Q01)
Recomputed from stored artifacts (`research_finalization/r7/accounting.json`).

| Source | Records |
| --- | ---: |
| Math 13 (stored set members examined) | 3,289 |
| R1 recovered representatives | 296 |
| R4 flatly-8 and lux-8 additions | 841 |
| R5 medium-cover additions | 223 |
| R6A fine covers (all representatives) | 1,061 |
| R6B / R6C / R6F | 2,244 / 2,153 / 4,000 |
| R6G (769 + 67 closure, 1 recovery) | 837 |
| R6H | 2,393 |
| R6I | 460 |
| **Total verification records** | **17,797** (all verified) |
| **Unique instance–vector pairs** | **16,734** |

- 15,862 of the 16,734 unique pairs are the adopted exact-front vectors; the other 872 (485 flatly-16, 387 lux-16) are verified exact Pareto vectors from covers or earlier sets that are absent from the adopted partial fronts. They are **not** adopted counts; they only confirm that those two fronts are incomplete.
- Of the 15,862 adopted vectors, **12,026 were first certified in the R6B–R6I exact-front campaigns** and **3,836 by earlier records** (Math 13 2,869; R1 56; R4 683; R6A 228), reused by exact (instance, vector) identity. Reuse-by-identity events are not records. Superseded continuation checkpoints are never summed.
- **R6I.** The first attempt checked all 460 vectors in 242.3 s of its 300 s budget, then crashed in the merge step (a type error: a plain-string `global_query` was indexed as a dictionary) before anything was written; the output is kept as `research_finalization/r6i/closure.attempt1.stdout` and contributes **0 records**. After approval, one rerun repeated all 460 checks in 226.2 s (460/460 verified). Total solver time about 469 s against the 300 s cap.
- **Final scientific claim count: 64** ledger claims (52 before R7 + 12 new).
- Verification kinds: per-vector witness through two evaluators + CP-SAT attainability + CP-SAT nondominance; per-set global queries; per-cover coverage certificates.

## 7. Baseline comparisons

### 7.1 Exact references (all four complete fronts) [B03, B06, B07]
NSGA-II, 10,000 evaluations, median of 10 seeds, stored runs (not rerun); recovery, hypervolume ratio and IGD+ against the complete exact front:

| Instance | Exact vectors | Recovered | Recovery | HV / exact HV | IGD+ |
| --- | ---: | ---: | ---: | ---: | ---: |
| darkly-8 | 666 | 198.5 | 29.8% | 1.193 / 1.201 (99.3%) | 0.0026 |
| flatly-8 | 1,680 | 42.0 | 2.5% | 0.914 / 1.002 (91.2%) | 0.0153 |
| lux-8 | 1,050 | 53.5 | 5.1% | 0.862 / 0.971 (88.8%) | 0.0163 |
| darkly-16 | 3,990 | 44.0 | **1.1%** | 1.181 / 1.208 (**97.7%**) | **0.0051** |

- No final archive vector of any method escapes weak domination by the exact fronts (0 contradictions).
- **95 of the 3,990 darkly-16 exact vectors lie outside the stored hypervolume reference box** (normalized value ≥ 1.1 in some objective) and add nothing to the hypervolume; the stored reference point was not changed. Both hypervolumes, and hence the 97.7% ratio, are measured inside that box only; no conclusion is drawn about the part of the front outside it.
- Hypervolume normalizations differ between sources; use one normalization per table (H1 in the results-selection note).
- **No recovery percentage is computed against flatly-16 or lux-16.**

### 7.2 Other baselines
- **Exact MILP vs heuristics** on 108 certified subproblems: MILP certifies every optimum (mean 0.201 s); local search optimal in 47.1% of runs (79.6% best of 10 seeds); random and greedy 0%; heuristics never prove infeasibility [B01, B02]. Name the denominator.
- **5 × 5 ε-constraint grid** recovers 5/666 (0.75%) of the darkly-8 front but 83.7% of its hypervolume [P03].
- **Fine ε-covers vs NSGA-II** (physical-unit normalization): flatly-8 HV 0.996 vs 0.928, IGD+ 0.009 vs 0.014; lux-8 HV 0.951 vs 0.846, IGD+ 0.006 vs 0.017 [E06]. Small covers are worse on density metrics (darkly-8 coarse IGD+ 0.157 vs 0.003) [N03].
- **Practical recoloring** (three practical recoloring baselines, including greedy repair and RGB dark conversion) on five layouts: certified balanced K = 8 palettes reach 23.24–34.30 ΔE00 worst-case separation against ≤ 26.96 ΔE00 for any feasible practical palette; greedy repair always deviates less, dark conversion has lower modeled power on 4/5; 14 of 28 feasible baseline variants are strictly dominated by known certified vectors [B04, B05].

## 8. Robustness and external validation

- **Price of ignoring CVD.** Median loss of attainable worst-case separation 13.72 ΔE00 (54.6%) at balanced budgets and 14.00 ΔE00 (51.1%) at maximum-separation budgets; zero at minimum-deviation budgets [R01].
- **Severity and model.** Brettel vs Machado-100 tritan regret ≤ 1.13 ΔE00 (4.2%); severity regret up to 4.08 ΔE00 (13.1%) at Machado severity 50 [R02]; a ten-scenario robust objective rarely helps (median cost and benefit 0) [N06].
- **Power model perturbation.** Kendall τ = 1.00 in 288 perturbed cases; no sign flip [R03].
- **Minimum-power sensitivity (R3).** At exactly minimum encoded power the separation is already at its maximum (lux-16 2.14 ΔE00); this is not a tie-break artifact. A +6-encoded-unit budget (1.87 × 10⁻⁷ mW/pixel, 0.22–0.29% of F3_min, the encoding's own rounding bound) raises the best separation to 12.6–17.5 ΔE00 (lux-16 12.62). Six units are an arbitrary sensitivity budget, and the power model's resolution (1.12 × 10⁻⁴ mW/pixel) is about 600× coarser, so these power differences are not resolvable by the model [T04, N05].
- **Human data.** Typical cohort n = 426: median Spearman ρ 0.641 [0.627, 0.651] between ΔE00 and ratings; atypical n = 256: Machado simulation raises median per-participant ρ by +0.055 (protan) and +0.037 (deutan); Brettel tritan lowers it by 0.125 [V01]. Simulated confusion directions match Regan ellipse axes within a median of 1.06°–3.29° [V03].
- **Measured display power.** Within brightness levels the PowerTutor content term ranks AndroWatts Pixel 8 readings with mean ρ 0.945; pooled across levels content alone ρ 0.629 vs brightness alone 0.727 [V02]. This is ranking agreement on one modern device, not validation of savings on our palettes.
- **Automated pipeline** (scripted decisions only): extraction recall 0.00–0.64 on separation edges; 9/10 repair runs with 0 corrected annotated contrast failures; no run ready to apply without approvals [I01–I04].

## 9. Representative palette outcomes
Balanced representatives raise worst-case separation from 6.21–6.67 to 23.24–27.28 ΔE00 with no annotated contrast or critical failures and change modeled full-render power by −33% to −96% [T03]. Minimum-power selections cut modeled full-render content power by 68.82–98.42% but can collapse separation on edges without a hard floor [W02, N05]; maximum-separation palettes can raise modeled power by up to +343% [T03]. Report encoded and full-render power in separate columns.

## 10. Scientific guardrails (write exactly this way)

- Encoded Pareto completeness is not raw-objective completeness.
- Certified partial fronts (flatly-16, lux-16) are not complete fronts; their counts are lower bounds; no recovery percentage against them.
- Modeled OLED power is not measured energy consumption.
- Simulated CVD is not clinical or human perceptual validation.
- Annotated contrast checks are not full WCAG conformance.
- Refined raw coverage is double precision with safety margins, not arbitrary-precision arithmetic.
- Epsilon-covers are not claimed to have minimum cardinality.
- Matched short-workload speedups (6.3×, 4.2×, 2.2×) are not long-run speed guarantees; lookup-only latency is not end-to-end speed.
- Independent certification is not reproduction from scratch.
- No general claim that CP-SAT beats MILP or that the indexed enumerator is a new general algorithm.
- Do not use internal Math, Phase or R identifiers in section titles of the paper.

## 11. Negative results (summary; full list in `paper/evidence/NEGATIVE_RESULTS.md`)
Evolutionary witnesses in certified enumeration save little work [N01]; dynamic constraint generation gives no benefit [N02]; small ε-covers score worse than NSGA-II archives on density metrics [N03]; the frozen graph-refinement shows no held-out gain [N04]; minimum-power palettes can collapse unprotected edges [N05]; a ten-scenario objective rarely changes the optimum [N06]; semantic detection has gaps [N07]; the 5 × 5 ε-grid misses 99.25% of the darkly-8 front [P03]; K = 16 flatly and lux fronts were not completed [P05]; MILP failed on specific boxes that CP-SAT resolved [S02]; the standard raw certificate gives false positives on four covers [E10]; aggregation tightens the LP bound without speeding the solve [S01]; the R6I first attempt lost its output [Q01].

## 12. Scientific limitations

1. Everything is in encoded objectives; no claim about perceptual or physical equivalence.
2. CVD is simulated; no human, clinical or usability outcome was obtained for the optimized palettes.
3. Power is a historical single-device model; nothing was measured on our palettes.
4. Complete fronts exist for four of six instances; flatly-16 and lux-16 are partial, with unknown size and completion effort.
5. K = 16 and later experiments were deadline-driven continuations on checkpoint copies; independently certified but not reproduced from scratch.
6. Matched speedups use 50-solve workloads on one machine; the R6D profile is not stored.
7. Small scale: three dashboards, two templates by one author, a few pinned external pages.
8. ε tolerances, the 5 ΔE00 floor and equal fidelity weights are design parameters, not validated thresholds.
9. The approval workflow was exercised with scripted decisions only.
10. The LaTeX tables (T1–T6) are generated and structurally checked but have not been compiled in the IEEE template (no TeX engine on the host); no manuscript text exists yet.

## 13. Exact evidence paths for major claims

| Claim | Primary artifact | Report |
| --- | --- | --- |
| Final six-front and 18-cover table | `paper/evidence/tables/final_results.csv`; `research_finalization/r7/accounting.json` | `research_finalization/R7_REPORT.md` |
| flatly-8 / lux-8 complete (1,680 / 1,050) | `research_finalization/r4/state/*.r4.json`; `research_finalization/r6/completeness.json` | `R4_REPORT.md`, `R6_REPORT.md` |
| darkly-8 complete (666) | `math7/state/darkly-8.followup.json`; `math13/results/math13_results.json` | `math13/` reports |
| darkly-16 complete (3,990) | `research_finalization/r6g/state/darkly-16.r6g.json`; `r6g/certificates.json`; `r6g/recovery.json`; `r6i/certificates.json` | `R6G_REPORT.md` |
| flatly-16 / lux-16 partial (5,303 / 3,173) and counterexamples | `research_finalization/r6h/state/*.r6h.json`; `r6h/certificates.json`; `r6i/certificates.json`; `r6i/closure.json` | `R6H_REPORT.md`, `R6I_REPORT.md` |
| Failed first attempt of R6I | `research_finalization/r6i/closure.attempt1.stdout` | `R6I_REPORT.md` |
| 18 ε-covers | `math10/state/`, `math10b/state/`, `research_finalization/r5/state/`, `research_finalization/r6a/state/`; `math13b/results/coverage_results.json`; `r5/certificates/`; `r6a/certificates_final.json` | `R5_REPORT.md`, `R6A_REPORT.md` |
| Compression, NSGA-II vs darkly-16, 95 vectors outside HV box | `research_finalization/r6h/darkly16_comparison.json` | `R6H_REPORT.md` §5 |
| NSGA-II vs K = 8 complete fronts | `research_finalization/r6/nsga2_exact_reference.json` | `R6_REPORT.md` |
| Indexed enumerator | `research_finalization/r6e_indexed.py`; `r6e/validation.json`; `r6e/benchmark.json` | `R6E_REPORT.md` |
| Long-run overhead and unmatched rates | `research_finalization/r6f/enumeration.json`; `r6h/enumeration.json` | `R6F_REPORT.md`, `R6H_REPORT.md` |
| Minimum-power sensitivity | `research_finalization/r3/results.json`; `paper/evidence/tables/r3_min_power_sensitivity.csv` | `R3_REPORT.md` |
| Reproduction status | `paper/evidence/REPRODUCTION_MATRIX.md`; `research_finalization/r2_receipts/` | `R2B_REPORT.md` |
| Integrity | `paper/evidence/MAIN_CLAIMS_ARTIFACTS.sha256` (77); `paper/evidence/accepted_inputs.sha256` (70) | — |
