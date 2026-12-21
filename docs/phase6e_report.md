# Phase 6E: Stage 1b collection, Maneage benchmark preparation, other cases, de-inlining assessment

Date: 2026-12-18. Status: **done, stopped for researcher review.** No model inference, no upload of assets, no GitHub collection, no new evaluator. Tags: [exec] executed here, [read] read in files, [sub] read by a subagent from a web page and not independently verified.
The researchers will contact Christian about TikZilla's pre-filter data; nothing was assumed from that.

## Part 1: Stage 1b collection (20 of the 60 known-TikZ pool papers)
**Rule frozen and hashed before any download** (`results/stage1b/selection.json`, sha256 `5797d5f082184a1d...`, rule `stage1b-dl-v1`): within each year 2021-2025 order the pool ids by `sha256("stage1b-dl-v1|"+id)` and take 4 (20 in total); exact version = latest version recorded in Stage 1b. The other 40 pool papers were not touched.
**Collection** [exec] (`scripts/stage1b_collect.py`, Phase 6C downloader reused): `export.arxiv.org/e-print/<id>v<version>`, one connection, sequential, minimum observed gap 12 s, no retries, stop on 429/403. **20 of 20 retrieved, 0 failures, 0 HTTP 429**, 31,760,144 bytes, 2026-12-18T22:25:29Z to 2026-12-18T22:29:56Z; all 20 passed safe ingestion. Records (URL, final URL, status, size, sha256, timestamps): `results/stage1b/downloads.jsonl`. Archives are in git-ignored `data/raw_stage1b/`; not redistributed.

| year | arXiv ID (v) | category | pool licence | bytes | TikZ envs | float | figs with direct file dep (detector) | reading (rubric) |
|---|---|---|---|---|---|---|---|---|
| 2021 | 2102.03665 (v1) | math.GT | CC BY 4.0 | 470062 | 2 | 0 | 0 | - |
| 2021 | 2105.03005 (v2) | cs.LO | CC BY 4.0 | 51919 | 5 | 0 | 0 | - |
| 2021 | 2108.13394 (v2) | math.CO | CC BY 4.0 | 20190 | 13 | 13 | 0 | - |
| 2021 | 2112.08246 (v3) | math.AG | CC BY-SA 4.0 | 48913 | 17 | 5 | 0 | - |
| 2022 | 2204.07485 (v3) | cs.LG | CC BY-SA 4.0 | 114310 | 23 | 23 | 0 | - |
| 2022 | 2207.09996 (v1) | eess.SY | CC BY 4.0 | 342425 | 8 | 1 | 0 | - |
| 2022 | 2211.08948 (v1) | math.NA | CC BY 4.0 | 1522501 | 10 | 0 | 0 | - |
| 2022 | 2212.07622 (v3) | hep-ph | CC BY 4.0 | 5133817 | 3 | 3 | 0 | - |
| 2023 | 2306.14600 (v3) | math.NA | CC BY 4.0 | 1643519 | 17 | 17 | 3 | 3 figures: eligible by reading |
| 2023 | 2307.05060 (v1) | cs.LO | CC BY 4.0 | 32433 | 9 | 9 | 0 | - |
| 2023 | 2308.05333 (v3) | cs.GR | CC BY 4.0 | 8817329 | 1 | 0 | 0 | - |
| 2023 | 2309.00519 (v2) | cs.SI | CC BY 4.0 | 37558 | 4 | 4 | 1 | 1 figure: eligible by reading |
| 2024 | 2407.05831 (v2) | hep-ph | CC BY 4.0 | 196445 | 7 | 7 | 0 | - |
| 2024 | 2409.05439 (v2) | quant-ph | CC BY 4.0 | 76740 | 3 | 3 | 0 | - |
| 2024 | 2412.12328 (v2) | hep-th | CC BY 4.0 | 12320870 | 8 | 8 | 0 | - |
| 2024 | 2412.19094 (v3) | hep-ph | CC BY 4.0 | 234563 | 9 | 0 | 0 | - |
| 2025 | 2502.05531 (v1) | hep-th | CC BY 4.0 | 45606 | 26 | 0 | 0 | - |
| 2025 | 2504.16744 (v2) | cs.DS | CC BY 4.0 | 243542 | 5 | 5 | 0 | - |
| 2025 | 2505.19351 (v2) | math.AC | CC BY 4.0 | 57843 | 3 | 3 | 0 | - |
| 2025 | 2506.14019 (v1) | stat.ME | CC BY 4.0 | 349559 | 5 | 5 | 0 | - |

