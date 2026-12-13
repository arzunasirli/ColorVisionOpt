# R6G: certification closure and targeted darkly-16 recovery

**Result: darkly-16 now has independent evidence of encoded Pareto completeness, and its certification gap is closed.** The full-domain `find_uncovered` query on the 3,990 recovered vectors returned INFEASIBLE, every vector has an individual certificate, and the leave-one-out control passed (4 of 4 removals gave verified counterexamples). Flatly-16 certification is closed at 3,228 of 3,228 vectors, but flatly-16 and lux-16 remain certified partial fronts (verified counterexamples, pending boxes). I did not resume their enumeration.

Time: closure 103.5 s of 300 s (peak RSS 253 MB); recovery plus certification plus global checks 158.2 s of 600 s (peak RSS 533 MB). No budget was extended.

| | darkly-16 | flatly-16 | lux-16 |
|---|---:|---:|---:|
| Vectors | 3,989 → **3,990** | 3,228 | 2,156 |
| Certification closure (unchecked → verified) | 769 → 769 | 67 → 67 | none needed |
| Verified / unchecked after closure | 3,990 / 0 | 3,228 / 0 | 2,156 / 0 |
| Pending / unresolved boxes | 0 / 6 → **0 / 0** | 692 / 0 (unchanged) | 439 / 1 (unchanged) |
| Global query | **INFEASIBLE** (46.9 s) | counterexample from R6F (not rerun) | counterexample from R6F (not rerun) |
| Leave-one-out control | 4 of 4 counterexamples, pass | not applicable | not applicable |
| MILP checkpoint flag (historical, kept separate) | `complete = true` (pending 0, unresolved 0) | `complete = false` | `complete = false` |
| **Independent label** | **complete independently certified front (encoded Pareto)** | certified partial front | certified partial front |

## 1. Certification closure (budget 300 s, used 103.5 s)

The R6F checkpoint hashes were verified first. The 769 darkly and 67 flatly vectors came from `unchecked_vectors` in `r6f/certificates.json`, by exact instance-vector identity. Each one was checked with the unchanged `verify_recovered.classify`: stored witness through both evaluators, CP-SAT attainability, CP-SAT nondominance. All 836 verified, with 0 dominated, 0 unresolved and 0 witness failures. The 4,000 successful R6F records were not rerun and not modified. The new records are in `r6g/closure.json`.

## 2. Targeted recovery of the six darkly-16 boxes

`r6g_recover.py` works on an isolated copy (`r6g/state/darkly-16.start.json`, byte-identical to the R6F checkpoint, hash checked). It uses the unchanged `IndexedEnumerator`. The six UNRESOLVED records were removed from `done` and their boxes requeued through the enumerator's own `_push`. Nothing else in the state was edited and no vector was inserted by hand.

The box solver is the existing math13 CP-SAT `Model.lex_order((1,2,3), eps2=b2, eps3=b3)`: it applies the original bounds F2 ≤ b2 and F3 ≤ b3, maximizes F1, minimizes F2 at that F1, then minimizes F3 at that F1 and F2. Every stage had to return OPTIMAL, and the resulting vector went through `verify_assignment`. A box counts as infeasible only if stage 1 of the original bounded problem is proven INFEASIBLE; any other outcome is UNRESOLVED. This solver also handled child boxes that the index could not inherit.

| Box (b2, b3) | R6F outcome | R6G outcome |
|---|---|---|
| (8,794,787, 2,362) | stage 1 NUMERICAL_FAILURE (MILP variants only FEASIBLE or NUMERICAL_FAILURE) | CERTIFIED by CP-SAT (OPTIMAL ×3): (819, 8,702,628, 2,362), already stored |
| (4,815,789, 4,561) | stage 3 INFEASIBLE | CERTIFIED by CP-SAT (OPTIMAL ×3): **(1001, 4,177,283, 4,561), new vector** |
| (4,774,660, 4,561) | stage 3 INFEASIBLE | CERTIFIED, inherited from (4,815,789, 4,561), same vector |
| (4,742,019, 4,561) | stage 3 INFEASIBLE | CERTIFIED, inherited, same vector |
| (4,679,645, 4,561) | stage 3 INFEASIBLE | CERTIFIED, inherited, same vector |
| (4,647,004, 4,561) | stage 3 INFEASIBLE | CERTIFIED, inherited, same vector |

