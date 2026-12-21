# figdeps detector: scope, semantics and unsupported cases

Code: `src/figdeps/detector.py`. Tests: `tests/test_detector.py`, `tests/test_resolution.py`.

## What it does

1. **Mask:** blank out `%` comments (respecting `\%` and `\\%`), the bodies of `verbatim`, `verbatim*`, `Verbatim`,
   `lstlisting`, `minted` and `comment`, and single-line `\verb` arguments. Length and newlines are preserved, so
   offsets and line numbers stay valid.
2. **Detect:** find known command names and parse their arguments with a balanced-group parser. Nested `{}` in options
   are handled, and `]` closes an optional argument only at brace depth 0, as in TeX.
3. **Classify** each target:
   - `path`: literal file name
   - `dynamic`: contains `\macro` or `#n`, so it is never resolved
   - `inline_data`: table data written inline
   - `table_ref`: `{\macro}` that refers to a table loaded elsewhere
   - `empty`
   - `malformed`: a group was opened but never closed. Reported, not dropped.
4. **Resolve** (optional, `resolve_references` / `scan_file`) against `base_dir` and `root`:
   - `found` (with the resolved path)
   - `missing`
   - `outside_root`: absolute, or escapes the root; never looked at
   - non-path kinds keep their kind as status.

## Supported commands

| Category | Command | File argument | Extensions tried if none given |
|---|---|---|---|
| visual | `\includegraphics*[..][..]{f}` | 1st mandatory | pdftex.def list (`.pdf .png .jpg .mps .jpeg .jbig2 .jb2`, upper-case variants, `.eps`) |
| visual | `\includepdf[..]{f}` | 1st | `.pdf` |
| visual | `\includesvg[..]{f}` | 1st | `.svg` |
| visual | `\pgfimage[..]{f}` | 1st | graphics list |
| visual | `\pgfdeclareimage[..]{name}{f}` | 2nd | graphics list |
| visual | `\addplot graphics[..]{f}` | | graphics list |
| data | `\addplot[3][+][..] table[..]{f}` | | none (exact) |
| data | `\addplot ... file[..]{f}` | | exact |
| data | `\pgfplotstableread[..]{f}\macro` or `{\macro}` | 1st; also records the bound macro | exact |
| data | `\pgfplotstabletypeset[..]{f or \macro}` | 1st | exact |
| data | `\csvreader[..]{f}{..}{..}`, `\csvautotabular`, `\csvautobooktabular` | 1st | exact |
| data | `\DTLloaddb[..]{db}{f}` | 2nd | exact |
| typeset | `\lstinputlisting[..]{f}`, `\verbatiminput{f}` | 1st | exact |
| typeset | `\inputminted[..]{lang}{f}` | 2nd | exact |
| tex_source | `\input{f}`, `\input f` (space-delimited), `\include{f}`, `\subfile{f}` | 1st | `.tex`, then as-is |
| tex_source | `\includestandalone[..]{f}` | 1st | `.tex`, `.pdf` |
| tex_source | `\import{dir/}{f}`, `\subimport{dir/}{f}` | joined | `.tex` |

`\graphicspath{{a/}{b/}}` is parsed; the last declaration wins. It is applied to `\includegraphics` only, after
`base_dir`.

