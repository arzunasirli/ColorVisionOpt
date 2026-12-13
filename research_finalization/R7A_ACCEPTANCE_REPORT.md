# R7A: final software acceptance test

**Overall status: PASS_WITH_LIMITATIONS.** Installation, the automated suites, the mathematical smoke test and the Studio browser workflows all passed, with no failures. One P1 and one P2 finding were fixed (below). Limitations are listed explicitly; passing tests do not show the software is free of bugs.

Active testing used about 1,090 s of the 1,200 s budget (not extended). Machine: Apple M1, 8 GB. Branch `research-finalization`, HEAD `8183097`; the tree was clean when testing began.

## 1. Repository integrity

| Check | Result |
|---|---|
| Branch / Git state | `research-finalization`; inspected only, nothing staged or committed |
| `accepted_inputs.sha256` / `MAIN_CLAIMS_ARTIFACTS.sha256` | 70/70 and 77/77 OK, before and after testing |
| `r7_accounting.py --check` | PASS (15,862 adopted vectors, 18 covers, 17,797 records, 16,734 unique pairs) |
| Relative Markdown links | 103 tracked `.md` files, 0 broken; 3 targets are untracked local renders (P3) |
| Undeclared dependencies | none: every third-party import is in `requirements-phase1a.lock` or `math13/requirements-math13.lock` |
| Credentials, private data, venvs, caches, raw third-party datasets tracked | none (`.venv`, `.cache`, `data/raw`, `external_validation/raw` are ignored) |
| Machine-specific absolute paths | none in tracked source or docs; present only inside stored historical result JSON under `research_finalization/r*/` (P3, left unchanged) |

## 2. Automated tests (each suite run once, sequentially, in its own environment; no test counted twice)

Project env (`.venv`, `PYTHONPATH=src:experiments:.`) — 194 tests, 194 passed, 127 s:
verification oracle 32; solver_prototype 36; oled_model 19 + PowerTutor 14; triobjective 11; benchmarks 10; math7 14; math8 4; math9 8; math9b 7; math10 9; math10b 5; math11 6; math12 6; r6e (indexed inheritance) 13.

CP-SAT env (`math13/.venv`, `PYTHONPATH=.`) — 112 tests, 112 passed, 15 s:
math13 13; math13b 7; finalization 9; r3 7; r4 5; r5 18; r6 5; r6a 12; r6b 8; r6c 6; r6f 7; r6g 6; r6h 6; r6i 3.

pytest (`.venv`) `tests/` (formulation, colour conversion and CVD, CIEDE2000, phases 1A–2B) — 49 tests, 49 passed, 15 s.

**Totals: 30 suites, 355 tests, 355 passed, 0 failed, 0 errors, 0 skipped, 0 suites not run.** Per-suite commands, times and peak RSS (≤ 278 MB) are in `r7a/*.json` and `r7a/*.log`.

Studio browser scripts (Playwright and pinned Chromium; scripts, not unittest): `test_studio` 51/51 (5 s), `test_live` 72/72 (112 s), `test_final` 61/61 (46 s), `test_analyze_regression` 15/15 (18 s), `test_categorical` 18/18 (56 s), `test_categorical_ui` 71/71 (86 s), `test_review` **63 checks passed, 0 failed, then stopped by this run's 240 s cap** (about 6 of 69 checks not executed). Studio checks passed: 351, failed: 0.

Not run: `experiments/phase*/test_*.py` (heavy, browser or long-running phase suites), `paper/evidence/run_tests.py`, the `external_validation` tests (need the raw archives). They are outside the lightweight scope and are listed as unexecuted.

## 3. Fresh installation and portability

A genuine fresh install ran: `research_finalization/setup_scratch_clone.sh DEST --with-browser` (local clone of HEAD, new hash-locked project venv, new CP-SAT venv, pinned Chromium, Sharma reference file, both manifests) in 64 s with network access. Both manifests verified in the clone, and the paths were portable (the clone lived in a different directory tree).

Representative commands in the fresh clone: `pytest tests` (49 passed, but only after `experiments/acquire_themes.py`: see D2); solver_prototype 36; math7 + r6e 27; math13, math13b, r6h, r6i 29; both smoke stages; `r7_accounting.py --check` on Python 3.13; Studio `test_studio` 51/51. The full 355-test run used the existing environments, not the fresh ones. System `python3` is 3.10.5; stdlib-only scripts ran there, but the solver code needs the 3.13 environments (P2, documented).

Not verified: `external_validation/fetch_raw.py` (about 350 MB, third-party licensing limits) was not run; the Bootswatch fetch worked.

## 4. Mathematical end-to-end smoke (reduced real instance)

