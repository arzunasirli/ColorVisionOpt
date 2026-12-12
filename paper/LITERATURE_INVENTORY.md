# Primary literature inventory

Status: inventory only (research phase R7). It lists the sources that the repository itself identifies, with exactly the metadata stored there. **No reference was invented, completed from memory or checked against the web.** A field marked **MISSING** must be verified from the publisher or an index before it enters the bibliography. `references/` currently holds no `.bib` file, only the formulation note.

Legend: **V** = identifier stored and used by the project (DOI or URL, checked when the artifact was acquired); **P** = named in a report without a stored identifier; **G** = a topic where the manuscript needs a citation but the repository names none.

## A. Sources the repository identifies with stored metadata

| # | Source (as stored) | Stored identifier / locator | Used for | Missing information | Where |
| --- | --- | --- | --- | --- | --- |
| A1 | Machado, 2009, CVD simulation model (first author as named by the key `machado_2009`; the other authors are not stored; the stored note says Section 4 uses a spectral-shift approximation for tritanomaly and excludes physiological tritanopia) | DOI `10.1109/TVCG.2009.113`; PDF `https://lume.ufrgs.br/bitstream/handle/10183/27630/000751721.pdf` **V** | Protan and deutan simulation at severity 100; tritan proxy in sensitivity only | Full title, complete author list, venue, volume, issue, pages **MISSING** (only the DOI, key and PDF URL are stored) | `data/phase1b-sources.json` |
| A2 | Brettel et al., 1997, dichromat simulation (cited in the README as "Brettel et al.") | DOI `10.1364/JOSAA.14.002647` **V**; implementation: DaltonLens `libDaltonLens` at pinned commit `1a01fc1bf8d8dd419af8343b80b05e98ba50a75d` (Unlicense) | Primary tritan scenario (full dichromacy) | Title, full author list, journal volume and pages **MISSING** | `README.md`, `data/derived/phase1c/provenance.json` |
| A3 | Sharma et al., 2005, CIEDE2000 implementation notes and test data (key `sharma_2005`) | DOI `10.1002/col.20070`; data `https://www.hajim.rochester.edu/ece/sites/gsharma/ciede2000/dataNprograms/ciede2000testdata.txt`, SHA-256 `44aebb39…a4b8`, 34 cases **V** | CIEDE2000 reference check (34/34, max error 4.95 × 10⁻⁵) | Title, author list, journal, pages **MISSING** | `data/phase1b-sources.json` |
| A4 | L. Zhang, *Power, Performance Modeling and Optimization for Mobile System and Applications*, PhD dissertation, University of Michigan, 2013, §2.2.4 and §2.5.1; PDF SHA-256 `8189f100…5042f` | Full title, author initial, institution, year stored **V**; code: PowerTutor `https://github.com/msg555/PowerTutor` commit `6ba2d63f97bfdc9abf4b9ff54d6ae3fea7f6ef68` (GPL-3.0-or-later) | Pinned Nexus One OLED power model | Author's full given name and the dissertation's persistent URL **MISSING**; the dissertation does not print the coefficients (they are in the code) | `oled_model/MATH4C_POWERTUTOR.md`, `data/powertutor_source.json` |
| A5 | Regan, Reffin and Mollon, 1994, color-discrimination ellipses (used through a secondary transcription of Tables 1–2) | DOI `10.1016/0042-6989(94)90203-8` **V**; transcription `https://grkmyldz148.github.io/color-perception-datasets/datasets/regan_1994_cvd_ellipses.html` (no explicit redistribution grant) | Check of simulated confusion directions [V03] | Title and journal/volume/pages **MISSING**; the transcription's own credit line is not stored | `external_validation/dataset_inventory.json`, `ACQUISITION.md` |
| A6 | W3C, Web Content Accessibility Guidelines (WCAG) 2.2, Recommendation of 12 December 2024 | `https://www.w3.org/TR/2024/REC-WCAG22-20241212/`; non-text contrast guidance `https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html` **V** | Contrast thresholds 3:1 and 4.5:1 on annotated contexts | Editors list **MISSING** (cite as W3C Recommendation) | `data/phase1b-sources.json` |
| A7 | Kawakita et al., OSF project 9xwr2 (human dissimilarity ratings, 93 colors) | `https://osf.io/9xwr2/`; article `https://pmc.ncbi.nlm.nih.gov/articles/PMC11926686/` **V**; archive SHA-256 `96679e69…efd6`; no license declared | Human rank-agreement analysis [V01] | Article title, full author list, journal, year **MISSING** (only PMC ID stored) | `external_validation/dataset_inventory.json`, `ACQUISITION.md` |
| A8 | Hathibelagal et al., color-discrimination study (PLOS ONE) with Dryad deposit | Article DOI `10.1371/journal.pone.0290782`; dataset DOI `10.5061/dryad.0vt4b8h49` (CC0-1.0) **V** | Candidate dataset; cohort numbers described in the feasibility report (10 controls, 7 protans, 8 deutans) | Title, full author list, year **MISSING**; the Dryad workbook endpoints returned HTTP 401/403, so the workbook counts were not verified | `external_validation/dataset_inventory.json`, `DATASET_FEASIBILITY_REPORT.md` |
| A9 | Togashi et al., color-similarity dataset (Mendeley v1, with a bioRxiv article) | Dataset `https://data.mendeley.com/datasets/bhx8t6z4ff/1`; preprint DOI `10.64898/2026.02.13.705699` (bioRxiv v2 verified) **V** | Candidate dataset, not used in a reported result | Journal version: the Mendeley record names iScience but **no journal DOI was verified**; title and authors **MISSING** | `external_validation/dataset_inventory.json` |
| A10 | AndroWatts: measured Pixel 8 display-rail power dataset and article | Dataset DOI `10.5281/zenodo.14314943` (CC BY 4.0); article DOI `10.1109/MOBILESoft66462.2025.00015` **V** | Measured-power ranking check [V02] | Title and author list **MISSING** | `external_validation/dataset_inventory.json` |
| A11 | OLED-EQ (OLED display power study with code) | Article DOI `10.1145/3712676.3718337`; code `https://github.com/minhkstn/OLED-EQ` (CC BY-NC-ND 4.0) **V** | Candidate dataset and related work on OLED color power | Title and author list **MISSING** | `external_validation/dataset_inventory.json` |
| A12 | DisplayPower2k (InterDigital) with two linked ICIP 2023 papers | Dataset `https://www.interdigital.com/data_sets/displaypower2k-dataset` (evaluation license); DOIs `10.1109/ICIP49359.2023.10222364`, `10.1109/ICIP49359.2023.10222188` **V** | Candidate, not used in a reported result | Titles and authors **MISSING**; which DOI corresponds to which paper is not stored | `external_validation/dataset_inventory.json` |
| A13 | Bootswatch 5.3.8 (Flatly, Darkly, Lux), MIT | Release checksums in `data/bootswatch-5.3.8.json` **V** | Dashboard themes | Author and project URL as a citation **MISSING** (license text is stored) | `data/bootswatch-5.3.8.json` |
| A14 | Lee and Song, 2020, *Energies* 13(10):2425 (CC BY 4.0) | DOI `10.3390/en13102425` **V** | Whole-phone color-power table (Samsung Galaxy Note Edge, 29 full-screen colors) used as a restricted lookup-table source and as evidence that the LUT route has limits | Full title and complete author list **MISSING** (only the surname pair, journal, volume, article number and DOI are stored); the table was transcribed twice and not yet checked by a person against the typeset PDF | `oled_model/README.md`, `oled_model/MATH4B_EVIDENCE.md` |
| A15 | Dong, 2013, Rice University dissertation, *Energy accounting and optimization for mobile systems* (Chapters 7 and 8) | Title, institution and year stored **V** (no URL) | Evidence that component power is nonlinear in sRGB level; independent-subpixel form quoted as 19% error on the Nexus One in A4; no coefficient is taken from it | Author's given name and a persistent URL **MISSING** | `oled_model/README.md`, `oled_model/MATH4C_POWERTUTOR.md` |

