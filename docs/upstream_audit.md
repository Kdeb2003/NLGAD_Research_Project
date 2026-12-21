# Upstream audit: how TikZilla handles external dependencies

- Upstream: https://github.com/NL2G/TikZilla
- Commit audited: `edd9eaabf34f80c28304f44c0390d43e9532feba` (2026-06-22, "fixed error readme")
- Local copy: `external/TikZilla` (git-ignored, unmodified; recreate with `python scripts/fetch_upstream.py`)
- Audit date: 2026-12-18
- Line numbers below refer to that commit.

**Evidence labels.**
- **[exec]**: shown by running upstream code on synthetic inputs (`scripts/audit_upstream.py`, pinned in
  `tests/test_upstream_audit.py`; generated output in `results/upstream_audit.md`).
- **[static]**: shown by an automated static check.
- **[read]**: code reading only; not executed.

No arXiv data was downloaded and no LaTeX was compiled for this audit.

## Verdict on the initial independent review

| Claim | Verdict |
|---|---|
| The figure extraction script removes external dependencies through `REM_EXT = True`. | **Confirmed** [read+exec]. It also removes some *non*-dependencies, misses common variants, and leaves broken residue (see A2). Definitions are lost separately, without `REM_EXT` (see A4). |
| The arXiv extraction script keeps document text and metadata but does not keep the complete source archive. | **Confirmed** [read]. It also drops the `.tex` file's path inside the archive (B1). It rejects single-file submissions entirely (B2), and as released it reads an undefined `ROOT_DIR` (B3). |

## A. `DaTikZ-V4/arxiv_github_tikz_finder.py` (figure extraction)

### A1. Where removal happens [read, exec]

- Flags: `SAME_ENV = True` (L43), `REM_EXT = True` (L44).
- `EXTERNAL_DEPENDENCY_PATTERNS` (L24-32) has 7 regexes: `\includegraphics`, `\input`, `\includepdf`,
  `\csvreader`, `\pgfplotstableread`, `\addplot table`, `\addplot graphics`.
- `remove_external_dependencies` (L275-278) deletes every match with `re.sub(pattern, '', ...)`.
- It is called only in `build_tikz_document`, SAME_ENV branch (L310-312), on the extracted environment body after
  comment stripping (`clean_code`, L252-264), followed by `remove_empty_lines`.
- **Nothing records what was removed.** The output records hold only `caption`, `code`, `file_id`,
  `arxiv_id`, `url` and optionally `text_mentions` (L500-508). The dependency cannot be recovered from the dataset.
- Alternative branch (SAME_ENV=False, inactive by default): `replace_graphics` (L267-272) *replaces*
  `\includegraphics` file names with the `mwe` placeholder `example-image` [read].

### A2. What the regexes actually do [exec]

The audit ran 20 synthetic snippets through the verbatim upstream `remove_external_dependencies` + `remove_empty_lines`.

**Removed cleanly:** basic and multi-line `\includegraphics[..]{..}`, `\input{..}`, `\includepdf[..]{..}`.

**Not removed (dependency silently survives REM_EXT):**

| Snippet | Why |
|---|---|
| `\addplot[blue] table[x=a,y=b] {data.csv};` | pattern requires `\addplot\s+table`: plot options before `table` break it. This is the common pgfplots form. |
| `\addplot+ table {..}`, `\addplot3[surf] table {..}` | same |
| `\includegraphics*[..]{..}`, `\includegraphics[..][..]{..}` | no `*`, only one optional argument |
| `\input file.tex` | only the braced form |
| `\pgfimage`, `\includestandalone`, `\lstinputlisting` (and `\includesvg`, `\verbatiminput`, `\DTLloaddb`, `\csvautotabular`, ...) | not in the list |

**Removed incorrectly or with broken residue:**

