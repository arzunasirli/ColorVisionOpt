# Math 10: certified additive ε-Pareto sets

**Status: PASS_WITH_BLOCKERS.**
- **Validated:** the method is proved (`PROOFS.md`) and validated exhaustively. On darkly-8 it covers all 666 exact Pareto vectors at every tolerance, with 27–133× fewer vectors and 20–109× fewer MILP calls than exact enumeration.
- **Certified complete:** it produced the **first certified complete coverage for flatly-8, lux-8 and darkly-16**, whose exact fronts were never completed.
- **Blockers:** flatly-16 and lux-16 remain partial within the 30 s per-run limits. Each has pending boxes and **one UNRESOLVED box** that fails every exact solver variant.

**Base:** `f0316b4`, a verified ancestor of HEAD. All new work is in `math10/`; accepted artifacts and Codex's Phase 4D files are unchanged.

**Scope.**
- This is a problem-specific adaptation of additive ε-dominance and ε-Pareto sets, and of the Math 7 box enumeration. **No new general-purpose algorithm is claimed.**
- The tolerances are computational and design-resolution parameters. They are **not** validated perceptual thresholds or measured power uncertainty.
- Separation is CIEDE2000 between simulated CVD colors. Power is modeled historical Nexus One (PowerTutor) power.

## 1. Formulation (summary of `PROOFS.md`)

**Coordinates (minimization):**
- −S: worst-case separation in raw ΔE00 under the accepted scenarios, taken from full-precision values and never from rank differences;
- D: fidelity in weighted ΔE00;
- P: area-weighted modeled power in mW per pixel at brightness 255.

**Definition.** R is an additive ε-Pareto set if every feasible vector y has some r ∈ R with S(r) ≥ S(y) − ε₁, D(r) ≤ D(y) + ε₂ and P(r) ≤ P(y) + ε₃.

**Per box, four certified stages:**
1. maximize S;
2. minimize F2 among palettes with S within ε₁ of that maximum;
3. minimize F3 among those;
4. maximize S again subject to the chosen F2 and F3.

Children are (r₂ − E₂ − 1, b₃) and (b₂, r₃ − E₃ − 1), with conservative integer tolerances E₂ = ⌊10⁶ε₂⌋ and E₃ = ⌊ε₃Q/p_ref⌋.

**Proved:**
- **Soundness:** every representative is an exact Pareto vector.
- **Coverage and completeness:** if nothing is pending or unresolved, R ε-covers the entire feasible set.
- **Termination:** at most (|R| + 1)² boxes.
- **Interruptions and unresolved boxes:** every uncovered Pareto vector lies in a pending or unresolved box. An unresolved box is never treated as infeasible.

**Encoding errors.** The guarantee is exact for encoded-derived values. In unrounded units:
- fidelity gains at most 2·5.5·10⁻⁶ weighted ΔE00;
- area-weighted power gains at most 2·1.87·10⁻⁷ mW per pixel;
- separation is exact.

## 2. Tolerances (fixed in `eps_pareto.py` before any experiment)

| Config | ε₁ separation (raw ΔE00) | ε₂ fidelity (weighted ΔE00) | ε₃ power (mW per pixel) | E₂ / E₃ (encoded) |
| --- | --- | --- | --- | --- |
| fine | 0.5 | 0.10 | 5.58·10⁻⁵ (Math 4C held-pixel bound) | 100,000 / 1,794 |
| medium | 1.0 | 0.25 | 1.12·10⁻⁴ (Math 4C/5 unrendered ordering resolution) | 250,000 / 3,601 |
| coarse | 2.0 | 0.50 | 2.24·10⁻⁴ (2 × resolution) | 500,000 / 7,203 |

**Rationale:**
- **Separation:** ΔE00 ≈ 1 is the conventional order of magnitude for a just-noticeable difference under normal vision. It is not validated for simulated CVD. Fine is half and coarse is double; all stay far below the 5 ΔE00 critical floor.
- **Fidelity:** a weighted mean over 11 roles; 0.25 corresponds to 0.25 ΔE00 per role on average.
- **Power:** the established limits below which modeled power differences of unrendered palettes are not resolvable.

## 3. Validation

**Synthetic, exhaustive:**
- **Development check:** 320 runs (40 instances × 4 tolerances × 2 box solvers).
- **Results:** with zero tolerance the method reproduces the exact Pareto set. Coverage of the whole feasible set held in every run, R ⊆ N always, and the box bound held.
- **Tests:** a further 25 seeds of the same check, plus the edge cases below.

**Reduced real instances** (3 themes × 2–3 candidates per role × 3 tolerances, 18 runs): all complete, R ⊆ the oracle's exact Pareto set, **0 uncovered vectors**, maximum normalized error 0.75 (1 = the tolerance).

