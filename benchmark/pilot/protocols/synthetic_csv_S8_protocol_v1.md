# S8 formatting evaluation protocol, synthetic_csv pilot: version 1 (FROZEN)

Status: **frozen before any candidate render, candidate source, candidate mapping or candidate-specific measurement was inspected for this protocol.**
Its sha256 is recorded in `S8_PROTOCOL_HASHES.json` (same directory). Any change creates version 2 with a new hash and a research-log entry; results must cite the
protocol hash they were produced under. Evaluation is automatic; no human visual judgement decides a verdict.

## 0. Inputs used to write this protocol

* The original task prompt (`benchmark/pilot/cases/synthetic_csv/prompt.md`), quoted below.
* The existing S8 criterion (`reference/synthetic_csv/evaluation.json`), verbatim: *"Formatting: axis labels, ranges 0-7 / 0-100, ticks 1..6 and every 20, 8x6 cm, markers only, red filled, label above each point"*.
* The reference figure (render, PDF and reference source) only. Reference measurements are in `synthetic_csv_S8_reference_calibration_v1.json`, produced by `scripts/s8_reference_calibration.py`, which reads no candidate data.

Prompt sentences this protocol operationalises:
> One axis, 8 cm wide and 6 cm high. x axis labelled "Sample", range 0 to 7, ticks at 1,2,3,4,5,6. y axis labelled "Value", range 0 to 100, ticks every 20.
> Markers only (no connecting line): filled red circles, each with the y value written above it in a small black font.

**Independence statement.** The author of this protocol (the same working session that earlier set up the runs and executed S1-S5) had seen the candidates' source and the
anonymous S1-S5 results before this step. None of that was consulted to choose a rule, constant or reading here; every rule below follows from the prompt, the S8 text,
the reference and general PGFPlots/PDF behaviour. Independence is by procedure, not by ignorance; an independent reviewer should still read Section 9.

## 1. Decision logic

S8 has seven subcriteria S8.1-S8.7. Each is PASS, FAIL or UNRESOLVED.
* **S8 = PASS** only if all seven are PASS.
* **S8 = FAIL** if any subcriterion is FAIL.
* **S8 = UNRESOLVED** otherwise (no FAIL, at least one UNRESOLVED).
Candidate-level precondition: if S1 is not PASS there is no render, and all subcriteria are UNRESOLVED (reason "no render"; S1 carries the failure).
No aggregate score is produced.

## 2. Common definitions (fixed for v1)

* **Artifacts:** the package PNG (150 dpi, `png16m`, 1275 x 1650 px) and PDF of the candidate; for S8.4 only, the candidate's `figure.tex` read mechanically (static check). Text
  is extracted with Ghostscript `txtwrite -dTextFormat=0` (XML) in the pinned sandbox.
* **Units:** 1 pt = 150/72 px = 2.0833 px; 1 cm = 150/2.54 = 59.055 px. Pixel rows are top-origin; XML coordinates are top-origin points (verified on the reference).
* **Tolerances: only these two, both derived, no free parameters.**
  * **tau = 1.5 px** for the position of one edge, centroid or tick mark. This is the pixel tolerance already frozen in S5; it is inherited, not newly chosen.
  * **size tolerance = 2 tau = 3 px (0.051 cm)** for a distance between two edges (each edge may be off by tau).
  * **delta = 1 pt** for text coordinates: the XML has integer coordinates, so the difference of two rounded values is uncertain by up to 1 pt.
  * Probe distance for tick marks = ceil(tau) = 2 px.
* **Ink** = any pixel that is not pure white (255,255,255). **Red** = the established S5/Phase 4A detector predicate (R > 200, G < 80, B < 80).
* **Frame (plot box):** rows (columns) whose longest ink run is >= (maximum run length - 1) (floor(tau)); contiguous rows form a group; the frame is found only if there are exactly
  two row groups and two column groups; edge position = group centre. Otherwise "frame not found".
* **Markers:** 8-connected components of red pixels, sorted by x; "6 markers found" is required where stated. Marker centre = centroid, radius = max distance from centroid to a pixel of the component.
* **Mapping:** from the candidate's own 6 marker centroids and the known data (x = 1..6, y = CSV values 12,35,28,61,47,83), least-squares lines x_px(v), y_px(v). The mapping is valid only if its
  maximum residual <= tau; otherwise every subcriterion that needs it is UNRESOLVED.
* **Text strings:** spans from the XML; spans on the same baseline (horizontal) or same x (vertical text) with a gap <= delta are concatenated in drawing order. Numeric = matches `-?\d+(\.\d+)?`.
* **Text zones (frame in pt):** a string entirely left of the frame (x1 <= frame left + delta) is a y-tick label if numeric and horizontal, otherwise a y-label candidate; a horizontal string whose
  y is below the frame bottom is an x-tick label if numeric, otherwise an x-label candidate; a numeric string inside the frame is a point label.
* If text extraction fails or returns no text, every subcriterion that needs text is UNRESOLVED.

