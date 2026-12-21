# S6 / S7 robustness results (anonymous; generated, do not edit)

Rules: `synthetic_csv_S6_S7_execution_rules_v1.md` sha256 `0763ac3b2441bee5ea6b3943c9cd62b324af70993c233a2ed57c6908f43ec52a` (written before any candidate run). Image `texlive/texlive@sha256:3d914d7a71f700f1f77a6f4a4b357f05254218befd0e2c3fed14e872475f63c5`; command `pdflatex -no-shell-escape -halt-on-error -interaction=nonstopmode -file-line-error -recorder case.tex`. Tolerance 1.5 px (S5). No new thresholds.

Reference-only sanity gate (run before candidates): S6_reference_with_modified_csv: expected PASS, got PASS; S6_reference_with_original_csv_as_data: expected FAIL, got FAIL; S7_reference_csv_removed: expected PASS, got PASS; S7_hardcoded_variant_csv_removed: expected FAIL, got FAIL.

| | Candidate A | Candidate B |
|---|---|---|
| S6 | PASS | PASS |
| S7 | FAIL | FAIL |

## Candidate A

* **S6 PASS** (S4_on_modified_data=PASS; S5_on_modified_data=PASS; no_original_value_remains=PASS). Compile exit 0, passes 1, figure.tex hash `b92e89a0c0c276a7…`, CSV hash `9b9ee7156c7512ae…` (modified), recorder inputs ['./data/values.csv', './figure.tex', 'case.aux', 'case.tex', 'data/values.csv', 'figure.tex']. Non-tick numbers in the PDF [13.0, 19.0, 38.0, 56.0, 74.0, 91.0] = modified values [13, 19, 38, 56, 74, 91]; original values remaining []; 6 markers, max residual vs modified mapping 0.202 px vertical / 0.074 px horizontal (tol 1.5); diagnostic: against the ORIGINAL values the vertical residual would be 161.861 px.
* **S7 FAIL** (compilation succeeded without values.csv (hard-coded fallback or file not read)). Same sandbox/command, only `data/values.csv` removed (empty `data/`): exit code 0, PDF produced: True, TeX errors: none. Numeric text in the PDF: axis ticks only [0.0, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 20.0, 40.0, 60.0, 80.0, 100.0] (no data values, no original values); red markers in the render: 0. Mechanical source token counts (source not printed): `\IfFileExists` x1, `coordinates` x1.

## Candidate B

* **S6 PASS** (S4_on_modified_data=PASS; S5_on_modified_data=PASS; no_original_value_remains=PASS). Compile exit 0, passes 1, figure.tex hash `549ddd0c517fe3f2…`, CSV hash `9b9ee7156c7512ae…` (modified), recorder inputs ['./data/values.csv', './figure.tex', 'case.aux', 'case.tex', 'data/values.csv', 'figure.tex']. Non-tick numbers in the PDF [13.0, 19.0, 38.0, 56.0, 74.0, 91.0] = modified values [13, 19, 38, 56, 74, 91]; original values remaining []; 6 markers, max residual vs modified mapping 0.25 px vertical / 0.241 px horizontal (tol 1.5); diagnostic: against the ORIGINAL values the vertical residual would be 161.931 px.
* **S7 FAIL** (compilation succeeded without values.csv (hard-coded fallback or file not read)). Same sandbox/command, only `data/values.csv` removed (empty `data/`): exit code 0, PDF produced: True, TeX errors: none. Numeric text in the PDF: axis ticks only [0.0, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 20.0, 40.0, 60.0, 80.0, 100.0] (no data values, no original values); red markers in the render: 0. Mechanical source token counts (source not printed): `\IfFileExists` x1, `coordinates` x0.

## Interpretation limits

* S6 is satisfied by both with residuals < 0.3 px; it does not discriminate between them.
* S7 FAIL is the pre-declared rule 'compilation must fail with a table-read error naming values.csv'. Both compile silently to an axes-only figure (a file-existence guard is present in both sources); no hard-coded data values appear. Whether a silent guard should be penalised is a property of the criterion, not of this evaluation; the verdict is reported as the frozen criterion defines it.
* Both S7 renders were produced by the same compile procedure as S1; the figure.tex files were copied byte-for-byte; originals unchanged (hash-verified).
* Integrity: {'before': True, 'after': True, 'candidate_artifacts_unchanged': True, 'runs_cases_reference_package_unchanged': True, 'private_mapping_untouched_by_stat': True, 'mapping_json_opened': False}
