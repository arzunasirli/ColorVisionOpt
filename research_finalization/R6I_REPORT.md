# R6I: final outstanding certification closure (flatly-16)

**Result: all 460 remaining flatly-16 vectors verified (460 of 460; 0 dominated, 0 unresolved, 0 witness failures). Every vector in all three K = 16 sets now has an individual certificate.**

| Final adopted set | Vectors | Certified | Unchecked | Global query | Label |
|---|---:|---:|---:|---|---|
| darkly-16 | 3,990 | 3,990 | 0 | INFEASIBLE (R6G), leave-one-out passed | **complete independently certified front (encoded Pareto)** |
| flatly-16 | 5,303 | 5,303 | 0 | verified counterexample (130, 13,896,312, 31,118) | certified **partial** front |
| lux-16 | 3,173 | 3,173 | 0 | verified counterexample (279, 13,743,594, 59,254) | certified **partial** front |

Flatly: 4,843 reused by identity from R6H and earlier records, plus 460 verified now. Darkly and Lux records came from R6G and R6H and were not rerun. The existing counterexamples and incomplete-front labels are preserved, and the enumerator flags stay separate (`complete = false` for flatly and lux).

## Execution cost, including a lost first attempt

- **Attempt 1:** the closure checks all 460 vectors (242.3 s of the 300 s budget), but my merge step then crashed on a type error: Darkly's `global_query` is a plain string in the R6G record, and my logging line indexed it as a dict. Nothing had been written yet, so the results were lost. The failed attempt's output is kept as `r6i/closure.attempt1.stdout`.
- **Attempt 2:** I fixed the bug and now write `closure.json` before the merge step. After you approved a single rerun, it repeated all 460 checks with a fresh 300 s cap: **226.2 s**, peak RSS 279 MB. The reported results are from this run.
- **Total solver time spent on the 460 vectors: about 469 s, above the 300 s cap.** The overrun was from the rerun I asked you to approve; no automatic extension was made.

## What was done

- R6H checkpoint hashes were verified before anything ran (flatly `6a47a652…`, lux `e1f5e386…`, equal to both `enumeration.json` and `certificates.json`).
- The 460 targets came from `r6h/certificates.json` `unchecked_vectors`, by exact instance-vector identity. The driver asserted that none overlap an already verified record, so none of the 4,843 verified flatly vectors was rerun.
- Each target went through the unchanged `verify_recovered.classify`: stored witness through both evaluators, CP-SAT attainability, CP-SAT nondominance.
- No enumeration, no global query, no historical receipt modified; merged records are in `r6i/certificates.json`.

## Claimed and not claimed

- **Claimed:** the final adopted sets are individually certified in full (3,990, 5,303, 3,173). Darkly-16's encoded Pareto completeness stands (R6G). Flatly and lux are certified partial fronts.
- **Not claimed:** completeness of flatly-16 or lux-16, or any estimate of their final sizes. Encoded objectives only; simulated CVD; historical power model.

## Manifests, tests, commands

`accepted_inputs.sha256` (70/70) and `MAIN_CLAIMS_ARTIFACTS.sha256` (77/77) verify with 0 failures. `r6e_indexed.py` is unchanged. Git shows only new files. `r6i_tests.py`: 3 tests pass (0.04 s, no solver call): exactly the 460 identities with no rerun of verified records, untouched checkpoints and R6H receipts, final adopted sets and preserved counterexamples. No full regression suite was run.

```sh
PYTHONPATH=. math13/.venv/bin/python -B -m research_finalization.r6i_closure --budget 300
PYTHONPATH=. math13/.venv/bin/python -B -m unittest research_finalization.r6i_tests -v
```

Outputs in `research_finalization/r6i/`: `closure.json`, `certificates.json`, `closure.log`, `closure.stdout`, `closure.attempt1.stdout`.

## Changed files (all new, uncommitted)

`research_finalization/{R6I_REPORT.md, r6i_closure.py, r6i_tests.py, r6i/}`.

Suggested commit message:

```
research(R6I): close flatly-16 individual certification

Verify the 460 vectors left unchecked in R6H (witness through both evaluators, CP-SAT
attainability and nondominance): 460/460 verified, 0 dominated or unresolved. Final K=16 sets are
fully certified: darkly-16 3,990 (complete), flatly-16 5,303 and lux-16 3,173 (certified partial,
counterexamples preserved). A first 242 s attempt lost its output to a merge-step bug and was
rerun once (226 s). Historical receipts unchanged.
```
