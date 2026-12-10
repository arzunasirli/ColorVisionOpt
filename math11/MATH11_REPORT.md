# Math 11: hybrid evolutionary witnesses and certified ε-Pareto enumeration

**Status: PASS_WITH_BLOCKERS.**
- **Sound and validated:** the witness-bounded hybrid is proved to give exactly the same certified enumeration (`PROOFS.md`) and is validated against exhaustive enumeration, the accepted Math 10 results and the complete darkly-8 front.
- **Negative result:** it brings **no meaningful benefit**. MILP calls fall by only 4–10%, end-to-end time is worse in 6 of 7 complete runs because of witness verification overhead, and interruption-time coverage under matched budgets is equal or worse.
- **Blocker:** the potentially stronger mechanism, solver MIP starts, is blocked because SciPy's `milp` has no initial-solution argument.

**Base:** `133b8f3`, a verified ancestor of HEAD. All new work is in `math11/`; accepted artifacts and Codex's files are unchanged. All results are for encoded objectives under simulated CVD and a historical single-device power model.

## A. Design (selected before benchmarking; see `PROOFS.md`)

**Mechanisms considered:**

| Mechanism | Verdict |
| --- | --- |
| **Witness lower bounds inside the certified separation search** (stages 1 and 4 of the Math 10 representative) | **Selected.** Sound and exact: a verified witness proves only S* ≥ S(w), and optimality still comes only from MILP infeasibility proofs |
| Witness-based region pruning | **Unsound.** Boxes carry only upper bounds on F2 and F3, so a witness says nothing about other points in a box |
| Solver hints or MIP starts | **API blocker.** `scipy.optimize.milp` (SciPy 1.15.3) accepts no initial solution |
| Witness-guided box priority | Sound but changes only anytime order; not selected |

**Ablation.** The stage-3 solver incumbent can serve as a stage-4 lower bound without any evolutionary input. The non-evolutionary "internal incumbent" variant is therefore reported separately, so gains are not wrongly attributed to NSGA-II.

**Guarantee.** Each certified stage value is identical to Math 10's (Lemma 1), so the representative vector of every box is identical. The enumeration is therefore identical too: the same boxes, children, inheritance and representatives. Math 10 Theorems 1–4 carry over unchanged:
- every representative is an exact Pareto vector;
- coverage is complete once no box is pending or unresolved;
- termination holds;
- after interruption, the residual region is the set of pending or unresolved boxes.

Witnesses never close or remove a box and never alter a child bound.

## B. Validation

- **Synthetic and adversarial:** 20 exhaustive instances × 3 tolerances, including zero tolerance, which reproduces the exact Pareto set. The witness pools contained duplicates, dominated vectors and **deliberately false claimed vectors**. The false claims were **rejected** by verification (2 per instance, as constructed), and the hybrid produced **identical box records** to the Math 10 enumeration.
- **Search exactness:** the witness-bounded search returns the same certified value as the accepted threshold search on random boxes, including infeasible ones.
- **Boundaries:** a witness exactly on a box bound is admissible, and witnesses outside the box are ignored.
- **Interruption:** interrupted hybrid runs resume to the same result, and an expired deadline gives UNRESOLVED, never INFEASIBLE.
- **Real instances:** every complete run (darkly-8, flatly-8 and lux-8 at coarse and medium, plus darkly-16 coarse) gives **identical representatives and box records** across all three methods. They equal the accepted Math 10 representatives exactly and ε-cover all known reference vectors, including all 666 exact darkly-8 Pareto vectors.
- **Witnesses:** all 1,791 NSGA-II witnesses were verified (seed-0 final archives across the 6 instances; 0 rejected).

## C. Controlled experiments (cached-witness / warm-start setting)

**Witness source:** the stored Phase 4C NSGA-II final archive (seed 0, 10,000 evaluations). This is a **cached-witness (warm-start) experiment, not a cold start**. The hybrid's end-to-end time includes the **recorded** NSGA-II search time from Phase 4C (0.07–0.09 s) plus measured witness verification (1.5–3.6 s per instance).

**Settings:** fixed before running. Strict 300 s total budget (used **198.7 s**), runs sequential, each call limited to min(10 s, remaining), and a box started only if ≥ 3 s remain.

### Complete runs (all certified complete; identical results)

| Instance | Tolerance | MILP calls (Math 10 / internal / hybrid) | Solver time (s) | End-to-end (s), hybrid incl. witnesses |
| --- | --- | --- | --- | --- |
| darkly-8 | coarse | 103 / 102 / 97 | 0.3 / 0.3 / 0.3 | 0.3 / 0.3 / **1.9** |
| darkly-8 | medium | 145 / 142 / 136 | 0.4 / 0.4 / 0.4 | 0.4 / 0.4 / **2.0** |
| flatly-8 | coarse | 951 / 946 / 885 | 5.3 / 5.2 / 4.0 | 5.3 / 5.2 / 5.7 |
| flatly-8 | medium | 1,841 / 1,797 / 1,700 | 11.4 / 10.4 / 7.9 | 11.4 / 10.4 / **9.6** |
| lux-8 | coarse | 853 / 835 / 804 | 3.8 / 4.1 / 3.9 | 3.9 / 4.1 / 5.4 |
| lux-8 | medium | 1,376 / 1,355 / 1,325 | 6.6 / 8.5 / 7.3 | 6.6 / 8.5 / 8.8 |
| darkly-16 | coarse | 124 / 120 / 112 | 1.0 / 1.1 / 1.1 | 1.0 / 1.1 / **4.8** |

