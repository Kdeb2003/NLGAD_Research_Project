# Synthetic fixtures (NOT genuine arXiv data)

Every file under this directory was **hand-written for testing** during Phase 1 (2026-12-18).
None of it comes from arXiv, GitHub, TeX.SE or the DaTikZ datasets, and it must never be mixed
into or reported as genuine data.

- `project_a/` is a miniature LaTeX project used to test path resolution (found / missing /
  extension inference / `\graphicspath` / case sensitivity / paths outside the root / nested `\input`).
  Asset files (`*.png`, `*.pdf`, `*.jpg`) are **placeholder text files**, not real images:
  only their existence matters for the tests. The project is not meant to be compiled.
- `rem_ext_cases.tex` holds labelled snippets (`%% CASE <id>: <description>`) used by
  `scripts/audit_upstream.py` and `tests/test_upstream_audit.py` to measure what TikZilla's
  `REM_EXT` regexes remove.
- `preamble_case.tex` is a synthetic preamble used to trace which definitions TikZilla's
  `extract_preamble` keeps.
