# R2: core research reproducibility

> **Superseded for rows 1, 5, 6, 7, 13, 16, 17 and the confirmed defects by [R2B_REPORT.md](R2B_REPORT.md).** This first-pass report is kept as the historical record.

**Overall status: PASS for the headline scientific claims, with 5 matrix rows not executed (all need a browser) and 2 rows partial by design.**
All executed commands ran in a scratch clone at `fb51d72` (pinned venvs from R0). Nothing in the real repository was overwritten.
No correctness problem in the science was found. Two test/documentation defects and several reproducibility gaps are listed below.

Integrity after all runs: 77/77 main-claim hashes and 70/70 accepted-input hashes valid in **both** the real repository and the scratch clone.
The clone's tracked tree was restored to HEAD after every row (the runner does `git checkout` plus `git clean`; accepted files are never kept modified).

**How to read statuses.** *Fresh execution* means the solver or analysis ran again and its output was compared with the accepted file.
Comparison ignores timing and provenance fields (field-name regex in `repro_runner.py`), and uses a relative tolerance of 1e-9 for numbers. Everything else must be equal.
*Hash-only* means the stored file matched its manifest (no experiment ran). R1 is **not** counted as a matrix row.

## Results for all 18 rows

| # | Experiment | Status | Evidence (fresh unless noted) |
| --- | --- | --- | --- |
| 1 | Dashboard rendering (D01) | **NOT EXECUTED** (browser) | Hash-only. Chromium not prepared in the clone. |
| 2 | Metrics, corrected instances (D02–D04) | **PASS** | `run_phase1c` regenerated all outputs **byte-identical** (3.3 s). `tests/test_color_metrics.py` 16/16 after the documented Sharma fetch (see D1). Consumes accepted row-1 outputs, not a re-render. Sharma max error 4.95e-5 is asserted by the test's tolerance, not re-measured. |
| 3 | ε-constraint sampling (T01) | **PASS** | 150 cells = 105 OPTIMAL + 42 INFEASIBLE + 3 uncertified; 40 front points. File equal except 522 timing fields. 58 s, 260 MB. |
| 4 | Three uncertified cells (T02) | **PASS** | darkly-16 (4,0) z\*=140, G\*=709,706,538,164; lux-16 (3,1) and (4,1) z\*=1,112, G\*=3,133,109,856,526. Equal except timing. 70 s, 340 MB. |
| 5 | Palette rendering (T03, W02) | **NOT EXECUTED** (browser) | Hash-only. |
| 6 | Exact Pareto enumeration (P01–P03) | **PARTIAL** | Fresh: `validate` 12/12 reduced real runs equal the oracle; `followup_darkly8` regenerated the complete 666-point state (equal); `compare` reproduces. Math7 unit tests 11/12 (D2). Stored-state check equivalent to the failing test passes on all four states. **Not run:** flatly-8/lux-8 enumeration (excluded as continuation); their 1,175/714 counts are verified from the stored checkpoints only. |
| 7 | ε-covers (E01, E04, E05) | **PARTIAL** | Fresh run with `math10/state` removed: all 9 K=8 covers and both darkly-16 covers complete with identical sizes (5/7/25, 42/72/137, 33/61/124, 5/7), states equal. The four K=16 partial runs differ (e.g. flatly-16 coarse 64 reps, pending 12 vs 15): deadline-dependent as documented. **Not run:** `math10b.recover` (a resume job). See D3. |
| 8 | CP-SAT certification (C01–C05) | **PASS** | 626 checks, 0 mismatches; 18/18 payoff; 105/105 cells, 42/42 infeasible, 3/3 HiGHS-uncertified certified; 40/40 front; darkly-8 666 attained, completeness INFEASIBLE; 3,289/3,289 nondominated, 0 dominated. Only difference: time-capped self-enumeration found 230 vs 229 vectors (UNCERTIFIED either way). 240 s, 169 MB. |
| 9 | CP-SAT ε-coverage (E02, E03) | **PASS** | 13/13 encoded and 13/13 raw exact-ε certified; 5/5 controls and 2/2 partial covers give counterexamples. All verdicts identical; only the counterexample witnesses differ (different valid solutions). 14 s, 233 MB. |
| 10 | Formulation scalability (S01) | **PASS** | K=64 pairwise 9/9, marginal 3/9, aggregated 9/9; formulations agree on every certified value. Only difference: the dual bound of one time-limited FEASIBLE run. 165 s, 802 MB. |
| 11 | MILP vs heuristics (B01, B02) | **PASS** | Local search 509/1,080 runs and 86/108 best-of-seed optimal; random/greedy 0; 882 infeasible-cell runs, 0 false feasibility claims. Only `runtime_s` differs. 309 s, 199 MB. |
| 12 | Matched-budget NSGA-II (B03) | **PASS** | 60/60 replays match Phase 4B. HV, IGD+, archive sizes and exact-recovery equal accepted on every non-timing metric; best median HV and IGD+ on 6/6; darkly-8 median recovery 198.5. 59 s, 176 MB. |
| 13 | Practical baselines (B04, B05) | **NOT EXECUTED** (browser) | Hash-only. |
| 14 | Robustness (R01–R04, N06) | **PASS** | Median loss 13.72 / 14.00 ΔE00; max regret 1.13 (Brettel), 4.08 (Machado 50); τ = 1.00 in 288/288 perturbed cases, 0 sign flips; 10-scenario cost/benefit median 0, max 1.26/1.01. Outputs equal. 31 s + 28 s, 236 MB. |
| 15 | External validation (V01–V03) | **PASS** | Four raw archives downloaded fresh; SHA-256 equal to the inventory and Zenodo MD5 equal. `analyze.py` rewrote all outputs **byte-identical** (ρ = 0.641 typical/normal). 18 s, 406 MB. The acquisition is not scripted (B1). |
| 16 | Additional real templates (I01, N05) | **NOT EXECUTED** (browser) | Hash-only. |
| 17 | Repair pipeline and approval gate (I03, I04) | **NOT EXECUTED** (browser, pinned upstream pages) | Hash-only. |
| 18 | Algorithmic negative results (N01, N02) | **PASS** | N01: all 21 complete runs equal except wall/solver time; the 6 time-capped runs vary as designed. N02: full pairwise 54/54 certified, 11/54 dynamic runs uncertified, identical statuses and values; only iteration/row counts of time-capped runs differ. 196 s + 241 s, 308 MB. |

