# Benchmarking Scientific Figure Generation with External Data and Visual Assets

UTN Nuremberg, NLGAD course project. Researchers: Kushal Deb, Sidhartha Sankar Hazarika. Supervisor: Christian Greisinger.
**Private working repository. Contains no redistribution rights for third-party material; do not publish or share outside the team.**

Goal: a benchmark for TikZ/PGFPlots figure generation and reconstruction **conditioned on external assets**: (1) visual assets, (2) structured data, (3) typeset content, (4) definitions. Research questions: how models use external assets, where they fail to compose them, and how robust they are when assets change. The data side extends the [TikZilla](https://github.com/NL2G/TikZilla) pipeline, which currently strips these dependencies.

## Status (repository preparation updated 2026-12-21; research results through 2026-12-20; first progress report due 2026-12-22)
Prototype and pilot stage. Nothing here is a benchmark result yet.
- **Upstream audit** of TikZilla at `edd9eaab`: [docs/upstream_audit.md](docs/upstream_audit.md).
- **Pipeline** (`src/figdeps/`): dependency detector, safe archive ingestion, manifests, enhanced extractor; sandboxed compilation (pinned TeX Live image, no network, no shell escape) and one-file-at-a-time ablation. 244 tests pass (4 skipped: symlink privilege). The tests check software correctness, **not detector accuracy** (unmeasured).
- **Observed extraction yield** on three small samples (5 local archives, 20 random-strata archives, 20 known-TikZ archives): 5 of 176, 1 of 187 and 4 of 176 distinct figures with a direct file dependency. This is the behaviour of a heuristic detector on these samples, not prevalence in arXiv.
- **Ablation:** 18 single-file removals on 6 figures: 17 fatal errors, 1 silent degradation.
- **Synthetic pilot** (frozen): 2 models x 1 sample x 1 synthetic case; no ranking or score.
- **Real-world Maneage evaluation:** preliminary, anonymous, n = 2; second independent review pending. No model comparison is claimed.
Details: handoffs in `docs/`, phase reports, and generated tables in `results/report_materials/`. Preliminary Maneage judgments remain outside the Stage 1 collaboration snapshot.

## Quick start
Python >= 3.10 (3.11.9 used), standard library only; `pytest` for tests; Docker for compilation. No local TeX needed.
```bash
python scripts/fetch_upstream.py          # pinned TikZilla clone into external/ (git-ignored, never edited)
python -m pytest -q                       # 244 passed, 4 skipped
python -B scripts/freeze_s8_evaluator.py --verify          # frozen S8 evaluator hashes
PYTHONPATH=src python -m figdeps FILE.tex [--base-dir DIR] [--root DIR]
python -B scripts/build_report_materials.py                # regenerate results/report_materials/
```
PowerShell: `$env:PYTHONPATH="src"`.

## Layout
```
src/figdeps/      detector, ingest, manifest, enhance, upstream_audit, cli
scripts/          entry points per phase (build_*, compile_*, stage*, evaluate_*, ...)
tests/            tests + tests/fixtures/synthetic (hand-written, NOT arXiv data)
docs/             handoffs, phase reports, upstream_audit.md, report_prep/
results/          generated outputs (never hand-edited): inventory, stage0/1/1b, case_studies, report_materials
benchmark/pilot/  frozen synthetic pilot + S8 evaluator validation
benchmark/real_world/maneage_v1/   protocol and prompt materials; private evaluation parts are NOT in Stage 1
data/, external/  git-ignored: raw archives and the upstream clone
```

## Working together (two researchers)
- **Not in the repository:** private evaluation material (`evaluation_private/`), model-labelled raw responses, raw archives (`data/`), third-party assets and renders, credentials. The approved snapshot must exactly match the Stage 1 allowlist in `results/git_proposal/`.
- **Frozen artifacts** (hashes in the handoff) are never edited; new work goes into new files. `.gitattributes` keeps all files byte-exact (`* -text`) so hashes survive clone and checkout.
- **Independent review:** the reviewer does not see the other researcher's judgments before returning their sheet; the mapping is opened only by a joint decision to unblind.
- **Log:** after the independent review, every session appends a dated, signed entry to the local `docs/research_log.md`; old entries are never edited. Resolve future log merge conflicts by keeping both entries.
- **Changes** go on a branch and are reviewed by the other researcher before merging into `main`; no force-push, no history rewriting.
- **Rules:** never fabricate results; count and log failed samples; no LaTeX compilation outside the pinned sandbox; no model inference or new downloads without both researchers' approval and the supervisor's rules.

## Licences and terms
Paper-level licences were checked for the papers used (CC BY 4.0, CC BY-SA 4.0, or the arXiv non-exclusive licence); asset-level licences and provider terms (U1-U7 in the handoff) are unresolved. See `results/report_materials/licensing_flags.md`. This private repository grants no redistribution rights; see `NOTICE`.