- The five "stage 3 INFEASIBLE" boxes were feasible. Their F1/F2 optima are consistent with the CP-SAT result, so the earlier MILP failure was a solver inconsistency, not infeasibility of the original box. This matches the instruction not to read stage-3 infeasibility as proof of box infeasibility.
- The enumerator processed 8 box solves (24 CP-SAT stage calls), 331 inherited feasible boxes and 5 inherited infeasible boxes. Seven of the eight children were already-known vectors. Pending went to 0 and unresolved to 0, and the checkpoint now reports `complete = true`. That flag is a historical-method label, not independent evidence.
- One new vector, (1001, 4,177,283, 4,561), was individually certified (witness, attainability, nondominance). It dominates the earlier counterexample (1001, 4,250,311, 4,561), which explains why that counterexample is gone.
- All 3,989 R6F vectors and witnesses are preserved, and 3,989 of 3,990 certificates were reused by identity.

## 3. Global completeness (darkly-16)

- Candidate set: 3,990 vectors, all witnesses pass both evaluators, mutually nondominated.
- Global `find_uncovered` on the full feasible domain: **INFEASIBLE** (46.9 s, 100 s limit). So no feasible assignment exists that no stored vector weakly dominates.
- Individual certification: 3,990 of 3,990 verified, 0 unchecked.
- Negative control (leave-one-out, 4 seeded removals): each removal produced a verified counterexample that the removed vector dominates and no member covers.
- All required conditions passed. This is independent evidence of encoded Pareto completeness for darkly-16 at K = 16.
- The counterexample-driven loop was available but not needed.

## 4. Flatly and lux

No enumeration was resumed. Flatly now has all 3,228 vectors certified, and its verified counterexample from R6F stays, so the label is unchanged. The lux unresolved box (18,841,445, 68,130) was inspected without spending solver budget: its stage 1 returned FEASIBLE under the default, aggregated, aggregated-presolve-off and presolve-off variants (not proven optimal within the 20 s stage limit) and NUMERICAL_FAILURE under the marginal variants; the original box took 73.4 s over 31 solver calls. The same CP-SAT recovery would be the natural next step for it; I did not run it.

## 5. What is and is not claimed

- **Claimed:** darkly-16 encoded Pareto front of 3,990 vectors is independently certified complete (INFEASIBLE global query, all vectors individually certified, negative control passed). Flatly-16 (3,228) and lux-16 (2,156) are fully certified partial fronts.
- **Not claimed:** completeness of flatly-16 or lux-16; any size estimate; that the MILP checkpoint flag proves completeness; anything about the real-world quality of the encoded model.
- Encoded objectives only; simulated CVD; historical power model. K = 8 results are unchanged. The historical R6F, R6C and R6B checkpoints and certificates are unmodified, and the MILP `complete` flags stay separate from the independent labels.

## 6. Manifests, tests, commands

`accepted_inputs.sha256` (70/70) and `MAIN_CLAIMS_ARTIFACTS.sha256` (77/77) verify with 0 failures. `r6e_indexed.py` is unchanged (SHA-256 `5a53b86b…`). Git shows only new files. `r6g_tests.py`: 6 tests pass (0.6 s, no solver call): exact unchecked-set identity and no rerun of successful records, merged counts, isolated copies and preservation, six-box handling with original bounds and OPTIMAL stages, budget and accounting, label conditions. No full regression suite was run.

```sh
PYTHONPATH=. math13/.venv/bin/python -B -m research_finalization.r6g_closure --budget 300
PYTHONPATH=. math13/.venv/bin/python -B -m research_finalization.r6g_recover --budget 600
PYTHONPATH=. math13/.venv/bin/python -B -m research_finalization.r6g_merge
PYTHONPATH=. math13/.venv/bin/python -B -m unittest research_finalization.r6g_tests -v
```

Outputs in `research_finalization/r6g/`: `state/` (start copy and recovered checkpoint), `closure.json`, `recovery.json`, `certificates.json` (merged status), logs and stdout files.

## 7. Changed files (all new, uncommitted)

`research_finalization/{R6G_REPORT.md, r6g_closure.py, r6g_recover.py, r6g_merge.py, r6g_tests.py, r6g/}`.

Suggested commit message:

```
research(R6G): close K16 certification gaps; recover darkly-16 unresolved boxes

Certify the 836 unchecked R6F vectors (769 darkly, 67 flatly): all verified. Re-solve the six
UNRESOLVED darkly-16 boxes with the CP-SAT lexicographic model under their original bounds,
integrated through the unchanged IndexedEnumerator: one new vector, 0 pending, 0 unresolved.
Global find_uncovered on 3,990 vectors is INFEASIBLE, all vectors certified, leave-one-out
control passes: darkly-16 independently certified complete. Flatly-16 and lux-16 stay partial.
```