## B. Software and solver references (cite as software; metadata to complete)

| # | Software (versions stored) | Used for | Missing |
| --- | --- | --- | --- |
| B1 | HiGHS 1.8.0 (bundled with SciPy 1.15.3) | MILP solves | The HiGHS paper reference is not named in the repository: **MISSING** |
| B2 | OR-Tools CP-SAT 9.15.6755 | Independent certification, recovery | A citable OR-Tools reference is not named in the repository: **MISSING** |
| B3 | NumPy 2.2.6, SciPy 1.15.3, pandas 2.2.3, NetworkX 3.4.2, Matplotlib 3.10.3, Pillow 12.1.1, colour-science 0.4.7, colorspacious 1.1.2, Playwright 1.65.3 / Chromium 159.0.8154.6 | Analysis and rendering | Preferred citation forms not stored; the lock file records versions and hashes |
| B4 | colorspacious tutorial and colour-science documentation URLs | CVD and color-space conversions | URLs stored in `data/phase1b-sources.json`; no formal citations |

## C. Named in reports without a stored identifier (P)

Also named but not accessible when examined: "Fully Automated OLED Display Power Modeling", *Pervasive and Mobile Computing*, 2018 (the DOI reached only a publisher redirect stub; authors and DOI **MISSING**; it was not used).

| # | Mention in the repository | Where | Missing |
| --- | --- | --- | --- |
| C1 | "Papadimitriou–Yannakakis; Laumanns et al." for additive ε-dominance and ε-Pareto sets | `math10/PROOFS.md` | Titles, years, venues, DOIs **MISSING**; verify before citing |
| C2 | NSGA-II as the evolutionary baseline | `experiments/phase4c_fair_benchmark/` | The originating paper is not named in the repository: **MISSING** (G) |

## D. Topics the manuscript needs but the repository does not source (G)

Verify each from primary sources before drafting. Do not copy a citation from memory.

1. Color-vision-deficiency prevalence and the clinical classification of protan, deutan and tritan deficiency.
2. Recoloring and accessibility tools for CVD (daltonization and palette-adaptation literature), and CVD-aware color-scheme generation.
3. OLED display power modeling and color-power optimization beyond PowerTutor (OLED-EQ, A11, and the DisplayPower2k line, A12, are the only stored leads).
4. Multi-objective optimization background: the ε-constraint method, exact Pareto enumeration for integer programs, additive ε-dominance and ε-Pareto sets (C1 is the only lead), hypervolume and IGD+ indicators.
5. Constraint-programming and MILP formulations for conflict-graph problems (clique-style aggregation).
6. Certified or independently verified optimization (solution checking with a second solver).
7. Contrast and perceptual difference standards beyond WCAG 2.2 and CIEDE2000 (for example the CIE standard that defines CIEDE2000, which is not named in the repository).
8. Inheritance or dominance-index data structures for box-based Pareto enumeration (the contribution is a problem-specific adaptation; related-work claims need a literature check before any novelty statement).

## E. Hand-off checklist
- Create `references/references.bib` only from verified metadata; start with A1–A6 and complete the **MISSING** fields from the publisher record.
- Keep license limits for A5 and A7 (no redistribution of the raw archives).
- Do not cite A8–A12 as results unless a reported analysis uses them; A8, A9, A11 and A12 are inventory candidates only.
- The preprint in A9 must be cited as a preprint unless a journal DOI is verified.
