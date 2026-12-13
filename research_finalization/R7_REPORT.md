# R7: final research freeze and publication evidence

**Result: the evidence package is reconciled with R0–R6I. All adopted counts were recomputed from stored machine-readable artifacts and match the stated values; no count disagreed.** No solver ran, no experiment was started, no tracked source or Studio file changed, and nothing was staged or committed.

`python3 research_finalization/r7_accounting.py --check` passes (standard library only, a few seconds). `accepted_inputs.sha256` (70/70) and `MAIN_CLAIMS_ARTIFACTS.sha256` (77/77) verify with 0 failures. No full regression suite was run.

## Final counts (recomputed)

| Exact front | Vectors | Individually certified | Status |
|---|---:|---:|---|
| flatly-8 | 1,680 | 1,680 | complete, independently certified (encoded) |
| darkly-8 | 666 | 666 | complete, independently certified |
| lux-8 | 1,050 | 1,050 | complete, independently certified |
| flatly-16 | 5,303 | 5,303 | certified partial (verified counterexample preserved) |
| darkly-16 | 3,990 | 3,990 | complete, independently certified |
| lux-16 | 3,173 | 3,173 | certified partial (verified counterexample preserved) |
| **Total** | **15,862** | **15,862** | |

- **ε-covers:** 18/18 complete (0 pending, 0 unresolved), all with encoded CP-SAT coverage; **14 standard and four refined** raw certificates (lux-16 medium, 1 exclusion; the three K = 16 fine covers, 2 / 26 / 19). Representatives, coarse / medium / fine: flatly-8 42/72/137; darkly-8 5/7/25; lux-8 33/61/124; flatly-16 102/291/549; darkly-16 5/7/39; lux-16 78/264/473. Every representative is individually verified.
- **Verification records:** 17,797, all verified (Math 13 3,289; R1 296; R4 841; R5 223; R6A 1,061; R6B 2,244; R6C 2,153; R6F 4,000; R6G 837; R6H 2,393; R6I 460). **Unique instance–vector pairs: 16,734** (15,862 on the adopted fronts plus 872 on cover or earlier sets that are not in the adopted partial fronts: 485 flatly-16, 387 lux-16).
- **Newly executed versus reused (adopted vectors, by earliest certifying record):** 12,026 first certified in the R6B–R6I campaigns; 3,836 by earlier records reused by exact identity (Math 13 2,869; R1 56; R4 683; R6A 228). Reuse events are not counted as records and superseded continuation states are never summed.
- **R6I:** attempt 1 checked all 460 vectors (242.3 s) and lost its output to a merge-step type error before writing anything: 0 records, output kept as `r6i/closure.attempt1.stdout`. After approval, one rerun repeated all 460 checks in 226.2 s: 460/460 verified; about 469 s of solver time against the 300 s cap.
- **Final scientific claim count: 64** (52 + 12 new rows: P04, P05, E09, E10, E11, B07, A01–A04, S02, Q01).
- **Comparisons from stored results:** K8 and darkly-16 compression (darkly-16 798× / 570× / 102.31×); darkly 666 → 3,990 (5.99×); darkly-16 NSGA-II median 44.0/3,990 (1.1%), HV 97.7%, IGD+ 0.0051; 95 exact vectors outside the stored hypervolume box. No recovery percentage or compression ratio was computed for flatly-16 or lux-16.
- **Indexed enumerator:** 0 mismatches over 151,764 replayed decisions (62,222 + 52,384 + 37,158); matched end-to-end 6.3× / 4.2× / 2.2×; lookup-only 5,119× / 4,813× / 2,945× by median; long-run non-solver share 0.7–2.5%; index memory 0.75–0.90 MB. Matched, lookup-only and unmatched numbers are kept in separate rows and sentences.

## Changed files

New: `research_finalization/{R7_REPORT.md, r7_accounting.py, r7/accounting.json}`, `paper/{FINAL_RESEARCH_FACTS.md, PAPER_FIGURE_TABLE_PLAN.md, LITERATURE_INVENTORY.md}`, `paper/evidence/tables/final_results.csv` (the single authoritative table: six fronts and 18 covers).

