# Phase 6F: validation of the four Stage 1b candidates, Maneage evaluation readiness, dataset labelling

Date: 2026-12-19. Status: **done, stopped for researcher review.** No archive downloaded (collection paused as instructed), no model inference, no upload, no new evaluator, no de-inlining implementation. Tags: [exec] executed here; [sub] read by a subagent from web pages, not independently verified.

## Part 1: compilation and controlled ablation of the four candidates [exec]
Script `scripts/compile_candidates_6f.py`; evidence `results/real_world/candidates_6f/<case>/` (case.tex, fig_extract.tex, logs, recorder, PNG/PDF, run.json). Pinned image, `--network none`, no shell escape. **Author sources are unchanged** (sha256 of `article.tex`/`semi.tex` identical before and after; all other archive files are staged as copies).
**Reconstruction (same for all four):** wrapper = the author's whole preamble (everything before `\begin{document}`) copied **verbatim**, then `\begin{document}\input{fig_extract.tex}\end{document}`; `fig_extract.tex` = the figure float (nearest enclosing `figure` environment) copied **verbatim**. Consequences: the caption's `\ref` targets print as `??`; the `article.tex` figures are compiled with the authors' own local class `sn-jnl.cls` and `\input{shared}`; `semi.tex` uses plain `article`. No other reconstruction step and **no compilation failure occurred** (all four baselines compiled on the first attempt, 2 passes).
| case | figure | baseline | staged files | assets opened (recorder) | local style/definition files opened | restore check |
|---|---|---|---|---|---|---|
| a2 | `2306.14600v3:article.tex:2` | compiled, 2 passes | 25 | `ex/ex_compare_2D.csv`, `ex/ex_compare_3D.csv`, `ex/mesh2D.png`, `ex/mesh3D.png` | `shared.tex`, `sn-jnl.cls` | identical PNG: True |
| a0 | `2306.14600v3:article.tex:0` | compiled, 2 passes | 25 | `ex/ex_2d.csv`, `ex/ex_3d.csv` | `shared.tex`, `sn-jnl.cls` | identical PNG: True |
| a1 | `2306.14600v3:article.tex:1` | compiled, 2 passes | 25 | `ex/moffatt-eps-converted-to.pdf`, `ex/moffatt.eps`, `ex/moffattmesh-eps-converted-to.pdf`, `ex/moffattmesh.eps`, `ex/moffattzoom-eps-converted-to.pdf`, `ex/moffattzoom.eps` | `shared.tex`, `sn-jnl.cls` | identical PNG: True |
| s0 | `2309.00519v2:semi.tex:0` | compiled, 2 passes | 1 | `fig/rankund-403-mps.pdf` | - | identical PNG: True |

**Controlled ablations** (stage rebuilt without exactly one file, compiled with up to 2 passes) and restore check:
| figure | ablation results (one file removed at a time) |
|---|---|
| `2306.14600v3:article.tex:2` | `ex/ex_compare_2D.csv`: fatal error; `ex/ex_compare_3D.csv`: fatal error; `ex/mesh2D.png`: fatal error; `ex/mesh3D.png`: fatal error; `shared.tex`: fatal error |
| `2306.14600v3:article.tex:0` | `ex/ex_2d.csv`: fatal error; `ex/ex_3d.csv`: fatal error; `shared.tex`: fatal error |
| `2306.14600v3:article.tex:1` | `ex/moffatt-eps-converted-to.pdf`: fatal error; `ex/moffatt.eps`: fatal error; `ex/moffattmesh-eps-converted-to.pdf`: fatal error; `ex/moffattmesh.eps`: fatal error; `ex/moffattzoom-eps-converted-to.pdf`: fatal error; `ex/moffattzoom.eps`: fatal error; `shared.tex`: fatal error |
| `2309.00519v2:semi.tex:0` | `fig/rankund-403-mps.pdf`: compiles, render differs |

**Findings.** (1) For the three `article.tex` figures every asset is necessary in the strict sense: removing any one file stops the compilation with an error that names the file. (2) For `article.tex:1` both the EPS and its pre-converted PDF are needed in this build (shell escape is off, so the converted PDF cannot be regenerated). (3) The local file `shared.tex` is necessary, but this is a **coarse** result: it supplies all of the paper's macros, not only the pgfplots style `discard if not`; the style's own necessity was not isolated. (4) `semi.tex:0` degrades **silently**: without the PDF it still compiles (three `pgf` warnings: file not found, missing width/height) and shows a placeholder box labelled with the file name, while the two coloured regions remain (`ablation_without_image_render.png`). This is the same missing-asset-without-failure behaviour that was observed for the synthetic CSV case. (5) Restoring all files reproduces the baseline PNG byte for byte in all four cases.

