# Project specification

## Research design

Represent an interface as a graph whose vertices are semantic color roles. Each role has an original color and a finite set of candidate colors. Edges record relevant role pairs, with labels for contrast or critical perceptual separation where applicable. Assign one candidate to each role.

| Objective | Direction | Planned interpretation |
| --- | --- | --- |
| Robust perceptual separation | Maximize | Minimum perceptual distance over designated role pairs and four scenarios: normal vision, protanopia, deuteranopia, and the tritanopia proxy |
| Palette fidelity | Minimize | Aggregate perceptual deviation from the original role colors |
| OLED display power | Minimize | Estimated power from assigned colors and their pixel-area contributions under a documented display model |

Enforce applicable WCAG contrast rules, role-specific candidate restrictions, and minimum separation for critical pairs. Document the relationship between separation thresholds and the robust objective and define a policy for infeasible instances before running comparisons.

Use a MILP on tractable cases and compare against seeded random and deterministic or seeded greedy baselines. Define the Pareto dominance and gap calculations before running experiments. Record solver status, bounds, time limits, and the scalar subproblem associated with each reported solver gap. Reserve NSGA-II for a demonstrated need and enough time to compare it under a common evaluation budget.

## Scientific assumptions and evidence needed

| Open decision | Evidence or check needed before experiments |
| --- | --- |
| CVD simulation | Phase 1B uses normal vision as identity and the Colorspacious Machado endpoints at severity 100. The tritan endpoint approximates severe tritanomaly and serves as the experimental tritanopia proxy. Record the effect of clipping and the limits of the proxy on interpretation. |
| Perceptual distance and fidelity | Phase 1B uses D65 CIELAB and CIEDE2000. The status-pair floor, separation scale, and uniform fidelity weights are experimental design parameters. Assess sensitivity before interpreting results. |
| WCAG rules and graph | Verify the applicable specification, conformance level, and contrast rules. Map text and component contexts to role pairs, including state, compositing, and exceptions where relevant. |
| Candidate construction | Specify the color encoding, candidate generation, role restrictions, and handling of the original color. Check feasibility on each initial graph. |
| Theme and screenshot protocol | Select versioned Bootswatch assets and verify licensing. Fix a page, viewport, device scale, browser version, fonts, state, and color handling. Validate the role-to-pixel mapping and document how blended or unmapped pixels are handled. |
| Pixel-area assumptions | Check whether recoloring preserves the role coverage used by the power model. State what a single screenshot represents and how screens or states are weighted if multiple are used. |
| OLED model | Locate a published model with usable coefficients and document the target panel, operating conditions, input encoding, and units. If suitable coefficients remain unavailable, leave device-power results unresolved. Label any separately justified surrogate and its units. |
| Prior work | Verify primary references for color science, power modeling, and comparable optimization methods before making claims about prior work or novelty. |

Bootswatch assets are planned real source data. Screenshot-derived pixel counts are computed observations of a controlled render. CVD transformations and synthetic data are simulated outputs. OLED power values computed by a model are estimates. Record modeling choices as assumptions and follow the provenance convention in [data/README.md](data/README.md).

## Technical limits

The target machine is an 8 GB Apple M1. Phase 0 uses the standard library on native macOS arm64. A CPU-only solver, any numerical packages, and a screenshot renderer still need to be selected and validated on that machine. Set candidate counts, instance sizes, time limits, and any concurrency limits after a small pilot.

## Final deliverables

- IEEE research paper of at most 10 pages, including references in the planning budget.
- Source code, versioned inputs or acquisition instructions, configurations, and commands to reproduce every reported result.
- Graphical abstract based on the verified method and available evidence.