Modified (all tracked, none hashed in a manifest): `README.md`, `paper/evidence/{README.md, CLAIM_LEDGER.csv, RESEARCH_SUMMARY.md, PAPER_RESULTS_SELECTION.md, REPRODUCTION_MATRIX.md, NEGATIVE_RESULTS.md}`. Stale current-result counts (13 covers, 15 of 18, "K = 16 not attempted", "complete only for K = 8", 4,649 records) were rewritten or tagged as the state at that stage with a pointer to the successor claim. The older stage-specific ledger rows were edited in place (P02, C04, E02, E07, E08, B06); historical reports, checkpoints, certificates and both manifests are untouched. `tables/certification_status.*` keeps the accepted-phase state and is labeled historical.

## Genuine inconsistencies found

1. **R6D has no stored artifact.** There is no R6D report or machine-readable file in the repository. The only trace is the R6E report's sentence that its overhead share "matches the R6C measurement (79% / 67% / 50%)". The R6C report and `r6c/enumeration.json` do not contain that figure. I used the R6E matched measurement (82% / 76% / 55%) as the evidence and cited the 79/67/50 values only as quoted by R6E (ledger A04 and the facts file say so). If the bottleneck profile is wanted in the paper, it must be recreated or dropped.
2. **K = 16 reports described fine-cover and partial-front states that later reports superseded** (for example flatly-16 grew 754 → 1,368 → 3,228 → 5,303 across R6B, R6C, R6F and R6H). They are historical and unchanged; only the paper-facing documents were reconciled.
3. **The evidence README had a broken Markdown table** in its research-finalization section (a blank line split the rows), and `PAPER_RESULTS_SELECTION.md` H13 quoted 13/13 without its scope; both fixed.
4. **Verified vectors outside the adopted partial fronts.** 485 (flatly-16) and 387 (lux-16) individually verified vectors from covers or earlier sets are absent from the adopted partial fronts, so the true fronts are at least 5,788 and 3,560 by individually verified vectors. I did **not** adopt these numbers (the brief fixes 5,303 and 3,173); they are recorded in `accounting.json` and the facts file and are consistent with the incomplete-front finding. Decide whether the paper should quote the stronger lower bounds.
5. The Math 13 record count (3,289) is a stored-set-member count (C04 convention), not a stored per-vector record list; it is flagged in the ledger.

## Remaining publication blockers

1. **No experiment after the accepted Phase 1A–5 set was reproduced from scratch.** Rows 19–27 of the matrix are independently certified or deterministic arithmetic; the K = 16 enumerations are deadline-bound continuations on checkpoint copies. The roadmap requires reproduction before the December 13, 2026 deadline: decide whether the paper states "independently certified, not reproduced" (honest and supported) or a bounded scratch reproduction is run.
2. **LaTeX tables are uncompiled** (no TeX engine on the host); the new final table exists only as CSV.
3. **No bibliography.** `LITERATURE_INVENTORY.md` lists 15 sources with stored identifiers and the missing fields; topics D1–D8 have no verified source (prevalence, CVD recoloring related work, ε-constraint and ε-dominance, NSGA-II, hypervolume and IGD+, HiGHS, OR-Tools).
4. **Figures F2 and F3 are not drawn** (darkly-16 front with ε-representatives; K = 16 progress). They can be plotted from stored states with no solver.
5. **R6D profile missing** (inconsistency 1).
6. The first-attempt cost of R6I exceeded the 300 s cap through the approved rerun; the report states this, and no other budget was exceeded.

## Reproduce

```sh
python3 research_finalization/r7_accounting.py --check          # recompute and check; writes r7/accounting.json and tables/final_results.csv
LC_ALL=C shasum -a 256 -c paper/evidence/accepted_inputs.sha256
grep -v '^#' paper/evidence/MAIN_CLAIMS_ARTIFACTS.sha256 | LC_ALL=C shasum -a 256 -c -
```

## Suggested commit message

```
docs(research): R7 final research freeze and publication evidence

Recompute all adopted counts from stored artifacts (research_finalization/r7_accounting.py): six
exact fronts, 15,862 individually certified vectors (flatly-8 1,680, darkly-8 666, lux-8 1,050,
darkly-16 3,990 complete; flatly-16 5,303 and lux-16 3,173 certified partial), 18/18 epsilon-covers
(14 standard, 4 refined raw certificates), 17,797 verification records, 16,734 unique pairs.
Add ledger claims P04, P05, E09-E11, B07, A01-A04, S02, Q01 (64 total), reconcile README, evidence
README, summary, results selection, reproduction matrix and negative results, and add the final
results table, FINAL_RESEARCH_FACTS, PAPER_FIGURE_TABLE_PLAN and LITERATURE_INVENTORY.
No experiments, solver runs or historical artifact changes.
```