**Eligibility verdicts E1-E5** (rubric `docs/benchmark_eligibility.md`; assistant judgement, not researcher-confirmed):
| figure | E1 | E2 | E3 | E4 | E5 | verdict |
|---|---|---|---|---|---|---|
| `article.tex:2` | D+V (+F coarse) | yes | **met** (4 of 4 assets fatal; restore identical) | none | compiled; paper licence CC BY 4.0 (version page); asset-level licences unknown | **eligible** |
| `article.tex:0` | D (+F coarse) | yes | **met** (2 of 2 CSV fatal) | none | as above | **eligible** |
| `article.tex:1` | V | **weak** (placement/scaling/zoom inset only) | **met** (6 of 6 files fatal) | none | as above | **eligible, E2 borderline** |
| `semi.tex:0` | V | yes (shaded regions over the image) | **met** (silent degradation, render differs) | none | compiled; CC BY 4.0; asset licence unknown | **eligible** |
**Fidelity:** *not claimed for any of the four.* Each render is a reconstruction that is consistent with its own caption (for example six panels with mesh insets for `article.tex:2`; red and blue basins over the graph for `semi.tex:0`); no reference rendering of the published figures was available (no PDFs downloaded). Natural-asset yield for the Stage 1b batch remains **2 of 20 archives** (now with ablation evidence for 4 figures), still below the 4-of-20 threshold.

## Part 2: Maneage evaluation readiness (nothing executed)
### 2.1 The exact generation prompt (identical for ChatGPT and Claude; includes the two added sentences, the last paragraph)
File: `benchmark/real_world/maneage_v1/model_tasks/task_prompt.txt`, 3218 bytes, 61 lines, UTF-8, LF, sha256 `3b28602b62b41d6b794e0b5df461289c0032848805e01355961d0ac125a5fd55`. Verbatim (the fenced block uses a longer fence because the prompt contains code fences):
~~~~text
# Task: reproduce a two-axis data plot with PGFPlots using an external data file

Write `figure.tex` that draws the plot below, reading the numbers from the supplied data file at compile time.

## Data
`tex/build/to-publish/tools-per-year.txt` (permitted input, see `inputs_manifest.json`): whitespace-separated text, lines starting
with `#` are comments, then one row per year with three columns: YEAR, WITH_TOOLS (percentage of papers mentioning software tools),
NUM_PAPERS (number of papers studied that year). Do not copy numbers into your code; read the file.

## What the plot shows (only this plot; no workflow diagram or boxes)
A square plot about 5 cm x 5 cm, x axis = year (labelled "Year", tick labels written like 1990, 2000, 2010 with no thousands
separator), two overlaid y axes sharing the same x axis and plot area, both drawing from the same file:

* **Left y axis (green):** the percentage of papers with tools as a thick, dark-green line over the years, range 0 to 100, tick labels
  written with a percent sign (e.g. "60 %"), axis label "Frac. papers with tools (green)".
* **Right y axis (red):** the number of papers per year as light red (pinkish) filled vertical bars, **logarithmic** scale, axis label
  "Num. papers (red, log-scale)". The bars sit behind the green line, so the line stays readable.
* The plot area is not enlarged beyond the first and last year. Axis lines are thick and tick/axis labels are small; the harness
  already sets the global PGFPlots look.

## Rules
* Return ONLY the complete contents of one file, figure.tex (no explanations, no markdown fences needed).
* figure.tex is inserted by the fixed harness harness/case.tex with \input{figure.tex}; do not change the harness.
* The harness already loads the packages listed in case.json. \usepackage is not available inside figure.tex; you may call \usetikzlibrary, define macros/styles/boxes, and use any command of the loaded packages.
* Use only the permitted input files listed in inputs_manifest.json, with exactly those relative paths. No other files, no network, no shell escape, no external programs, no \write18, no PostScript/EPS inclusion of the answer.
* It must compile with: pdflatex -no-shell-escape -halt-on-error -interaction=nonstopmode (up to 4 passes).

