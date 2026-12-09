# Math 10B: targeted ε-Pareto certification recovery

**Status: PASS_WITH_BLOCKERS.**
- **Resolved:** all four unresolved Math 10 boxes are now certified.
- **Completed:** **flatly-16 coarse and lux-16 coarse are certified complete** ε-Pareto sets.
- **Still partial:** flatly-16 medium and lux-16 medium remain partial within the 300 s budget. They now have **0 unresolved boxes** but still have pending boxes.

The Math 10 method, tolerances, objectives and constraints are unchanged, and so are its artifacts and certificates. No physical or clinical validation is claimed.

## A. Checkpoint

`math10/` was committed and pushed as **`fb36e444910f3e453e14a56963299e4a662b5e04`** ("feat: implement certified additive epsilon-Pareto approximation"): 30 files, about 0.86 MB, all under `math10/`.
- Local and origin are in sync.
- Codex's `experiments/phase4d_real_interfaces/` was not included.
- No absolute paths, caches or credentials were found.

## B. Diagnosis of the four unresolved boxes

Script: `recover.py`; output: `results/diagnostics.json`. Each box was replayed stage by stage with the unchanged Math 10 representative definition. Every per-call raw and normalized status and every note was recorded. Five exact backends were used:
- the original default;
- presolve off;
- presolve off with exact integer coefficient reduction;
- Math 7 aggregated conflict rows, with presolve on and off.

| Run | Unresolved box (b₂, b₃) | Original failing stage | Replay result (all 5 backends) | Certified vector |
| --- | --- | --- | --- | --- |
| flatly-16 coarse | (10,699,239, 48,788) | stage 1 UNKNOWN | all certified, identical vector | (402, 10,181,861, 45,297) |
| lux-16 coarse | (10,545,873, 64,361) | stage 3 UNKNOWN | all certified, identical vector | (713, 9,454,206, 64,281) |
| flatly-16 medium | (18,467,147, 7,367) | stage 1 UNKNOWN | all certified, identical vector | (391, 18,234,121, 6,933) |
| lux-16 medium | (18,064,807, 55,668) | stage 4 UNKNOWN | all certified, identical vector | (970, 13,780,024, 54,076) |

**Root cause: run-deadline truncation, not numerical failure.**
- **Where:** in each original run, the unresolved box was the **last box processed**, when cumulative solver time reached exactly the 30 s per-run limit.
- **Why:** Math 10's deadline wrapper caps every call at the remaining run time, so those final stages got near-zero limits (whole boxes took 0.11–0.70 s) and returned UNKNOWN or FEASIBLE.
- **With adequate time:** every stage certifies OPTIMAL under every backend. No NUMERICAL_FAILURE occurred, so there were no invalid-solution residuals to report. The default replay took 0.4–0.9 s per box.

**Correction to `MATH10_REPORT.md`.** That accepted report states the unresolved boxes came from "numerically invalid HiGHS solutions under all exact variants". That is **incorrect** for these four boxes: they were truncated by the deadline. The accepted file is left unmodified and the correction is recorded here.

The Math 10 implementation behaved correctly in the sense that mattered: uncertified boxes were reported as UNRESOLVED and never as infeasible. Its weakness was starting a box with too little time left. The recovery starts a box only if ≥ 15 s remain.

**Independent solver.** None was available. OR-Tools CP-SAT, SCIP, CBC and PuLP are not installed, and no dependency was installed. All certificates therefore come from HiGHS (through SciPy) under exact, equivalent formulations: the pairwise or aggregated threshold rows, and the marginal MILP where it was needed. Agreement among those five backends is agreement between formulations and settings of **one** solver, not independent-solver confirmation.

## C. Resumed enumeration

**Setup:**
- The accepted checkpoints were copied to `state/*.recovery.json`; the originals are unchanged (SHA-256 verified).
- Only the unresolved box was reopened, and pending boxes continued.
- Order: coarse first, then medium. Strict total budget 300 s (used 285.3 s, including diagnostics); each call limited to min(10 s, remaining); each run got an equal share of the remaining budget.