**Yield with explicit denominators** (distinct figures = whitespace/comment-normalised code; "reading" = assistant reading with script-asserted lines, `docs/phase6e_verification.json`, rubric E1, E2, E4 only; E3 ablation and E5 compile are NOT done, so "eligible by reading" is not "confirmed"):
| measure | Stage 1b (known-TikZ pool) | Stage 1 (random strata, Phase 6C, same pipeline) |
|---|---|---|
| archives downloaded / ingested | 20 / 20 | 20 / 20 |
| archives with at least 1 TikZ environment | 20 of 20 (by pool design) | 8 of 20 |
| archives with a TikZ figure inside a float | 14 of 20 | 2 of 20 |
| TikZ environments / distinct | 178 / 176 | 188 / 187 |
| distinct figures by container: float / inline / math / macro body | 104 / 34 / 28 / 10 | 6 / 160 / 11 / 10 |
| distinct figures with a direct external file dependency (detector) | **4** (data: 2, visual: 3); enhanced rule adds 0 | 1 |
| archives with such a figure (detector) | **2 of 20** | 1 of 20 |
| of these: distinct figures passing E1, E2, E4 by reading | **4** (3 in `2306.14600v3`, 1 in `2309.00519v2`) | 1 (`virasoro.tex:10`) |
| **archives with at least 1 figure passing E1, E2, E4 by reading** | **2 of 20 (10%)** (descriptive interval 3%-30%) | 1 of 20 (5%) |
| figure level | 4 of 176 distinct (2.3%) | 1 of 187 (0.5%) |
| pre-registered practical threshold (>= 4 of 20 archives) | **not met (2 of 20)** | n/a |
The threshold is a collection decision rule, not a significance test. The known-TikZ pool raised the TikZ presence (20/20 vs 8/20) and the float-figure rate (14/20 vs 2/20), but the natural external-asset yield stayed low: 2 of 20 archives. No GitHub collection was started.
**The four figures (all CC BY 4.0 at the exact version, official arXiv abstract pages, `results/stage1b/licences.json`):**
* `2306.14600v3:article.tex:2` (math.NA): groupplot panels built from CSV files with `\addplot table` **and** mesh PNGs placed inside the subplots with `rel axis cs`; uses the pgfplots style `discard if not` defined in the archive file `shared.tex` (type D + V + F). Strongest candidate.
* `article.tex:0`: groupplot from `ex/ex_2d.csv`, `ex/ex_3d.csv` (D + F). `article.tex:1`: three images (EPS referenced without extension; converted PDFs are in the archive) arranged with scopes and a zoom inset (V).
* `2309.00519v2:semi.tex:0` (cs.SI): a PDF graph picture with two smooth coloured regions drawn over it (V with overlay).
Detector false positives for type F (checked by reading): `z-eves.sty` redefining `\begin`, `dsdshorthand.sty` redefining `\Re`/`\Im`, a class file defining a colour: **none of these is an F dependency**.
**Caveats:** compile feasibility and asset necessity (ablation) not tested for these four; `article.tex` needs its preamble (`shared.tex`, pgfplots libraries); the sample is small and its categories math-heavy; the pool papers are TikZilla training sources (contamination for TikZilla-family models only); pgfplots with *inline* `coordinates` (23 axes) occur in a single paper, `2204.07485v3`.

