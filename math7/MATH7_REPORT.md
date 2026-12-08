# Math 7: exact Pareto enumeration and a strengthened threshold MILP

**Status: PASS_WITH_BLOCKERS.**
- **Proofs:** complete.
- **Exactness:** validated against the exhaustive oracle on synthetic and reduced real-theme instances.
- **Part B:** complete within its budget.
- **Follow-up result:** **darkly-8 now has a complete encoded Pareto front of 666 points** (see "Follow-up" below).
- **Blocker:** flatly-8 and lux-8 remain partial certified sets, and the K=16 instances were not reached before the enumeration was stopped by request.

**Base:** checkpoint `67bf9c8`. All new work is in `math7/`; accepted artifacts and Codex's files are unchanged.

**Scope.**
- This is a problem-specific adaptation of lexicographic box (ε-constraint) enumeration and of clique-style conflict aggregation. It is not a new general algorithm.
- All statements concern the **encoded** objectives: exact separation rank, integer fidelity (10⁶ per weighted ΔE00) and integer modeled power (Q = 10⁵).
- CVD separation is computed from simulated vision; power is **modeled historical Nexus One** (PowerTutor) content power. Neither is a measurement.

## Part A: certified box enumeration

**Method** (`pareto_boxes.py`; proofs in [`PROOFS.md`](PROOFS.md)).
- **Boxes** are upper bounds (b2, b3) on F2 and F3, and each box is solved for its lexicographic optimum, maximizing F1, then minimizing F2, then F3.
- **Children:** a result z produces the child boxes (z2 − 1, b3) and (b2, z3 − 1).
- **Order and deduplication:** boxes are processed in decreasing (b2, b3) order and deduplicated by their exact integer bounds.
- **Inheritance:** a box inherits the certified result or infeasibility of an already-processed superset when the result lies inside it. This is exact by Lemma 2.
- **Fallbacks:** a stage that is not certified is retried with exact variants, all from the Math 6 backends: presolve off, presolve off with exact coefficient reduction, and for stage 1 the marginal MILP. If no variant certifies, the box is **UNRESOLVED**, never infeasible.
- **Resumability:** state is checkpointed atomically after every box.

**Proofs:**
- **Soundness (Theorem 1):** every certified vector is nondominated, including after interruption.
- **Completeness (Theorem 2):** if no box is pending or unresolved, the returned set equals N.
- **Termination (Theorem 3):** at most (|N| + 1)² distinct boxes are processed. The proof does not assume that each solve finds a new point; duplicates are counted.

### Validation against the oracle

- **Synthetic:** 30 random instances, plus 30 with forced ties. The box enumeration with both the MILP and the exact oracle box solver gives **exact set equality** with the oracle's complete Pareto set, and the (|N| + 1)² bound holds.
- **Reduced real-theme instances:** all six instances with 2 or 3 candidates per role, up to 177,147 assignments each. All 12 runs give **exact set equality with the oracle and are complete**: 904 box solves in 14.5 s, with |N| from 14 to 76.
  - The reduced K=8 and K=16 instances coincide, because both keep the same first candidates.
  - On the first attempt one box stayed UNRESOLVED (stage-1 NUMERICAL_FAILURE with presolve on and off). The oracle confirmed that box is infeasible. The marginal fallback then certified it, and the result was **not** declared infeasible before that.
- **Edge cases tested:** ties and duplicate vectors, overlapping boxes, infeasible instances and boxes, interruption and exact resumption (same set and same solve count), injected UNRESOLVED boxes (front incomplete and sound), and uncertified stages (UNRESOLVED, never INFEASIBLE).

### Full instances: bounded runs

**Limits:**
- 60 s per MILP call;
- for K=8, 2,000 box solves or 900 s per instance;
- for K=16, 2,000 box solves or 1,200 s.

The run was stopped by request after about 19.5 min, during lux-8. Checkpoints were kept; the box being solved remains pending.

| Instance | Front type | Certified nondominated points | Pending | Unresolved | Box solves (MILP calls) | Inherited boxes | Duplicate vectors | Solver time |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| flatly-8 | partial certified set | 1,175 | 128 | 5 | 2,000 (22,035), solve limit | 17,114 | 737 | 251 s |
| darkly-8 | **complete encoded front** after the follow-up (partial before it) | 666 | 0 | 0 (1 before the follow-up) | 1,074 (11,239) | 5,978 | 326 | 51 s |
| lux-8 | partial certified set | 714 | 133 | 11 | 1,196 (13,603), stopped | 6,666 | 397 | 325 s |
| flatly-16, darkly-16, lux-16 | not attempted | — | — | — | — | — | — | — |

