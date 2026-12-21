# Pilot benchmark (Phase 5A): 3 cases, no model run yet

Task for a model: given a natural-language prompt, a fixed LaTeX harness and a set of PERMITTED external input files, write
`figure.tex` that compiles to the described figure. Nothing has been run through an LLM; this folder only prepares the benchmark.

| case | sample type | external inputs |
|---|---|---|
| `clima` | **real publication** (AutomaTikZ arXiv:2310.00367v2, Fig. 1) | 3 reusable TikZ sub-figure sources (permitted inputs, not model output), 3 vector PDF icons, the paper's style file (definitions), caption text |
| `maneage` | **real publication** (Maneage arXiv:2006.03018v3, left plot of Fig. datalineage) | the original data file (31 rows x 3 columns, CC BY-SA 4.0) |
| `synthetic_csv` | **SYNTHETIC** (invented numbers, original figure) | one CSV |

## Layout and the separation rule
* `cases/<id>/` is everything a model may see: `prompt.md`, `case.json` (rules, loaded packages), `harness/case.tex`, `inputs/`, `inputs_manifest.json`.
* `reference/<id>/` is evaluator-only and must never be shown to a model: target source `figure.tex`, `reference.pdf/png`, logs/recorder
  files of the reference compile, `evaluation.json` (case-specific criteria), provenance and hashes; synthetic case also the held-out modified CSV.
* Leakage checks (run by `scripts/build_pilot_benchmark.py`, recorded in `benchmark_manifest.json`): no target-source line of >= 25 characters
  and no case-specific code token appears in anything under `cases/<id>/` except the declared permitted inputs, and the target source is not in `inputs/`.
* Solvability check: each reference solution was compiled under its harness with ONLY the permitted inputs in the pinned Docker sandbox
  (`reference_compile.json`: recorder inputs vs permitted set).

## Evaluation
Criteria per case are in `reference/<id>/evaluation.json`, each marked automatic / rubric / report-only and whether it is implementable with
existing code or still to be written. Results are reported per criterion; no aggregate score and no statistical claim for 3 cases.

## Caveats
* Contains third-party material (AutomaTikZ icons/style/sub-figures, Maneage data). Licences: Maneage data CC BY-SA 4.0 (file header); AutomaTikZ
  materials not checked. Local use only; do not publish this folder without checking licences.
* The CLiMA left-column text is given as an input file (typeset text asset), so the prompt does not paste it.
* Evaluation scripts for several criteria (geometry for Maneage, image similarity, rubric judging) are specified but not implemented.
