# R8B — Targeted literature review and manuscript-ready related work

Prepared 13 December 2026. The research is a focused narrative review for a 10-page IEEE course paper, not a systematic literature review. The 32-entry working bibliography includes 30 DOI-bearing records, one dissertation and one normative standard without DOI. Metadata were checked against publisher, institutional, indexed bibliographic, or official dataset records; the audit CSV identifies the inspected source and access scope. Some ACM DOI redirects did not load; author/conference records and bibliographic cross-checks were used instead. No claim of a full-text review of all sources or exhaustive novelty search is made.

## 1. Accessibility and color modeling

Color vision varies across populations (Birch, 2012). For this project, the physiological simulation by Machado et al. (2009) supplies the protan/deutan transformations and Brettel et al. (1997) the tritan transformation. Sharma et al. (2005) supplies the implementation guidance and reference data for CIEDE2000. These sources justify the computational model choices, not a universal perception threshold or user benefit. WCAG 2.2 supplies contrast criteria but the project checks only annotated contexts; its separate critical separation floor of 5 Delta E00 is a design choice.

CVD-aware recoloring predates our work. Kuhn et al. (2008) study naturalness-preserving image recoloring; Flatla et al. (2013) address website colors and subjective properties; Yanagida et al. (2015) formulate palette adjustment with fuzzy constraints. Colorgorical (Gramazio et al., 2017) and cividis (Nuñez et al., 2018) illustrate different palette-generation or colormap objectives. Zhu and Mao (2021) survey recoloring approaches and evaluation. Jamil and Denes (2024) evaluate UI screenshots under simulations. Geddes et al. (2025) identify opportunities for tools that help designers choose alternative colors. Together these motivate role-aware optimization but do not make an accessibility guarantee for the optimized palettes.

## 2. Power-aware interfaces

Dong et al. (2009) and Chameleon (Dong and Zhong, 2011) establish power-aware GUI/web recoloring. Lee and Song (2020) formulate color selection over multiple GUI objects under a power budget with a preference model and dynamic programming. They are directly relevant precedents, rather than competitors that have been run on our fixtures. The ColorVisionOpt power model is historical and device-specific (Zhang, 2013; Zhang et al., 2010), with all blended pixels held at their original color in the solver approximation. Modern per-frame power profiling (Dash and Hu, 2021) reinforces the need to qualify any extrapolation to other devices and brightness settings. The project reports content power, not battery life.

## 3. Exact and approximate multiobjective optimization

Adaptive epsilon-constraint methods (Laumanns et al., 2006) and exact rectangle-based enumeration (Kirlik and Sayın, 2014) are direct methodological background. Compact representative sets with coverage guarantees are also established: Kuhn and Ruzika (2017) address a three-objective box approach, and Kirlik and Sayın (2025; online 2024) extend discrete search to representative sets with specified coverage errors. The latter is indispensable to a fair novelty statement. Epsilon-dominance (Laumanns et al., 2002) provides broader approximation context but should not be equated mechanically with this project's additive scheme. The project applies known optimization ideas to semantic recoloring, adds a validated inheritance index, and documents a separate CP-SAT model for certification and recovery.

## 4. Benchmarks and external evidence

The evolutionary comparator is NSGA-II (Deb et al., 2002). Hypervolume (Zitzler and Thiele, 1999) and IGD+ (Ishibuchi et al., 2015) are complementary metrics: exact point recovery is different from dominated volume and approximation distance. The paper must report the fixed reference box and the 95 Darkly K=16 exact vectors outside it, without asserting an unsupported direction of bias. The software stack uses HiGHS and OR-Tools CP-SAT (Huangfu and Hall, 2018; Perron et al., 2023). The former is a recommended LP background citation, not a complete description of the MIP engine.

The project reuses published human color-similarity judgments (Kawakita et al., 2025), discrimination ellipses (Regan et al., 1994), and measured Pixel 8 component-power data (AndroWatts, 2024). The project's analyses are secondary; the correlations and confidence intervals come from internal evidence V01–V03, not from the original sources. They do not establish clinical outcomes or absolute power accuracy on the project's optimized palettes.

## 5. Suggested LaTeX Related Work draft (approximately 300 words)

The following is newly written synthesis, not quoted text. It can be adapted into the manuscript after checking course authorship requirements. The keys match references.bib.

```latex
\section{Related Work}
Color-vision-deficiency (CVD) recoloring methods seek to improve color discrimination while preserving useful properties of the original design. SPRWeb adapts website color schemes to retain aspects of subjective appearance while improving differentiability~\cite{flatla2013}. Yanagida et al. formulate color-scheme adjustment as fuzzy constraint satisfaction~\cite{yanagida2015}, whereas CVD-aware scientific colormaps address perceptual uniformity and ordered data representation~\cite{nunez2018}. A recent scoping review identifies opportunities for design tools that support the exploration of alternative accessible colors rather than simulation alone~\cite{geddes2025}. These approaches motivate palette exploration, but simulated color differences are not direct measurements of accessibility or usability.

OLED-aware interface adaptation is also established. Chameleon adapts web colors to reduce display power subject to user constraints~\cite{dong2011}. Lee and Song formulate multi-object GUI color selection under a power budget with a color-preference model~\cite{lee2020}. Modern OLED profiling further highlights the importance of device and brightness dependence~\cite{dash2021}. In contrast to measured power-saving claims, our formulation uses a fixed historical content-power model to study trade-offs under controlled assumptions.

Exact multiobjective discrete optimization has been studied using adaptive epsilon-constraint methods and objective-space rectangles~\cite{laumanns2006,kirlik2014}. Coverage-oriented representative-set methods likewise precede this work, including three-objective box algorithms and discrete representations with specified coverage errors~\cite{kuhnruzika2017,kirlik2025}. We adapt these established ideas rather than claim a new general enumeration or representation algorithm. Our focus is their joint application to a finite semantic-role graph with simulated-CVD separation, palette fidelity, and modeled OLED power. A separately implemented CP-SAT model checks the encoded results, using the same precomputed instance tables and some shared evaluation utilities. The evaluation distinguishes complete encoded fronts, certified partial fronts, and additive coverage guarantees, thereby quantifying the trade-off between exact enumeration and compact representations in this application.
```

## 6. Source verification notes

- `SOURCE_VERIFICATION.csv` contains the checked record per key; `references.bib` contains the actual citation metadata. Fields not supported by retrieved records are omitted. DOI presence in a checked record is not the same as successful full-text resolution. Several ACM links were not accessible through the research tool.
- The 2025 Kirlik/Sayın article uses final publication year 2025 despite 2024 online publication. Its accessible publisher abstract supports the coverage-guarantee characterization, not equivalence to our mathematical proof.
- The OSF direct link was not retrievable in this review; cite Kawakita's verified paper and keep the project's pinned dataset provenance. No raw data were downloaded or inspected anew.
- This bibliography is not a replacement for the project's code and data manifests. No project files or experiments were changed. Source citations and the manuscript's layout must be checked after LaTeX compilation.