- **MILP calls:** the hybrid saves 4–10% (ratio 0.90–0.96); the internal incumbent alone saves 0.5–3%. Box counts are identical, because the enumeration is identical.
- **Solver time** does not fall reliably: the hybrid is faster in 2 of 7 runs and within noise or slower in the rest. Wall times are single runs.
- **End to end,** the hybrid is **slower in 6 of 7** runs, because verifying 269–400 witnesses (1.5–3.6 s) costs more than the calls saved. The exception is flatly-8 medium, at 9.6 s against 11.4 s.
- **Why the savings are small:** a witness lets the binary search skip only the **cheap** low-level feasibility solves. The expensive solves, near the optimum and including the infeasibility proofs above it, remain.

### Interruption-time comparison (matched 20 s end-to-end budget, fresh start)

The hybrid's budget includes its witness overhead.

| Instance | Method | Representatives | Pending | Known vectors ε-covered (observed) |
| --- | --- | --- | --- | --- |
| flatly-16 coarse | Math 10 / internal / hybrid | 38 / 35 / 35 | 24 / 21 / 21 | 70.6% / 70.4% / 70.4% (of 1,043) |
| lux-16 coarse | Math 10 / internal / hybrid | 25 / 21 / 18 | 20 / 17 / 16 | 70.3% / 67.7% / **65.5%** (of 933) |

- **No improvement at interruption:** the hybrid is equal (flatly-16) or worse (lux-16), with one run each.
- **Not certified:** these are observed coverage fractions of known vectors. None of the interrupted runs is certified.
- **Where certified coverage stands:** the certified complete coarse sets for both instances remain those of Math 10B.

### NSGA-II alone (uncertified reference)

Coverage of all known reference vectors by the verified seed-0 archive:

| Instance | Uncovered at coarse | Uncovered at medium |
| --- | --- | --- |
| darkly-8 | 0 of 666 (all exact Pareto vectors covered) | 0 of 666 |
| flatly-8 | 160 | 293 |
| lux-8 | 135 | 250 |
| darkly-16 | 7 | 40 |
| flatly-16 | 48 | 393 |
| lux-16 | 115 | 323 |

NSGA-II has no certificate, so on instances with no exact front it is impossible to know whether coverage is complete. The darkly-8 result shows it can sometimes cover the whole front empirically.

## Conclusion

The hybrid is **sound**: it preserves the exact representatives, coverage guarantee, termination and interruption semantics. In this implementation it **does not reduce end-to-end computation** and **does not improve interruption-time coverage**.
- The only gain is 4–10% fewer MILP calls, and it comes from skipping cheap solves.
- Mechanisms that could matter more, such as MIP starts for the expensive near-optimal solves, are blocked by the solver API.
- Cheaper witness verification, for example verifying only the witnesses actually used, was **not** tried. It would have been a post-hoc change.

## Deliverables

| Path | Contents |
| --- | --- |
| `PROOFS.md` | Mechanism analysis and proofs |
| `hybrid.py` | Witness pool, witness-bounded certified search, hybrid representative |
| `run_math11.py` | Budgeted experiments |
| `math11_tests.py` | Tests |
| `make_figures.py`, `figures/hybrid_comparison.{pdf,svg}` | Figure |
| `results/runs.csv`, `witnesses.csv`, `meta.json`, `run_log.txt` | Raw results |

**Reproduce:**

```sh
PYTHONPATH=src .venv/bin/python -B -m math11.run_math11
PYTHONPATH=src .venv/bin/python -B -m unittest math11.math11_tests -v
```

## Tests

`math11_tests.py`: **6 of 6 pass.**
- **Adversarial witness pools:** duplicates, dominated vectors and false claims; the false claims are rejected and the box records are identical.
- **Search exactness:** the witness-bounded search matches the accepted search.
- **Boundaries:** inclusive box bounds.
- **Resumption:** an interrupted run resumes to the same result.
- **Deadlines:** an expired deadline gives UNRESOLVED, not INFEASIBLE.
- **Stored complete runs:** identical across methods, equal to the accepted Math 10 results, and covering every known vector, within budget.

## Limitations

- **Cached witnesses only:** no cold-start NSGA-II run was made, and witness generation time comes from Phase 4C's record.
- **Single runs:** timings are from one run on one M1 machine, so small differences are within noise.
- **One solver:** only SciPy/HiGHS was used, which has no MIP-start interface. Other solvers might benefit more from evolutionary incumbents; that was not tested.
- **Narrow experiment:** one witness source (seed 0), coarse and medium tolerances, and K=16 only in matched-budget form.
