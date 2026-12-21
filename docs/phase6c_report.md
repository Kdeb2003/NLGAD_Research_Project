# Phase 6C: Stage 1 pilot collection and extraction (20 archives)

Date: 2026-12-18. Status: **done, stopped for researcher review. The other 30 primary candidates were not collected.**
Everything below comes from code that was run; commands are in Section 7. Heuristic = detector output only; "R" = lines read by the assistant and asserted by script (not researcher-verified); nothing was compiled in this phase, no model was run.

## 1. Collection (`scripts/stage1_collect.py`, results in `results/stage1/`)
* **Selection rule (fixed and hashed before any download; `selection.json` sha256 `29826ed49d818db6...`):** from the 5 primary candidates of each Stage 0 stratum, order by `sha256("stage1-v1|"+arxiv_id)` and take the first two. Reserves and the other 30 primary candidates were not touched.
* **Access:** `https://export.arxiv.org/e-print/<id>v<version>`, one connection, strictly sequential, 12 s between the end of one request and the start of the next (observed minimum gap 12 s), no retries, stop on 429/403, 50 MiB cap, never more than 20. Generic User-Agent without personal data.
* **Outcome: 20 of 20 retrieved (`ok`), 0 failures, 0 HTTP 429**, total 27,430,208 bytes, 2026-12-18T20:44:18Z to 2026-12-18T20:48:40Z. All 20 are gzip, all 20 passed safe ingestion (`figdeps.ingest`, no rejection). Every attempt (URL, final URL, status, content type, bytes, sha256, timestamps) is in `downloads.jsonl`. Archives are in git-ignored `data/raw_stage1/` and are not redistributed.

| stratum | arXiv ID (version) | v1 date | size (bytes) | sha256 (first 12) | TikZ envs | float | with direct file dep | includegraphics calls (outside TikZ too) |
|---|---|---|---|---|---|---|---|---|
| cs.LG | 2601.05205 (v1) | 2026-01-08 | 87130 | 09f3ebcc1d11 | 0 | 0 | 0 | 9 |
| cs.LG | 2608.29600 (v1) | 2026-08-30 | 1970319 | c33a85180147 | 0 | 0 | 0 | 4 |
| cs.LO | 2607.19160 (v1) | 2026-07-21 | 28944 | bd627d67289c | 3 | 0 | 0 | 0 |
| cs.LO | 2611.11199 (v1) | 2026-11-08 | 249555 | 488c00534118 | 3 | 2 | 0 | 0 |
| eess.SY | 2511.04461 (v2) | 2025-11-06 | 1907461 | cd23a89736c5 | 1 | 0 | 0 | 8 |
| eess.SY | 2604.21941 (v1) | 2026-04-12 | 2937171 | 2cfc9839259c | 1 | 0 | 0 | 39 |
| quant-ph | 2509.18206 (v2) | 2025-09-20 | 17214 | 8e253fc4d14d | 0 | 0 | 0 | 0 |
| quant-ph | 2510.04594 (v2) | 2025-10-06 | 291032 | 87952dcb2df9 | 0 | 0 | 0 | 13 |
| math.CT | 2512.12556 (v4) | 2025-12-14 | 27318 | 94f895ae92b3 | 2 | 0 | 0 | 0 |
| math.CT | 2602.07604 (v1) | 2026-02-07 | 103025 | 90c96cff1bd4 | 160 | 0 | 0 | 0 |
| math.CO | 2507.13298 (v1) | 2025-07-17 | 20721 | cf79f09b5442 | 0 | 0 | 0 | 0 |
| math.CO | 2509.03784 (v1) | 2025-09-04 | 12205 | e6052e13fdc6 | 0 | 0 | 0 | 0 |
| hep-th | 2602.22335 (v2) | 2026-02-25 | 1239777 | 228ef4d23fcf | 13 | 4 | 1 | 30 |
| hep-th | 2611.36471 (v1) | 2026-11-26 | 52924 | a943e309abcf | 0 | 0 | 0 | 0 |
| stat.ME | 2509.21691 (v1) | 2025-09-25 | 169230 | 1a1c21da4614 | 0 | 0 | 0 | 11 |
| stat.ME | 2512.21379 (v1) | 2025-12-24 | 269511 | 867925b227d7 | 0 | 0 | 0 | 1 |
| eess.SP | 2606.09113 (v2) | 2026-06-08 | 944435 | db21df92ef95 | 0 | 0 | 0 | 9 |
| eess.SP | 2607.07298 (v1) | 2026-07-08 | 13872161 | bfac1bbc62bf | 5 | 0 | 0 | 7 |
| cond-mat.stat-mech | 2509.20730 (v4) | 2025-09-25 | 2343855 | 9e054d6502d7 | 0 | 0 | 0 | 60 |
| cond-mat.stat-mech | 2610.37569 (v1) | 2026-10-27 | 886220 | 2c8290611a57 | 0 | 0 | 0 | 8 |

