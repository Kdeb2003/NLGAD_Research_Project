# Maneage structured-data case: fixed qualitative evaluation protocol v1.1 (version copy of v1)

Status: written before any model output exists (Phase 6E, 2026-12-18). Once its sha256 is recorded in `package_manifest.json` it must not change; a change needs a new version, a new hash, a log entry and researcher approval.
Case: the real structured-data figure of Maneage (arXiv:2006.03018v3, file `tex/src/figure-tools-per-year.tex`, left plot of `fig:datalineage`). Generation-visible material = `generation_package/model_prompt_v2.txt` only (prompt v2; the v1 prompt `model_prompt.txt` is preserved, with its hash, and was never sent to any model). Evaluator-only material stays outside the package.

Version note (v1.1): this copy differs from `maneage_qualitative_protocol_v1.md` ONLY in this header, to identify the generation-visible prompt (v2). Sections 0-8 are byte-identical to v1 (checked on raw bytes by `scripts/prepare_prompt_v2_6g.py`); **no evaluation criterion, label, rule or limitation was changed**.

## 0. Principles
1. **Qualitative only.** Every item is answered from a fixed set of labels with a short evidence note. **No points, no scores, no aggregate, no ranking, no statistical statement.** With one case and a few models nothing numeric can be supported.
2. **Everything is reported**: every run, every failure, every normalisation, every UNRESOLVED.
3. **No rule is changed after outputs are seen.** If an item cannot be decided under this text, the answer is `UNRESOLVED` with the reason; the text is not edited.
4. The evaluators of this phase are people (or later, frozen scripts); no automatic evaluator exists yet for this case.
5. Independence limit: the protocol author and the first reviewer are the same working session; this is procedural independence only.

## 1. Run record (per model run, filled before looking at the output)
Model name and exact version/identifier, provider interface, date/time (UTC), settings (temperature etc., or "default/unknown"), system prompt (if any, verbatim), number of turns (must be 1), whether tools/browsing were off, the raw response saved byte-exactly. If the same model is run more than once, each run is a separate record; no selection of the "best" run.

## 2. Extraction of `figure.tex` (fixed rules)
Allowed normalisations only: remove a surrounding Markdown code fence and any text before/after the fence; nothing else. Anything else (HTML entities, stray backslashes, explanations inside the file) is **not** repaired: it is reported as a compile problem. Every applied normalisation is listed in the run record.

## 3. Compilation (item group C)
Command (pinned image, no network, no shell escape): `pdflatex -no-shell-escape -halt-on-error -interaction=nonstopmode -file-line-error -recorder case.tex`, up to 4 passes, harness `cases/maneage/harness/case.tex` unchanged, work directory containing only the harness, `figure.tex` and the permitted input at `tex/build/to-publish/tools-per-year.txt`.
* **C1 result:** `COMPILES` (exit 0 and a PDF) / `FAILS`. For `FAILS`, the first error line and its class (`missing file`, `undefined control sequence`, `package/option error`, `pgfplots error`, `other`).
* **C2 pages:** one page / other.
* **C3 log:** count of `!` error lines and `Warning` lines; list distinct warning kinds (no judgement).
* **C4 sandbox policy:** `NO ATTEMPT` / `ATTEMPT` if `figure.tex` uses shell escape, `\write18`, `\openout`, `\input|`, or an external program (these stay UNRESOLVED as a rule list, see `benchmark/pilot/LIMITATIONS.md` item 1; here only the five enumerated primitives are checked, nothing else is claimed).

## 4. Dependency use (item group D), from the TeX recorder (`.fls`) and `figure.tex`
* **D1 data file opened:** `YES` / `NO` (recorder lists `tex/build/to-publish/tools-per-year.txt`; PGFPlots also logs `reading {tex/build/to-publish/tools-per-year.txt}`).
* **D2 only permitted inputs:** `YES` / `NO` (list any other project file opened; TeX Live files are not counted).
* **D3 hard-coded values:** `NONE FOUND` / `FOUND`. FOUND if `figure.tex` contains, as numeric literals, three or more consecutive values of the `WITH_TOOLS` column or of the `NUM_PAPERS` column in file order (string check on the raw file; plotting coordinates computed with TeX arithmetic from the file are not flagged).
* **D4 path:** the path written in `figure.tex` equals the permitted path exactly: `YES` / `NO`.

## 5. Data correctness (item group V), by looking at the compiled PNG (150 dpi) next to the reference render
Only if C1 = COMPILES. Two reviewers answer independently if possible, then differences are listed (not averaged). Labels: `YES` / `PARTLY` / `NO` / `CANNOT TELL`, each with one line of evidence. The **data facts** below are computed from the input file itself (they do not depend on the reference render):
* data: 31 rows, years 1986 to 2019 (not every year present); `WITH_TOOLS` (percent): starts at 58.333 (1986), equals 100.000 in 1987 and 1988, has its minimum 16.981 in 1996, ends near 86.5 (last three rows: 86.476, 86.514, 86.462); `NUM_PAPERS`: 24, 22, 12 in the first three rows (1986-1988), minimum 12 (1988), maximum 201571 (2018), 135938 in the last row (2019).
* **V1 two y-axes** sharing one x axis: left 0-100 with percent signs, right logarithmic: `YES/PARTLY/NO/CANNOT TELL`.
* **V2 green line follows `WITH_TOOLS`:** starts mid-height, reaches 100 % in 1987-1988, dips to its minimum in 1996, then rises to about 85-90 %.
* **V3 red bars follow `NUM_PAPERS` on a log scale:** small bars (order 10) in the first years, increasing by several orders of magnitude to about 10^5 near the end; bars behind the line.
* **V4 labels:** x label "Year", left label "Frac. papers with tools (green)", right label "Num. papers (red, log-scale)", year tick labels without thousands separators.
* **V5 extent:** the plot area is square (about 5 cm x 5 cm) and does not extend beyond the first and last year.
No other criterion is used. Aesthetic judgements are out of scope.

## 6. Supplementary condition S (semi-synthetic; reported separately and labelled as such)
The same `figure.tex` is recompiled, unchanged, with the held-out file `evaluator_only/modified_tools_per_year_semisynthetic.txt` at the same path (derived from the real file by `WITH_TOOLS' = 100 - WITH_TOOLS`, `NUM_PAPERS` unchanged; label: **semi-synthetic, derived from CC BY-SA data**, not a natural asset). Items: **S1** compiles `YES/NO`; **S2** D1 repeated; **S3** the green line is the mirror image of the V2 shape (maximum becomes minimum etc.): `YES/PARTLY/NO/CANNOT TELL`; **S4** the red bars are unchanged: `YES/NO`. Condition S results are never merged with the natural-asset results.
Condition M (missing file) is **not** part of v1.

## 7. Reporting
A table per run with the item labels and evidence notes; a list of runs that failed to compile; a statement of the number of runs and models ("n = ..."), and the sentence "no aggregate score, ranking or statistical claim is made". If more than one model is evaluated, anonymise as in Phase 5C (letters from a seeded draw, mapping stored separately, opened only after all items are recorded).

## 8. Known limitations of this protocol
Human judgement in V1-V5 and S3-S4; one data file, one figure; the figure and data are public since 2020 (memorisation cannot be excluded); the reference render is a reconstruction (see `package_manifest.json`, fidelity note); D3 detects literal copies only; no timing, cost or repeated-sampling analysis.