- **darkly-8:** its single unresolved box failed every original exact variant. The follow-up resolved it with the aggregated threshold formulation.
- **The 16 boxes still unresolved** (flatly-8 and lux-8) share the original failure pattern: numerically invalid HiGHS solutions in stage 1.
- **Re-verification:** all 2,555 certified points were re-verified independently with `triobjective.run_math5.verify`, and they are mutually nondominated.

### Sampled ε-constraint (Math 5) against the certified sets

**darkly-8 is an exact-front comparison.** flatly-8 and lux-8 are **not**:
- for them, coverage is measured against the certified subset (partial set ∪ Math 5 samples, all certified nondominated);
- their normalized hypervolume uses that subset's ideal and nadir.

Every row uses reference point 1.1 in each normalized coordinate (maximum 1.331).

| Instance | Reference set | Math 5 sampled points | In reference set | Not yet reached | Coverage | Hypervolume: samples / reference |
| --- | --- | --- | --- | --- | --- | --- |
| flatly-8 | certified subset (partial) | 7 | 5 | 2 | 0.59% | 0.911 |
| darkly-8 | **complete encoded front** | 5 | 5 | 0 | **0.75% exact (5 of 666)** | **0.837 exact** |
| lux-8 | certified subset (partial) | 7 | 5 | 2 | 0.98% | 0.820 |

- **darkly-8:** all 5 Math 5 samples are in the exact front. The 5×5 ε grid recovers 0.75% of the nondominated encoded vectors and 83.7% of the exact normalized hypervolume. The follow-up added no point, so these values are unchanged from the partial-set figures, but they are now exact.
- **No contradiction elsewhere:** the 4 flatly-8 and lux-8 Math 5 points not yet reached lie in pending or unresolved regions.
- **Not available:** exact coverage and the exact hypervolume ratio for flatly-8 and lux-8.

### Follow-up: the unresolved darkly-8 box

Script: `followup_darkly8.py`; output: `results/followup_darkly8.json`.
- **Setup:** it reused the accepted checkpoint (left unchanged, SHA-256 verified) and re-opened only box (F2 ≤ 5,213,700, F3 ≤ 3,532). The lexicographic order and encoded objectives were unchanged.
- **Backends added:** the aggregated threshold formulation, with presolve on and then off. It has the same integer feasible set (Proposition 1). Each call was capped at the remaining time of a strict 120 s total budget.
- **Result:**
  - The default backend again stopped with only a feasible incumbent (status FEASIBLE).
  - The **aggregated formulation certified stage 1**, and stages 2 and 3 were certified with the default backend.
  - The box returned (118, 5030231, 3476), a vector already in the front. This was a duplicate result, consistent with Theorem 3.
  - Its 4 child boxes were all resolved by inheritance: 3 inherited certified vectors and 1 inherited infeasibility. No further solves were needed.
- **Wall time:** 10.2 s of 120 s.
- **Checks:**
  - the returned assignment re-verifies independently;
  - the point set equals the accepted checkpoint's;
  - the 666 points are mutually nondominated;
  - no boxes are pending or unresolved.
- **Updated checkpoint:** saved separately as `state/darkly-8.followup.json`.

## Part B: conflict aggregation

**Formulation.** For each role pair (i, j) and candidate c with N_ij(c) ≠ ∅, all pairwise rows are replaced by `x_ic + Σ_{d∈N_ij(c)} x_jd ≤ 1`, in both directions. This covers the hard WCAG and critical-separation conflicts and the threshold conflicts D < λ.

**Proofs (PROOFS.md §B):**
- **Integer equivalence under the exactly-one rows:** Proposition 1.
- **LP containment, P_agg ⊆ P_pair:** Proposition 2.
- **Strict-strengthening counterexample:** Proposition 3. All variables at ½ satisfy every pairwise row, but the aggregated row sums to 3/2.

All three are checked by tests, and the containment test exercises 2,866 fractional points that are feasible in the aggregated LP.

**Experiment** (`run_part_b.py`):
- **Shared objective:** minimize F2 subject to F1 ≥ λ, so LP values are comparable across formulations.
- **Levels:** λ ∈ {z*, z* + 1, ⌊z*/2⌋}, where z* is the certified Math 5 maximum separation rank.
- **Scope:** all six instances (K = 8 and 16), the same HiGHS settings (presolve on), LP limit 4 s, MILP limit 8 s.
- **Budget:** 120 s total, strictly enforced; it used **52.7 s**, and every one of the 54 runs completed.
- **Verification:** every integer solution was decoded and verified independently. Formulations agree on every certified value and feasibility verdict.

