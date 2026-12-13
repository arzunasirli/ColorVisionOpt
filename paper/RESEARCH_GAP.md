# ColorVisionOpt — Research gap and contribution

## Scope and evidence

This is a targeted narrative literature review (13 December 2026), not a systematic review or proof of global novelty. It is based on the updated project facts sheet, particularly §§3–9 and 12, and the source records listed in SOURCE_VERIFICATION.csv. Search terms combined CVD, accessible web recoloring, color scheme adjustment, OLED GUI power, multiobjective integer optimization, exact Pareto enumeration, representative sets and epsilon-coverage. Bibliographic records and accessible abstracts were checked; subscription full texts and some DOI redirects were not accessible. No cross-paper experiments were run.

## Defensible gap

Three research strands are established: accessibility-oriented recoloring and design preservation (Flatla et al. 2013; Yanagida et al. 2015), content-dependent OLED power-aware interface design (Dong and Zhong 2011; Lee and Song 2020), and exact/coverage-guaranteed multiobjective discrete optimization (Kirlik and Sayın 2014, 2025; Kuhn and Ruzika 2017). The selected application papers do not describe the full combination of these strands with independently checked encoded Pareto fronts and additive coverage in the same semantic role-assignment model. This is a **positioning statement limited to the works inspected**, not evidence that such a combination has never appeared anywhere.

The project's contribution is an application-specific synthesis: an auditable finite-domain graph model with worst-case simulated color separation, fidelity and historical modeled OLED content power; explicit annotated contrast and critical-pair constraints; an implementation of exact and additive-cover search with indexed inheritance and independent solver-model verification; and a quantitative account of when exact enumeration remains incomplete while full-domain epsilon-coverage is established.

## Evidence-backed contributions for the paper

1. A semantic role-assignment formulation with three competing objectives and hard constraints, defined on a finite candidate domain and precomputed integer coefficients.
2. Four complete encoded Pareto fronts and two certified partial fronts, totaling 15,862 adopted individually certified instance-vector pairs; all 18 additive covers independently checked for encoded coverage, with 14 standard and four refined raw area-approximation coverage certificates.
3. An indexed inheritance implementation with unchanged box logic, 151,764 historical decision replays without mismatch, and 2.2–6.3x measured end-to-end acceleration on matched 50-box workloads. This is not a new general-purpose algorithm or a full-run runtime guarantee.
4. An empirical illustration of trade-offs: for Darkly K=16, 3,990 complete encoded vectors summarized by 5 coarse representatives (798x count ratio); median NSGA-II exact recovery 1.1% but 97.7% HV inside the fixed reference box. Compactness is not minimum cardinality, and coverage is not recovery.

Sources of project numbers: paper/FINAL_RESEARCH_FACTS.md §§4, 6–9; paper/evidence/CLAIM_LEDGER.csv P04, P05, E10, E11, B07, A01–A04, Q01; final_results.csv. Optional union lower bounds (5,788 Flatly and 3,560 Lux) should be explicitly separated from adopted checkpoint counts, if reported at all. Do not change the 15,862 adopted total.

## Suggested English positioning paragraph (author-review draft)

Accessibility-oriented recoloring and OLED-aware color adaptation have developed along related but distinct lines. Rather than proposing another general-purpose multiobjective optimizer, this work studies their joint formulation as a finite semantic palette-assignment problem. The emphasis is on auditable trade-offs under simulated color-vision deficiency, palette deviation, and modeled OLED content power, with explicit contrast and separation constraints. Existing exact and representative-set techniques are adapted to this problem, and a separately implemented integer solver model checks nondominance, completeness where attainable, and additive coverage. The study consequently distinguishes certified approximation from exact front recovery, including cases in which exhaustive enumeration remains incomplete.

## Claims to avoid

- First CVD recoloring, first OLED web recoloring, first constrained palette optimization, first epsilon-cover or first exact box enumerator.
- Universal or clinically validated accessibility, measured battery savings, full WCAG conformance, minimum-size cover, complete raw Pareto fronts, or proof that all possible palettes were explored.
- General CP-SAT superiority or direct performance superiority to external recoloring papers: the objectives, datasets, devices and evaluation methods differ.
- Claiming a second independent solver backend for every CP-SAT-generated point: independence is between the separately implemented MILP and CP-SAT models; their integer tables and some checking utilities are shared. Some later box solves also use CP-SAT.
