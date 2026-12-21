# Minimal plan: compile the CLiMA figure (fig:clima) in isolation

Status: **plan only, not executed** (Phase 2C forbids running TeX and downloading). Facts and assumptions A1-A5 refer to
`results/case_studies/clima_manifest.json`.

## Goal
Show that the complete figure builds from exactly the files listed in the manifest, and turn the assumptions into
verified facts (especially A1/A2: how `contour.tex`, `island.pdf`, ... are really found).

## Prerequisites (need the researchers' approval, because they download)
- A pinned TeX Live **2023** image (the paper is Oct 2023; `pgfplots` compat 1.18 needs pgfplots >= 1.18). Choose the
  tag, record its digest; verify the tag exists before relying on it (not checked).
- Docker is present locally. Pulling the image is the only download.

## Inputs
Fresh copy of the extracted archive (`data/raw/arXiv-2310.00367v2.tar.gz`, sha256 in the manifest; extract with
`figdeps.ingest`) into a new work directory. Mount it **read-only**; write only to a separate `/out`.

## Wrapper (written to the work copy, originals untouched)
`clima_standalone.tex`, reproducing only the preamble the manifest lists as needed (`preamble_context.needed_by_figure`):
```latex
\documentclass{article}
\usepackage{styles/automatikz}
\usepackage{graphicx}
\usepackage{tikz,pgfplots,calc}
\usepackage[most]{tcolorbox}      % no `minted`: not needed by the figure, avoids shell-escape
\usetikzlibrary{calc}
\pgfplotsset{compat=1.18}
\begin{document}
\begin{figure}\centering
  \input{clima.tex}
  \caption{Exemplary scientific figures generated with \clima. \clima takes the captions as input, processes them
  with \clip and \llama, and generates \tikzname drawings that compile to vector graphics.}\label{fig:clima}
\end{figure}
\end{document}
```
No `\graphicspath` / `\input@path` lines on purpose: file lookup is driven only by `TEXINPUTS`, mirroring `latexmkrc`
(manifest I9).

## Runs (container: `--network none`, non-root, `--cap-drop ALL`, `--security-opt no-new-privileges`,
`--memory`/`--cpus`/`--pids-limit`, hard timeout ~120 s, **no** `-shell-escape`)
1. **Run A (expected to succeed):** `TEXINPUTS=.:figures/:figures/clima/:figures/examples/:figures/python/:build/figures/:styles/:`
   `pdflatex -interaction=nonstopmode -halt-on-error -recorder clima_standalone.tex`, twice (`remember picture` needs two passes).
2. **Run B (ablation, expected to fail at `\input{contour.tex}`):** same without the `figures/...` TEXINPUTS entries. If it
   succeeds, assumption A1 is wrong and the manifest must be corrected.

## What to record
- Image digest, `pdflatex --version`, exit codes, full logs.
- The `.fls` recorder file: the list of files TeX actually opened. Diff it against manifest `direct` + `indirect`
  resolved paths: every direct dependency must appear, and nothing outside the manifest (besides TeX tree files) may.
- Output PDF: sha256, `pdfinfo` (1 page), `pdftoppm` PNG for a **human** visual check against the paper's figure
  (the researchers supply the reference rendering; we do not download it).
- Warnings and any `File ... not found`.

## Success criteria
Run A exit 0 and 1-page PDF; `.fls` covers all manifest dependencies; Run B fails for the expected reason; A1-A5 each
updated to `verified` / `refuted` in the manifest with the log line that shows it.

## Not in scope
Full-paper build with `latexmk` (needs pygments/minted, python figures, bibtex); compiling any other archive; a
general automated pipeline.