## 2. Extraction yield (actual)
| measure | result |
|---|---|
| archives retrieved / ingested | 20 / 20 |
| archives with at least one TikZ environment | **8 of 20 (40%)** (tikz-cd and tikzpicture; the other 12 have none; 1 uses an inline `\tikz` command) |
| TikZ environments | 188 occurrences, **187 distinct** (160 of them in one math.CT paper, 2602.07604, mostly small commutative diagrams) |
| by container (distinct) | **float figure 6**, inline in text 160, inside a math environment 11, inside a macro body 10 |
| archives with a TikZ *float* figure | 2 of 20 |
| distinct TikZ figures with a literal external file dependency (baseline detector) | **1** (3 PDF plots, all found; 0 missing, 0 dynamic) |
| archives with such a figure | **1 of 20 (5%; Wilson 95% interval about 0.9% to 24%)** |
| figures with same-file definitions | 13 (20 records; macros, colours, styles defined in the figure's own file) |
| pgfplots axis environments, table-reading commands, `\input` of `.tikz`/`.pgf` files | **0 in all 20 archives** |
| `\includegraphics` calls (anywhere) | 199 calls in 12 of 20 archives (plots shown as PDF/PNG outside TikZ) |
The wide interval means this pilot gives no usable yield estimate for the remaining 30 candidates; it only shows that the yield is low in these strata.

**Asset categories (Christian's four), distinct figures, this batch:** visual **1** (the same figure), structured data **0**, typeset content **0**, definitions **13** same-file (not all in float figures; the 6 definitions-bearing figures that are float or inline are the usable ones). Paper-level tables, equations and definitions were not counted.

## 3. Enhancements (`src/figdeps/enhance.py`, 16 tests in `tests/test_enhance.py`, all passing; whole suite 244 passed / 4 skipped)
1. **Author/sample classification** (path segment example/sample/demo; secondary complete documents; reachability by name mention). On this batch **all 188 are `author`** (no examples occur), so the rule cannot be evaluated here. On the Phase 6A archives, where examples dominate, it labels 294 sample / 9 author / 4 unreached (`classifier_on_phase6a_archives.json`; the 294 equals the earlier path rule; correctness of the 9+4 was not checked).
2. **File-level wrapper dependencies** (tier "context": filename tokens in the same file as the figure that resolve to an existing file).
   * **First pass over-counted and was corrected.** As first run, 18 figures were "enhanced" (395 PDF/PNG tokens and 11 `\input` tokens), but inspection showed they came from whole-paper documents (`main.tex`, `virasoro.tex`) where every `\includegraphics` and `\input` of the paper body was attached to the TikZ figures: exactly the paper-level contamination to be avoided. Those v1 numbers are kept in `results/stage1/enhancement_v1_overcount/` and are **not** results.
   * **Final rule (v2):** outside the figure itself, tokens are attributed only if the file is figure-unit-like (no document body, `\section` or `\caption`). **On this batch the enhancement adds 0 figures** (baseline 1, enhanced 1): there is no wrapper-macro dependency in these 20 archives; the evidence for the enhancement remains the DeTikZify case of Phase 6B (16 files opened, 6 found by the baseline).
3. **Container kind** (`float` / `math` / `macro_body` / `inline`), not requested but needed: reading `virasoro.tex` showed that most of its 13 tikzpictures are math glyphs defined in `\newcommand` bodies or sit in `equation`. Without it a naive count would treat them as figures.

| (distinct figures) | baseline detector | enhanced (v2) |
|---|---|---|
| with direct file dependency | 1 | 1 |
| with context-level file dependency (added) | - | 0 |
| visual / data / typeset / tex_source figures | 1 / 0 / 0 / 0 | 1 / 0 / 0 / 0 |
| of which float figures | 1 of 6 | 1 of 6 |

## 4. Dependency tiers
* **direct** (detector, literal reference inside the environment): 3 references, 1 figure.
* **possible context-level** (filename tokens, same-file definitions): 0 file tokens after the v2 rule; 20 same-file definition records, listed in `dependencies.csv` with `tier=context`; shared (preamble) definitions are listed with `counted=False`.
* **manually verified** (assistant reading, asserted by script, **not** researcher-verified): the 5 figures in `docs/phase6c_verification.json` (evidence "R" in `figures.csv`).

## 5. Shortlist (provisional; only 1 of 5 has an external asset)
| tier | figure | why | evidence |
|---|---|---|---|
| **A** external assets | `2602.22335v2:virasoro.tex:10` (hep-th; `figure` float `fig:veff-VMS`, lines 1774-1780) | three PDF plots (`ReVeff.pdf`, `ImVeff.pdf`, `stokeslines.pdf`) composed in TikZ nodes with a drawn decoration; style `snake it` from the preamble (`decorations.pathmorphing` library, `tikzset` line 16); the pdf files are in the archive | R |
| B definitions / context | `virasoro.tex:5` | float, TikZ only; uses colour `LightBlue`, which exists only because the preamble loads xcolor with `svgnames` | R |
| B (weak) | `virasoro.tex:6` | float; labels use the paper macro `\rmi` | R |
| C self-contained controls | `2611.11199v1:new-proof.tex:1`, `:2` | float figures with local node styles, no external file, no preamble dependency detected | R |
Compile feasibility is **not tested**. `virasoro.tex` is a whole paper using `jheppub-nosort.sty` (in the archive) plus many packages, so a standalone build needs the preamble-flattening recipe R3 of Phase 6B; `new-proof.tex` belongs to a `lipics-v2021` class paper (class file is in the archive).
**Recommended candidate for the next compilation attempt: `virasoro.tex:10` (A).** The remaining entries are controls or weak examples, not strong benchmark cases.

## 6. Licences (shortlisted papers only; official arXiv abstract page of the exact version; `licences.json`)
| paper (version) | licence shown | note |
|---|---|---|
| 2602.22335 v2 | arXiv non-exclusive distribution licence (`arxiv.org/licenses/nonexclusive-distrib/1.0/`) | does not grant redistribution; archives and assets must not be redistributed; plots inside may have their own terms |
| 2611.11199 v1 | CC BY 4.0 | applies to the paper as posted; third-party assets inside were not checked and remain **unknown** |
Licences of the other 18 papers are **unknown** (not looked up, by instruction); the Stage 0 `licence` column also stays `unknown`.

## 7. Limitations, failures, honest notes
* No download or ingestion failure occurred. The first enhancement pass was wrong (Section 3) and was corrected after I inspected the result; the corrected rule was chosen after seeing the data, so its 0 added figures is not an independent test.
* The pilot sample is small and biased (Stage 0 strata). TikZ is rare in these strata: 12 of 20 archives have none, and where papers show assets they mostly use `\includegraphics` of PDF/PNG plots outside TikZ (199 calls in 12 archives). Whether such plot-plus-annotation figures belong in a *TikZ* benchmark is a scope question for the researchers.
* No pgfplots, no table reading, no external typeset content in any of the 20 archives: categories 2 and 3 are empty in this batch; the Phase 6B DeTikZify case remains the only typeset-asset example.
* The container classifier calls separate-file figure units "inline"; the 160 tikz-cd diagrams of one paper dominate the counts, so per-figure statistics are dominated by one archive.
* Shortlist reading is by the assistant only; the compile feasibility and every category claim await researcher confirmation. The author/sample rule has not been tested on a batch containing examples other than the Phase 6A archives.
* Licence lookup used one abstract-page request per shortlisted paper (12 s gap); nothing else beyond the 20 e-print requests was fetched in this phase.

## 8. Reproduce
```bash
python -B scripts/stage1_collect.py --select-only     # once; refuses to overwrite selection.json
python -B scripts/stage1_collect.py --download        # 20 sequential e-print requests (already done; resumes, never repeats)
python -B scripts/run_stage1_extract.py               # ingest + baseline + enhancement + comparison + ranking
python -B scripts/classifier_on_6a.py                 # classifier on the Phase 6A archives
python -I scripts/stage1_construct_counts.py          # construct counts per archive
python -B scripts/stage1_licence.py                   # reads results/stage1/shortlist.json
python -B -m pytest -q -p no:cacheprovider            # 244 passed, 4 skipped
```