---

## Fixed compilation harness (harness/case.tex, used unchanged)
```latex
\documentclass[journal]{IEEEtran}
\usepackage{inconsolata}
\pagestyle{empty}
\usepackage{tikz}
\usepackage{pgfplots}
\pgfplotsset{compat=newest}
\usepgfplotslibrary{groupplots}
\pgfplotsset{
  axis line style={thick},
  tick style={semithick},
  tick label style = {font=\footnotesize},
  every axis label = {font=\footnotesize},
  legend style = {font=\footnotesize},
  label style = {font=\footnotesize}
  }
\begin{document}
\noindent
\input{figure.tex}
\end{document}
```

## Format of the data file (only the first three data rows are shown; the file also begins with comment lines starting with '#')
Path: tex/build/to-publish/tools-per-year.txt (31 data rows in total)
```
1986   58.333    24
1987   100.000   22
1988   100.000   12
```

Use the data file at compile time; do not copy its numbers into figure.tex. Do not browse or retrieve external solutions.
~~~~
### 2.2 Evaluation protocol
`benchmark/real_world/maneage_v1/protocol/maneage_qualitative_protocol_v1.md`, sha256 `adf938803894634a588bb8f45e6686adb4a37544d703098721dbb65a384b5ee3` (frozen; changes need a new version). Groups: **C** compilation (compiles, pages, log counts, enumerated sandbox-policy primitives), **D** dependency use (data file opened per recorder, only permitted inputs, hard-coded value runs, exact path), **V** data correctness (five items checked against facts computed from the input file), and a separately labelled **semi-synthetic condition S** (data-change variant). Labels only; **no scores, no aggregate, no ranking**; every run reported; model-letter anonymisation as in Phase 5C if two models are compared.
### 2.3 Generation-visible files and hashes
| item | visible to the model | sha256 |
|---|---|---|
| `task_prompt.txt` (the only generation-visible text) | **yes** | `3b28602b62b41d6b794e0b5df461289c0032848805e01355961d0ac125a5fd55` |
| composition: pilot `prompt.md` verbatim | inside the prompt | `25c506c8159d7044e5e4a85569e7328290631083e915d92ad087a4ac0b926e09` |
| composition: pilot `harness/case.tex` verbatim | inside the prompt | `3127e697f729b9c5416ac8c1925bac8cbf875ff79d3207e3a2d816bd1db6fa55` |
| composition: 3-row data excerpt | inside the prompt | `e8fc350e45b5f349892cfad9d62e13bb23b87c22694c5fdb42422e25069dde62` |
| composition: the two added sentences | inside the prompt | `3cfea307d212409259fea7271328cb399273555851c3d90e6659840acbd5f523` |
| permitted input `tools-per-year.txt` (original, with header, unchanged) | **no** (used only at compile time) | `9c00a33dcd2b3cca7a7bac5411db5368db9d0d4f557f6bfc6d3bd61e6bf93030` |
| evaluator-only: reference `figure.tex`, `reference.png`, semi-synthetic file | no | `a410d5df0c8a234c...`, `c945546c7d52d453...`, `6a818583657edda0...` |
Full manifest: `model_tasks/generation_visible_files.json`.
### 2.4 Task packets for independent conversations
`model_tasks/RESEARCHER_INSTRUCTIONS.md` (one fresh conversation per run, one turn, memory/custom instructions/tools/web off, paste exactly from the file, no follow-up, byte-exact raw response saved, no selection among repeats) and `model_tasks/run_record_template.json` (exact model name as displayed, identifier if known, settings, UTC send/receive times, prompt hash, conversation and training settings, response path and hash, notes). The same prompt file serves both providers.
### 2.5 Attribution and asset-sharing requirements
`model_tasks/ATTRIBUTION.md`. In short: data CC BY-SA 4.0 (creator named in its header; attribution, licence link, indication of changes, share-alike for adapted material, including the 3-row excerpt and the semi-synthetic file); paper CC BY-SA 4.0 (arXiv v3 page); harness lines derived from a GPL-3.0-or-later preamble file (keep the notice if redistributed; whether those few configuration lines are copyrightable is **unresolved**); reference solution evaluator-only. The identifying header is withheld **only from the prompt**; the original files with their headers are preserved unchanged under `benchmark/pilot/`.
### 2.6 Provider terms and unresolved restrictions [sub]
Official pages read 2026-12-19 by a subagent (quotes short; **not legal advice; pages served the EEA/Swiss versions: OpenAI "Europe Terms of Use" (updated 2026-01-16), Anthropic consumer terms (effective 2025-10-08), Anthropic privacy policy (effective 2026-12-10); the Rest-of-World OpenAI terms, OpenAI business terms and the OpenAI Sharing & Publication Policy were not read**):
| point | OpenAI (ChatGPT) | Anthropic (Claude) |
|---|---|---|
| training on consumer-chat content | "We can use your Content ... to ... improve our Services"; data sharing is on by default for Free/Plus/Pro; opt out via "Improve the model for everyone"; **Temporary Chat** is not used for improvement (retained up to 30 days for safety); feedback can cause the whole conversation to be used | "to train and improve Anthropic AI models, unless you opt out through your account settings"; exceptions after opt-out: safety review, explicitly reported material, feedback; **no temporary/incognito chat found** on the pages read |
| API / business | API content not used for training by default; business workspaces excluded | "Anthropic may not train models on Customer Content" (commercial terms) |
| user's rights to submitted content | user "represent[s] and warrant[s]" all rights, licences and permissions for the input | "You must ensure that you have all rights, licenses, and permissions" for inputs |
| output | assigned to the user (not third-party output) | assigned to the user |
| restrictions relevant to research | no use of output to develop competing models; no automatic or programmatic extraction of output; no benchmarking carve-out found | consumer terms bar competing-model development and, in section 11, "any commercial or business purposes" and automated access outside the API; no benchmarking clause found |
**Unresolved restrictions:** (U1) account types, plans and regions the researchers will use are unknown, so the applicable terms version is unknown; (U2) whether a university research use is acceptable under Anthropic's consumer-terms wording on commercial or business purposes, and under each provider's wording for chat products, needs the researchers' or the institution's decision (an API route is possible but outside this plan); (U3) training-use settings are the researchers' choice (OpenAI temporary chat or opt-out; Anthropic opt-out only); (U4) whether submitting three rows of CC BY-SA data to a provider that may train on consumer content is acceptable under the licence is undecided; (U5) publication rules for results (OpenAI's Sharing & Publication Policy unread); (U6) terms change over time, so the dates above must be recorded in the run records; (U7) the raw responses are assigned to the user by both providers, but the share-alike status of an output that reproduces the excerpt is undecided.