**Darkly-8 against the complete 666-vector front** (independent check):

| Tolerance | Representatives | Compression | Exact vectors uncovered | Max error / tolerance | Box solves | MILP calls | Solver time |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Math 7 exact | 666 | 1× | 0 | 0 | 1,074 | 11,239 | ≈51 s |
| fine | 25 | 26.6× | **0** | 0.77 | 33 | 560 | 1.9 s |
| medium | 7 | 95× | **0** | 0.94 | 11 | 145 | 0.5 s |
| coarse | 5 | 133× | **0** | 0.80 | 8 | 103 | 0.4 s |

## 4. Full-instance experiments

**Budget:** strict 300 s; experiments used **200.3 s**. Per-run limits were 60 s (darkly-8), 40 s (K=8 medium) and 30 s otherwise; each solver call was limited to min(10 s, remaining). Runs were sequential, checkpointed every 10 boxes and resumable.

| Instance | Tolerance | Status | Representatives | Pending / unresolved | Box solves (MILP calls) | Solver time |
| --- | --- | --- | --- | --- | --- | --- |
| darkly-8 | fine / medium / coarse | **certified complete** | 25 / 7 / 5 | 0 / 0 | 33 / 11 / 8 | 1.9 / 0.5 / 0.4 s |
| flatly-8 | fine / medium / coarse | **certified complete** | 137 / 72 / 42 | 0 / 0 | 200 (3,578) / 105 (1,841) / 64 (951) | 20.0 / 10.6 / 5.7 s |
| lux-8 | fine / medium / coarse | **certified complete** | 124 / 61 / 33 | 0 / 0 | 174 (3,112) / 84 (1,376) / 55 (853) | 14.3 / 6.2 / 4.0 s |
| darkly-16 | medium / coarse | **certified complete** | 7 / 5 | 0 / 0 | 10 / 9 | 1.7 / 1.1 s |
| flatly-16 | medium / coarse | partial (time limit) | 66 / 64 | 43 / 1 and 15 / 1 | 84 / 83 | 30 / 30 s |
| lux-16 | medium / coarse | partial (time limit) | 45 / 41 | 30 / 1 and 12 / 1 | 60 / 57 | 30 / 30 s |

Fine tolerance was not attempted for K=16, and flatly-16 and lux-16 were not resumed. Their unresolved boxes rule out certified completeness, so the unused budget could not change their status.

**Exact enumeration on the same K=8 instances** (Math 7) was **incomplete** after 2,000 box solves (flatly-8: 1,175 points) and 1,196 box solves (lux-8: 714 points). The ε-runs **certify** coverage of the entire feasible objective space with 64–200 box solves.

**Coverage of known vectors (observed).** Known vectors pool the Phase 4C reference, the Math 5 samples and the Math 7 sets: 666–1,456 per instance.
- **Complete ε-runs** cover **all** known vectors at their own tolerance (maximum normalized error < 1).
- **Partial runs** leave some known vectors uncovered, but **every one lies inside a pending or unresolved box**. That is checked for all four partial runs and confirms Theorem 4.
- Observed coverage of known vectors is not certified coverage of the feasible space. Certification is claimed only for complete runs.

## 5. Comparison with stored results

**Common normalization:**
- the Phase 4B/4C per-instance envelope, mapped into physical units (raw ΔE00, weighted ΔE00, mW per pixel);
- minimization coordinates, with reference point (1.1, 1.1, 1.1), maximum 1.331;
- IGD+ against the Phase 4C reference: the complete front for darkly-8, and the frozen pooled empirical reference elsewhere.

| Instance | Set | Size | Hypervolume | IGD+ |
| --- | --- | --- | --- | --- |
| darkly-8 | Math 7 exact | 666 | 1.209 | 0 |
| | NSGA-II final archive (median of 10) | 301 | 1.199 | 0.003 |
| | ε fine / medium / coarse | 25 / 7 / 5 | 1.154 / 0.953 / 0.949 | 0.027 / 0.156 / 0.157 |
| | Math 5 sampled | 5 | 1.008 | 0.062 |
| flatly-8 | ε fine / medium / coarse | 137 / 72 / 42 | **0.996** / 0.976 / 0.925 | **0.009** / 0.019 / 0.024 |
| | NSGA-II (median) | 289 | 0.928 | 0.014 |
| | Math 7 partial / Math 5 | 1,175 / 7 | 0.935 / 0.863 | 0.014 / 0.045 |
| lux-8 | ε fine / medium / coarse | 124 / 61 / 33 | **0.951** / 0.921 / 0.903 | **0.006** / 0.012 / 0.019 |
| | NSGA-II (median) | 264 | 0.846 | 0.017 |
| | Math 7 partial / Math 5 | 714 / 7 | 0.918 / 0.758 | 0.016 / 0.102 |
| darkly-16 | ε medium / coarse | 7 / 5 | 1.096 / 1.054 | 0.071 / 0.074 |
| | NSGA-II (median) / Math 5 | 408 / 4 | 1.182 / 1.030 | 0.004 / 0.064 |
| flatly-16 | ε coarse / medium (partial) | 64 / 66 | 0.956 / 0.862 | 0.018 / 0.062 |
| | NSGA-II / Math 5 | 287 / 9 | 0.878 / 0.853 | 0.023 / 0.069 |
| lux-16 | ε coarse / medium (partial) | 41 / 45 | 0.914 / 0.912 | 0.034 / 0.048 |
| | NSGA-II / Math 5 | 280 / 8 | 0.858 / 0.865 | 0.033 / 0.065 |