## 3. S8.1 Axis labels

* **Requirement:** x axis labelled "Sample", y axis labelled "Value".
* **Evidence:** reconstructed strings in the two label zones.
* **PASS:** exactly one x-label candidate and it equals `Sample`, and exactly one y-label candidate and it equals `Value` (case-sensitive; vertical text read in drawing direction; either rotation direction accepted).
* **FAIL:** (tick labels were recovered, so extraction works, and) a zone has no candidate, or its single candidate is a different string.
* **UNRESOLVED:** extraction failed, or a zone has two or more candidates (which one is the axis label is ambiguous).
* *Reference:* x = `Sample`, y = `Value` (the rotated label is two adjacent spans `V` + `alue`) -> PASS.

## 4. S8.2 Axis ranges

* **Requirement:** x range 0 to 7, y range 0 to 100.
* **Evidence:** the four frame edges mapped through the candidate's own marker mapping (not the reference's), so the check is independent of page position and size.
* **PASS:** frame found, 6 markers found, mapping valid, and left/right/top/bottom edges are each within tau of x_px(0), x_px(7), y_px(100), y_px(0).
* **FAIL:** frame found, mapping valid, and at least one edge is farther than tau from its expected position.
* **UNRESOLVED:** frame not found, markers != 6 or mapping invalid.
* *Reference:* edge residuals 0.24 / 0.22 / 0.11 / 0.19 px (left/right/top/bottom) -> PASS.

## 5. S8.3 Tick positions

* **Requirement:** x ticks exactly at 1,2,3,4,5,6; y ticks every 20. *Interpretation I1:* "every 20" means every multiple of 20 inside the range, i.e. {0,20,40,60,80,100} (as in the reference); a different set is FAIL.
* **Evidence:** (a) tick-label strings of each axis; (b) tick marks, found as ink runs along the bottom and left frame edges at 2 px inside and 2 px outside the frame line (union of both sides); runs at the frame-side lines
  (columns left/right, rows top/bottom) coincide with the frame and cannot be separated from it, so they are not counted as tick marks.
* **PASS:** frame found, mapping valid, and for each axis (a) the numeric label values equal the expected set exactly (x: {1..6}; y: {0,20,...,100}), and (b) the run centres, excluding frame-line coincidences, match the expected
  positions mapped through the candidate's mapping one-to-one within tau (x expected: 1..6; y expected: 20,40,60,80; 0 and 100 coincide with the frame and are verified by labels only), with no extra and no missing runs.
* **FAIL:** a label set differs from the expected set, or a tick mark is missing, extra or farther than tau from its expected position.
* **UNRESOLVED:** frame not found / markers != 6 / mapping invalid / no text; or labels are correct but no tick marks at all were detected on an axis (positions then rest on labels alone, which is insufficient).
* *Reference:* labels x {1..6}, y {100,80,60,40,20,0}; left-edge run centres 273,325,377,430,482,534 vs expected 273.1,325.3,377.5,429.8,482.0,534.2; bottom-edge 406,461,515,569,623,677 vs expected 406.4,460.5,514.7,568.8,622.9,677.1 (max deviation 0.54 px) -> PASS.

## 6. S8.4 Dimensions: configured vs physical

The requirement "8 cm wide and 6 cm high" is ambiguous in PGFPlots, so both quantities are defined and kept apart.
* **Configured dimensions (static):** the `width`/`height` keys of the candidate's `\begin{axis}[...]` list (options split at top-level commas; units cm, mm, in, pt, bp converted to cm).
  Classes: **CONSISTENT_A**: both keys present, equal to 8 cm and 6 cm within 0.001 cm, and none of the scaling constructs `scale only axis`, `scale=`/`xscale`/`yscale`, axis keys `x=`/`y=`, `unit vector ratio`, `\resizebox`, `\scalebox`, `transform shape` (outside comments).
  **CONSISTENT_B**: as CONSISTENT_A but with `scale only axis` as the only scaling construct. **INCONSISTENT**: a key is missing (PGFPlots defaults differ), has another value, or another scaling construct is present.
  **NOT_DETERMINABLE**: no axis option list, or a value that is not a plain dimension.
* **Physical dimensions (render):** the size of the plot box (frame) as defined in Section 2, in px and cm. In PGFPlots, `width`/`height` by default size the whole axis including tick labels, axis labels and node padding, **not** the frame; the
  frame of the reference (configured 8 x 6 cm) measures **379 x 261 px = 6.42 x 4.42 cm**, and its ink extent 7.55 x 5.45 cm (informational only). Two physical hypotheses are therefore defined:
  * **H_A (reference reading):** frame = 379 x 261 px, tolerance +-3 px per dimension (the size tolerance).
  * **H_B (literal reading):** frame = 8 x 6 cm = 472.4 x 354.3 px, tolerance +-3 px per dimension.
