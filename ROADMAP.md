# Roadmap

Target submission is December 13, 2026. Phase 0 ends at independent review. The following dates are provisional and prioritize a small, reproducible experiment over a larger benchmark.

| Phase | Target | Acceptance criteria |
| --- | --- | --- |
| 0. Initialization | Dec 7 | A local native-arm64 virtual environment runs the documented smoke test. Repository structure, setup, scientific questions, and later acceptance criteria are available for review. |
| 1. Data and model decisions | Dec 8 | Pin at least one Bootswatch theme and render one interface case reproducibly. Validate role and pixel-area extraction. Verify the CVD, perceptual-distance, WCAG, and OLED sources. Record the graph, constraints, candidate rules, and any unresolved OLED evidence. Verify a CPU-only solver and renderer on the M1. |
| 2. Formulation and baselines | Dec 9–10 | Compare a small MILP case against exhaustive enumeration. Independently check feasibility and all objective values with a shared evaluator. Run greedy and random baselines over the same candidates and constraints, with recorded seeds where applicable. Validate solver reporting on optimal, infeasible, and time-limited runs. |
| 3. Experiments and analysis | Dec 11 | Regenerate the reported tables and figures from manifests containing input versions, configurations, and seeds. Report sampled nondominated points, runtime, solver bounds and gaps for comparable scalar problems, infeasibility, and any unresolved objective. Label whether Pareto coverage was certified. Add NSGA-II only if the core experiment already runs and a pilot justifies it. |
| 4. Submission and reproduction | Dec 12–13 | Build an IEEE paper of at most 10 pages and export the graphical abstract. Reproduce every reported result from a fresh environment, match manuscript claims to run artifacts, and check all cited sources and input licenses. |

If a verified OLED model is unavailable, document that limitation and keep any experiment targeting a subset of the objectives clearly scoped. Preserve time for reproduction and submission by limiting themes, candidate colors, and interface states before expanding the method set.
