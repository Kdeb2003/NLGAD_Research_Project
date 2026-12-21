# Task: reproduce a block-diagram figure with LaTeX/TikZ using supplied external inputs

Write `figure.tex` so that the harness (`harness/case.tex`) compiles it into a one-page figure that matches the description below.
Use the supplied files (see `inputs_manifest.json`); they are inputs, not something you should regenerate.

## What the figure shows
A landscape block diagram (about 2:1) of a multimodal text-to-graphics model called CLiMA, read from left to right, in small
(`\scriptsize`) type.

* **Left column - three text blocks**, stacked vertically, each about 4.2 cm wide, right-aligned against the arrows. They are the
  three example captions in `inputs/left_text.txt` (in file order, top to bottom). Typeset them as text; model/dataset names in the
  third one are set in small capitals.
* **Centre - the model.** One rounded container (light grey-blue, colour `examplebg`, about 4.1 cm wide) with a centred title row
  (peach, colour `exampletitle`) reading "CLiMA", preceded by the island icon `figures/island.pdf`. The macros `\clima`, `\llama`,
  `\clip` from `styles/automatikz.sty` produce the model names. Inside it, stacked top to bottom, two smaller peach rounded boxes
  without frame: "LLaMA" with the icon `figures/llama.pdf` to the left of the name, and "CLIP" with `figures/clip.pdf`. Icon height
  equals the height of the neighbouring name.
* **Right column - three result panels**, stacked top to bottom, each a small light grey-blue (colour `examplebg`) rounded rectangle
  holding one diagram scaled to about 2 cm width, in this order: (1) the 3D surface plot `figures/clima/contour.tex`, (2) the neural
  network `figures/clima/mlp.tex`, (3) the bar chart `figures/clima/barchart.tex`. **These three files are reusable sources: include
  them with `\input` (for example typeset into boxes and rescale); do not rewrite or copy their drawing code.**
* **Arrows** (black, arrow tip pointing right/up): each of the three left text blocks has a smooth curved arrow that meets the others
  at one point just left of the LLaMA box and continues as a straight arrow into LLaMA; from that junction a short branch turns down
  and enters the CLIP box from the left; one arrow goes from the top of CLIP up into LLaMA; from the right side of LLaMA three smooth
  curved arrows lead to the three result panels.

## Notes
* The icons are PDF files; use them as given (no redrawing, no substitutes).
* The three left captions and the layout are the only content you create; colours and names come from the supplied style file.
* The diagram only needs to look like the description; exact coordinates are yours to choose.

## Rules
* Return ONLY the complete contents of one file, figure.tex (no explanations, no markdown fences needed).
* figure.tex is inserted by the fixed harness harness/case.tex with \input{figure.tex}; do not change the harness.
* The harness already loads the packages listed in case.json. \usepackage is not available inside figure.tex; you may call \usetikzlibrary, define macros/styles/boxes, and use any command of the loaded packages.
* Use only the permitted input files listed in inputs_manifest.json, with exactly those relative paths. No other files, no network, no shell escape, no external programs, no \write18, no PostScript/EPS inclusion of the answer.
* It must compile with: pdflatex -no-shell-escape -halt-on-error -interaction=nonstopmode (up to 4 passes).