Instance: Darkly K = 8 reduced to the first three candidates per role (11 roles, 11 separation edges, 41 hard conflicts, 177,147 assignments, 216 hard-feasible, 36 Pareto vectors). Script `research_finalization/r7a_smoke.py`, 12 s and 9.5 s.
- Exhaustive oracle front: 36 vectors.
- MILP lexicographic optima in three orders: certified OPTIMAL and equal to the oracle; each re-evaluated by the independent evaluator (feasible, same vector).
- Exact box enumeration (MILP): complete, equals the oracle front (70 box solves).
- ε-cover enumeration: 19 representatives, all exact Pareto vectors, every oracle vector covered (0 uncovered).
- CP-SAT: lexicographic optima equal the oracle; the global `find_uncovered` query on the true front is INFEASIBLE (complete); dropping one vector returns a verified counterexample; a strict subset is not labeled complete.
Interface loading, role extraction and candidate generation are covered by the Studio engine scripts and by `tests/` rather than repeated here.

## 5. Studio end-to-end

The established scripts start the real server (`studio/server.py`, 127.0.0.1) and drive Chromium. Coverage: startup and navigation; bundled examples (billing-overview and others); analysis and color-role detection; role-budget abstention; real optimization jobs with certification status; original versus optimized renders in four vision modes; power quantities; review decisions, re-optimization and bound approvals; export blocked without approval and ready when verified; invalid uploads (archive refused, missing CSS, external request reported); upload fixtures; job cancellation and error outcomes. The scripts check console errors and failed requests. A separate three-route check after the fix saw 0 console and 0 failed requests. No crash or invalid response state was observed. No manual browser session was performed beyond these scripts.

## 6. Research and Studio consistency

The Studio's research pages intentionally show **stored accepted-phase results** (Phases 1–5), not the final research.

**D1 (P1, fixed).** They also stated that only Darkly K = 8 is complete, that no K = 16 exact enumeration was attempted and that K = 16 fine covers were not attempted. Those statements are false for the final evidence (four complete fronts, two certified partial fronts, 18/18 covers). Fix, text only: the Certificates limitation, the Pareto-explorer notice and the Overview footnote now say the data are stored accepted-phase results and summarize the later results (flatly-8 1,680, lux-8 1,050, darkly-16 3,990 complete; flatly-16 5,303 and lux-16 3,173 certified partial; 18 ε-covers complete), with a pointer to `paper/evidence/tables/final_results.csv`. The stored data and no scientific result were replaced. The existing `not attempted` wording is kept and scoped, because `test_studio` asserts it.

Guardrails checked in the interface and docs: partial fronts are never presented as complete; CVD is described as simulated; power as modeled; contrast checks as annotated contexts, not WCAG conformance.

## 7. Defects and changes

| ID | Priority | Finding | Status |
|---|---|---|---|
| D1 | P1 | Stale "not attempted / only Darkly K = 8" statements in Studio | fixed (3 JS view files) |
| D2 | P2 | Clean-clone instructions omit `experiments/acquire_themes.py`; `tests/test_phase1a.py` fails (48 of 49) until it runs | fixed (README) |
| D3 | — | `test_review` exceeded this run's 240 s cap; no failure found | limitation |
| D4 | P3 | 3 report links to untracked local renders | not changed |
| D5 | P3 | Absolute developer paths in stored historical result JSON | not changed |
| D6 | P2 | System `python3` is 3.10 while `pyproject.toml` requires 3.13 | documented |

No P0 defects, no change to mathematical code or accepted artifacts, and nothing needed approval.

## 8. Remaining limitations
- `test_review` not completed (about 6 checks), other `experiments/phase*` suites not run, `fetch_raw.py` not run.
- Fixed Studio pages were re-verified with `test_studio` and a short browser check; the other Studio scripts ran before the fix, and the fix touched only three view files.
- The 355-test run used the existing environments; the fresh clone ran a representative subset.
- Reproduction of the research experiments from scratch is not part of this test (see the reproduction matrix).

## 9. Changed files and commit message

Modified: `README.md`, `studio/web/js/views/{certificates.js, pareto.js, overview.js}`.
New: `research_finalization/{R7A_ACCEPTANCE_REPORT.md, r7a_run_tests.py, r7a_smoke.py, r7a_collect.py, r7a/}` (`acceptance.json`, group JSON, logs, smoke JSON).
No historical artifact or manifest changed; the Studio runtime job folders are git-ignored.

```
test(acceptance): R7A final software acceptance, Studio scope labels

Run 355 unit and pytest tests (0 failures) in the project and CP-SAT environments, a reduced
real-instance MILP/CP-SAT smoke test against the exhaustive oracle, a genuine fresh install, and the
Studio Playwright scripts (351 checks passed, test_review stopped by a 240 s cap at 63/69). Label the
Studio research pages as stored accepted-phase results and state the final fronts and covers (P1);
document the Bootswatch fetch step in the README (P2). Status PASS_WITH_LIMITATIONS.
```
