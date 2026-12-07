# Presolve-dependent threshold-search evidence

The six failing feasibility subproblems come from the accepted Phase 2A threshold logs. Each record fixes the original fidelity budget and candidate pair thresholds. The diagnostic replays vary only the presolve option, with the same SciPy/HiGHS backend and requested three-second limit. [Accepted Phase 2A logs](../../results/generated/phase2a/analysis.json) · [Replay command](../../experiments/diagnose_phase2b.py) · [Machine evidence](../../results/generated/phase2b/threshold_diagnostics.json)

| Instance | Budget index | Requested rank | Roles omitted in the presolve-on vector | Certified full-budget rank after retry |
| --- | ---: | ---: | --- | ---: |
| Flatly / 8 | 1 | 112 | warning | 110 |
| Flatly / 8 | 5 | 320 | panel | 201 |
| Flatly / 8 | 6 | 322 | success | 201 |
| Flatly / 8 | 7 | 323 | success | 201 |
| Flatly / 8 | 8 | 323 | panel | 201 |
| Flatly / 16 | 2 | 1307 | text-secondary, danger, info | 747 |

Presolve-on replays all returned SciPy status 0 (HiGHS status 7). The vectors had maximum distance to the nearest integer of zero and violated eight one-color equality rows in total. Every failed row had activity 0 against a required value of 1. Its residual of 1 exceeded both the 10⁻⁷ primal feasibility setting and the prototype's 10⁻⁶ decoding tolerance. The recorded raw objective and dual bound were zero because these threshold decision subproblems use a constant-zero objective. The prototype classified the invalid vectors as numerical failures.

Presolve-off replays returned SciPy status 2 (HiGHS status 8, infeasible) for all six fixed decision subproblems. The already accepted marginal upper bound was below the requested rank in every case. At the full budget, presolve-off threshold search recovered both certified encoded objectives and matched the accepted marginal result for all six budgets. Recovery took approximately 0.094–1.266 seconds per call. [Raw vectors, activities, coefficients, options and recoveries](../../results/generated/phase2b/threshold_diagnostics.json)

The invalid vectors and subsequent recovery were reproducible as a function of the presolve switch on the locked environment. The internal HiGHS failure mechanism remains unidentified.
