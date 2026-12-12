# R3: minimum-power tie-break analysis (audit item A04)

**Result: the low separation of the minimum-power palettes is not a tie-breaking artifact. It is unavoidable at the exact power minimum. It is, however, very fragile: a power budget of +6 encoded units (about 0.25% of F3, 1.9e-7 mW/pixel) raises the best achievable separation in every instance, and in lux-16 from 2.14 to 12.62 ΔE00.**
Solver execution: about 2.3 s of CP-SAT (limit 10 min); the raw evaluation adds a few seconds. No optimization was repeated, and no accepted artifact or frozen model was touched.

## 1. Objective order actually used (task 1)

The accepted minimum-power representative is the Math 5 payoff row (3,1,2): **minimise F3, then maximise F1 (separation rank), then minimise F2** (`triobjective/run_math5.py:263`, the README selection table, test `math5_tests.py:152`). The Math 9 robustness re-solve uses the same order (`math9/run_math9.py`, `lexicographic_optimum(inst, (3, 1, 2))`). Separation is therefore already the second criterion: only palettes tied on encoded F3 compete, and the best-separated one wins. R3 checks this directly rather than inferring it.

## 2. Method (tasks 2, 3, 5, 6)

Reused unchanged: the Math 13 CP-SAT model (`math13/cpsat_model.py`), the instances in `triobjective/instances/`, and the stored certified F3_min from the Math 5 payoff row. Driver: `r3_min_power_tiebreak.py`, a thin script around `Model.lexicographic` with an F3 budget (no new algorithm).

- F3_min is checked from below: CP-SAT returns INFEASIBLE for F3 ≤ F3_min − 1 in all six instances.
- For budget B0 (F3 ≤ F3_min, i.e. F3 = F3_min) and B6 (F3 ≤ F3_min + 6): a **max-separation** witness (max F1, min F2, min F3) and a **min-separation** witness (min F1, min F2, min F3).
- Certification: all 24 witness solves have every lexicographic stage OPTIMAL (CERTIFIED), and all 6 lower-bound checks are INFEASIBLE. Each witness passes the two-evaluator check inside the model (raw-JSON evaluator and the Math 2 oracle, with the budget enforced). It then passes the project evaluator (`triobjective.run_math5.verify`), which supplies the raw values below.

## 3. What six encoded units mean (task 4)

One encoded unit is p_ref/Q = 3.1087e-8 mW/pixel, so **6 units = 1.865e-7 mW/pixel = 1.865e-4 µW/pixel**, which is 0.22–0.29% of F3_min. Six is also the worst-case rounding error of one encoded power value (12 rounded terms × 0.5 unit). **It is an arbitrary sensitivity budget.** I chose it because it equals the encoding's own resolution. It is not a perceptual or physical threshold, and it says nothing about whether a user could notice or a battery could register the change.

## 4. Comparison table (all six instances)

Separation is the worst-edge ΔE00 over normal and simulated CVD views. Power is area-weighted modeled OLED power in µW/pixel (unrounded, double precision). Each witness cell is F1 rank / separation ΔE00. "Unrounded power difference" is B6 max-separation witness minus B0 max-separation witness, in encoded-unit equivalents.

| Instance | F3_min | B0 (F3 = F3_min): min – max sep | B6 (F3 ≤ F3_min+6): min – max sep | Accepted min-power sep | Fidelity ΔE00, B0 max → B6 max | Power µW/px, B0 max → B6 max | Unrounded power difference |
|---|---:|---|---|---:|---|---|---:|
| flatly-8 | 2576 | 28 / 6.76 – 28 / 6.76 | 28 / 6.76 – 89 / 13.13 | 6.76 | 43.42 → 37.78 | 0.08010 → 0.08026 | 5.3 |
| flatly-16 | 2503 | 37 / 2.91 – 136 / 6.76 | 37 / 2.91 – 557 / 17.51 | 6.76 | 44.37 → 38.28 | 0.07785 → 0.07800 | 4.9 |
| darkly-8 | 2148 | 24 / 6.54 – 24 / 6.54 | 20 / 5.69 – 100 / 14.19 | 6.54 | 26.46 → 20.47 | 0.06678 → 0.06697 | 6.0 |
| darkly-16 | 2077 | 39 / 2.91 – 140 / 6.76 | 39 / 2.91 – 512 / 16.18 | 6.76 | 26.64 → 20.17 | 0.06461 → 0.06476 | 5.1 |
| lux-8 | 2762 | 31 / 5.79 – 31 / 5.79 | 23 / 5.20 – 113 / 12.88 | 5.79 | 39.96 → 34.31 | 0.08585 → 0.08604 | 5.9 |
| lux-16 | 2257 | 15 / 2.14 – 15 / 2.14 | 15 / 2.14 – 447 / 12.62 | 2.14 | 43.56 → 35.96 | 0.07018 → 0.07037 | 6.2 |