**Negative findings:**
- **Small sets score worse on density metrics.** On darkly-8 and darkly-16, the small ε-sets have lower hypervolume and much worse IGD+ than NSGA-II's ~300–400-vector archives (darkly-8 coarse IGD+ 0.157 against 0.003). Those metrics reward density, while the ε-guarantee is a worst-case tolerance statement.
- **Coarser is not always cheaper per point.** Medium and coarse give nearly the same darkly results, and for flatly-16 the partial medium set scores below the partial coarse set.
- **K=8 flatly and lux:** here the certified ε-sets beat NSGA-II on both metrics, with fewer vectors and a coverage guarantee.
- **Correction during this phase:** the comparison was recomputed once with no new solves. Phase 4C stores NSGA-II archives as (−F1, F2, F3), and this is now converted with an explicit sign assertion; the first pass produced invalid hypervolumes above 1.331.

## 6. Does it reduce computational effort while keeping the guarantee?

**Yes, on every instance where it completes**, by large margins:
- darkly-8: 33 rather than 1,074 box solves at fine tolerance;
- flatly-8 and lux-8: exact enumeration never completed, while ε-runs certified complete coverage in 4–20 s of solver time.

**But not enough for flatly-16 and lux-16** within 30 s per run, and their unresolved boxes block certification regardless of time.

## Deliverables

| Path | Contents |
| --- | --- |
| `PROOFS.md` | Formulation and proofs |
| `eps_pareto.py` | Tolerances, enumerator, MILP and oracle box solvers, coverage verification, metrics |
| `run_math10.py` | Budgeted, resumable experiments; `compare` mode re-runs post-processing only |
| `math10_tests.py` | Tests |
| `make_figures.py`, `figures/*.{pdf,svg}` | Vector figures |
| `results/validation_reduced.csv`, `runs.csv`, `comparison.csv`, `meta.json`, `run_log.txt` | Results |
| `state/*.json` | Resumable checkpoints for all 15 runs |

**Reproduce:**

```sh
PYTHONPATH=src .venv/bin/python -B -m math10.run_math10            # experiments (resumes from state/)
PYTHONPATH=src .venv/bin/python -B -m math10.run_math10 compare    # post-processing only
PYTHONPATH=src .venv/bin/python -B -m unittest math10.math10_tests -v
```

## Tests

`math10_tests.py`: **9 of 9 pass.**
- **Theorems:** soundness, coverage, the termination bound and zero-tolerance exactness, against exhaustive enumeration.
- **Ties and duplicates:** duplicated candidate tables produce unique, mutually nondominated representatives.
- **Infeasible instance:** handled correctly.
- **Interruption:** interrupted runs resume to the same result. Interrupted and injected-unresolved runs satisfy Theorem 4.
- **False claims:** dropping a representative creates a false coverage claim, and the verifier detects it.
- **Boundaries and encoding:** inclusive integer boundaries, and the conservative separation guard and integer tolerances.
- **Stored results:** independent coverage of the 666-vector darkly-8 front, reduced-instance validation, Theorem 4 on the partial runs, hypervolume bounds and the budget.

## Limitations

- **Two partial instances:** flatly-16 and lux-16 each have one unresolved box, from numerically invalid HiGHS solutions under all exact variants, plus pending boxes. No other exact certificate source was used.
- **Guarantee scope:** it holds for encoded-derived values, with the stated encoding bounds in unrounded units. Full-render power differs from the area-weighted model by up to the Math 4C held-pixel bound per palette.
- **Tolerances:** they are design and computational parameters. Their perceptual and physical meaning is not validated, and results at other tolerances may differ.
- **References:** the darkly-8 front is the only exact reference. Elsewhere, observed coverage is measured against known vectors only.
- **Scientific scope:** completeness concerns encoded objectives under simulated CVD and a historical single-device power model.
