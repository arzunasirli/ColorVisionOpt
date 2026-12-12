# Negative and limiting findings

Every value below is in [CLAIM_LEDGER.csv](CLAIM_LEDGER.csv) under the listed claim ID. Separation is in raw ΔE00 and power in modeled µW/pixel (historical Nexus One model, not measured).

| Area | Finding | Key measurement | Claim |
| --- | --- | --- | --- |
| Exact enumeration | A 5 × 5 ε-constraint grid misses almost all exact Pareto vectors | 5/666 (0.75%) of the darkly-8 vectors, but 83.7% of its hypervolume | P03 |
| Exact enumeration | In the accepted run, complete enumeration did not finish on two K = 8 instances. A bounded recovery (R4) closed all pending boxes but left 2 and 6 numerically unresolved MILP boxes. Completeness was therefore certified by the independent CP-SAT global query (E08), not by the MILP. K = 16 was not attempted | accepted: flatly-8 128 pending / 5 unresolved, lux-8 133 / 11; after R4: 0 / 2 and 0 / 6 | P02, E08 |
| ε-covers | Two medium-tolerance K = 16 covers were partial in the accepted runs, and CP-SAT found counterexamples inside their pending boxes. They were completed and certified later (E07) | 49 and 53 pending boxes before; 0 after | E03, E04, E07 |
| ε-covers | The standard conservative raw exact-ε certificate fails for the completed lux-16 medium cover; only a refined certificate with one verified exclusion succeeds | 1 exclusion; margins −1.95, −3.82 ΔE00 and −3.05e-7 mW/pixel | E07 |
| ε-covers | Small certified covers score worse than dense evolutionary archives on density metrics | darkly-8 coarse IGD+ 0.157 vs 0.003 (NSGA-II) | N03 |
| Formulation | Conflict aggregation tightens the LP bound but does not reduce solve time | K = 64 median 0.387 s (aggregated) vs 0.188 s (pairwise) | S01 |
| Formulation | Dynamic constraint generation brings no runtime benefit | 11 runs uncertified within 15 s; the full model certifies 27/27 | N02 |
| Hybrid search | Evolutionary witnesses inside certified enumeration barely reduce work | MILP calls −4% to −10%; slower end to end in 6/7 runs | N01 |
| Heuristics | Heuristics find optima without certifying them, and some never reach them | local search optimal in 47.1% of runs; random and greedy 0% | B01 |
| Robustness | The assumed CVD severity changes the optimum | up to 4.08 ΔE00 (13.1%) regret at Machado severity 50 | R02 |
| Robustness | A ten-scenario multi-severity objective rarely changes the optimum | median cost 0 and benefit 0; maxima 1.26 and 1.01 | N06 |
| Trade-off | Minimum-power palettes can collapse separation edges that have no hard floor. At exactly minimum encoded power this is unavoidable, not a tie-break artifact; a 6-unit budget removes most of it (lux-16: 2.14 → 12.62 ΔE00), and 6 units is below the power model's resolution | 0.00 (storefront); 2.14 (lux-16 dashboard) | N05, T04 |
| Trade-off | Maximum-separation palettes can raise modeled power | +160% (darkly-8), +343% (darkly-16), full render | T03 |
| Practical baselines | Simple recoloring beats the optimizer on single objectives | greedy repair lower deviation on 5/5 layouts; dark conversion lower power on 4/5 | B04 |
| External power data | The content-power term alone ranks measured power worse than brightness alone | pooled ρ 0.629 vs 0.727 | V02 |
| External human data | Tritan simulation lowers agreement with atypical observers | median Δρ −0.125 | V01 |
| Graph automation | Extracted graphs miss relations and need review | separation-edge recall 0.00–0.64; 3/3 palettes keep ≥ 1 reference contrast failure | I02 |
| Graph automation | Refinement as frozen before evaluation brought no held-out improvement | 6 → 6 violations; the gains came only after post-hoc revisions | N04 |
| Semantic detection | No high-confidence relations were detected on 2 of 3 external pages | Semantic UI: 156 review items in 109 groups | N07 |
| Repair pipeline | One configuration keeps a reference contrast failure, and no run is ready to apply without approvals | 9/10 runs with 0 corrected failures; 0/10 ready | I03 |
| Approval workflow | Readiness was demonstrated only with scripted decisions | no human reviewer | I04 |
| Reporting errors (corrected) | Mislabeled power units; an overstated optimality-after-expansion proposition; a misattributed cause of unresolved ε-boxes | nW printed as µW; proposition restricted to pure domain expansion; the cause was deadline truncation, not numerical failure | E04; errata in `experiments/phase5a4_semantic_preservation/` and `experiments/phase5a5_final_validation/` |
