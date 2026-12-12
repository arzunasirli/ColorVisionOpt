# R1: independent CP-SAT verification of the 296 recovered ε-cover representatives

**Status: PASS (individual nondominance only).** Closes audit item A03 / evidence gap H12.

**Scope.** Each added representative was checked for (1) witness validity, (2) attainability, (3) nondominance.
This is not global ε-coverage (Math 13B) and not completeness of any set. The existing 3,289-record claim
(C04) is unchanged; these 296 vectors are additional and outside it.

## Actual vector differences (math10/state vs math10b/state, compared by objective vector)

| Run | Original | Recovered | Added | Removed | Witness changed | Expected added |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| flatly-16 coarse | 64 | 102 | 38 | 0 | 0 | 38 |
| lux-16 coarse | 41 | 78 | 37 | 0 | 0 | 37 |
| flatly-16 medium | 66 | 183 | 117 | 0 | 0 | 117 |
| lux-16 medium | 45 | 149 | 104 | 0 | 0 | 104 |
| **Total** | 216 | 512 | **296** | **0** | **0** | 296 |

No duplicates in any state; the recovered sets are strict supersets here (established by vector comparison, not by counts).
Each recovered set is mutually nondominated.

## Results (296 checked)

| Check | Verified | Unresolved |
| --- | ---: | ---: |
| Stored witness (two evaluators agree, vector as claimed) | 296 | 0 |
| Attainable (CP-SAT finds an assignment with exactly that vector; raw status OPTIMAL) | 296 | 0 |
| Nondominated (CP-SAT dominator search INFEASIBLE) | 296 | 0 |
| Dominated | 0 | |
| All three | 296 | 0 |

Slowest call: 2.38 s (attainer), 0.34 s (dominator); per-call limit 10 s. No UNKNOWN or timeout occurred.

## Controls
- **Reduced-instance oracle** (flatly-16, first 2 candidates per role, exhaustive enumeration): 48 feasible vectors, 18 on the oracle front. CP-SAT agrees on all 48 (18 nondominated, 30 dominated), 0 mismatches.
- **Dominated-vector negative control** (real flatly-16 coarse vectors made worse by F2+1, F3+1 or F1−1): 15/15 detected with a verified dominating vector. All 15 are also unattainable (attainer INFEASIBLE), reported separately.
- Unit tests also force UNKNOWN and an exhausted budget and confirm neither counts as verified.

## Reproduce
```sh
PYTHONPATH=. math13/.venv/bin/python -B -m research_finalization.verify_recovered --out research_finalization/results
PYTHONPATH=. math13/.venv/bin/python -B -m unittest research_finalization.finalization_tests -v
```
Run in a scratch clone on an Apple M1 (8 GB): 83.8 s wall, peak RSS 202 MB (8 CP-SAT workers). Inputs, driver and model hashes and environment are in `results/results.json`.
