# S8 evaluator validation (synthetic_csv pilot)

**Everything under `controls/` is SYNTHETIC: deliberately defective variants of the REFERENCE source (`benchmark/pilot/reference/synthetic_csv/figure.tex`).
No candidate code, render or result was used to build or validate anything here.** Do not mix these files with candidate or evaluation-package data.

Purpose: show that `scripts/evaluate_synthetic_s8.py` (implementing the frozen `synthetic_csv_S8_protocol_v1`, sha256 `7ba0f774…dc0f`) separates the reference from
defective renders, **before** any candidate is scored.

| file | content |
|---|---|
| `controls_spec.json` (+ `controls_spec.sha256`) | 24 controls: edit(s) to the reference source, expected verdict per subcriterion, rationale derived from the protocol text. **Pre-registered**: written before the evaluator existed. `revisions` lists the two control-construction repairs (the intended defect was not realised); expected verdicts were never changed. |
| `controls_spec_rev1_superseded.json` | spec version 2 of 3 (superseded by the final `controls_spec.json`; kept for transparency; version 1 is identified only by its hash in `revisions`) |
| `controls/<id>/` | `figure.tex`, `figure.diff` (vs reference), harness `case.tex`, `data/values.csv`, compile logs, `case.pdf`, `case.png` (150 dpi), `case.xml` (Ghostscript txtwrite), `build.json`, `s8_result.json` (evaluator output) |
| `controls_build_summary.json` | compile status/PNG hash of every control |
| `reference_result/` | evaluator output on the original reference (`s8_result.json`, `reference.xml`) |
| `validation_results.json`, `validation_report.md` | final machine-readable / generated human-readable results |
| `validation_results_run1_superseded.json` | the first validation run (23/24 controls matched; the mismatch was a control-construction fault, see `revisions`) |
| `S8_EVALUATOR_HASHES.json` | freeze record: sha256 of the evaluator, scripts, tests, spec, results and every preserved control file |

Reproduce (needs Docker + the pinned TeX Live image; ~3 minutes; nothing is downloaded):
```bash
python scripts/build_s8_negative_controls.py     # compile the 24 controls in the sandbox
python scripts/validate_s8_evaluator.py          # evaluate reference + controls, compare with the pre-registered expectations
python scripts/freeze_s8_evaluator.py --verify   # check the frozen hashes
python -m pytest tests/test_s8_evaluator.py      # 52 unit tests of the pure functions
```
PDF files embed timestamps, so a rebuild changes `case.pdf` hashes (PNG hashes are stable); `--verify` is meant for the preserved files, not for a rebuild.

Protocol deficiencies and ambiguities found while validating are in `docs/research_log.md` (entry "S8 evaluator implemented and validated") and summarised in `validation_report.md`.
