# Phase 6B: real-world case expansion and collection preparation

Date: 2026-12-18. Status: **Parts 1-3 done, stopped for review. No source archive was downloaded (Stage 1 not started).**
Reproduce: `python -B scripts/compile_realworld_6b.py all` (+ the two `*_patched*` variants, see 1.2), `python -B scripts/stage0_arxiv_metadata.py`, `python -B scripts/detector_ideas_6b.py`. Evidence: `results/real_world/`, `results/stage0/`, `results/detector_ideas/`.

## 1. Real-world compilation (pinned sandbox, same flags as Phases 3A/4B: `--network none`, non-root, read-only, no shell escape)

**Original vs reconstructed (summary)**
| figure | compiled from the original sources as they are? | what had to be reconstructed |
|---|---|---|
| Maneage `fig:branching` | **no**: the paper's own build (latex + dvips, shell escape, externalization) was not run; the TikZ file itself is unmodified | wrapper, EPS to PDF conversion (M1-M3); **reconstructed** |
| DeTikZify `architecture.tex` | **no, it failed** with the original `architecture.tex` and the paper's own preamble (minted cache incompatible) | patched **copy** of `architecture.tex` and a changed `tcolorbox` option (D1, D2): **reconstructed with deviations**, listings not highlighted |
Neither figure was compiled exactly as the authors built it; the original-source attempt for DeTikZify is `results/real_world/detikzify_architecture/` (failure), the reconstructions are `..._patched_v1`, `..._patched_v2`, `..._patched`.

### 1.0 Name clarification: Maneage figure names vs the Phase 4B case study (asserted by script, `results/real_world/maneage_branching/run.json`)
| name | what it is | evidence |
|---|---|---|
| `fig:datalineage` (the Phase 4B compiled case) | `tex/src/figure-tools-per-year.tex` (left plot + lineage boxes in one TikZ file) | `paper.tex` L349 `\begin{figure*}`, L351 `\includetikz{figure-tools-per-year}`, L355 `\label{fig:datalineage}` |
| `figure-data-lineage.tex` | a **different** file; in `paper.tex` it is commented out (L352); used only by the long paper `tex/src/paper-long.tex` L920 | |
| `fig:branching` | `tex/src/figure-branching.tex` (compiled below) | `paper.tex` L412 `\includetikz{figure-branching}`, label L414 |

So the Phase 4B case and `figure-branching` are two separate figures of the same paper; `figure-data-lineage` (listed as tier-2 in Phase 6A) is not the Phase 4B figure. The file name invites that confusion; no Phase 6A number changes, but the tier-2 entry should be read as "an alternative lineage drawing from the long paper".

### 1.1 Maneage `fig:branching`: **compiled** (1 pass, exit 0, 1 page)
| item | result |
|---|---|
| sources | `figure-branching.tex` and 3 EPS icons, staged unmodified (sha256 equal to the extraction; unchanged after the run) |
| output | 1 page, bbox `62 496 484 737`; `case.png` shows both panels (a)/(b), commit ellipses, the three icons (collaboration, processing, complete); 0 TeX errors, 1 warning, 1 overfull hbox |
| actually opened (recorder) | `figure-branching.tex`, the 3 icons as `*-eps-converted-to.pdf`; nothing outside TeX Live |
| detector (Phase 6A) | found the 3 EPS references; all 3 confirmed |
| manual reconstruction | **M1** EPS to PDF conversion in the sandbox (Ghostscript, `-dSAFER -dEPSCrop`, written under the file name that `epstopdf` itself would use) because the paper's Makefile uses `latex`+`dvips` with `-shell-escape`; **M2** wrapper: IEEEtran class, graphicx and inconsolata copied from `preamble-project.tex` L34/L70, the `\projectversion` line copied from `tex/build/macros/initialize.tex` L3, a `\textwidth` minipage in place of `figure*`+`center`; **M3** the paper preamble (externalization, `\includetikz`, bibliography) is not used |
| not done | no pixel comparison with the archive's pre-rendered `tex/tikz/figure-branching.eps` (it exists); fonts and sizes are therefore only visually plausible |

