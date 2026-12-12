# R2B: final closure of R2

**Overall: all 18 reproduction rows PASS, with the scope notes below.** 11 rows were already PASS in R2 and were not re-run. The 7 remaining rows (1, 5, 13, 16, 17 from a browser; 6 and 7 from scratch checkpoints) and the confirmed defects are now closed.
Manifests: 77/77 main-claim hashes and 70/70 accepted-input hashes valid. **No hashed file changed against `fb51d72`**, so no old/new hash record is needed; the stale `math7/results/part_a_fronts_summary.csv` label is deliberately left as historical evidence (see D3).
Additional experiment execution: 25.6 min wall (limit 30 min), sequential, peak RSS 406 MB (row 15; ≤ 341 MB for the new rows). Chromium (about 100 MB) and the four external archives (about 350 MB) were downloaded into the scratch clone.

## 1. Final status of all 18 rows

Receipts: `r2_receipts/rowN.json` + `.log` (command, return code, wall time, peak RSS, per-file comparison); `r2b_status.json`; `results/continuation_check.json`. "Fresh" = executed from inputs in a scratch clone and compared with the accepted files, ignoring only timing and provenance fields.

| # | Status | New in R2B (previous status) |
| --- | --- | --- |
| 1 | PASS (fresh) | Pinned Bootswatch fetched; 9 PNGs and provenance byte-identical; 509,095 + 9,305 + 0 = 518,400 px per theme (was not executed) |
| 2 | PASS (fresh) | Unchanged from R2; Sharma fetch now documented |
| 3, 4, 8, 9, 10, 11, 12, 14, 15, 18 | PASS (fresh) | Not re-run (R2 results stand) |
| 5 | PASS (fresh) | 24 selections, 0/0 failures, max \|full − area\| 0.0250 µW/px ≤ 0.0558, min-power −68.82…−98.42%, range −98.42…+343.25%, 16/24 below original; all outputs byte-identical (was not executed) |
| 6 | PASS (fresh), scoped | From empty state: flatly-8 1,175 / 128 pending / 5 unresolved and darkly-8 666 / 1 unresolved → follow-up 666/0/0, states equal to the accepted ones; `validate` 12/12; unit tests 14/14 (was PARTIAL) |
| 7 | PASS (fresh) for invariants | From empty state: 9 K=8 and 2 darkly-16 covers identical; K=16 partial runs deadline-dependent (was PARTIAL) |
| 13 | PASS (fresh) | All metrics equal; balanced K=8 separation highest 5/5; only the documented SB Admin 12-pixel instability (was not executed) |
| 16 | PASS (fresh) | 12 certified endpoints; 51 tracked outputs equal; 38 untracked shop renders byte-identical (was not executed) |
| 17 | PASS (fresh) | 0 new violations; 0/10 ready without approvals; ready only in run 3 on 2/2 pages; stale approvals rejected (was not executed) |

**What each "PASS" does not claim.**
- **Row 6:** lux-8's accepted run ended by manual interruption, so it cannot be repeated. It is verified by checkpoint load and continuation only. No front other than darkly-8 was completed.
- **Row 7:** `math10b.recover` from scratch was not run. K=16 partial states differ run to run because they stop on a clock.
- **Row 13:** the 14/28 dominance count was not recomputed separately (its table is byte-identical to the accepted one).
- **Row 17:** 4 of 69 PNGs differ in 14 pixels (≤ 2/255 per channel, one 138 × 2 px strip, Spectre pages); the metrics are equal. After normalising output-path strings and set-iteration order of unordered role lists, all JSON/CSV equal the accepted files. The order difference is `design_property_changes` and `pending_design`, which hold the same entries.
- Fresh runs change nothing but timing, except where listed in the matrix.

## 2. Checkpoint continuation (reported separately, not fresh reproduction)

`continuation_check.py` copies a checkpoint to a directory outside the repository, continues it under a wall limit, and audits it. All checks passed for the four checkpoints: accepted points, witnesses and finished-box records retained; accepted witnesses and new points re-verified with the independent evaluator; mutual nondominance; reload round trip; the accepted file unchanged.

| Checkpoint | Before | After (bounded) |
| --- | --- | --- |
| flatly-8 (90 s, ≤ 150 solves) | 1,175 pts, 128 pending, 5 unresolved | 1,229 pts, 116 pending, 7 unresolved (+54 points, not complete) |
| lux-8 (90 s) | 714, 133, 11 | 778, 143, 14 (+64, not complete) |
| flatly-16 medium cover (75 s) | 183 reps, 49 pending | 291 reps, 0 pending, **stop = complete**, Theorem 4 residual 0 |
| lux-16 medium cover (75 s) | 149 reps, 53 pending | 264 reps, 0 pending, **stop = complete**, Theorem 4 residual 0 |

**Unplanned result you must see.** Both K=16 medium covers finished inside the 75 s bound on the scratch copies. I did not intend to complete them and did not promote them: they are outside the repository (SHA-256 `1744464b…7e6f` and `49b7e1db…2db02`), have no CP-SAT coverage certificate, and no accepted file changed. Whether they can be certified, and then adopted, belongs to R4/R5. The K=8 exact fronts, in contrast, did **not** get close to completion: pending boxes fell slowly while unresolved boxes grew.

## 3. Confirmed defects: before and after