## Part 2: Maneage structured-data case: preparation (package `benchmark/real_world/maneage_v1/`, nothing run)
* **Reference fidelity.** [exec] The reference is lines 31-65 of the paper's own `figure-tools-per-year.tex` inside a `tikzpicture`. Re-compiling it under the frozen harness (gate, `results/real_world_prep/maneage_v1_gate/`) reproduced the frozen `reference.png` **byte-for-byte** (same sha256), so the reference is reproducible. Fidelity to the *published* figure: visual comparison of `reference.png` with the left part of the paper's own full-figure render (`results/case_studies/maneage_real/reference_eps.png`): same green line (spike to 100 % in 1987-88, dip in 1996, rise to about 87 %), same red log-scale bars, ticks and labels. **No pixel-level or numeric comparison was made**; status: visually consistent, not numerically verified.
* **Asset-sharing permissions.** Paper (arXiv v3 page): CC BY-SA 4.0 [exec]; data file header: CC BY-SA 4.0 with the copyright holder named [read]; code in the archive: GPL (not part of the package). Obligations: attribution; share-alike for adapted material (including the condition S file). Not reviewed: model-provider terms for sending the data to a provider.
* **Generation-visible inputs.** The package prompt is the frozen pilot `prompt.md` + harness, both verbatim, + a 3-row format excerpt of the data file + two added sentences (`generation_package/model_prompt.txt`). I **withheld the data file's comment header** because it names the paper, repository, DOIs and arXiv id (pointing to the source). Two small inconsistencies found and left unchanged: the data header calls column 2 a "fraction" while the values are percentages (the prompt says percentage); the prompt says the plot is not wider than the first/last year while the file has gaps in years. Leakage check [exec]: none of the 13 reference lines of at least 25 characters appears in the package text.
* **Protocol** (`protocol/maneage_qualitative_protocol_v1.md`, sha256 `adf938803894634a...` recorded in the manifest before any output exists): groups C (compilation: compiles, pages, log, policy), D (dependency use: data file opened per recorder, only permitted inputs, no hard-coded value runs, exact path) and V (data correctness: five items checked against facts computed from the input file). Labels only (`YES/PARTLY/NO/CANNOT TELL`, `COMPILES/FAILS`, ...); **no scores, no aggregate, no ranking**; all runs reported; anonymisation as in Phase 5C if several models are used.
* **Supplementary condition S** (**semi-synthetic**, labelled separately): `WITH_TOOLS' = 100 - WITH_TOOLS`. Gate [exec]: the reference compiles with it, opens the file, mirrors the green line and leaves the bars unchanged (`gate.json`).
* **Not done:** no inference, no upload, no evaluator script. Open: choice of models and the run-record data (versions/settings), reviewers.

