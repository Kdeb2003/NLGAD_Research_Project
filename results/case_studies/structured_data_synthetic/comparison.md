# Structured-data feasibility (Phase 4A): SYNTHETIC

**Synthetic experiment: original hand-written figure and invented numbers. NOT a real arXiv sample and NOT an LLM evaluation.**

Image `texlive/texlive@sha256:3d914d7a71f700f1f77a6f4a4b357f05254218befd0e2c3fed14e872475f63c5`; `pdflatex -no-shell-escape -halt-on-error -interaction=nonstopmode -file-line-error -recorder case.tex`. Source `case.tex` sha256 `a0be15631e5a` is identical in all conditions: `True`.

- original y = [12, 35, 28, 61, 47, 83]
- modified y = [74, 19, 56, 13, 91, 38]

| | c1_original | c2_missing_csv | c3_modified |
|---|---|---|---|
| CSV present | yes | **no** | yes |
| passes (exit) | 1 (0) | 1 (1) | 1 (0) |
| compiled | yes | **no** | yes |
| outcome class | success | expected_missing_csv_failure | success |
| first error | - | `./case.tex:13: Package pgfplots Error: Could not read table file 'data/values.c` | - |
| runtime (s) | 1.66 | 1.4 | 1.44 |
| CSV opened (recorder) | True | False | True |
| labels in PDF == CSV | True | n/a | True |
| PNG sha256 (12) | 0b19766dcb43 | - | ebc824de5414 |

Geometry check (marker pixels vs mapping calibrated on c1):

```json
{
  "method": "red marker centroids in the 150 dpi PNG; linear fit y_px = a + b*value on c1; c3 residuals vs that fit",
  "markers_found": {
    "c1": 6,
    "c3": 6
  },
  "slope_px_per_unit": -2.6108,
  "intercept_px": 534.191,
  "c1_fit_max_residual_px": 0.121,
  "c3_max_residual_px": 0.202,
  "c3_vs_original_prediction_max_px": 161.861,
  "x_positions_equal_px": true,
  "c3_marker_y_px": [
    341.0,
    484.5,
    387.95,
    500.05,
    296.6,
    434.92
  ],
  "c3_predicted_y_px": [
    340.99,
    484.59,
    387.98,
    500.25,
    296.61,
    434.98
  ],
  "tolerance_px": 1.5,
  "c3_matches_modified_values": true,
  "c3_would_NOT_match_original_values": true
}
```

- PNG c1 != c3: `True`
- hypothesis (c1 ok, c2 fails on values.csv, c3 ok with labels AND marker positions following the modified data): `True`
