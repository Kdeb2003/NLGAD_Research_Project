# CLiMA figure — isolated compilation plan (not executed)

**Case:** AutomaTikZ, arXiv:2310.00367v2, `fig:clima`. This is a proposed figure-only reproduction, not a confirmed compilable package. Use the original archive and paths in the accompanying manifest.

## 1. Stage only the reviewed figure inputs

In a fresh disposable working directory, copy the eight files below, preserving their relative paths and checking their SHA-256 values against the manifest:

- `figures/clima.tex`
- `figures/clima/{contour,barchart,mlp}.tex`
- `figures/{island,llama,clip}.pdf`
- `styles/automatikz.sty`

Retain the original main paper, introduction and conference styles as provenance separately. They are not required inputs to the proposed first figure-only attempt. Keep the original archive immutable.

## 2. Prepare a minimal candidate wrapper

Proposed `case.tex` (not executed):

```latex
\pdfoutput=1
\PassOptionsToPackage{dvipsnames,table}{xcolor}
\documentclass{article}
\usepackage{styles/automatikz}
\usepackage{graphicx,tikz,pgfplots,calc}
\usepackage[most]{tcolorbox}
\usetikzlibrary{calc}
\pgfplotsset{compat=1.18}
\graphicspath{{figures/}{figures/clima/}}
\makeatletter\let\input@path\Ginput@path\makeatother
\pagestyle{empty}
\begin{document}
\noindent\input{figures/clima.tex}
\end{document}
```

This preserves the original font/style macros, package settings, three saved subfigures, and three icons. The intended changes from the paper are an explicit figure-only wrapper, normalized search paths, no minted option, and no conference formatting. A missing package or appearance difference may require adjustment; record it rather than silently changing the source.

## 3. Run only after separate approval

Use a previously available, version-pinned isolated TeX Live container (record image digest, engine and package versions). Run as a non-root user with no network, no host sockets, no secrets or unrelated host mounts, a read-only container filesystem except the disposable work area, dropped capabilities, and CPU, memory, process and time limits. Copy only the listed inputs into that area. Keep TeX input/output access constrained to the scratch tree and required distribution files.

**Do not run the original `latexmkrc`.** It defines a Python plotting rule at lines 24–39 and enables shell escape at line 45. Invoke the engine directly, from the staged root, with shell escape disabled:

```sh
pdflatex -no-shell-escape -halt-on-error -interaction=nonstopmode -file-line-error -recorder case.tex
```

If the first pass succeeds, repeat it in the same disposable run to settle remembered picture positions. Preserve both pass logs and exit statuses. No installation, image pull, PDF rendering, or compilation is being performed in Phase 2C.

## 4. Validate and run the paired control later

- Baseline is valid only if the compiler succeeds and produces a readable PDF with expected components. Compare the figure visually with the exact source-paper reference when available, noting any layout or font differences.
- Record archive and input hashes, wrapper hash, container digest, engine version, commands, exit codes, logs, resulting PDF hash, and `.fls` recorder input paths. Separate project files from TeX distribution files.
- If the baseline succeeds, make a **fresh separate copy** and remove only one asset (start with `figures/island.pdf`). Keep the wrapper, engine and all other inputs identical. Report the observed failure/success and visual difference, not a presumed outcome. Repeat for other dependencies only if useful.
- Do not interpret setup errors as evidence of external-asset dependence. No accuracy, compile-rate or model evaluation claim is supported yet.

**Checkpoint:** Static source trace and file hashes verified; runtime dependency closure and reproduction are pending.