Relative paths resolve against `base_dir`, which is **the directory TeX compiles in (the main document's)**, not the
directory of an `\input`-ed file. `scan_file` defaults `base_dir` to the scanned file's own directory. For a
sub-file, pass the main document's directory (see `test_nested_input_resolves_relative_to_main_document`).

Existence checks are **case-exact on every OS**, to match Linux TeX. `figs/casetest.png` does not match
`figs/CaseTest.png`, even on Windows.

## Unsupported cases (known, documented, not silently mishandled)

### 1. Dynamic, macro-generated paths
Reported as `kind="dynamic"` with the raw target, and never resolved:
- `\includegraphics{\figdir/logo}` (`\def` or `\newcommand` path prefixes)
- `\foreach \i in {1,2} {\includegraphics{icon\i}}` (loop variables)
- `\newcommand{\logo}[1]{\includegraphics{#1}}` (macro parameters)
- `\jobname`, `\csname ...\endcsname`, `\edef`/`\expandafter`-built names, `\pgfplotsforeachungrouped`, `\pgfmathparse`
  results

Possible next step: expand simple literal `\def`/`\newcommand` values (upstream `TexDemacro` can do this), and
enumerate `\foreach` over literal lists.

### 2. Nested dependencies
- The detector does **not recurse**. A `tex_source` reference (`\input`, `\include`, `\import`, ...) is reported, but
  its file is not opened. The caller must scan it separately with the main document's `base_dir`.
- Not followed: dependencies of dependencies, such as an `\input`-ed `.tikz` file that loads a CSV, a local `.sty`
  that `\input`s other files, or a PDF panel that embeds images. `\subimport` changes TeX's base directory for
  the sub-file; this is not modelled.
- Uses of a macro that wraps a file command are not counted. After
  `\newcommand{\logo}{\includegraphics{logo.png}}`, the definition yields one reference; each `\logo` use yields none.

### 3. Commands not detected
- Local packages and classes (`\usepackage{mystyle}` with a `mystyle.sty` in the archive, `\documentclass{local}`).
  Deciding "local" needs the archive listing.
- `\bibliography`, `\addbibresource`
- fancyvrb `\VerbatimInput`, `\csvloop`, `\DTLloadrawdb`, `\includemedia`, `\movie`
- `\datavisualization ... data[read from file=...]`
- pgfplots `table/search path` and `\pgfplotsset{table/...}` defaults
- Files created during compilation: `\addplot gnuplot` temp files, `\tikzexternalize` output, `.aux`

### 4. TeX syntax the masker or parser does not model
- `\iffalse ... \fi` and other conditionals: the content is scanned.
- Custom comment environments (`\excludecomment{foo}`), and `\verb` whose delimiters span lines.
- `\catcode` changes, active characters, `\makeatletter` tricks that redefine commands.
- A blank line (`\par`) between a command and its argument is tolerated here, but TeX would stop.
- Unbraced `\input` is recognised only when followed by a space and a target that does not start with `\`.

### 5. Heuristics
- `inline_data`: an `\addplot table`, `\pgfplotstableread` or `\pgfplotstabletypeset` argument containing whitespace,
  a newline or `\\` is treated as inline data. A data file name containing spaces would therefore be misclassified.
- Extension lists approximate pdfLaTeX defaults. XeLaTeX/LuaLaTeX and `\DeclareGraphicsExtensions` are not modelled.
- Files in the TeX distribution (for example `example-image` from `mwe`, or `\input{tikzlibraryfoo.code.tex}`) are
  reported `missing`, because kpathsea/TEXINPUTS search is not modelled.
- The root check uses normalised paths, not `realpath`. A symlink inside the root that points outside it is treated as
  inside. Archive extraction must reject links (`tarfile` `filter="data"`).
- Files are read as UTF-8 with `errors="replace"`.

## Phase 2A: ingestion and manifest

Code: `src/figdeps/ingest.py`, `src/figdeps/manifest.py`. Tests: `tests/test_ingest.py`, `tests/test_manifest.py`.

### Phase 2A limitations
- **Symlink tests:** the three real-symlink tests were skipped on the development machine (no privilege); only
  the simulated variant ran. Run `python -m pytest tests/test_resolution.py -rs` on Linux/macOS or an elevated
  Windows shell to execute them.
- **Whole-archive rejection:** one bad member rejects the archive (conservative); partial salvage is not offered.
- **Formats:** only tar, gzip(tar), gzip(single file) and plain TeX. zip, bz2 and xz are rejected as "not a tar
  archive and not a text TeX file" or fail to parse. Concatenated gzip members are rejected.
- **Memory:** archives are read and decompressed fully in memory (bounded by the limits above).
- **Single-file name:** the original file name is unknown, so it is stored as `source.tex`. Any non-NUL input that
  is not a tar is accepted as "TeX" without checking that it is LaTeX.
- **Resolution base:** all dependencies are resolved against the archive root (arXiv compiles at the top level).
  A main document in a subdirectory gives spurious `missing`. No main-file detection is attempted.
- **`\graphicspath`:** the union over all `.tex`/`.pgf` files in the archive is applied to every file.
- **Figures:** first `\end{env}` closes a figure; nested same-name environments are not handled; only
  `tikzpicture`, `circuitikz`, `tikzcd` are candidates; figures defined through macros/`\input` are found only in
  the file that contains the environment. The manifest stores offsets and hashes, not the code itself.
- **Table macros:** `table_ref` is linked to the first `\pgfplotstableread` binding that macro anywhere in the
  archive; rebinding and scoping are ignored.
- **Not followed:** dependencies inside `\input`-ed files are reported as `tex_source` references, not scanned
  (unchanged from Phase 1), though the included file is itself scanned if it is a `.tex` file of the archive and
  contains a figure.
- **Encoding:** non-UTF-8 files are decoded with replacement (`utf8_clean: false`); offsets refer to the decoded text.
- **Windows names:** names with `:`, `<>"|?*`, control characters, trailing dot or space are rejected even for
  archives that would be harmless on Linux (deliberately conservative).
- No real arXiv data has been ingested; behaviour on real archives is untested.
