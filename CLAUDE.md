# CLAUDE.md: persistent project instructions

## Project
- **Benchmarking Scientific Figure Generation with External Data and Visual Assets**, UTN Nuremberg, course NLGAD.
- Researchers: Kushal Deb, Sidhartha Sankar Hazarika. Supervisor: Christian Greisinger.
- First progress report: **22 December 2026** (10 marks, 4 for research results). The remaining marking scheme, length, template,
  submission rules and code-sharing requirements are **not known**: ask, never assume. Long-term aim: a publishable benchmark.
- Goal: a benchmark for TikZ figure generation and reconstruction conditioned on external assets: visual, structured data,
  typeset content, definitions. Research questions: how models use assets; where they fail to compose them; robustness when assets change.
- Related work: TikZilla, AutomaTikZ, DeTikZify, TikZero, ChartMimic, VisCoder2, VFig. Do not describe a paper you have not read.

## Status (repository preparation 2026-12-21; research results through 2026-12-20)
Phases 1-6 done (upstream audit, `figdeps`, safe ingestion, sandboxed compilation and ablation, frozen synthetic pilot, real-world
sampling, preliminary anonymous Maneage evaluation). Read first: the handoffs in `docs/`, the current phase reports, and
`docs/report_prep/`. Preliminary Maneage judgments and the local append-only research log are excluded from Stage 1 until the
independent review is returned. Phase 1 review and later checkpoints: stop at researcher review points; no large-scale collection,
fine-tuning or FigTrace implementation without approval.

## Upstream
- TikZilla pinned at `edd9eaabf34f80c28304f44c0390d43e9532feba` in `external/TikZilla`: git-ignored, **never edited** (`python scripts/fetch_upstream.py`).
- Reuse by reading it or copying into `src/` with a provenance comment. Findings: `docs/upstream_audit.md`.

## Rules (non-negotiable)
- Never fabricate results; report only numbers from code that was run, with the command. Count and log failed samples.
- Never modify frozen artifacts (hash lists in the handoff); new work goes in new files. Never change a threshold or protocol after seeing results: mark UNRESOLVED; a new protocol version needs a new hash, a log entry and approval.
- **Anonymity:** never open `benchmark/real_world/maneage_v1/evaluation_private/` or any mapping file; compare mapping hashes only; do not print letter-keyed raw sizes/hashes; unblind only on the researchers' joint decision after all items are recorded. Candidate letters differ per experiment.
- Independent review: the reviewer does not receive prior judgments, the mapping, raw responses or results tables.
- Keep synthetic fixtures (`tests/fixtures/synthetic/`) apart from genuine data (`data/`, git-ignored).
- No GitHub repo, remote, push or publication without both researchers' explicit approval; never commit what is outside the approved allowlist (`results/git_proposal/`); `.gitattributes` `* -text` must be in place before the first commit.
- No LaTeX compilation outside the pinned Docker sandbox (no network, no shell escape); extract archives with path-traversal protection.
- No model inference, uploads, new downloads or scraping without approval; arXiv only via the documented route, at least 12 s between requests, stop on 429/403.
- Third-party material and model outputs are local use only until the licence review and provider-terms questions (U1-U7) are settled.
- Prefer a small working prototype; standard library unless a dependency clearly pays off.

## Collaboration workflow
- Branch per change, review by the other researcher, merge to `main`; no force-push.
- After the independent review, one signed, dated entry per session goes into the local append-only `docs/research_log.md`; keep both entries on future merge conflicts. Stage 1 deliberately excludes that file.
- Generated outputs are written to `results/` by scripts and never edited by hand. Tag upstream claims [exec], [static] or [read].
- Keep `README.md` status current; the report materials are rebuilt with `scripts/build_report_materials.py` only after review-sensitive work may be shared.

## Commands
```bash
python -B -m pytest -q -p no:cacheprovider      # 244 passed, 4 skipped
python -B scripts/freeze_s8_evaluator.py --verify
python scripts/fetch_upstream.py
python -B scripts/build_report_materials.py
python -B scripts/propose_git_allowlist.py 1|2   # dry run only
PYTHONPATH=src python -m figdeps FILE.tex [--base-dir DIR] [--root DIR]
```
Environment: Windows 11, Python 3.11.9, pytest, Docker Desktop, no host TeX. Pitfalls: call Docker from Python, not Git Bash (path mangling); never leave the shell inside a scratch directory (Windows lock); files may have CRLF, so compare bytes.

## Layout
`src/figdeps/` (detector, ingest, manifest, enhance, upstream_audit, cli); `scripts/`; `tests/`; `docs/` (handoffs, phase reports, `report_prep/`); `results/` (generated); `benchmark/pilot/` (frozen synthetic pilot, S8 validation); `benchmark/real_world/maneage_v1/` (protocol and prompts; private evaluation parts not in Stage 1); `data/`, `external/` (git-ignored).