| Measure | Marginal MILP | Pairwise threshold | Aggregated threshold |
| --- | --- | --- | --- |
| Constraints (K=8 / K=16, at z*) | ≈ 441–447 / 1,370–1,389 (plus y and z variables) | 527–539 / 2,235–2,275 | 234–241 / 482–487 (46–79% fewer rows than pairwise across all subproblems) |
| LP value vs pairwise (shared F2 objective) | Higher in 18 of 18 | — | **Higher in 18 of 18; higher than marginal in 18 of 18** |
| LP equal to the integer optimum | 0 | 0 | 4 of 6 easy-level subproblems |
| LP infeasible at z* + 1 | 0 of 6 | 0 of 6 | 0 of 6 (no formulation proves infeasibility at LP level) |
| MILP certification | 14 of 18 certified; **4 uncertified at 8 s** (darkly-16 z* and z* + 1, lux-16 z* + 1 UNKNOWN; lux-16 z* FEASIBLE) | 18 of 18 | 18 of 18 |
| MILP time (max) | 8.0 s (limit) | 0.133 s | 0.052 s |
| Branch-and-bound nodes (feasible levels) | 0–224 | 1 | 1 |

**Findings (including negative results):**
- **Strict strengthening was observed** in all 18 subproblems here, and the bound gains are large. For example, at flatly-8 z* the relative LP gap is 0.93 for pairwise and 0.61 for aggregated. This is an empirical observation on these instances, not a general claim.
- **No runtime benefit in practice.** HiGHS presolve and root cuts already solve the pairwise model at the root node in at most 0.13 s. The aggregated model is equally fast or slightly faster, but within noise at these sizes.
- **The marginal formulation is markedly slower** on K=16 and failed to certify 4 subproblems within 8 s.
- **No LP proves infeasibility:** at λ = z* + 1 every LP relaxation stays feasible, and infeasibility is proven only by branch and bound and presolve.
- **Nodes:** SciPy reports no node count for proven-infeasible MILPs, so those cells are empty.

## Deliverables

| Path | Contents |
| --- | --- |
| `PROOFS.md` | Proofs for Parts A and B |
| `pareto_boxes.py` | Enumerator (resumable), MILP and oracle box solvers, hypervolume |
| `run_part_a.py` | Validation, bounded enumeration and comparison |
| `aggregation.py`, `run_part_b.py` | Formulations and the Part B experiment |
| `make_figures.py` | Figures |
| `math7_tests.py` | Tests |
| `results/part_a_validation.json` | Reduced-instance equality with the oracle |
| `results/part_a_fronts.json`, `part_a_fronts_summary.csv` | Certified sets, Math 5 comparison and hypervolume |
| `results/enumerate_log.txt` | Enumeration log, including the requested interruption |
| `results/part_b_formulations.{csv,json}` | Part B raw table |
| `state/*.json` | Resumable checkpoints, 4.5 MB. The accepted ones are unchanged; `state/darkly-8.followup.json` is the completed darkly-8 state. |
| `followup_darkly8.py`, `results/followup_darkly8.json` | The darkly-8 follow-up |
| `figures/partial_fronts_projection`, `figures/formulation_comparison` | PDF and PNG |

**Reproduce:**

```sh
PYTHONPATH=src .venv/bin/python -B -m math7.run_part_a validate
PYTHONPATH=src .venv/bin/python -B -m math7.run_part_a enumerate     # resumes from state/
PYTHONPATH=src .venv/bin/python -B -m math7.run_part_a compare
PYTHONPATH=src .venv/bin/python -B -m math7.run_part_b
```

## Tests

`math7_tests.py`: **12 of 12 pass.**
- The 10 algorithmic tests (Part A logic and edge cases, Part B equivalence, containment, counterexample and oracle agreement) passed before Part B ran and were not rerun.
- The 2 stored-result tests passed in a separate run: oracle equality on the reduced instances, and re-verification plus mutual nondominance of all 2,555 certified points.

## Limitations

- **One complete front out of six.** Only darkly-8 has a complete encoded front. flatly-8 and lux-8 are partial certified sets (sound but incomplete), and K=16 was not attempted.
- **Unresolved boxes:** 16 boxes in flatly-8 and lux-8 failed every exact variant tried in the main run. The cause is observed numerical behavior (invalid solutions), not a diagnosed solver defect.
  - The aggregated formulation resolved the darkly-8 box. It has not been tried on these 16 boxes, because resuming those instances was outside the follow-up's scope.
- **One-box evidence:** the darkly-8 success is a single case. It does not show that aggregation resolves numerical failures in general.
- **Implementation overhead:** wall time was about 1.9× the solver time (about 1,170 s against 626 s). The inheritance scan grows quadratically with the number of processed boxes, and the multi-megabyte checkpoint is rewritten after every box. Both are fixable, but untouched here to keep scope.
- **Part B scale:** results cover K ≤ 16 and three levels per instance. Larger K is deferred to the next phase, as requested.
- **Scientific scope:** completeness and optimality concern encoded objectives only. CVD separation is simulated and power is a historical single-device model; there are no physical, perceptual or battery claims.