* **Verdict:**
  * **PASS:** frame found, frame matches H_A in both dimensions, and the configured class is CONSISTENT_A or NOT_DETERMINABLE.
  * **FAIL:** the configured class is INCONSISTENT and the frame matches neither H_A nor H_B (source and render both contradict the requirement).
  * **UNRESOLVED:** everything else, specifically: frame not found; frame matches H_B only (the prompt does not choose between the readings and the reference follows H_A; recorded as "reading B"); configured class CONSISTENT_A/B or
    NOT_DETERMINABLE but the frame matches neither hypothesis (different label or tick-label sizes legitimately change the frame while the PGFPlots dimensions stay 8 x 6 cm); frame matches H_A while the configuration is INCONSISTENT (contradictory evidence).
* The ink extent is reported for transparency and never decides a verdict.
* *Reference:* configured CONSISTENT_A, frame 379 x 261 px = H_A -> PASS.

## 7. S8.5 Markers only, without connecting lines

* **Requirement:** markers without a line between them. *Interpretation I2:* a "connecting line" is ink along the straight segment between two consecutive markers (ordered by x). Grid lines, legends and other graphics are not assessed here.
* **Evidence:** for each of the 5 consecutive marker pairs, sample the straight segment every 1 px (arc length), skip samples within (marker radius + tau) of either marker and samples inside text boxes (each XML span: x from x0-delta to x1+delta, y from baseline-font size-delta to baseline+delta,
  using the XML font size), and count a sample as inked if any pixel in its 3 x 3 neighbourhood is ink.
* **PASS:** 6 markers found and, for all 5 segments, at least one eligible sample and **zero** inked samples.
* **FAIL:** any segment has all eligible samples inked (at least 3 eligible samples): a solid line.
* **UNRESOLVED:** markers != 6, a segment has no eligible sample, or any segment is partially inked (dashed/dotted line, or another object crossing the segment).
* *Reference:* eligible samples 54/41/70/47/76 (text-box exclusions 11/0/16/3/17), inked 0/0/0/0/0 -> PASS.

## 8. S8.6 Red filled markers and S8.7 numerical labels above every point

### S8.6 Red filled markers
* **Requirement:** markers are red and filled.
* **Evidence:** the red components (S5 predicate). A component is **hollow** if, within its bounding box padded by 2 px, some non-red pixel is not reachable from the padded box border through 4-connected non-red pixels (a hole).
* **PASS:** exactly 6 red components and none has a hole.
* **FAIL:** zero red components (no marker satisfies the red predicate), or at least one of 6 components has a hole.
* **UNRESOLVED:** 1-5 or more than 6 red components (occlusion, merging or extra red objects).
* *Reference:* 6 components, 0 hole pixels in each -> PASS. (Marker shape and size are not part of S8; the prompt's "circles" is not assessed.)

### S8.7 Numerical labels above every point
* **Requirement:** the y value is written above every point. *Interpretation I3:* "above the point" means above the data point (marker centre) and horizontally over it; "numerical label" means a string equal as a number to that point's y value (so `12` and `12.0` both count; formatting is not assessed).
* **Evidence:** for each point k (marker k in x order, value y_k): the strings equal to y_k as a number; the string baseline (lower of y0, y1) in pt; the marker centre in pt.
* **PASS:** 6 markers found and, for every point, exactly one matching string with (vertical) baseline <= marker centre y - delta **and** (horizontal) marker centre x within [x0 - delta, x1 + delta] of the string.
* **FAIL:** for some point there is no matching string, or its single matching string violates the vertical or horizontal condition.
* **UNRESOLVED:** markers != 6, no text, or some value has two or more matching strings (ambiguous association).
* *Reference:* baselines 1.98-2.61 pt above the (centre - delta) limit and 4.96-5.08 pt inside horizontally for all six -> PASS. (Label colour and font size, "small black font", are not part of S8.)

## 9. Not assessed, limits and change control

* **Not assessed by S8:** marker shape and size, label font size/colour/format, extra elements (title, legend, grid), figure position on the page, axis label placement beyond zone, tick direction (inward/outward).
* **Interpretations to review:** I1 (tick set includes 0 and 100), I2 (connecting line = ink between consecutive markers), I3 (above = above the data point), the two physical readings H_A/H_B of the dimensions, and the inherited tau = 1.5 px.
* **Limits:** one synthetic figure, six points; the 150 dpi PNG and integer-point XML resolve differences of about 1.5 px / 1 pt only; the reference passes all seven subcriteria with the margins quoted above, but no negative control exists for S8.5 (a drawn line) or
  S8.6 (hollow marker) because no such render has been produced; their FAIL branches are untested on real renders.
* **S3 (separate):** remains UNRESOLVED; its pass rule contains the unenumerated clause "shell-escape-only commands" (see `benchmark/pilot/LIMITATIONS.md`).
* **Change control:** nothing in this file may be edited after freezing. If the evaluator implementation cannot follow a rule, the affected subcriterion is UNRESOLVED and the issue is documented; the protocol is not silently adjusted. The evaluator implementation must record this file's sha256 in its output.
