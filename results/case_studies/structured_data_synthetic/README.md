# SYNTHETIC structured-data experiment

Everything here is synthetic: an original hand-written PGFPlots figure and invented numbers. It is not a real arXiv sample and not an LLM evaluation. Regenerate with `python scripts/structured_synth.py`.

- `case.tex`: the single source, identical in all conditions (reads `data/values.csv`)
- `data/original_values.csv`, `data/modified_values.csv`: the two datasets (staged as `data/values.csv`)
- `c1_original/`, `c2_missing_csv/`, `c3_modified/`: logs, recorder files, PDF/PNG/text, `condition.json`
- `comparison.md/json`: results
