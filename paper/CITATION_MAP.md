# Citation map for IEEE manuscript

Use `\cite{key}` (IEEEtran assigns the numbers in first-citation order). Do not hardcode reference numbers from this document. Keep roughly 24–28 actually cited entries depending on the final space. The full 32-entry bibliography is a working library, not a requirement to cite all 32.

| Manuscript location | BibTeX keys | What the source supports | Internal evidence or qualification |
|---|---|---|---|
| Introduction: problem | birch2012, geddes2025, wcag22 | Population variation in inherited red-green CVD; design tools; accessibility criteria | Avoid universal prevalence figures; no clinical claim. |
| Related Work: CVD | flatla2013, yanagida2015, nunez2018, zhu2021 | Web recoloring, constraint-based palette adjustment, scientific colormaps, prior review | Optional kuhn2008, gramazio2017, jamil2024 for image/visualization context. |
| Related Work: OLED | dong2011, lee2020, dash2021 | Existing power-aware web/GUI color optimization and modern power profiling | dong2009 optional; no cross-study numeric ranking. |
| Related Work: exact enumeration | laumanns2006, kirlik2014 | Adaptive epsilon constraints, rectangular search | Project's algorithm is an adaptation, not a general algorithm invention. |
| Related Work: representatives | kuhnruzika2017, kirlik2025, laumanns2002 | Coverage-based boxes and representative-set guarantees; epsilon-dominance background | Distinguish the paper's own additive tolerance and exact rank decoding from prior error definitions. |
| Problem Formulation: vision | machado2009, brettel1997, sharma2005 | CVD transforms and CIEDE2000 computation | D03, D04; Machado severity 100 protan/deutan, Brettel tritan; no human outcome. |
| Problem Formulation: constraints | wcag22 | SC 1.4.1, 1.4.3, 1.4.11; applicable contrast thresholds | 5 Delta E00 critical floor is a project design parameter, not W3C or clinical standard. |
| Problem Formulation: power | zhang2013, zhang2010 | Historical device model and PowerTutor context | W01, W02; pinned source in repo. Do not attribute exact Nexus One coefficients to unrelated modern panels. |
| Method and proofs | kirlik2014, kirlik2025, kuhnruzika2017 | Existing algorithmic context | P01, E01; state and prove the actual implemented child rules, not claims taken from prior papers. |
| Solvers and implementation | huangfu2018, perron2023 | HiGHS LP background and official CP-SAT citation | Versions in facts sheet; HiGHS MIP implementation not fully described by simplex paper. |
| Experimental setup and metrics | deb2002, zitzler1999, ishibuchi2015 | NSGA-II, hypervolume, IGD+ | B03, B06, B07; fixed normalization, reference point, seeds and evaluation budget; 95 Darkly-16 exact points outside HV reference box. |
| Results | Normally no external citation needed for original numbers | Project data only | E08, P04, P05, E10, E11, A01–A04, B06–B07, T03. Use T1–T4 and F1–F3. |
| External evidence | kawakita2025, regan1994, androwatts2024 | Human similarity task, discrimination ellipses and actual measured rail dataset | V01–V03; secondary analysis, not user study on our palettes. OSF deposit link https://osf.io/9xwr2/ is from project provenance, not independently retrieved during this review. |
| Limitations | dash2021, jamil2024, geddes2025, wcag22 | Device-specific power, limitations of simulation and contrast-only guidance | Project limitations remain explicit: no user study, no measured savings, partial fronts, checkpoint continuations. |

## Proposed compact page budget

| Section | Pages (target) |
|---|---:|
| Abstract, Introduction and Related Work | 1.4 |
| Problem formulation | 1.25 |
| Enumeration, epsilon-covers and certification | 1.6 |
| Experimental setup | 0.65 |
| Results and discussion | 2.7 |
| Robustness, external evidence, limitations and conclusion | 0.9 |
| References | 1.5 |
| Total | 10.0 |

The budget is a planning target, not a compiled count. Prioritize F1/F2, T1/T3/T4 and compact representative results. Move optional F3/F4 and larger robustness tables to repository if necessary; deliver the graphical abstract separately if the instructor's instructions permit. Keep exact vs raw and measured vs modeled distinctions. Compile with actual IEEEtran and check page count before submission.

## Source usage checklist

- Match each citation to the sentence that it supports; cite the original papers for the implemented models, not just surveys.
- Use the final adopted encoded results; do not cite an external paper as evidence of our numerical results.
- Include both Kirlik papers (2014 and final issue 2025). Online publication of the latter was 20 November 2024; final issue citation uses 2025.
- Use the main SPRWeb CHI paper DOI 10.1145/2470654.2481283, not the separate extended abstract DOI.
- Use the exact 2024 AndroWatts dataset DOI, not an unrelated or newer manuscript deposit.
- Before final submission, check the source-code citation/licensing details for DaltonLens and the pinned PowerTutor source using the repository provenance. No raw third-party data is redistributed by this package.