### 1.2 DeTikZify `graphics/architecture.tex`: **first attempt failed; compiled only with a documented patched copy**
**Unit of compilation.** `architecture.tex` contains two `tikzpicture` environments. `:0` (system box, model blocks) and `:1` (`remember picture,overlay`, inputs/outputs) reference each other's nodes, and the file is used inside a float in `sections/introduction.tex`. Phase 6A's "`architecture.tex:1`" is therefore **not a standalone figure**: the figure is the whole file.

| run (directory in `results/real_world/`) | outcome |
|---|---|
| `detikzify_architecture` (original source, wrapper = `detikzify.tex` L1-17 verbatim + float) | **FAILED**, pass 1, `./graphics/architecture.tex:230: Package minted Error: Missing definition for highlighting style "default"`. Cause: the archive ships a minted **2.x cache** (`minted/*.pygtex`, `default.pygstyle`); TeX Live 2025's minted cannot use it, and regenerating it needs `pygmentize` through shell escape, which we do not allow |
| `..._patched_v1` | compiled (3 passes) but **not faithful**: the code listings overflow the page (bbox = full page) |
| `..._patched_v2` | compiled but **not faithful** (forced `\tiny` overrides the original `fontupper` scaling; still overflows) |
| `..._patched` (final) | compiled (3 passes, exit 0, 1 page, bbox `107 42 505 460`); `case.png` shows the full composite: three input icons, SigLIP/Linear/LLaMA blocks, LaTeX-engine box with stacked listing pages, three outputs |

**Manual reconstruction in the final run (all visible in `run.json`, `patch.diff`):** wrapper from `detikzify.tex` L1-17 verbatim, with `\usepackage[most,minted]{tcolorbox}` changed to `[most]` (**deviation D1**); a staged **copy** of `architecture.tex` with the `minted language=latex` / `minted options={...}` keys replaced by `listing engine=listings` and `listing options={breaklines=true,breakatwhitespace=false,basicstyle=\ttfamily,columns=fullflexible}` (**deviation D2**, the options are my choice). The original file (sha256 `11fc56db...2626ec`) is unmodified; the patched copy has sha256 `7263ac87...5ee7`. Consequence: syntax highlighting in the three listings is lost; the listing text is very small and was not checked for legibility. Staged: whole `graphics/`, `styles/`, `minted/` (344 files, a superset).

**Dependencies TeX actually opened (recorder), against the detector:**
| kind | opened | found by the Phase 6A detector |
|---|---|---|
| visual PDF | 11 (4 examples + 7 icons: `camera, fire, ice, link, llama, pencil, picture`) | 3 (output1-3 PDFs) + input2 PDF = 4 |
| visual PNG | 2 (`input1_png.png`, `input3_png.png`) | 2 |
| typeset content: listing files read by the macro `\tikzlisting` | 3 (`examples/output{1,2,3}_tex.tex`) | **0** |
| local style/class | `styles/detikzify.sty`, `styles/neurips_2024.sty` | 0 (not a detector target) |
| **external content files (visual + typeset)** | **16** | **6 (37.5%)** |
All 6 detector hits were genuine. The missing 10 come from macro-wrapped calls (`\model{picture.pdf}{ice.pdf}{...}`, `\sbox{\pencil}{\includegraphics{pencil.pdf}}`, `\tikzlisting{..}{file}`).
**Consequence for the shortlist:** this figure is the first case in the data with an external **typeset** asset (3 listing files), so the typeset category is not empty; and its visual-asset count is 13, not 6.

## 2. Stage 0: arXiv metadata candidate list (metadata only; **no source archive downloaded**)

**Official guidance read first (2026-12-18, `info.arxiv.org` API Terms of Use, user manual, bulk-data and robots pages):** at most one request every 3 seconds from one connection for the API and OAI-PMH; descriptive metadata is CC0 and may be stored and shared; e-print content may be retrieved for personal/research use but not redistributed without the copyright holder's permission; "indiscriminate automated downloads" are not permitted (use the API, OAI-PMH or the bulk S3 mechanism). The query date format is `submittedDate:[YYYYMMDDHHMM+TO+YYYYMMDDHHMM]`. (The rate-limit and CC0 quotes are from the fetched pages; the date format is from a summarised part of the manual.)

