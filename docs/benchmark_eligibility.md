# Benchmark eligibility rubric (Phase 6D, provisional: awaiting researcher approval)

Purpose: decide whether a real-world figure may become a benchmark case on "TikZ composition with externally supplied assets".
Status words: **eligible** (all criteria met on evidence), **provisional** (plausible but a criterion is unverified), **control** (kept as a comparison case), **not eligible**.

## Criteria
**E1 external asset.** The figure's rendering depends on a file that is not in the TikZ source and could be supplied as an input, of one of four types:
* **V** visual asset (image/PDF/EPS panel) placed by TikZ (node, overlay, `\addplot graphics`);
* **D** structured data read at compile time (`\addplot table`, `\pgfplotstableread`, `\csvreader`, ...);
* **T** typeset content read from a file and set inside the figure (listing file, `\input`ed table/equation inside a node);
* **F** externally supplied definitions: styles, macros or colours that live in a *separate file supplied with the figure* (local `.sty`, `\input`ed preamble file) and without which the figure does not compile or renders differently.

**E2 meaningful TikZ composition.** The picture contains TikZ drawing or layout that relates to the asset (overlay lines, labels, arrows, several assets arranged by coordinates, a plot built from the data). Plots with TikZ overlays may qualify.

**E3 asset necessity.** Removing or replacing the asset changes the result (a missing-file error counts; a documented ablation is the evidence, the detector is not).

**E4 explicit exclusions** (never sufficient alone):
* a standalone `\includegraphics` outside a TikZ picture;
* unrelated paper-level content (other figures, tables, equations, sections, bibliography, macros of the paper that the figure does not use);
* self-contained macros, colours or styles defined in the figure's own file or the main preamble, or package options (for example `xcolor` with `svgnames`);
* TikZ environments inside macro bodies or math environments used as glyphs (not figures);
* tikz-cd diagrams and similar drawings without an external file.

**E5 practical.** Compiles in the pinned sandbox without shell escape (original sources or a documented reconstruction), the asset files are in the archive, and the **licence of the paper and of the assets is known and allows the intended use**; unknown stays unknown.

## Evidence levels for a case
`heuristic` (detector) < `R` (assistant reading, script-asserted) < `C` (compiled) < `A` (compiled and asset ablation done) < researcher-confirmed. A case is called **confirmed** only after the researchers confirm it.

## Assessment of the current candidates (assistant judgement; not researcher-confirmed)
| case | type | E1 | E2 | E3 | E4 | E5 | status |
|---|---|---|---|---|---|---|---|
| CLiMA `fig:clima` (AutomaTikZ 2310.00367v2) | V, F, T-text | 3 PDF icons + style file; left text as file | many boxes, arrows, nested components | **A**: removing `island.pdf` gives a file-not-found error (Phase 3B) | none | compiled (3A), paper licence CC BY 4.0, icon licence unverified (credited to OpenMoji) | **eligible** (icon licence pending) |
| Maneage plot (`figure-tools-per-year`, 2006.03018v3) | D | `tools-per-year.txt` read twice | two overlaid pgfplots axes, log scale | C: data read confirmed by recorder; ablation not run | none | compiled (4B), data CC BY-SA 4.0 (file header), paper CC BY-SA 4.0 | **eligible** |
| Maneage `fig:branching` (2006.03018v3) | V (EPS) | 3 icons | circles, lines, labels around icons | C: icons opened; ablation not run; needs EPS conversion | none | compiled with reconstruction (6B); icon licence: CC BY-SA stated in the header of all three EPS files (checked), copyright holder named in the header | **provisional** (ablation, EPS handling) |
| DeTikZify `architecture.tex` (2405.15306v3) | V, T, F | 13 visual files, 3 listing files, local `.sty` | large composition | C: opened by recorder; no ablation | none | **only a patched copy compiled**; paper licence not checked | **provisional** (original does not compile; listings lose highlighting) |
| **virasoro.tex:10** (2602.22335v2) | V (+F: `snake it`) | 3 PDF plots | `snake it` red line and orange line overlaid on the right panel | C: opened by recorder; no ablation | none | compiled (6D); **paper licence is the arXiv non-exclusive licence: no redistribution** | **provisional** (ablation, licence, fidelity; geometry depends on the class `\textwidth`) |
| virasoro.tex:5, :6 (Tier B) | F weak | colour from an xcolor option / paper macro | TikZ only | n/a | **fails E4** (package option, paper-level macro) | n/a | **control** |
| 2611.11199 `new-proof.tex:1`, `:2` (Tier C) | none | none | self-contained | n/a | **fails E1** | n/a | **control** |

Notes: the licence text in the three EPS headers (`Creative Commons Attribution-ShareAlike`, with the URL of version 4.0 seen in `icon-complete.eps`) was read in the files; it was not verified against any external licence file.

## Phase 6F assessments of the four Stage 1b candidates (assistant judgement from compilation and ablation evidence; not researcher-confirmed)
Evidence: `results/real_world/candidates_6f/<case>/run.json`. Compilation uses the author's own preamble verbatim plus the figure float copied verbatim; ablation = rebuild the stage without one file, compile; restore check = full stage reproduces the baseline PNG.
| figure | E1 | E2 | E3 (ablation) | E4 | E5 | verdict |
|---|---|---|---|---|---|---|
| `2306.14600v3` `article.tex:2` | D (2 CSV) + V (2 PNG) + F (`shared.tex`, coarse) | yes: 6 panels with images placed in the axes | each of the 4 assets removed alone: fatal error naming the file; `shared.tex` removed: fatal (coarse, it supplies the whole preamble definitions); restore identical | none | compiles (2 passes); paper licence CC BY 4.0 (version page); asset-level licences unknown | **eligible** |
| `article.tex:0` | D (2 CSV) + F (coarse) | yes: 2 x 2 groupplot with legends and reference slopes | each CSV removed alone: fatal; restore identical | none | as above | **eligible** |
| `article.tex:1` | V (3 images; EPS referenced without extension; the archive's converted PDFs are needed because shell escape is off) | **weak**: placement, scaling and a zoom inset only, no drawn TikZ | each of the 6 files (3 EPS, 3 converted PDF) removed alone: fatal | none | as above | **eligible, E2 borderline** |
| `2309.00519v2` `semi.tex:0` | V (1 PDF graph image) | yes: two smooth shaded regions drawn over the image | image removed: **still compiles** (only `pgf` warnings), the figure degrades to a placeholder box with the file name while the shaded regions remain; render differs from the baseline; restore identical | none | compiles (2 passes); paper licence CC BY 4.0; asset licence unknown | **eligible** (silent degradation when the asset is missing) |
No figure's reference fidelity is claimed: each render is only a reconstruction consistent with its own caption.
