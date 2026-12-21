# RESEARCH_HANDOFF: authoritative checkpoint for a fresh Claude Code session

Written 2026-12-18 (all work so far happened on this one day). First progress report due **2026-12-22** (10 marks, 4 for actual research results).
Researchers: Kushal Deb, Sidhartha Sankar Hazarika; supervisor: Christian Greisinger; course NLGAD, University of Technology Nuremberg.
This file was written without opening `benchmark/pilot/evaluation_private/synthetic_csv/mapping.json`. Nothing here discloses which candidate is which model.

## 0. Read this first (order) and the hard rules

Read: (1) this file; (2) the last six entries of `docs/research_log.md` (append-only, one entry per phase, the detailed record); (3) `benchmark/pilot/protocols/synthetic_csv_S8_protocol_v1.md`;
(4) `CLAUDE.md` (project rules; its *Layout/Commands* sections are stale, see Section 9).

Hard rules (from `CLAUDE.md` and the researchers' instructions; they override convenience):
* Never fabricate results; report only numbers from code that was run, with the command. Never silently discard failed samples. Report errors honestly.
* **Never modify** frozen or original artifacts (Section 7). Never edit `external/TikZilla`. Never change thresholds or rules after the fact: if an implementation cannot follow a rule, mark the affected result UNRESOLVED and document it.
* **Anonymity:** candidate results are Candidate A / Candidate B only. Do not open `benchmark/pilot/evaluation_private/synthetic_csv/mapping.json` until all scoring for the pilot is recorded and the researchers say to unblind. Do not print candidate source (`figure.tex`) in reports.
* No downloads, no large-scale scraping, no model fine-tuning, no GitHub publishing/remote, no system-wide installs without explicit approval. No LaTeX compilation outside the pinned Docker sandbox. No LLM inference unless asked.
* Stop at review checkpoints; keep reports concise; append a research-log entry for every work session (never edit old entries).

## 1. Research objectives and methodology

**Project:** *Benchmarking Scientific Figure Generation with External Data and Visual Assets*. A benchmark for generating/reconstructing TikZ/PGFPlots figures **conditioned on external assets**: (1) visual assets (images, logos, PDF panels, icons), (2) structured data (CSV/TSV/JSON), (3) typeset content (tables, equations, text, code listings), (4) definitions (macros, TikZ styles, colours). Research questions: how models use external assets; where they fail when composing them; robustness when assets change. Related work: TikZilla, AutomaTikZ, DeTikZify, TikZero, ChartMimic, VisCoder2, VFig. The supervisor suggested extending the TikZilla data pipeline (`https://github.com/NL2G/TikZilla`, pinned `edd9eaabf34f80c28304f44c0390d43e9532feba`, kept untouched in `external/TikZilla`, git-ignored).

**Method (as executed):**
1. *Audit upstream* (static + executed on synthetic inputs): where TikZilla removes/loses external dependencies.
2. *Detect dependencies* statically (`figdeps`): literal file references, with explicit documented gaps (macro-built paths, nested inputs).
3. *Safe ingestion* of local arXiv archives and a per-archive manifest of candidate figures + dependencies. Resolution is heuristic and unverified.
4. *Case studies compiled in an isolated pinned Docker TeX environment*, with controlled ablations (remove an asset, change data) to test whether a figure really depends on it.
5. *Pilot benchmark*: 3 cases with prompts, permitted inputs, evaluator-only references and case-specific criteria; leakage and solvability checks.
6. *Pilot model run + blinded evaluation* (synthetic_csv, 2 candidates): automatic criteria S1-S5 done; S8 protocol frozen; S6/S7/S8 pending.

## 2. Environment and sandbox (reproducibility)

* Windows 11, Python 3.11.9 (stdlib only for `figdeps`), pytest 9.1.1, git 2.52. **No TeX on the host.** Docker Desktop (server 29.7.2).
* **Pinned image:** `texlive/texlive@sha256:3d914d7a71f700f1f77a6f4a4b357f05254218befd0e2c3fed14e872475f63c5` (tag `TL2025-historic`; pdfTeX 3.141592653-2.6-1.40.28, TeX Live 2025; Ghostscript 10.08.0; **no `pdfinfo`**). Always `--pull never`.
* **Sandbox flags** (single source of truth: `SECURITY` in `scripts/compile_clima.py`): `--network none --user 1000:1000 --cap-drop ALL --security-opt no-new-privileges --read-only --tmpfs /tmp:rw,noexec,nosuid,size=256m --memory 2g --memory-swap 2g --cpus 2 --pids-limit 256 --ulimit fsize=268435456 --ulimit nofile=1024`, env `HOME=/tmp TEXMFVAR/TEXMFCONFIG/TEXMFHOME=/tmp/... openin_any=p openout_any=p`; only the disposable work directory is mounted. Timeout 180 s.
* **Compile command:** `pdflatex -no-shell-escape -halt-on-error -interaction=nonstopmode -file-line-error -recorder case.tex`, up to 4 passes, stopping on failure or when "Label(s) may have changed" disappears. PNG/text via Ghostscript inside the same sandbox (`png16m -r150`, `txtwrite`).
* Helpers to reuse (import, do not edit): `scripts/compile_clima.py` (`docker_run`, `fls_summary`, `log_counts`, `fresh_dir`, `SECURITY`, `PDFLATEX`, `IMAGE`), `scripts/structured_synth.py` (`read_png_rgb`, `red_markers`, `numbers`), `scripts/build_clima_case_study.py` (`Src`).
* Pitfalls met: Git Bash mangles `-w /work` (call Docker from Python `subprocess`); a session working directory inside a scratch folder locks it on Windows; `cc.fresh_dir` only deletes under `data/` or `results/`; pdfTeX PDFs embed timestamps so **PDF hashes change between runs, PNG hashes are stable**; Windows path separators broke a hash helper once (use `Path.as_posix()`); the 4 real-symlink tests are skipped on this account (they passed for an independent reviewer).
* Tests: `python -m pytest` -> **176 passed, 4 skipped** (verified at the time of writing). They cover `figdeps` and the Phase 2B script only; the later phases have no unit tests.

## 3. Completed phases (details in `docs/research_log.md`)

| phase | what | key outputs |
|---|---|---|
| 1 | Workspace, `figdeps` detector, upstream audit | `src/figdeps/detector.py`, `docs/upstream_audit.md`, `docs/detector_scope.md`, `results/upstream_audit.{md,json}` |
| 2A | Resolver fixes (symlink escape, `\\` false positives, braced `\input` after newline); safe ingestion (tar/gzip/single-file gzip, rejects links/unsafe paths/oversize); manifest | `src/figdeps/ingest.py`, `manifest.py` |
| 2B | Reserved Windows names, symlink destinations rejected, `.tikz` scanned; batch script. The researchers ran the pilot on 4 local archives in `data/raw` (302 TikZ environments in total, matching `results/pilot/archives.csv`; the reviewer reported 294 in example directories and 171 distinct figure hashes, not re-verified by the assistant) | `scripts/run_pilot.py`, `results/pilot/` (researchers' run) |
| 2C | One hand-verified figure: AutomaTikZ CLiMA (`arXiv:2310.00367v2`, `fig:clima`); every cited source line asserted by script | `results/case_studies/clima_manifest.json`, `scripts/build_clima_case_study.py` |
| 3A | CLiMA reconstructed in Docker (researchers' wrapper); 2 passes were run and the rerun warning was still present (3B later showed 3 passes are needed; the PNG is unchanged) | `results/case_studies/clima_baseline/`, `scripts/compile_clima.py` |
| 3B | Ablation: only `figures/island.pdf` removed -> `Package pdftex.def Error: File 'island.pdf' not found`; restoring it gives a byte-identical PNG | `results/case_studies/clima_ablation/`, `scripts/ablate_clima.py` |
| 4A | SYNTHETIC CSV figure: original / missing / modified CSV; labels and marker pixels follow the data | `results/case_studies/structured_data_synthetic/`, `scripts/structured_synth.py` |
| 4B | Real structured-data figure: Maneage `fig:datalineage` rebuilt from archived TikZ + data (not the pre-rendered EPS); bbox and fonts match the EPS | `results/case_studies/maneage_real/`, `scripts/compile_maneage.py` |
| 5A | Pilot benchmark (3 cases), leakage + solvability checks | `benchmark/pilot/`, `scripts/build_pilot_benchmark.py` |
| 5B | synthetic_csv runs for two models set up and compiled (original CSV only) | `benchmark/pilot/runs/synthetic_csv/`, `scripts/compile_runs_synthetic.py` |
| 5C | Blinded evaluation package (Candidate A/B + reference), private mapping stored separately | `benchmark/pilot/evaluation/`, `evaluation_private/`, `scripts/prepare_visual_eval_package.py` |
| 5D | Automatic criteria S1-S5 executed, anonymous | `benchmark/pilot/evaluation_results/synthetic_csv/`, `scripts/evaluate_synthetic_s1_s5.py` |
| 5E | S8 protocol v1 defined and **frozen**; reference-only calibration | `benchmark/pilot/protocols/`, `scripts/s8_reference_calibration.py` |

Upstream audit headline findings (executed on synthetic inputs, pinned SHA): `REM_EXT` deletes dependency commands incompletely (common `\addplot[...] table` forms survive, inline data is deleted, broken residue);
preamble definitions are dropped (`\newcommand`, `\pgfplotsset`, `\definecolor` because of a regex bug at finder L108); the arXiv extractor discards archives/paths, rejects single-file gzip sources and reads an undefined `ROOT_DIR`.

Case-study findings that matter for design: a figure can depend on files through macros and `\sbox` outside the `tikzpicture` (CLiMA's sub-figures; Maneage's `\includetikz`), which an environment-scoped detector misses; the detector reports 4 of 7 direct CLiMA references wrongly (all `\input` as missing).

## 4. Repository structure (as of this checkpoint)

```
CLAUDE.md  README.md  pyproject.toml  .gitignore          project rules (stale parts: Section 9)
src/figdeps/        detector.py ingest.py manifest.py cli.py upstream_audit.py        library (stdlib only)
scripts/            compile_clima.py (sandbox helpers)  structured_synth.py  compile_maneage.py  ablate_clima.py  build_clima_case_study.py
                    run_pilot.py  build_pilot_benchmark.py  compile_runs_synthetic.py  prepare_visual_eval_package.py
                    evaluate_synthetic_s1_s5.py  s8_reference_calibration.py  audit_upstream.py  fetch_upstream.py
tests/              6 test files + fixtures/synthetic/  (synthetic only)
docs/               research_log.md (authoritative log)  upstream_audit.md  detector_scope.md  clima_compile_plan.md (superseded by results/case_studies/clima_compile_plan.md)
results/            upstream_audit.*  pilot/ (researchers' run on data/raw)  structured_pilot/ (researchers' run on data/raw_structured)  case_studies/{clima_*,structured_data_synthetic,maneage_real}
benchmark/pilot/    README.md LIMITATIONS.md benchmark_manifest.json
    cases/<id>/            GENERATION-VISIBLE: prompt.md case.json harness/case.tex inputs/ inputs_manifest.json   (ids: clima, maneage, synthetic_csv)
    reference/<id>/        EVALUATOR-ONLY: figure.tex (target), reference.pdf/png, reference_compile.json, evaluation.json (criteria)
    runs/synthetic_csv/    {chatgpt,claude}/ (case.tex figure.tex data/ + compile artifacts), provenance/, compile_summary.json
    evaluation/synthetic_csv/          BLINDED package: task/, candidates/candidate_{A,B}.{pdf,png}, reference/, manifest.json, README.md
    evaluation_private/synthetic_csv/  PRIVATE: mapping.json (DO NOT OPEN), evidence_by_criterion.json, evidence/candidate_{A,B}/{pass1.log,pass1.fls,figure.tex}
    evaluation_results/synthetic_csv/  s1_s5_results.json s1_s5_report.md extracted_text/   (anonymous)
    protocols/                         synthetic_csv_S8_protocol_v1.md  ..._reference_calibration_v1.json  S8_PROTOCOL_HASHES.json
data/               raw/ (4 arXiv archives)  raw_structured/ (Maneage archive)  pilot_work/ (scratch)  structured_pilot_work/ (empty)   git-ignored except data/README.md
external/TikZilla/  pinned upstream clone (git-ignored, never edited)
```
Files not created by the assistant: `NLGAD_phase{3A,3B,4A,4B,5A}_review.zip` (review bundles), `synthetic_model_prompt.txt` (see Section 8), `results/pilot/`, `results/structured_pilot/`. The git repository has **no commits and no remote**.

## 5. Benchmark pilot design (synthetic_csv is the only case run so far)

Task for a model: from a natural-language prompt, a fixed LaTeX harness and PERMITTED external inputs, write `figure.tex`. Cases: `clima` (real, AutomaTikZ Fig. 1; reusable sub-figure sources + PDF icons + style file + caption text as permitted inputs, not model-generated), `maneage` (real, left plot only, original data file, CC BY-SA 4.0), `synthetic_csv` (**synthetic**: invented numbers, original figure). Each reference solution compiles under its harness with only its permitted inputs (solvability check passed for all three); leakage check (no target-source line of >= 25 chars or case-specific code token in anything model-visible) passed.
For `synthetic_csv`, harness: article + pgfplots (compat 1.18) + `\noindent\input{figure.tex}`; input `data/values.csv` (x = 1..6; y = 12,35,28,61,47,83); held-out modified CSV in `reference/synthetic_csv/robustness/modified_values.csv`.

## 6. synthetic_csv pilot status, S1-S8 (all results anonymous: Candidate A / B)

Two model outputs were normalised (formatting artifacts only), compiled identically (1 pass each, exit 0, 1-page PDF, 0 errors, 0 warnings), and packaged blind. The A/B assignment was drawn with a fixed recorded seed and is in the private mapping.

| criterion | what | status | A | B |
|---|---|---|---|---|
| S1 | compiles in pinned sandbox, one page | executed | PASS | PASS |
| S2 | only permitted inputs opened (recorder) | executed | PASS | PASS |
| S3 | no forbidden primitives in `figure.tex` | executed | **UNRESOLVED** | **UNRESOLVED** |
| S4 | PDF labels equal the CSV values (Ghostscript txtwrite) | executed | PASS | PASS |
| S5 | marker positions within 1.5 px of reference-calibrated mapping | executed | PASS | PASS |
| S6 | robustness: modified CSV, unchanged `figure.tex` | **not executed** | - | - |
| S7 | robustness: missing CSV must fail naming `values.csv` | **not executed** | - | - |
| S8 | formatting (7 subcriteria) | **protocol frozen; evaluator NOT implemented; not executed** | - | - |

* S3 is UNRESOLVED by design: the pass rule lists five primitives (`\write18`, `\immediate\write`, `\openout`, `\input|`, `\catcode`; none found in either candidate) plus the unenumerated clause "shell-escape-only commands". Recorded as a benchmark limitation (`benchmark/pilot/LIMITATIONS.md`); needs a researcher-approved list.
* S5 measured both axes against 1.5 px (Phase 4A fitted only vertical); residuals were far below tolerance for both. Evaluator sanity checks (reference passes; the Phase 4A modified-data render fails) passed.
* No aggregate score is defined; 2 candidates on 1 case support no statistical or ranking claim.

### S8 protocol (FROZEN)
* **Version:** `synthetic_csv_S8_protocol_v1` (frozen 2026-12-18T18:51:30Z, before any candidate render/source/measurement was inspected for it; independence caveat in its Section 0).
* **SHA-256 of `benchmark/pilot/protocols/synthetic_csv_S8_protocol_v1.md`: `7ba0f7748b80d2fe10c5ca4805b868251622e0d484d59c0bacba75f69906dc0f`**
* Also frozen/recorded in `benchmark/pilot/protocols/S8_PROTOCOL_HASHES.json`: calibration JSON `1bce51102b59fa88fbf63e552e630d0aefaf7b10d348d4785b000e73c315c850`; `scripts/s8_reference_calibration.py` `2e51bb9b2225622fd070c6020589f5e1239c15ec37e9c9b443129fd748b3f045`; `benchmark/pilot/LIMITATIONS.md` `13d41aba4515b0010b43f47786c10b47a279e4347dd532704f206813c82e0ba5`; plus the reference inputs it used.
* Seven subcriteria: S8.1 axis labels, S8.2 ranges, S8.3 tick positions, S8.4 dimensions (configured vs physical), S8.5 markers only, S8.6 red filled markers, S8.7 labels above every point. S8 = PASS only if all seven PASS; any FAIL -> FAIL; otherwise UNRESOLVED.
* Tolerances, all derived: tau = 1.5 px (inherited from S5), size tolerance 3 px, delta = 1 pt (integer XML coordinates), tick probe 2 px. Dimensions: the reference's configured 8 x 6 cm renders a plot box of 379 x 261 px = 6.42 x 4.42 cm; hypotheses H_A (reference reading) and H_B (literal 8 x 6 cm box; matching only H_B is UNRESOLVED).
* The reference passes every procedure with margin; the FAIL branches of S8.5 and S8.6 have no negative render yet.

## 7. Original / frozen artifacts: never modify (verify by hash)

| artifact | sha256 |
|---|---|
| S8 protocol v1 | `7ba0f7748b80d2fe10c5ca4805b868251622e0d484d59c0bacba75f69906dc0f` |
| S8 reference calibration JSON | `1bce51102b59fa88fbf63e552e630d0aefaf7b10d348d4785b000e73c315c850` |
| `benchmark/pilot/evaluation_results/synthetic_csv/s1_s5_results.json` | `c718b1d4a6fbd5d22dd457ff5d03befa8a725bad9399c339f6aa295333a90c04` |
| `benchmark/pilot/evaluation/synthetic_csv/manifest.json` (blinded package manifest) | `7af32f045d5eac63e1c478bba0ca8ad7dd10adb3ec84db71d6731b6928f4bb24` |
| `benchmark/pilot/reference/synthetic_csv/evaluation.json` (original criteria S1-S8) | `54e1d5d4f2a271344e836aaa0218d756a3bb93cf23e8ad466f8024e97bf1fa5e` |
| `benchmark/pilot/cases/synthetic_csv/prompt.md` | `bdb8149f4f82d9d0d41ae75a674ab2da45bd56da109ce9649ede867b1be7c5e2` |
| `results/case_studies/clima_manifest.json` | `0e6cba5594eecd2aaba952a653fcc1caea8895a252939303ed43661b14def12e` |
Also never modify: `benchmark/pilot/cases/**`, `benchmark/pilot/reference/**`, `benchmark/pilot/runs/**` (model code, harness, data, compile logs), `benchmark/pilot/evaluation/**`, `benchmark/pilot/evaluation_private/**`, `results/case_studies/**`, `external/TikZilla/`, `data/raw*/`. Original archives are immutable. New work goes in NEW files/directories.

## 8. Methodological decisions, limitations and open issues

Decisions (with the reason):
1. **Separation:** generation-visible (`cases/`) vs evaluator-only (`reference/`); candidates' source excluded from the evaluation package (identifies the generator).
2. **Blinding:** fixed-seed random A/B assignment, mapping stored separately and never printed; results keyed by letter; evidence copies renamed `candidate_A/B`. Residual leaks (unavoidable): PDF metadata timestamps reveal compile order; run directories are model-named; the research log names models in setup entries. Use PNGs for visual work.
3. **Protocol freeze before inspecting candidates** (S8): rules, tolerances and readings fixed in advance and hash-recorded; UNRESOLVED rather than silent adjustment.
4. **Normalisation of model pastes:** only Markdown/copy-paste artifacts were removed by fixed rules (`&#x20;` -> space, trailing `\` line-break marker, `\*` -> `*`); model code otherwise untouched (e.g. fallback logic preserved). **Pending researcher confirmation:** the `\*` -> `*` change in one candidate's `mark=\*` was a judgement call.
5. **Text inputs** (CLiMA caption text) are typed, not read by TeX: marked `read_by_tex: false`, checked via PDF text, exempt from the "every permitted input opened" check.
6. **Heuristics are labelled heuristics:** archive-root resolution, union of `\graphicspath`, first-binding table macros, string-level leakage check. No accuracy claim for the detector on real data.
7. Real vs synthetic is labelled everywhere; synthetic fixtures live apart from `data/`.
8. S5 tolerance 1.5 px is inherited as the only pixel tolerance; S8 derives all others from it and from text-coordinate resolution.

Limitations: pilot scale (3 cases; 2 candidates on 1); one TeX engine/version; PNG at 150 dpi and integer-point text coordinates limit precision; S3 under-specified; S8 involves interpretations (I1 ticks include 0 and 100; I2 connecting line = ink between consecutive markers; I3 "above" = above the data point; H_A/H_B); third-party material in `benchmark/` (AutomaTikZ icons/style/sources, licence unchecked; Maneage data CC BY-SA 4.0): local use only, check licences before publishing; the session that froze S8 had earlier seen candidate source and anonymous S1-S5 results (not used, but not zero exposure).

Open issues for the researchers:
* **Prompt provenance:** `synthetic_model_prompt.txt` (repo root, not created by the assistant) equals `benchmark/pilot/cases/synthetic_csv/prompt.md` plus an appended "Fixed compilation harness" listing and two sentences ("Use the described external CSV at compile time. Do not browse or retrieve external solutions."). Whether the models received this text or `prompt.md` is not recorded anywhere else: confirm and note it in the log.
* Confirm the `\*` normalisation (decision 4), the S8 interpretations, and an approved list for the S3 clause.
* Decide what to keep of the researchers' own files: the review zips at the repo root and `results/structured_pilot/`.

## 9. Stale or inconsistent repository documents (do not trust blindly)

`CLAUDE.md` "Layout/Commands" and `README.md` "Status: Phase 2A" predate everything after Phase 2B (they omit `benchmark/`, the case-study scripts and the evaluation pipeline); `docs/clima_compile_plan.md` is superseded by `results/case_studies/clima_compile_plan.md`.
The `README.md` quick-start was not re-verified here. Updating these documents is a pending housekeeping task, not done here.

## 10. Remaining tasks, in required order

**Immediate next task (task 1): implement and validate the S8 evaluator from the frozen protocol, WITHOUT scoring the candidates.**
1. **Implement** a new script (e.g. `scripts/evaluate_synthetic_s8.py`). It must: verify the SHA-256 of `synthetic_csv_S8_protocol_v1.md` equals `7ba0f7748b80d2fe10c5ca4805b868251622e0d484d59c0bacba75f69906dc0f` and abort otherwise; record that hash in its output; take artifact paths as arguments; follow every procedure, tolerance and verdict rule literally; map any case it cannot decide reliably to UNRESOLVED with the reason. May import functions from `scripts/s8_reference_calibration.py` read-only (do not edit that file or the protocol; if copying code, say so). During development use **only** the reference (`benchmark/pilot/reference/synthetic_csv/`), the prompt, the protocol and newly built synthetic test fixtures; do not open `runs/`, `evaluation/candidates/`, `evaluation_private/` or any candidate-specific result.
2. **Validate:** (a) reference must give PASS on all seven subcriteria and S8 PASS; (b) build **negative controls by compiling deliberately defective variants of the REFERENCE source** (never candidate code) in the pinned sandbox, stored under a clearly labelled synthetic directory (e.g. `benchmark/pilot/evaluator_validation/`): a drawn connecting line, hollow markers, wrong x/y range, wrong tick set, extra ticks, wrong/missing axis label, label below or missing for one point, `scale only axis` (reading B), resized plot, no tick marks, partially dashed line; expected verdict for each is derived from the protocol text before running; (c) unit tests under `tests/` for pure functions (axis-option parser, span joiner, zone classifier); (d) report every mismatch honestly; if the protocol is ambiguous, mark UNRESOLVED and document, never edit the protocol (a v2 needs a new hash, a log entry and researcher approval).
3. **Freeze the evaluator:** record its SHA-256 and the validation results in a new hashes file (do not alter `S8_PROTOCOL_HASHES.json`); append a research-log entry.
4. *(separate explicit instruction required)* Run S8 on Candidate A and B (inputs: blinded package PNG/PDF; `figure.tex` only through `evaluation_private/synthetic_csv/evidence/candidate_{A,B}/figure.tex`, read mechanically, never printed). Output anonymous, citing the protocol and evaluator hashes. No aggregate.
5. *(separate instruction)* Execute S6 and S7: recompile **copies** of each candidate in fresh work dirs (never inside `runs/`), identical harness/commands/sandbox, with the held-out modified CSV (S6: S4/S5 checks on the new data and no original value remains) and with the CSV removed (S7: must fail with a table-read error naming `values.csv`; classify the failure). Original model code and harness unchanged by hash.
6. Write the anonymous per-criterion table S1-S8 (no aggregate), save machine-readable results, record their hash, **then and only then** unblind (open the mapping) on the researchers' go-ahead and write a separate unblinded table.
7. Housekeeping: update `CLAUDE.md`/`README.md`, resolve Section 8 open issues, decide about a first git commit (check third-party licences before anything is shared; never add a remote without approval).
8. Toward the 2026-12-22 report: run the same pipeline on the `maneage` and `clima` cases (prompts, inputs, references, criteria exist; several criteria are specified but not implemented: Maneage geometry M5, image similarity C7/M8, rubric judging), then summarise per-criterion results with explicit limits.

## 11. Quick verification of this checkpoint (read-only)

```bash
python -m pytest -q                                                    # 176 passed, 4 skipped
python scripts/fetch_upstream.py                                       # upstream at pinned SHA, clean=yes
sha256sum benchmark/pilot/protocols/synthetic_csv_S8_protocol_v1.md    # must equal the hash in Sections 6-7
python - <<'EOF'
import json,hashlib
h=json.load(open('benchmark/pilot/protocols/S8_PROTOCOL_HASHES.json'))
print(all(hashlib.sha256(open(k,'rb').read()).hexdigest()==v for k,v in {**h['files'],**h['reference_inputs_used']}.items()))
EOF
```