**Focused unit tests:** oracle 32/32; Phase 1B metrics 16/16 (after the fetch); PowerTutor 14/14; Math 5 11/11; Math 10 and 10B 14/14; Math 9 and 9B 15/15; Math 13, 13B and R1 29/29; Math 7 **11/12** (D2). I did not run the full regression suite.

**Machine-readable evidence:** `r2_receipts/rowN.json` (command, return code, time, peak RSS, per-file comparison) and `rowN.log`; `r2_receipts/invariants.json` (45 recomputed headline invariants, 0 failures).

## Confirmed problems (none scientific)

- **D1: Sharma file not in a fresh clone (reproducibility).** `data/raw/` is gitignored, so `tests/test_color_metrics.py::test_every_published_sharma_reference_case` fails with "Acquire the Sharma reference data". Root cause is the missing input, not CIEDE2000. The README documents a `curl`, and I ran that exact command in the clone. The downloaded file hash equals the manifest and the accepted local file, and the test then passes. The matrix row 2 lists the table as required data but never says it must be fetched.
- **D2: stale test (confirmed bug in test code).** `math7/math7_tests.py::PartAStoredResults::test_full_run_points_are_mutually_nondominated_and_reverified` globs `math7/state/*.json` and fails with `KeyError: 'darkly-8.followup'` because `common.instance` has no such id. It fails at the accepted HEAD, since the follow-up state is tracked. I did not modify it. The same assertions with the id taken before the first dot (`equiv_math7_stored.py`, read-only) pass: all four states mutually nondominated, all witnesses re-verified, darkly-8.followup complete and a superset of the sampled front.
- **D3: row 7 command resumes (hazard).** `math10.run_math10` loads existing `math10/state/*.json` and continues from them. My first run was therefore a continuation, not a fresh reproduction (identical unresolved-box records to 15 digits gave it away). It is kept as `row7_resumed_NOT_FRESH.*`. I then re-ran it from scratch by deleting the clone's state. In the real repo the command would extend accepted, hashed checkpoints.
- **D4: `math7 compare` mislabels darkly-8.** It reads `darkly-8.json` (1 unresolved box) and reports `partial_certified_set`, contradicting the ledger (C03) and the matrix, which say complete. Confirmed again this run. Counts and hypervolume ratios are unaffected.
- **D5: matrix wording.** Row 6 says "72 validation runs", but `validate` performs 12; the 60 synthetic runs are in `math7_tests.py`. Several ledger commands use `PYTHONPATH=src`; I ran everything with `PYTHONPATH=src:.` (equivalent for `python -m` from the root, but I did not test the exact strings).
- **Correction to my earlier audit:** I wrote that the main manifest had 80 files and the "77 files" in the docs was stale. The manifest has 77 hashed lines plus 3 comment lines; the docs are right.

## Remaining blockers

- **B1: external data acquisition is not scripted.** URLs, sizes and hashes exist in `dataset_inventory.json`, so I fetched them with `curl`. A script is still needed. OSF data declares no license, so raw files must stay local.
- **B2: browser rows 1, 5, 13, 16, 17 are unreproduced** (Chromium revision 1255 not installed in the clone; row 17 also needs pinned upstream pages). Row 13 has a known 12-pixel render instability.
- **B3: exact-front and cover continuation.** Rows 6 and 7 cannot be fully reproduced without resume jobs (excluded here).
- **B4: LaTeX layout, bibliography and the unchecked README items** (A10, A11 in the audit) are unchanged.
- The R1 files were committed by you as `99cc4f0`, but the clone was based on `fb51d72` with the R1 files copied in. They are identical to the committed ones.

## Changed files (all new, uncommitted, under `research_finalization/`)

`R2_REPORT.md`, `repro_runner.py`, `r2_invariants.py`, `equiv_math7_stored.py`, `r2_receipts/` (54 files: per-row receipts and logs, `invariants.json`, `equiv_math7_stored.txt`). No existing tracked file was touched.

## Commands and cost

Runner: `python3 research_finalization/repro_runner.py --clone CLONE --row N --cmd '...' --out RECEIPTS --regen DIR`.
All matrix commands were run as `PYTHONPATH=src:. .venv/bin/python -B -m ...` (CP-SAT rows with `math13/.venv`). The `--cmd` strings are in each `rowN.json`.
Total execution about 31 min wall (1,868 s summed), strictly sequential. Peak RSS 802 MB (row 10); all other rows under 410 MB. Row 15 downloaded about 350 MB.

## Recommended next action

1. Add the Sharma fetch to the matrix and fix D2 and D4 (small edits; they need your approval since they touch tracked code).
2. Decide whether to run the browser rows 1, 5, 13, 16 and 17. They are the only unreproduced rows.
3. Only after that consider the optional resume jobs.

## Suggested commit message (not committed)

```
test(research): reproduce core matrix rows in a clean clone

Rows 2-4, 8-12, 14, 15 and 18 pass; rows 6 and 7 partial; browser rows not run.
Adds a bounded runner, an invariants checker and receipts. Documents the stale
math7 stored-result test, the Sharma fetch gap and the resuming math10 command.
```