| Snippet | Output after REM_EXT |
|---|---|
| `\addplot table {data.csv};` | `;` |
| `\addplot table { x y \n 0 0 \n 1 1 };` (inline data, **not** external) | `;` (the plot's data is deleted) |
| `\pgfplotstableread[..]{data.csv}\loadedtable` + `\addplot table {\loadedtable};` | `\loadedtable` and `;` |
| `\csvreader[..]{data.csv}{}{\node ...;}` | `{}{\node at (\x,\y) {\name};}` (only 1 of 3 arguments removed) |
| `\includegraphics{{figs/my.logo}.png}` | `\node {.png}};` (unbalanced braces) |

`[^}]*` cannot handle nested braces, and residue is not cleaned up. Samples that still contain a dependency, or have
broken residue, either fail to compile (and are presumably filtered later; not verified) or stay in the data
with a silently changed meaning.

### A3. Removal is the only treatment of dependencies [read]
There is no "keep and record" option. With REM_EXT=False the dependency text stays in `code`, but the asset itself
was never collected (see B1). Plotting the data a figure used therefore cannot be reconstructed from DaTikZ.

### A4. Definitions (macros, styles, colours, packages) are lost [exec]
Traced with `tests/fixtures/synthetic/preamble_case.tex` through the verbatim `extract_preamble` (L66-91),
`expand_macros` (L94-99, with upstream `demacro.py` imported unmodified) and `extract_color_definitions` (L102-110). The
`clean_imports` prefix filter (L301-307) was **re-implemented**, not executed.

| Preamble line | Fate in the rebuilt standalone document |
|---|---|
| `\usepackage{tikz/pgfplots/pgfplotstable/xcolor}`, `\usetikzlibrary`, `\tikzset` | kept |
| `\newcommand{..}`, `\renewcommand`, `\newenvironment` | **dropped**: excluded outright (L69, L81-82) |
| `\pgfplotsset{compat=1.18}` | **dropped**: kept in `imports` but fails the prefix filter (L306) |
| `\usepackage{csvsimple}`, `\usepackage{graphicx}`, local `\usepackage{mystyle}`, `\input{macros}`, `\graphicspath`, `\def\myscale{0.8}` | **dropped**: routed to `macros`, which only re-adds what `TexDemacro.find()` returns |
| `\definecolor{utnblue}{..}` (used as `fill=utnblue`) | **dropped**: see the regex bug below |

Mechanism:
1. `TexDemacro.scan_defs` (`ArXiv/demacro.py` L748-763) registers only `\newcommand`, `\renewcommand`,
   `\newenvironment` and `\renewenvironment`. Those are exactly the statements `extract_preamble` has already excluded,
   so `expand_macros(..., expand=False)` returned `""`.
   - Control: the same call with the `\newcommand` lines restored returned them.
2. `extract_color_definitions` L108 uses `rf"\\b{name}\\b"`. In a raw string this is the regex `\\b...\\b`, which
   matches a literal backslash followed by `b`, not a word boundary. Verified in isolation: `fill=utnblue` does not match.
   As a result, colour definitions are effectively never re-added.

Caveat: TexSoup was stubbed, so `extract_preamble` took its `splitlines()` fallback (L73-75). Statement
segmentation can differ with TexSoup for multi-line definitions, but the per-statement rules (L78-90) are the same.

### A5. Silent failure handling [read]
`_load_worker` swallows every exception (L510-515), as do `safe_worker` (L571-575) and the per-file loop in
`extract_tikz` (L598-599, `except Exception: continue`). Nothing is logged, so failed papers vanish without a count.
The finder is also POSIX-only (`signal.SIGALRM` L562, `os.sched_getaffinity` L606) and cannot run natively on Windows.

## B. `DaTikZ-V4/ArXiv/extractor_monthly_post_2021.py` (arXiv source extraction)

### B1. What is kept and what is lost [read]
- Each e-print is extracted into a `tempfile.TemporaryDirectory()` (L122), which is deleted on exit. The cached
  tarball is deleted after processing (L178-182).
- Each `.tex`/`.pgf` file in the archive (`find_tex_files`, L82-83) that contains `tikzpicture`/`circuitikz`/`tikzcd`
  becomes **one record per file** (not per paper): `{"text": ..., "meta": {timestamp, yymm, arxiv_id, url, source}}`
  (L138-149).
- `text` is the `latexpand --keep-comments` output (L97-107), or the raw file if latexpand fails (L130-137).
  latexpand inlines `\input`/`\include`d `.tex` files, so **TeX-source dependencies are partly kept by inlining**.
  It runs without `--expand-usepackage` / `--expand-bbl`, so local `.sty`/`.cls`/`.bbl` are not inlined. The
  latexpand behaviour is per its documentation; it was not run here.
- **Lost:** all non-TeX assets (images, PDFs, CSV/DAT/JSON data, code listings), local style and class files, the
  archive file list, which file is the main document, and **the path of the `.tex` file inside the archive**. That path
  is needed to resolve relative asset paths.
  - By contrast, the GitHub extractor stores `"path"` (`GitHub/extractor_github.py` L68-71).

### B2. Single-file submissions are rejected [exec]
arXiv serves a single-file source as a **gzipped TeX file, not a tar archive**
([arXiv: unpacking](https://info.arxiv.org/help/unpack.html)). `safe_extract_tarball` (L86-94) opens with
`tarfile.open(mode="r:*")`, gets a `ReadError`, and returns `False`. `process_tarball` then returns silently (L123-124).

Executed on synthetic bytes:
- gzipped tar → `True`, `['main.tex']`
- gzipped single `.tex` → `False`, `[]`

`ArXiv/cleaner.py` L200-203 does have a gzip fallback; the post-2021 extractor does not. How many papers this affects
was **not measured**.

### B3. `ROOT_DIR` is undefined [static, read]
`fetch_and_process` reads `ROOT_DIR` (L158), which is never assigned or imported in the module. This was found by an
automated check of names read but never bound. Every call would raise `NameError` before downloading, and
the exception is swallowed at L266-270. As released, the script would process nothing. Presumably the authors
define it locally. Not executed, because running it would start network scraping.

### B4. Other robustness issues [read]
- The extraction buffer is flushed only inside a bare `except:` (L273-274). On normal completion the final partial chunk
  (fewer than `CHUNK_SIZE`=200 records) is never written.
- `append_to_buffer` / `flush_extraction_buffer` mutate globals from `NUM_WORKERS`=2 threads without a lock (L53-70).
- `tar.extractall` without a member filter (L89) on untrusted archives allows path traversal (`../`, absolute paths,
  links). The same pattern appears in `cleaner.py` and `extractor_github.py`.
- The User-Agent and Accept headers are placeholders (L112-115).

## C. Related places that also strip dependencies [read]
- `TeX_SE/tex_stackexchange.py` L97-111 (`filter_tikz_code`): line-wise removal of `\input`, `\includegraphics` and
  `\includepdf`.

## D. Implications for our benchmark pipeline

1. Run dependency detection on the **original** source, before any removal. Store a per-figure dependency manifest
   (command, target, status, resolved path, line).
2. Keep the archive, or at least every referenced asset plus the archive file list, the main-file guess and each
   `.tex` file's relative path.
3. Handle gzipped single-file submissions; count and log every skipped or failed paper.
4. Keep the preamble definitions (`\newcommand`, `\definecolor`, `\pgfplotsset`, local `.sty`), because they are
   asset type 4 ("Definitions").
5. Extract archives with `tarfile` `filter="data"` (or equivalent checks) and compile only inside a container.