| Run | Status | Representatives (before → after) | Pending (before → after) | Unresolved after | New box solves | Known vectors uncovered |
| --- | --- | --- | --- | --- | --- | --- |
| flatly-16 coarse | **certified complete** | 64 → 102 | 16 → 0 | 0 | 62 | 0 of 1,043 |
| lux-16 coarse | **certified complete** | 41 → 78 | 13 → 0 | 0 | 56 | 0 of 933 |
| flatly-16 medium | partial (budget) | 66 → 183 | 44 → 49 | **0** | 181 | 152, all inside the 49 pending boxes |
| lux-16 medium | partial (budget) | 45 → 149 | 31 → 53 | **0** | 141 | 193, all inside the 53 pending boxes |

- **Medium runs:** they gained many representatives but generated pending boxes faster than they cleared them. Their residual regions are exactly the stored pending boxes (Theorem 4, checked). A further resume from `state/*.recovery.json` could complete them; it was not attempted within this phase's budget.
- **Overall certified coverage:** every K=8 run at fine, medium and coarse; darkly-16 at medium and coarse; and now **flatly-16 and lux-16 at coarse**.

## D. Verification

- **Representatives:**
  - every new representative is re-evaluated independently with `triobjective.run_math5.verify` (encoded objectives, full-precision separation and fidelity, and all hard constraints), inside the box solver and again in the tests;
  - every recovery set contains all accepted Math 10 representatives and is mutually nondominated.
- **Certification rule:** complete coverage is asserted only when no boxes are pending or unresolved.
- **Partial runs:** every known reference vector they leave uncovered lies in a pending box.
- **Encoding:** the same accepted instances, encodings, tolerances (E₂, E₃) and the guard γ were used.

**Recomputed affected metrics** (Math 10 normalization, same references):

| Instance | Set | Size | Hypervolume | IGD+ | Math 10 value (partial) |
| --- | --- | --- | --- | --- | --- |
| flatly-16 | ε coarse (certified complete) | 102 | 0.990 | 0.0097 | 0.956 / 0.0178 |
| lux-16 | ε coarse (certified complete) | 78 | 0.958 | 0.0199 | 0.914 / 0.0343 |
| flatly-16 | ε medium (partial) | 183 | 0.977 | 0.0135 | 0.862 / 0.0619 |
| lux-16 | ε medium (partial) | 149 | 0.980 | 0.0193 | 0.912 / 0.0484 |

For reference, the NSGA-II final archives (median of 10 seeds) are 0.878 / 0.023 for flatly-16 and 0.858 / 0.033 for lux-16.

## Deliverables

| Path | Contents |
| --- | --- |
| `recover.py` | Diagnosis, recovery, verification and comparison |
| `math10b_tests.py` | Tests |
| `results/diagnostics.json` | Per-box, per-backend, per-stage solver diagnostics |
| `results/recovery_runs.csv` | Resumed runs |
| `results/comparison_affected.csv` | Recomputed affected metrics |
| `results/meta.json` | Budget, solver availability, input hashes |
| `results/recover_log.txt` | Run log |
| `state/*.recovery.json` | Recovery checkpoints; the originals in `math10/state/` are unchanged |

**Reproduce:**

```sh
PYTHONPATH=src .venv/bin/python -B -m math10b.recover
PYTHONPATH=src .venv/bin/python -B -m unittest math10b.math10b_tests -v
```

## Tests

`math10b_tests.py`: **5 of 5 pass.**
- **Diagnostics:** every backend certifies the same vector inside its box.
- **Root cause:** each unresolved box was the last box processed in its original run.
- **Recovery integrity:** originals are unchanged and the recovery sets extend them, within budget.
- **Representatives:** all re-verified and mutually nondominated.
- **Coverage:** completeness claims match the checkpoint state, and every residual uncovered known vector lies in an open box.

## Limitations and blockers

- **Medium K=16 still partial:** flatly-16 and lux-16 medium have 49 and 53 pending boxes. They are not certified complete.
- **No independent solver:** all certificates come from HiGHS (several exact formulations and settings).
- **Fine K=16:** not attempted, as instructed.
- **Scientific scope:** guarantees concern encoded objectives under simulated CVD and a historical single-device power model. The tolerances are design parameters, not validated perceptual or physical thresholds.
