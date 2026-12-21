# Phase 6D: targeted discovery and real-world case validation

Date: 2026-12-18. Status: **done, stopped for researcher review.** No model inference, no assets uploaded, no new evaluator, no source archive downloaded in this phase (the 20 Stage 1 archives from Phase 6C were reused). Network use: 1 arXiv API metadata request (60 ids), 2 arXiv abstract-page requests (licences), and 2 read-only requests by a subagent to Hugging Face (the dataset card page and one `datasets-server` info URL, which returned 404); no data files were fetched. Tags: [exec] executed in this phase, [read] code/file reading, [sub] read by a subagent from a web page and not independently verified.

## Part 1: compilation of `2602.22335v2` `virasoro.tex:10` (`fig:veff-VMS`, lines 1772-1783)
Scripts and evidence: `scripts/compile_virasoro_6d.py` [`full` and `minimal` modes], `results/real_world/virasoro_fig10/` and `.../virasoro_fig10_minimal/` (case.tex, fig10_extract.tex, logs, .fls, PDF/PNG/txt, run.json). Pinned image, `--network none`, no shell escape, author source unchanged (sha256 of `virasoro.tex` identical before and after; staged files sha-checked).

| item | result |
|---|---|
| author build hint | `00README.json`: pdflatex, TeX Live 2025 (the pinned image is TL2025) [read] |
| unit | the `figure` float lines 1772-1783; preamble = lines 1-325 (line 326 is `\begin{document}`), all definitions (`\tikzset{snake it/...}` L16, `decorations.pathmorphing` L14, colours L251-261) precede it |
| **full wrapper** | preamble lines 1-325 **verbatim** + `\input{fig10_extract.tex}` (lines 1772-1783 copied **verbatim**): **compiled**, 2 passes, 0 TeX errors, 1 page, 8 warning lines (`\ref` targets of the paper are undefined: `??` in the caption; the `epstopdf` shell-escape note is irrelevant, no EPS is used) |
| files TeX actually opened | `ReVeff.pdf`, `ImVeff.pdf`, `stokeslines.pdf`, `jheppub-nosort.sty` (only the paper's own style file; nothing outside TeX Live) |
| what the figure needs | the three PDFs (V); `tikz` + `decorations.pathmorphing` + style `snake it` (F, defined in the main preamble); `graphicx`, `xcolor`, a `figure` float with caption |
| **minimal wrapper** (only those definitions, `article`) | **compiled**, 2 passes, opened only the 3 PDFs |
| reconstruction steps | M1 wrapper from the preamble; M2 extract of the float; M3 unresolved `\ref`s. No asset or author file edited |

**Rendering vs fidelity.** *Successful rendering:* yes, both wrappers. The three panels appear, and the red wavy `snake it` line with the thick orange line is drawn over the positive real axis of the right panel, consistent with the caption (assistant inspection of `case.png`). *Verified fidelity to the author's intended figure:* **NOT verified**: no reference rendering of the published figure was available (the paper PDF was not downloaded), so no comparison was possible. Two observations show why this matters: (1) in the full wrapper (paper's class) the overlay ends at the right panel's border as intended; in the minimal `article` wrapper the panels, sized as fractions of `\textwidth`, shrink while the overlay uses fixed cm coordinates, so the wavy line **overshoots** the right panel (visual observation, not measured; bbox widths 456.6 pt vs 414.5 pt). The figure's geometry therefore depends on the paper class's `\textwidth`; a benchmark harness must fix it. (2) The caption's `??` references show that context outside the float cannot be reproduced.
Not done: asset ablation (removing a PDF) for this figure.

## Part 2: targeted collection strategy