Encoded power at each B6 max-separation witness is F3_min + 6. Per-witness rows (encoded vectors, assignments, solver statuses, raw metrics) are in `r3/results.json`, `r3/witnesses.json` and `r3/raw.json`.

## 5. Interpretation

1. **At exactly F3_min the accepted separation is already the maximum** in all six instances. The tie-break cannot be improved. In flatly-8, darkly-8, lux-8 and lux-16 the minimum-power set has a single separation value (min = max). In flatly-16 and darkly-16 it spans 2.91–6.76 ΔE00, and the accepted choice is already the top of that range.
2. **Lux K16 (task 7).** The reported 2.14 ΔE00 is **unavoidable at F3 = F3_min = 2257**: both the min and the max give rank 15. It does not depend on tie-breaking. It does depend strongly on the power budget: 6 more units give rank 447 and 12.62 ΔE00, and fidelity deviation improves from 43.56 to 35.96 ΔE00. The N05 figure (2.14) is correct as "the separation of the strict minimum-power endpoint". It should not be read as the cost of low power in general.
3. **Knife edge.** A power increase of about a quarter of one percent buys 5 to 10 ΔE00 of separation and lower fidelity deviation. The minimum-power endpoint is an extreme point of the model, not a recommendation. The trade-off is real only at strictly equal minimum encoded power and is mild under a tiny budget. No claim is made about the perceptual significance of the extra separation or of the power difference.
4. **Resolution caveat.** The README's stated resolution for unrendered palettes is 1.12e-4 mW/pixel. That is about 600 times larger than six units and larger than the modeled power itself (about 7e-5 mW/pixel), so the model cannot resolvably order the B0 and B6 witnesses by power. This is a further reason not to treat the strict minimum as special.

## 6. Encoded equality versus unrounded equality (task 8)

Encoded F3 is an integer sum of 12 rounded terms, so each witness's unrounded power differs from F3·p_ref/Q by at most 6 units. Equal encoded power therefore does **not** mean equal modeled power. In the data, the unrounded-minus-encoded offsets range from −1.3 to +1.3 units. B0 witnesses that share F3_min can differ in unrounded power: flatly-16 gives 7.7850e-5 vs 7.7846e-5 mW/pixel, about 0.14 units, and darkly-16 is similar. The B6 max-separation witness differs from the B0 witness by 4.9–6.2 units of unrounded power; lux-16 is 6.17, slightly above six, which is allowed because the two roundings can add. Consequences: B0 witnesses are tied in the encoded model but not exactly tied in unrounded power, and an unrounded-power minimum could in principle differ from the encoded minimum by up to 12 units. R3 does not solve an unrounded-power optimization and does not resolve that second point. In these data every B6 max-separation witness has higher unrounded power than its B0 counterpart.

## 7. Limits

- Only encoded-model optimality is certified. Unrounded power, full-render power and perceptual relevance are not.
- "Minimum" and "maximum" separation are taken within the B0 and B6 feasible sets; F2 and F3 only choose among ties of the stated stage values.
- A single sensitivity budget (+6 units) was run on purpose. It is a point, not a front; a fuller front would be a new experiment and was excluded.

## 8. Reproduction and tests

```sh
PYTHONPATH=. math13/.venv/bin/python -B -m research_finalization.r3_min_power_tiebreak solve --out research_finalization/r3 --project-python .venv/bin/python
PYTHONPATH=. math13/.venv/bin/python -B -m unittest research_finalization.r3_tests -v
```
`r3_tests.py` has 7 tests, all passing: unit constants, objective order, stored-minimum match, certification and budgets, min/max ordering, rounding bound and classification logic. They read the stored results and do not call the solver.

## 9. Changed files (all new, uncommitted)

`research_finalization/R3_REPORT.md`, `r3_min_power_tiebreak.py`, `r3_tests.py`, `r3/witnesses.json`, `r3/raw.json`, `r3/results.json`.

Suggested commit message:

    research(R3): minimum-power tie-break analysis (A04)

    Certify min/max separation at F3 = F3_min and F3 <= F3_min + 6 for the six
    core instances. Low minimum-power separation (lux-16: 2.14 dE00) is
    unavoidable at exact minimum power, not a tie-break artifact, but is highly
    sensitive to a 6-unit (1.9e-7 mW/pixel) power budget.