| ID | Defect | Before | After |
| --- | --- | --- | --- |
| D1 | Sharma reference data absent from a fresh clone | `test_every_published_sharma_reference_case` fails; matrix silent | Documented in the matrix, README and `setup_scratch_clone.sh` (hash-checked); test 16/16 |
| D2 | Stale Math7 stored-result test | `KeyError: 'darkly-8.followup'` (fails at `fb51d72`) | Instance id taken from the file stem; every assertion kept; 14/14 |
| D3 | `compare` mislabels darkly-8 | `partial_certified_set` | `checkpoint_path` prefers the follow-up; `complete_encoded_front`, 666/0/0, HV ratio 0.83677; refuses to overwrite hashed outputs; `--out DIR`; 2 new tests |
| D4 | `run_math10`, `enumerate`, `recover` silently resume and rewrite accepted state | R2's first row 7 run was a continuation | Documented hazards; `setup_scratch_clone.sh`; fresh = state removed in a scratch clone |
| D5 | Invalid README command | `-m experiments.plot_phase2b.py` | `-m experiments.plot_phase2b` (runs, rc 0) |
| D6 | Hard-coded Homebrew Python | `/opt/homebrew/bin/python3.13` | `python3.13`; portable discovery in the setup script (tested: finds 3.13.11) |
| D7 | Browser rows missing `experiments` in `PYTHONPATH` | `ModuleNotFoundError: acquire_themes` | Matrix commands use `src:experiments:.` |
| D8 | Row 16 `acquire` fails in Python (TLS) | `CERTIFICATE_VERIFY_FAILED` | `fetch_pinned_curl.py`; all 8 assets hash-match |
| D9 | External acquisition undocumented | URLs only in the inventory | `fetch_raw.py` + `ACQUISITION.md` (URLs, hashes, restrictions); verified fresh |
| D10 | My runner crashed on binary files and skipped its restore | `UnicodeDecodeError` | fixed |

The row 7 matrix wording "72 validation runs" is now explicit: 12 from `validate` and 60 synthetic in the unit tests. The `/opt/homebrew/Cellar/theora` path in `experiments/phase5a6_release_gate/run.py` is a data path for an optional external document, not an interpreter path; it is left unchanged.

## 4. Evidence updates

- **C04 unchanged in scope:** 3,289 records. **New C06:** the 296 R1 representatives (296/296 witness, attained, nondominated; 0 dominated; 0 unresolved). Ledger now has 48 claims.
- **Accounting:** 3,289 + 296 = **3,585 verification records**, which are **3,183 unique** (instance, objective vector) pairs (`results/unique_vectors.json`). 294 of the 296 are distinct, and 252 were never in the historical verified set.
- H12 and the blocker "recovered members have no check" are closed in `PAPER_RESULTS_SELECTION.md`, `RESEARCH_SUMMARY.md` and `CLAIM_LEDGER.csv` (C04, C06, E04). The wording keeps nondominance, attainability, ε-coverage and completeness separate. Only darkly-8 is complete.
- New `tables/r1_additional_verification.csv`; `paper/evidence/README.md` links the new records. The hashed `tables/certification_status.{csv,tex}` are unchanged and keep the historical 3,289 scope.
- The matrix now separates fresh execution, checkpoint continuation and stored-result verification, and never counts hashes as reproduction.

## 5. Focused tests

math7 14/14 (12 + 2 new); oracle 32/32; Phase 1B metrics 16/16 (after fetch); rows 3/5/13/16/17 test suites 41/41; PowerTutor 14/14, Math 5, 9/9B, 10/10B and 13/13B/R1 suites from R2; `plot_phase2b` module command rc 0; `fetch_raw.py` verify + partial download OK; `setup_scratch_clone.sh` (without installs) clones, finds Python, verifies hashes, and refuses in-repo, non-empty and missing-parent destinations. No full regression suite was run. Not re-tested: the setup script's install steps (they only repeat commands run in R0) and `--with-browser` (the same Playwright command ran by hand).

## 6. Remaining genuine blockers

- Browser output can differ by a few pixels across runs (SB Admin, Spectre). That is a property of the renderer, now documented.
- `math10b.recover` from scratch and lux-8's original interrupted run are not reproducible by design.
- Open from the audit and out of scope here: LaTeX layout and bibliography (A11), minimum-power tie-break check (A04), and R4/R5 recovery of the exact fronts and the K=16 medium covers (including certifying the two scratch covers).

## 7. Changed files (all uncommitted)

Modified: `README.md`, `math13/README.md`, `math7/run_part_a.py`, `math7/math7_tests.py`, `paper/evidence/{CLAIM_LEDGER.csv, PAPER_RESULTS_SELECTION.md, README.md, REPRODUCTION_MATRIX.md, RESEARCH_SUMMARY.md}`.
New: `external_validation/{ACQUISITION.md, fetch_raw.py}`, `paper/evidence/tables/r1_additional_verification.csv`, `research_finalization/{R2_REPORT.md, R2B_REPORT.md, r2b_status.json, repro_runner.py, r2_invariants.py, equiv_math7_stored.py, continuation_check.py, count_unique_vectors.py, fetch_pinned_curl.py, setup_scratch_clone.sh, results/continuation_check.json, results/unique_vectors.json, r2_receipts/}`.
Run `git diff fb51d72 --stat` to review. Nothing was staged or committed.

## 8. Suggested commit message

```
fix(repro): close R2 reproducibility defects and record fresh reproduction

All 18 matrix rows now pass from a clean clone (browser rows 1, 5, 13, 16, 17
and fresh math7/math10 runs added). Fix the stale math7 stored-result test, make
math7 compare use the complete darkly-8 follow-up without overwriting hashed
outputs, fix the README module command and Homebrew path, and add a scratch-clone
setup script, a pinned-asset curl fetch and external data acquisition docs.
Record the 296 verified recovered representatives (C06): 3,585 records, 3,183
unique vectors. No hashed accepted file changed.
```
