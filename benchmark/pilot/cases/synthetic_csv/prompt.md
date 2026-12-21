# Task: reproduce a labelled scatter plot with PGFPlots using an external CSV file (SYNTHETIC sample)

Write `figure.tex` that plots the data in `data/values.csv` (permitted input): comma-separated, header `x,y`, six rows.

## What the plot shows
* One axis, 8 cm wide and 6 cm high. x axis labelled "Sample", range 0 to 7, ticks at 1,2,3,4,5,6. y axis labelled "Value", range 0
  to 100, ticks every 20.
* Markers only (no connecting line): filled red circles, each with the y value written above it in a small black font.
* The data must be read from the CSV when the document is compiled. Evaluators will recompile your unchanged `figure.tex` with the CSV
  replaced by another file of the same format (same header, six rows, different numbers) and with the file missing; the axis limits
  must stay fixed.

## Rules
* Return ONLY the complete contents of one file, figure.tex (no explanations, no markdown fences needed).
* figure.tex is inserted by the fixed harness harness/case.tex with \input{figure.tex}; do not change the harness.
* The harness already loads the packages listed in case.json. \usepackage is not available inside figure.tex; you may call \usetikzlibrary, define macros/styles/boxes, and use any command of the loaded packages.
* Use only the permitted input files listed in inputs_manifest.json, with exactly those relative paths. No other files, no network, no shell escape, no external programs, no \write18, no PostScript/EPS inclusion of the answer.
* It must compile with: pdflatex -no-shell-escape -halt-on-error -interaction=nonstopmode (up to 4 passes).