## Part 3: other case studies
**OpenMoji licence** [sub] (official pages `openmoji.org/faq/` and the GitHub README; the repository `LICENSE.txt` was listed but not read): graphics are **CC BY-SA 4.0**; code (helpers/tests) LGPL-3.0; required attribution text "All emojis designed by OpenMoji - the open-source emoji and icon project. License: CC BY-SA 4.0" (and indicate changes); adapting/remixing is allowed if contributions are distributed under CC BY-SA 4.0; the README also asks for a citation in academic use. **Not addressed by those pages:** conversion to PDF and whether a dataset or benchmark that contains the icons is a derivative under share-alike. The CLiMA icon PDFs (`island.pdf`, `llama.pdf`, `clip.pdf`) carry no OpenMoji marker: they were produced by Ghostscript (`ps2write`), so they are converted files whose identity as OpenMoji rests only on the paper's acknowledgement; nothing here verifies that they are unmodified. Consequence for CLiMA: if included in a released benchmark, the icons need the attribution and CC BY-SA 4.0 notice, and the share-alike question for the benchmark as a whole needs the researchers' (or a lawyer's) decision.
**`virasoro.tex:10` geometry** [exec] (`scripts/compile_virasoro_6d.py probe|harness`, `scripts/measure_virasoro_geometry.py`, `results/real_world/`): the original wrapper's geometry was measured with a `\typeout` probe (`virasoro_fig10_probe/geometry.json`): `\textwidth` = `\columnwidth` = `\linewidth` = 458.65913 pt, paper 597.50787 x 845.04684 pt, `\textheight` 639.32349 pt, left text edge 69.42436 pt, top of text 84.50982 pt, base font 10.95 pt (11 pt class option), `\hoffset`=`\voffset`=-72.27 pt. A **harness without any author preamble** (`virasoro_fig10_harness/case.tex`: article class plus `geometry` with these values plus the packages and the `snake it` style) reproduces `\textwidth` exactly and the rendered **picture block exactly** (891 x 270 px at 150 dpi, same position, size difference 0 x 0), whereas the minimal Phase 6D wrapper differs by -34 x -59 px (`virasoro_geometry_comparison.json`). **Reconstructed appearance** = the harness render; **verified fidelity to the published figure = not verified** (no reference render of the published figure; the paper PDF was not downloaded). The harness equals the original wrapper's geometry, not necessarily the published layout.
**Licence note:** `results/real_world/virasoro_fig10/case.tex` contains the author's preamble (arXiv non-exclusive licence: no redistribution); it must not be published; the harness does not copy it.

## Part 4: de-inlining as a supplementary dataset construction method (assessment only)
Static survey [exec] (`scripts/deinline_survey_6e.py`, `results/deinline/survey.json`; heuristic counts of distinct TikZ environments):
| group | distinct figures | with a pgfplots axis | inline data (coordinates or inline table) | prose-like node (>= 100 characters) | tabular in a node | figure-local definitions |
|---|---|---|---|---|---|---|
| Phase 6A archives (mostly model-generated examples) | 176 | 24 | 14 | 3 | 0 | 56 |
| Stage 1 (random strata) | 187 | 0 | 0 | 0 | 0 | 6 |
| Stage 1b (known-TikZ pool) | 176 | 25 | 23 (all in one paper, `2204.07485v3`) | 0 | 0 | 36 |
Assessment (no implementation):
* **Structured data (most promising).** Inline `\addplot coordinates` / inline `table` data can be turned mechanically into a CSV plus `table{file}`; the reference is the original figure, and the result can be **verified automatically** (the de-inlined figure must render identically to the original). Limits: error bars, 3D meshes, metadata columns, formatting of numbers; only a safe subset (plain 2D coordinates) is eligible; the available natural material is concentrated (23 of 23 in one paper here). Provenance class: `semi_synthetic_deinlined` (the data are real, the external dependency is constructed).
* **Typeset content.** Prose-like node text is rare (3 of 539) and table-in-node is absent; externalising short labels would be contrived. Low value; keep to natural cases (listing files such as the DeTikZify example).
* **Definitions.** Moving figure-local styles, colours and macros into a `.sty` is mechanical and verifiable by identical renders, and figure-local definitions are common (98 of 539), but under the Phase 6D rubric self-contained definitions do not establish an external-asset dependency; a de-inlined definitions case would be an artificial F case, useful at most as a controlled ablation.
* **Labelling (proposed, to keep classes apart):** `natural_external` (as authored; all current cases), `semi_synthetic_deinlined` (derived from a natural figure by a recorded, deterministic script; records original id, script hash, equality check, licence inheritance), `synthetic` (invented content, e.g. the Phase 4A/5 CSV case). Every table and score must be reported per class; no pooling.
* **Licensing:** a de-inlined figure inherits the licence of the source paper/data (CC BY-SA share-alike obligations carry over).
* **Recommendation:** a pilot of at most 10 plain 2D inline-coordinate figures after the researchers have the pre-filter data from Christian; no large-scale implementation now.

## Limitations and errors
* Stage 1b yield uses the assistant's reading for E1, E2 and E4; no ablation, no compile for the four figures; no figure is researcher-confirmed.
* The threshold result (2 of 20) is from one small sample drawn from a TikZ-prior pool; it supports a collection decision only.
* Geometry equivalence of the virasoro harness is geometry only; no fidelity claim.
* OpenMoji statements rest on a subagent's reading of two pages; the repository licence file was not read.
* Error found and corrected during the work: my first harness margin formula ignored the paper's negative `\hoffset`/`\voffset` (it would have shifted the page); the geometry probe exposed it before the harness was compiled.

## Decisions requested
1. Given 2 of 20 (below the threshold of 4): stop the known-TikZ route, widen it (other 40 pool papers), or wait for Christian's pre-filter data?
2. Approve compiling the four eligible-by-reading figures (and an ablation each), starting with `2306.14600v3` `article.tex:2`?
3. Approve the Maneage protocol v1 as written (it is hash-recorded), the added prompt sentences and the withheld data header, and which models to run (the researchers run them; this repository never calls a model).
4. Decide whether the share-alike status of a benchmark containing CC BY-SA icons/data is acceptable, and whether to review provider terms.
5. Approve the three-class label scheme and a de-inlining pilot of at most 10 figures after Christian's data.

## Reproduce
```bash
python -B scripts/stage1b_collect.py --select-only   # once (refuses to overwrite)
python -B scripts/stage1b_collect.py --download      # 20 sequential requests (done)
python -B scripts/run_stage1_extract.py --out results/stage1b --work data/stage1b_work --registry docs/phase6e_verification.json
python -B scripts/stage1_licence.py results/stage1b/shortlist_papers.json results/stage1b/licences.json
python -I scripts/stage1_construct_counts.py stage1b_work stage1b/archive_construct_counts.json
python -B scripts/prepare_maneage_package_6e.py ; PYTHONPATH=src python -B scripts/gate_maneage_condition_s_6e.py
PYTHONPATH=src python -B scripts/compile_virasoro_6d.py probe ; PYTHONPATH=src python -B scripts/compile_virasoro_6d.py harness ; python -B scripts/measure_virasoro_geometry.py
python -B scripts/deinline_survey_6e.py
```