**Procedure** (`scripts/stage0_arxiv_metadata.py`, seed `20261218`, fixed before any result was seen): 10 strata by arXiv primary category; for each stratum a seeded RNG draws a random day in 2025-07-01 .. 2026-11-30, asks the API how many submissions that day match `cat:<stratum>` (`max_results=1`), then fetches one at random. Records whose *primary* category is not the stratum (cross-lists), duplicates and withdrawn papers are rejected and logged (42 rejections in the final replay's log, 1 empty day). The first 5 valid records per stratum are **candidates**, the next 2 **reserves**. User-Agent is generic (`nlgad-stage0-metadata/0.1 (academic research; metadata only)`), no personal details.

**Result:** 50 candidates + 20 reserves = 70 records, 7 per stratum; v1 dates 2025-07-01 .. 2026-11-27; candidate months: 2025-07 (2), 2025-08 (1), 2025-09 (4), 2025-10 (4), 2025-11 (7), 2025-12 (4), 2026-01 (2), 2026-02 (5), 2026-03 (3), 2026-04 (3), 2026-05 (3), 2026-06 (2), 2026-07 (3), 2026-08 (2), 2026-09 (1), 2026-10 (1), 2026-11 (3). Full list with titles, comments and sampling provenance: `results/stage0/candidates.csv`.

| stratum | candidates | reserves | draws needed (cross-list/duplicate rejections included) |
|---|---|---|---|
| cs.LG | 5 | 2 | see selection_log.json |
| cs.LO | 5 | 2 | see selection_log.json |
| eess.SY | 5 | 2 | see selection_log.json |
| quant-ph | 5 | 2 | see selection_log.json |
| math.CT | 5 | 2 | see selection_log.json |
| math.CO | 5 | 2 | see selection_log.json |
| hep-th | 5 | 2 | see selection_log.json |
| stat.ME | 5 | 2 | see selection_log.json |
| eess.SP | 5 | 2 | see selection_log.json |
| cond-mat.stat-mech | 5 | 2 | see selection_log.json |

**Network record.** Run 1: 69 requests in about 4 minutes, then **HTTP 429** (no `Retry-After`) on a math.CT query; the script stopped without retrying (partial output kept in `results/stage0/network_logs/`). After a 20-minute cool-down I resumed **once** with 6 s between requests; cached responses replayed, 108 new requests, **no further 429 or error**. The final files were regenerated from the cache with `--skip-licence` (0 network requests). Raw API responses are cached in `data/stage0_cache/` (git-ignored). An earlier smoke test (`--per-stratum 1`, same seed) used the same random sequence, so it did not change the sample.

**Licences: UNKNOWN for all 70 records.** The Atom API does not carry the per-paper licence; it is in the OAI-PMH record, and `oaipmh.arxiv.org` timed out (60 s in the script, 120 s in a manual test; the legacy `export.arxiv.org/oai2` path only redirects there), so no licence was retrieved. The `licence` column says `unknown`. It must be obtained (OAI-PMH or the abstract page) before any archive is stored beyond private research use or any asset is redistributed.

**Selection criteria and known biases (read before using the list)**
* The 10 categories were chosen by me from a prior that TikZ is common in them (ML diagrams, logic, control, quantum circuits, category theory, combinatorics, hep-th, statistics, signal processing, statistical mechanics). The prior is untested; categories where TikZ is rarer (astro-ph, most of biology, social sciences, humanities) are absent, so the list is **not** representative of arXiv.
* Equal quota per stratum regardless of its size, and a uniformly random *day* (weekends included, 1 empty day) rather than uniformly random paper: papers submitted on quiet days are over-represented.
* Cross-listed papers are excluded; a paper whose primary category differs from the stratum never appears even if it is relevant.
* TikZ use is **not known** from metadata. Expect many candidates without TikZ or without external assets; the real yield is measured only in Stage 1, and nothing here predicts it. 2 TikZ-generation papers are *not* excluded by rule; the list was not screened by title.
* arXiv-only, English-dominated, July 2025 to November 2026 (very recent: possible contamination issues for model evaluation are reduced, but source versions change after v1; `version_seen` is the version at sampling time).
* Sampling is metadata-only, so licence, source size and compilability are all unknown.

**Candidates and reserves (generated from `results/stage0/candidates.csv`)**

| # | role | stratum | arXiv ID | v1 date | categories |
|---|---|---|---|---|---|
| 1 | candidate | cond-mat.stat-mech | 2508.02398 | 2025-08-04 | cond-mat.stat-mech;quant-ph |
| 2 | candidate | cond-mat.stat-mech | 2509.20730 | 2025-09-25 | cond-mat.stat-mech;nlin.CG;quant-ph |
| 3 | candidate | cond-mat.stat-mech | 2512.18147 | 2025-12-20 | cond-mat.stat-mech;cs.LG;physics.comp-ph |
| 4 | candidate | cond-mat.stat-mech | 2608.08546 | 2026-08-09 | cond-mat.stat-mech;physics.comp-ph |
| 5 | candidate | cond-mat.stat-mech | 2610.37569 | 2026-10-27 | cond-mat.stat-mech |
| 6 | candidate | cs.LG | 2511.03808 | 2025-11-05 | cs.LG;cs.AI |
| 7 | candidate | cs.LG | 2601.05205 | 2026-01-08 | cs.LG;cs.PF |
| 8 | candidate | cs.LG | 2602.09130 | 2026-02-09 | cs.LG |
| 9 | candidate | cs.LG | 2607.04113 | 2026-07-05 | cs.LG;math.NA |
| 10 | candidate | cs.LG | 2608.29600 | 2026-08-30 | cs.LG;cs.IR |
| 11 | candidate | cs.LO | 2511.01754 | 2025-11-03 | cs.LO;cs.CR;cs.SC |
| 12 | candidate | cs.LO | 2511.13890 | 2025-11-17 | cs.LO |
| 13 | candidate | cs.LO | 2603.12171 | 2026-03-12 | cs.LO |
| 14 | candidate | cs.LO | 2607.19160 | 2026-07-21 | cs.LO |
| 15 | candidate | cs.LO | 2611.11199 | 2026-11-08 | cs.LO |
| 16 | candidate | eess.SP | 2511.16277 | 2025-11-20 | eess.SP |
| 17 | candidate | eess.SP | 2606.09113 | 2026-06-08 | eess.SP |
| 18 | candidate | eess.SP | 2607.07298 | 2026-07-08 | eess.SP;eess.SY |
| 19 | candidate | eess.SP | 2609.08006 | 2026-09-07 | eess.SP |
| 20 | candidate | eess.SP | 2611.07171 | 2026-11-04 | eess.SP |
| 21 | candidate | eess.SY | 2510.20040 | 2025-10-22 | eess.SY;cs.AI;math.OC |
| 22 | candidate | eess.SY | 2511.04461 | 2025-11-06 | eess.SY;cs.CE;cs.LG |
| 23 | candidate | eess.SY | 2601.02958 | 2026-01-06 | eess.SY |
| 24 | candidate | eess.SY | 2604.21941 | 2026-04-12 | eess.SY;cs.GT |
| 25 | candidate | eess.SY | 2605.17256 | 2026-05-17 | eess.SY;cs.AI;cs.LG |
| 26 | candidate | hep-th | 2602.02357 | 2026-02-02 | hep-th;gr-qc |
| 27 | candidate | hep-th | 2602.22335 | 2026-02-25 | hep-th;cond-mat.stat-mech;math-ph |
| 28 | candidate | hep-th | 2604.16977 | 2026-04-18 | hep-th |
| 29 | candidate | hep-th | 2605.16172 | 2026-05-15 | hep-th |
| 30 | candidate | hep-th | 2611.36471 | 2026-11-26 | hep-th;gr-qc |
| 31 | candidate | math.CO | 2507.13298 | 2025-07-17 | math.CO |
| 32 | candidate | math.CO | 2509.03784 | 2025-09-04 | math.CO |
| 33 | candidate | math.CO | 2510.13298 | 2025-10-15 | math.CO |
| 34 | candidate | math.CO | 2605.29633 | 2026-05-28 | math.CO |
| 35 | candidate | math.CO | 2606.18172 | 2026-06-16 | math.CO |
| 36 | candidate | math.CT | 2510.11672 | 2025-10-13 | math.CT |
| 37 | candidate | math.CT | 2512.12556 | 2025-12-14 | math.CT |
| 38 | candidate | math.CT | 2602.07604 | 2026-02-07 | math.CT;math.AT |
| 39 | candidate | math.CT | 2603.19437 | 2026-03-19 | math.CT;math.AT;math.CO |
| 40 | candidate | math.CT | 2603.24300 | 2026-03-25 | math.CT;math.RT |
| 41 | candidate | quant-ph | 2509.18206 | 2025-09-20 | quant-ph |
| 42 | candidate | quant-ph | 2510.04594 | 2025-10-06 | quant-ph |
| 43 | candidate | quant-ph | 2511.03590 | 2025-11-05 | quant-ph;physics.optics |
| 44 | candidate | quant-ph | 2512.24577 | 2025-12-31 | quant-ph |
| 45 | candidate | quant-ph | 2604.19482 | 2026-04-21 | quant-ph |
| 46 | candidate | stat.ME | 2507.01732 | 2025-07-02 | stat.ME |
| 47 | candidate | stat.ME | 2509.21691 | 2025-09-25 | stat.ME |
| 48 | candidate | stat.ME | 2511.21282 | 2025-11-26 | stat.ME |
| 49 | candidate | stat.ME | 2512.21379 | 2025-12-24 | stat.ME;cs.LG;math.OC |
| 50 | candidate | stat.ME | 2602.07707 | 2026-02-07 | stat.ME |
| 51 | reserve | cond-mat.stat-mech | 2604.01540 | 2026-04-02 | cond-mat.stat-mech;cs.SI;math.PR;physics.soc-ph |
| 52 | reserve | cond-mat.stat-mech | 2607.19818 | 2026-07-22 | cond-mat.stat-mech |
| 53 | reserve | cs.LG | 2507.21197 | 2025-07-28 | cs.LG;stat.ML |
| 54 | reserve | cs.LG | 2508.13406 | 2025-08-18 | cs.LG;cs.AI |
| 55 | reserve | cs.LO | 2604.15266 | 2026-04-16 | cs.LO;cs.PL |
| 56 | reserve | cs.LO | 2606.14652 | 2026-06-12 | cs.LO;cs.PL |
| 57 | reserve | eess.SP | 2508.04253 | 2025-08-06 | eess.SP |
| 58 | reserve | eess.SP | 2604.11294 | 2026-04-13 | eess.SP |
| 59 | reserve | eess.SY | 2606.19069 | 2026-06-17 | eess.SY;cs.LG |
| 60 | reserve | eess.SY | 2607.15430 | 2026-07-16 | eess.SY;stat.AP |
| 61 | reserve | hep-th | 2509.00156 | 2025-08-29 | hep-th |
| 62 | reserve | hep-th | 2606.16911 | 2026-06-15 | hep-th;gr-qc;hep-ph |
| 63 | reserve | math.CO | 2507.00395 | 2025-07-01 | math.CO |
| 64 | reserve | math.CO | 2611.37412 | 2026-11-27 | math.CO |
| 65 | reserve | math.CT | 2507.13749 | 2025-07-18 | math.CT |
| 66 | reserve | math.CT | 2606.28691 | 2026-06-27 | math.CT;math.GN |
| 67 | reserve | quant-ph | 2605.01716 | 2026-05-03 | quant-ph |
| 68 | reserve | quant-ph | 2606.29079 | 2026-06-27 | quant-ph |
| 69 | reserve | stat.ME | 2512.17635 | 2025-12-19 | stat.ME;math.ST;stat.AP |
| 70 | reserve | stat.ME | 2609.13698 | 2026-09-12 | stat.ME;econ.EM;math.ST |

## 3. Detector improvements: smallest practical changes (evidence: `scripts/detector_ideas_6b.py`, `results/detector_ideas/summary.json`; heuristics measured on the 5 local archives only)

| # | goal | smallest change | evidence (these 5 archives) | cost | limits |
|---|---|---|---|---|---|
| R1 | author vs example figures | per figure file, set `kind=sample` if its path has an `example` segment **or** the file is a complete document (`\begin{document}`); otherwise `kind=author`; optionally require reachability from a main document that is not itself a sample (file-stem mention, stem >= 5 characters) | path rule alone leaves 13 of 307 occurrences; path + complete-document + reachability leaves 11 (Maneage 5, AutomaTikZ 3, DeTikZify 2, TikZero 1). The 2 differences: `clima/mlp.tex` (stem too short, false negative) and one TikZero figure (not checked) | about 30 lines | files that are never named in the text (macro-built names) are missed by reachability; the path rule is corpus-specific, so reachability must be validated on the Stage 1 batch |
| R2 | dependencies through wrapper macros | scan the **whole file** that contains the figure (not only the environment) for file-name tokens `name.(pdf/png/jpg/eps/svg/csv/tsv/txt/dat/json/tex/tikz)`; resolve with root and `\graphicspath`; report as `kind=token`, `evidence=heuristic`; count only tokens that resolve to an existing file | on `architecture.tex` the token scan recovers **16/16** of the files TeX opened with 0 extra files (single file, so not a general recall estimate); unresolved tokens are noisy in some archives (Maneage: 65 of 151 tokens have no file, mostly names of build outputs), hence the "must resolve" rule | about 25 lines in `manifest.py` | cannot see names built at run time (`\foreach`, `\csname`); gives no category by itself (use the extension) |
| R2b | ground truth for R2 | when a candidate is compiled, store the recorder (`.fls`) list of opened project files (already done in `compile_realworld_6b.py`) and compare with the static list | this is how the 16 above were found | already implemented | needs a successful compile |
| R3 | preamble and document context | build the wrapper mechanically: main document's preamble verbatim (flatten `\input` inside the preamble), + `\graphicspath`, + local `.sty`; then `\begin{document}` float + `\input{unit}`; **strip a deny-list** (`\tikzexternalize`, `\usetikzlibrary{external}`, `\write18`, `minted` unless a valid frozen cache exists); record `needs_shell_escape` | both manual wrappers followed exactly this recipe. Main preambles are 1.6-4.2k characters; the three ML papers have 2 local `.sty` each and 0 preamble `\input`; Maneage `paper.tex` has 3 preamble `\input`; deny-list hits in the main preamble itself: `minted` in 3 ML papers (**this was the failure above**); Maneage: `\tikzexternalize` appears in `paper-long.tex`'s preamble chain, while for `paper.tex` a one-level scan of its 3 preamble `\input`s finds none (Phase 4B read it in `preamble-pgfplots.tex` L68-L106, one level deeper), so **flattening must be recursive** | about 60 lines | multi-file preambles with conditionals, `.cls` files and journal-specific classes are untested; a failing compile still needs a human |
| R3b | unit of compilation | use "the file that is `\input` into a float" as the unit, not the environment; group `tikzpicture`s of one file (`:0` and `:1`) | architecture.tex above | small | files used in several floats |
| R4 | externally supplied typeset content | (a) R2 already catches listing files passed to macros (3 files here); (b) classify the content of `\input` targets (table / equation / listing / definitions / figure source) instead of trusting the command name | content classifier on `\input` targets: tables 26 (AutomaTikZ 2, DeTikZify 4, TikZero 5, 2603.03072: 15), equations 3, **but all at paper level, none inside a TikZ figure**; inside TikZ figures the only external typeset assets found are the 3 listing files | about 20 lines | tables or equations drawn inside nodes via `\input` were not observed, so the rule is untested for that case |

**Decision for the researchers (affects category 3):** within these papers, typeset content appears as (i) listing files read by figure macros and (ii) paper-level tables/equations that are not TikZ figures. If the benchmark should include tables/equations as assets, it either needs figures with `\input` inside nodes (not yet observed) or must widen "figure" beyond TikZ.

**Explicitly not recommended now:** a general LaTeX parser or macro expander, resolving `\foreach`/`\csname` paths, following conditionals (`\ifdefined`), measuring precision/recall of the definitions detector (needs a hand-labelled set: next phase, ~30 figures).
**Suggested order:** R3 (decides whether a figure compiles at all), R2 (+R2b), R1, R4, with the 30-figure labelled check before Stage 1 scaling.

## 4. Integrity and honesty notes
* All frozen artifacts, `external/TikZilla`, `data/raw*`, `results/case_studies/`, `results/inventory/`, `results/pilot/` untouched (hash checks in the log entry).
* First DeTikZify attempt failed, two reconstruction attempts overflowed; all four runs are kept.
* Phase 6A statements that need updating: (a) `architecture.tex:1` is one half of a composite figure; (b) the detector's 6 refs are 6 of 16 external content files; (c) typeset content is not empty; (d) the `figure-data-lineage` / `fig:datalineage` naming (1.0).