### 2.1 What the TikZilla pipeline and DaTikZ-V4 preserve (evidence)
* **Intermediate pipeline records keep the paper identifier** [read]: `DaTikZ-V4/arxiv_github_tikz_finder.py` lines 504-505 write `"arxiv_id"` and `"url"` for each extracted snippet next to `file_id`, `caption`, `code`; `ArXiv/cleaner.py` builds the arXiv URL.
* **The repository ships paper-level metadata** [exec: counted]: `ArXiv/license_per_paper.json` (70,576 ids with their arXiv licence) and `ArXiv/tikz_per_paper.json` (the number of TikZ snippets extracted per paper); all ids end at `2506.22431` (none in the Stage 0/1 window). Licence counts: arXiv non-exclusive 35,774; CC BY 4.0 26,074; CC BY-NC-ND 3,700; CC BY-NC-SA 2,614; CC BY-SA 1,664; CC0 702; none 48. `GitHub/repos_with_tikz.json` lists 5,526 repositories (names only).
* **The published dataset does not keep the identifier** [sub]: the card of `nllg/DaTikZ-V4` (427,753 rows, 11.1 GB) lists the columns `file_id` (e.g. `arxiv_src_new_528_716_64_0`, a chunk/paper/figure index, not an arXiv id), `caption`, `vlm_description`, `tikz_code`, `source`, `png_image`; no arXiv-id, URL or licence column. The mapping from `file_id` to a paper would need the unreleased intermediate files. (Not independently checked; the dataset was not downloaded.)
* **External dependencies are removed from the code before saving** [read]: with `REM_EXT = True` the builder deletes `\includegraphics`, `\input`, `\includepdf`, `\csvreader`, `\pgfplotstableread`, `\addplot table` and `\addplot graphics` calls (lines 24-33, 276-281, 310-312; this is the audit's earlier finding). So dataset code cannot be mined for asset-bearing figures: the signal is deleted.
Consequence: DaTikZ gives a **TikZ-known, licence-labelled pool of arXiv ids**, not an asset signal.

### 2.2 Targeting each asset type
| target | offline signal in the repo | metadata signal (arXiv API) | cheap probe (not run) | decided only from source |
|---|---|---|---|---|
| PGFPlots + external data | none (patterns deleted) | category prior only (weak) | archive size from the e-print response headers (untested proxy) | `\addplot table`, `\pgfplotstableread`, `\csvreader` with a data file in the archive |
| TikZ compositions with images/PDF panels | none | none | size | `\includegraphics` inside a tikz node/overlay in a float figure (the detector's in-figure token) |
| external typeset content | none | none | none | listing/table files read inside a figure (rare: 0 of 20 in Stage 1; 1 case in Phase 6B) |
| external definitions | none | none | none | style/macro used from a separate local `.sty`/`\input` file (E1-F) |
| repositories | `repos_with_tikz.json` (5,526) | GitHub API (not used) | **file tree listing without cloning** (one API request per repository) shows `.csv/.dat/.pdf/.png` next to `.tex`; the licence is in repository metadata | confirmation by the detector |
Honest conclusion: **no offline signal for the asset types exists in the repository**; only TikZ presence, a licence label and a snippet count can be obtained without source. Everything asset-specific needs either a source archive or (for GitHub) a file-tree listing.

### 2.3 Proposed small, reproducible plan (not executed beyond the candidate list)
**Stage 1b pool (executed, offline + 1 API request): `scripts/stage1b_select_targeted.py`, rule `stage1b-v1`.** From the two repo files: new-style ids, licence in {CC BY 4.0, CC BY-SA 4.0, CC0 1.0}, year >= 2021, 3-40 snippets per paper (not stray single figures, not tikz-cd collections; fixed before any asset evidence); pool = **14,379** papers (2021: 1,842; 2022: 2,399; 2023: 3,262; 2024: 4,293; 2025: 2,583). Selection: 12 per year 2021-2025 by `sha256("stage1b-v1|"+id)` = **60 ids** (57 CC BY 4.0, 2 CC BY-SA 4.0, 1 CC0) in `results/stage1b/candidates.csv`, with primary category from one arXiv API request. Categories: 32 distinct; math 23, computer science 18, high-energy 9, other 10 (statistics, control, physics, economics, quantum). Bias: math-heavy, TikZ-snippet-count prior, licence filter (excludes the usual arXiv licence, which is the majority), papers up to mid-2025 only (TikZilla training sources: contamination for TikZilla-family models, not for other models).
**Next, needs approval:** (i) take 20 of the 60 by the same hash rule (no category rebalancing), download with the Stage 1 rules (sequential, >= 12 s, stop on 429), run the Phase 6C pipeline; (ii) **pre-registered decision rule** (proposal): scale this route only if at least 4 of 20 archives contain a figure that passes E1-E4 by detector plus assistant reading, compared with 1 of 20 for random strata in Stage 1; otherwise (iii) try the GitHub route on a seeded 40 of the 5,526 repositories via file-tree listings (needs a decision on using the GitHub API and a token). Failed downloads are recorded, never replaced silently.
Not executed: any download, any GitHub request, any HEAD/size probe.

## Part 3: scope and eligibility
Rubric E1-E5 in `docs/benchmark_eligibility.md`: qualifies = an external asset of type V/D/T/F that the picture depends on (E1), meaningful TikZ composition (E2, TikZ overlays on plots qualify), necessity shown by ablation (E3), none of the exclusions (E4: standalone `\includegraphics`, paper-level content, self-contained macros/colours/package options, glyphs in macro bodies/math, tikz-cd without files), practical compile and **known** licences (E5).
Result: CLiMA and the Maneage plot **eligible** (ablation exists only for CLiMA); `fig:branching`, DeTikZify `architecture.tex`, **virasoro.tex:10** **provisional**; Tier B (`virasoro.tex:5`, `:6`) and Tier C (`new-proof.tex:1`, `:2`) **kept as provisional cases/controls**, not entries (B fails E4: package option / paper macro; C fails E1).

## Part 4: readiness of the CLiMA and Maneage cases for model evaluation
(read from `benchmark/pilot/`, `docs/research_log.md`, archives; licences from arXiv abstract pages of the exact versions [exec], `results/phase6d/licences_clima_maneage.json`)

| dimension | CLiMA (AutomaTikZ 2310.00367v2) | Maneage plot (2006.03018v3) |
|---|---|---|
| reference | the paper's own `figures/clima.tex` verbatim (sha256 `135e5615...`), compiled in 3 passes under the harness with only permitted inputs | lines 31-65 of `figure-tools-per-year.tex` verbatim inside a `tikzpicture`; compiled in 1 pass |
| **reference fidelity to the published figure** | **not verified** (log, Phase 3A: "Not compared with the paper's figure"); only self-consistency | partly: Phase 4B compared the full figure with the paper's EPS (same plot, ticks, bbox, fonts); the benchmark's left-plot crop was **not** compared separately |
| permitted inputs | 8: 3 reusable TikZ component sources, 3 PDF icons, style file, `left_text.txt` (typed text, not read by TeX); solvability check passed (none outside, none unopened) | 1: `tex/build/to-publish/tools-per-year.txt` (31 rows x 3 columns); solvability passed |
| leakage control | string-level only: 35 target lines checked, 0 lines >= 25 characters leaked, 9 code tokens absent from model-visible files; limits: the prompt describes the layout in detail (deliberate), the figure is in a public 2023 paper (memorisation not testable), the supplied component sources are author TikZ | same method; public 2020 paper; the data file is needed by design |
| evaluators | **none for this case**; C1/C2 (compile, inputs) and C3-C5 are "implementable with existing code" but not implemented; C3 shares the unresolved forbidden-primitive list (S3); C6 needs a rubric judge; C7 image similarity not implemented; the frozen S8 evaluator is specific to the synthetic plot | **none for this case**; M1, M2, M4, M6 implementable but not implemented; M5 (geometry follows the data) and M8 to be written; a frozen protocol with negative controls (the 5G-5J template) would be needed before scoring |
| robustness (R3) conditions | none built (the Phase 3B ablation exists for the original build only) | none (data-change variant exists only for the synthetic case) |
| asset-sharing permissions | paper: **CC BY 4.0** (arXiv v2 page); icons credited to OpenMoji in the paper's acknowledgements (L9-10), **icon licence not verified in this session** (to be checked at the source before any sharing); sub-figure sources: covered only if the paper licence extends to the source files (not verified) | paper: **CC BY-SA 4.0** (arXiv v3 page); data file header: **CC BY-SA 4.0**; code GPL (COPYING); sharing needs attribution and share-alike |
| main blockers | no evaluator, unverified reference fidelity, icon licence, no robustness variant | no evaluator (M5/M8), no robustness variant, unverified crop fidelity |
| usable now | generation runs (outside the repository) + compile/inputs checks by adapting existing S1/S2-style scripts (not written) | same |
Verdict: **neither case is ready for a comparative evaluation claim.** Maneage is closer (one data file, permissive share-alike licences, simple evaluator ingredients); CLiMA needs reference-fidelity, licence and evaluator work first. Both could support an explicitly qualitative pilot run (compile + inputs check only) after approval. Nothing was uploaded and no evaluator was developed.

## Limitations and open points
* Part 1: no reference render; no ablation; the figure's geometry depends on class `\textwidth`.
* Part 2: DaTikZ metadata gives no asset signal; the pool is TikZ-biased and limited to papers up to 2025-06; the dataset-card facts are from a subagent's read and were not independently confirmed; the yield of the proposed route is unknown (pre-registered rule is a proposal).
* Part 3: the rubric is my proposal; the shortlist statuses are assistant judgements, not researcher-confirmed.
* Part 4: licence statements are from arXiv pages and file headers only; third-party licences (OpenMoji) unverified; "fidelity" claims for CLiMA are absent.

## Decisions requested
1. Approve the rubric E1-E5 (and the status words) or amend it.
2. Approve Stage 1b step (i): download 20 of the 60 pool papers (rule above) and the pre-registered decision threshold (4 of 20), or choose the GitHub route first (needs API/token approval).
3. Should the harness for `virasoro.tex:10` fix the class geometry (e.g. the paper's `\textwidth`) as a case parameter?
4. Which of CLiMA/Maneage should get evaluator work first, and may a qualitative pilot run (no scoring claims) be arranged?
5. Approve checking the OpenMoji icon licence (one external page) before any CLiMA sharing.

## Reproduce
```bash
PYTHONPATH=src python -B scripts/compile_virasoro_6d.py full      # results/real_world/virasoro_fig10/
PYTHONPATH=src python -B scripts/compile_virasoro_6d.py minimal   # results/real_world/virasoro_fig10_minimal/
python -B scripts/stage1b_select_targeted.py --fetch-categories   # results/stage1b/ (1 arXiv API request)
python -B scripts/stage1_licence.py results/phase6d/licence_targets_input.json results/phase6d/licences_clima_maneage.json   # 2 abstract-page requests
```
