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
