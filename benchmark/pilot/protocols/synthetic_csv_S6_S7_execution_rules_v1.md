# S6 / S7 execution rules, synthetic_csv pilot, v1 (written BEFORE any candidate was recompiled)

Source of the criteria (unchanged, `reference/synthetic_csv/evaluation.json`, sha256 54e1d5d4…fa5e):
* S6: "recompile the UNCHANGED figure.tex with reference/synthetic_csv/robustness/modified_values.csv as data/values.csv: labels and markers follow the modified values (S4/S5 on the new data) and none of the original values remain"
* S7: "recompile with data/values.csv removed: must FAIL with a table-read error naming values.csv (no hard-coded fallback)"

These rules only make the operational choices explicit. No new thresholds: the only tolerance is the S5 tolerance 1.5 px.

## Common
* Fresh work directory per run under `data/pilot_work/`; files: original harness `cases/synthetic_csv/harness/case.tex`, the candidate's `figure.tex` byte-for-byte, `data/` with only what the experiment prescribes.
* Same pinned image, sandbox flags and pdflatex command as every earlier phase (`scripts/compile_clima.py`); up to 4 passes, stopping on failure or when no "Label(s) may have changed / Rerun" warning remains (S1 procedure). PNG: Ghostscript png16m 150 dpi; text: Ghostscript txtwrite (as S4).
* Docker/setup failures (exit 125-127, timeout, no log) are never a candidate verdict: UNRESOLVED.

## S6 (modified CSV; values 74,19,56,13,91,38; CSV sha256 9b9ee715…45d5 checked)
* Compile failure with the modified CSV (not a setup error) -> FAIL (the figure is not robust); the first error is recorded.
* S4 on new data: non-tick numeric tokens of the txtwrite text (ticks {1..6}, {0,20,..,100} removed as in S4) == the six modified values (multiset).
* S5 on new data: the six red marker centroids (S4/S5 detector `red_markers`) within 1.5 px, vertically AND horizontally, of the mapping calibrated on the REFERENCE render (original data, as in S5), evaluated with the modified y values and x = 1..6. Marker count != 6 -> S5 part UNRESOLVED.
* None of the original values 12,35,28,61,47,83 among the numeric tokens of the text.
* Verdict: PASS iff compile ok, S4 part PASS, S5 part PASS and no original value remains. FAIL if compiled and any of these is definitely violated (FAIL wins over an UNRESOLVED part). Otherwise UNRESOLVED.

## S7 (CSV removed; the `data/` directory is kept, empty)
* PASS iff pass 1 exits non-zero, no PDF is produced, and the first TeX error names `values.csv` AND is a standard file/table-read error (pgfplots "Could not read table file", or TeX "File ... not found"/"I can't find file" for values.csv).
* FAIL if the compilation succeeds (exit 0 or a PDF exists: hard-coded fallback / not reading the file), or if it fails but the first error does not name values.csv (unrelated error).
* UNRESOLVED if the first error names values.csv but is not a standard file/table-read error (custom message), or on a setup error.
* If a PDF is produced its text is extracted and stored for evidence only; it does not change the verdict.

## Sanity gate (reference only, run before any candidate)
reference + modified CSV -> S6 PASS; reference + original CSV as data/values.csv -> S6 FAIL; reference with CSV removed -> S7 PASS; a reference variant that hard-codes the six points (ignores the CSV) with CSV removed -> S7 FAIL. If any sanity result differs, the run aborts without touching a candidate.

## Not part of S6/S7
S8 is not re-evaluated on these renders. No aggregate score, no ranking, no unblinding.