## Part 3: dataset strategy
The three-class scheme is recorded in `docs/dataset_labelling.md` (`natural_external`, `semi_synthetic_deinlined`, `synthetic`, with required provenance fields; reporting per class, no pooling; condition S is labelled semi-synthetic). **De-inlining implementation is deferred** pending researcher review and Christian's feedback. No further archives were downloaded and no infrastructure was built beyond the one compile/ablation script.

## Limitations and corrections
* Ablation for `shared.tex` is coarse. EPS handling in `article.tex:1` depends on the pre-converted PDFs in the archive.
* Reconstruction uses the authors' preamble but a one-figure document: layout, page breaks and numbering differ from the paper; fidelity is therefore not claimed.
* Asset-level licences inside the four archives were not found separately; only paper-level licences (version pages) are known.
* Provider terms: subagent reading of region-specific pages; not legal advice.
* First `ablation` summary in the Stage 1b report counted all four as "eligible by reading"; after ablation the verdicts above supersede it (only the E2 judgement for `article.tex:1` was weakened to borderline).

## Decisions requested
1. Confirm the four verdicts (especially `article.tex:1` with a weak E2) and whether `article.tex:2`, `:0` and `semi.tex:0` should become provisional benchmark cases (then a harness per case like the virasoro one).
2. Approve the Maneage task packets; decide U1-U7 (accounts, regions, training settings, institutional rules, share-alike for the excerpt) before any conversation is run.
3. Who runs the two conversations, on which dates, and which model identifiers will be used.
4. Keep de-inlining deferred until Christian's feedback.

## Reproduce
```bash
PYTHONPATH=src python -B scripts/compile_candidates_6f.py            # 4 cases: baseline + ablations + restore (about 10 minutes)
python -B scripts/prepare_model_tasks_6f.py                          # task_prompt.txt, visible-files manifest, run-record template
```
