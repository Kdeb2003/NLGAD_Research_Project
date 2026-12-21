"""Static detection of literal external file references in LaTeX/TikZ source.

Design (Phase 1 prototype):

* Purely static: no TeX is executed, no macros are expanded. A reference whose
  target contains a macro (``\\figdir/a.png``, ``img\\i``) or a parameter
  (``#1``) is reported with ``kind="dynamic"`` and is never resolved.
* Comments, verbatim-like environments and ``\\verb`` are blanked out first
  (same length, newlines kept) so that offsets and line numbers still refer
  to the original text.
* Commands are found with a regex on the masked text; their arguments are
  read with a small balanced-group parser (handles nested braces in options).
* Resolution against a directory is a separate step (`resolve_references`).

See docs/detector_scope.md for the list of supported commands and the
documented unsupported cases.
"""

from __future__ import annotations

import os
import re
from bisect import bisect_right
from dataclasses import asdict, dataclass, replace
from pathlib import Path, PurePosixPath
from typing import Iterable, Sequence

# ---------------------------------------------------------------------------
# Vocabulary
# ---------------------------------------------------------------------------

# Categories follow the asset types in the research objectives.
VISUAL = "visual"          # images, logos, PDF panels, icons
DATA = "data"              # CSV/TSV/DAT/JSON tables
TYPESET = "typeset"        # code listings, verbatim text
TEX_SOURCE = "tex_source"  # included TeX: may hold tables, equations, definitions

# Syntactic kind of the referenced target (set by detection).
PATH = "path"                # a literal file name
DYNAMIC = "dynamic"          # contains a macro or #parameter -> not resolvable statically
INLINE_DATA = "inline_data"  # table data written inline, not an external file
TABLE_REF = "table_ref"      # \addplot table {\macro}: refers to a table loaded elsewhere
EMPTY = "empty"              # e.g. \includegraphics{}
MALFORMED = "malformed"      # an argument group was opened but never closed

# Resolution status (set by resolve_references). Non-path kinds keep their kind as status.
UNCHECKED = "unchecked"
FOUND = "found"
MISSING = "missing"
OUTSIDE_ROOT = "outside_root"  # absolute path or escapes the project root; never followed

# Extensions pdfTeX's graphics driver tries when none is given (pdftex.def default list).
GRAPHICS_EXTS = (".pdf", ".png", ".jpg", ".mps", ".jpeg", ".jbig2", ".jb2",
                 ".PDF", ".PNG", ".JPG", ".JPEG", ".JBIG2", ".JB2", ".eps")
TEX_EXTS = (".tex",)


@dataclass(frozen=True)
class Reference:
    """One occurrence of a file-referencing command."""

    command: str                 # e.g. "includegraphics", "addplot table"
    category: str                # VISUAL / DATA / TYPESET / TEX_SOURCE
    target: str                  # argument text as written (whitespace/quotes stripped)
    kind: str                    # PATH / DYNAMIC / INLINE_DATA / TABLE_REF / EMPTY / MALFORMED
    line: int                    # 1-based line of the command in the original text
    column: int                  # 1-based column
    start: int                   # character offsets [start, end) into the original text
    end: int
    options: tuple[str, ...] = ()        # optional-argument contents, in order
    candidates: tuple[str, ...] = ()     # file names TeX would try (PATH only)
    bound_macro: str | None = None       # \pgfplotstableread target, or macro used by TABLE_REF
    note: str = ""
    status: str = UNCHECKED
    resolved: str | None = None          # POSIX path relative to root, if FOUND

    def to_dict(self) -> dict:
        d = asdict(self)
        d["options"] = list(self.options)
        d["candidates"] = list(self.candidates)
        return d


@dataclass(frozen=True)
class _Spec:
    category: str
    n_mandatory: int = 1          # mandatory {...} groups belonging to the command
    path_arg: int = 0             # which mandatory group holds the file name
    star: bool = False            # accepts a * variant
    max_optional: int = 1         # [...] groups allowed before the first mandatory group
    extensions: tuple[str, ...] = ()
    table_content: bool = False   # argument may be inline data or a \macro instead of a file


# Commands whose file argument is a plain mandatory group.
_SIMPLE: dict[str, _Spec] = {
    # visual assets
    "includegraphics": _Spec(VISUAL, star=True, max_optional=2, extensions=GRAPHICS_EXTS),
    "includepdf": _Spec(VISUAL, extensions=(".pdf",)),
    "includesvg": _Spec(VISUAL, extensions=(".svg",)),
    "pgfimage": _Spec(VISUAL, extensions=GRAPHICS_EXTS),
    "pgfdeclareimage": _Spec(VISUAL, n_mandatory=2, path_arg=1, extensions=GRAPHICS_EXTS),
    # structured data
    "csvreader": _Spec(DATA, n_mandatory=3),
    "csvautotabular": _Spec(DATA),
    "csvautobooktabular": _Spec(DATA),
    "pgfplotstabletypeset": _Spec(DATA, table_content=True),
    "DTLloaddb": _Spec(DATA, n_mandatory=2, path_arg=1),
    # typeset content
    "lstinputlisting": _Spec(TYPESET),
    "verbatiminput": _Spec(TYPESET),
    "inputminted": _Spec(TYPESET, n_mandatory=2, path_arg=1),
    # included TeX (content type unknown until the file itself is read)
    "input": _Spec(TEX_SOURCE, max_optional=0, extensions=TEX_EXTS),
    "include": _Spec(TEX_SOURCE, max_optional=0, extensions=TEX_EXTS),
    "subfile": _Spec(TEX_SOURCE, max_optional=0, extensions=TEX_EXTS),
    "includestandalone": _Spec(TEX_SOURCE, extensions=(".tex", ".pdf")),
}
_IMPORT = {"import", "subimport"}           # \import{dir/}{file}
_SPECIAL = {"addplot", "pgfplotstableread"} | _IMPORT
_ALL_NAMES = set(_SIMPLE) | _SPECIAL

_CMD_RE = re.compile(r"\\([A-Za-z@]+)")
_VERBATIM_ENVS = ("verbatim", "verbatim*", "Verbatim", "Verbatim*", "lstlisting", "minted", "comment")
_BEGIN_VERB_RE = re.compile(r"\\begin\s*\{(" + "|".join(re.escape(e) for e in _VERBATIM_ENVS) + r")\}")
_ADDPLOT_SOURCE_RE = re.compile(r"(table|file|graphics)(?![A-Za-z@])")
_MACRO_ONLY_RE = re.compile(r"\\[A-Za-z@]+")
_UNBRACED_INPUT_RE = re.compile(r"[^\s{}%\\]+")


# ---------------------------------------------------------------------------
# Masking of non-code regions
# ---------------------------------------------------------------------------

def mask_non_code(text: str) -> str:
    """Return `text` with comments, verbatim-like environment bodies and \\verb
    arguments replaced by spaces. Length and newlines are preserved."""
    out = list(text)
    n = len(text)
    i = 0

    def blank(a: int, b: int) -> None:
        for k in range(a, b):
            if out[k] not in "\r\n":
                out[k] = " "

    while i < n:
        c = text[i]
        if c == "%":
            j = text.find("\n", i)
            j = n if j == -1 else j
            blank(i, j)
            i = j
            continue
        if c != "\\":
            i += 1
            continue
        # c is a backslash
        m = _BEGIN_VERB_RE.match(text, i)
        if m:
            env = m.group(1)
            end_m = re.compile(r"\\end\s*\{" + re.escape(env) + r"\}").search(text, m.end())
            body_end = end_m.start() if end_m else n
            blank(m.end(), body_end)
            i = end_m.end() if end_m else n
            continue
        if text.startswith("\\verb", i) and not (i + 5 < n and text[i + 5].isalpha()):
            j = i + 5
            if j < n and text[j] == "*":
                j += 1
            if j < n and text[j] not in "\r\n":
                delim = text[j]
                close = text.find(delim, j + 1)
                line_end = text.find("\n", j + 1)
                line_end = n if line_end == -1 else line_end
                if close != -1 and close < line_end:
                    blank(j + 1, close)
                    i = close + 1
                    continue
        i += 2  # skip the escaped character (handles \%, \\, \{ ...)
    return "".join(out)


# ---------------------------------------------------------------------------
# Small argument parser
# ---------------------------------------------------------------------------

def _skip_ws(s: str, i: int, newlines: bool = True) -> int:
    ws = " \t\r\n" if newlines else " \t"
    while i < len(s) and s[i] in ws:
        i += 1
    return i


class _Unclosed(Exception):
    pass


def _read_group(s: str, i: int, open_ch: str) -> tuple[str, int] | None:
    """Read a balanced ``{...}`` or ``[...]`` group starting at ``s[i]``.

    Returns (content, index after the closing delimiter), or None if ``s[i]``
    is not ``open_ch``. Raises _Unclosed if the group never closes.
    ``]`` only closes an optional argument at brace depth 0, as in TeX.
    """
    if i >= len(s) or s[i] != open_ch:
        return None
    close_ch = "}" if open_ch == "{" else "]"
    depth = 0
    j = i + 1
    while j < len(s):
        c = s[j]
        if c == "\\":
            j += 2
            continue
        if c == "{":
            depth += 1
        elif c == "}":
            if depth == 0:
                if close_ch == "}":
                    return s[i + 1:j], j + 1
                raise _Unclosed()  # stray } inside [...]
            depth -= 1
        elif c == "]" and close_ch == "]" and depth == 0:
            return s[i + 1:j], j + 1
        j += 1
    raise _Unclosed()


def _read_optionals(s: str, i: int, limit: int) -> tuple[list[str], int]:
    opts: list[str] = []
    while len(opts) < limit:
        k = _skip_ws(s, i)
        g = _read_group(s, k, "[")
        if g is None:
            break
        opts.append(g[0])
        i = g[1]
    return opts, i


def _clean_target(raw: str) -> str:
    t = raw.strip()
    if len(t) >= 2 and t[0] == t[-1] == '"':  # graphicx allows "file name with spaces"
        t = t[1:-1]
    return t


def _classify(target: str, table_content: bool) -> str:
    if target == "":
        return EMPTY
    if table_content:
        if _MACRO_ONLY_RE.fullmatch(target):
            return TABLE_REF
        if "\n" in target or "\\\\" in target or re.search(r"\s", target):
            return INLINE_DATA
    if "\\" in target or "#" in target:
        return DYNAMIC
    return PATH


def _candidates(target: str, extensions: Sequence[str]) -> tuple[str, ...]:
    if not extensions:
        return (target,)
    suffix = PurePosixPath(target).suffix.lower()
    if suffix and suffix in {e.lower() for e in extensions}:
        return (target,)
    return tuple(target + e for e in extensions) + (target,)


# ---------------------------------------------------------------------------
# Detection
# ---------------------------------------------------------------------------

class _LineIndex:
    def __init__(self, text: str):
        self.starts = [0] + [m.end() for m in re.finditer(r"\n", text)]

    def pos(self, offset: int) -> tuple[int, int]:
        line = bisect_right(self.starts, offset)
        return line, offset - self.starts[line - 1] + 1


def detect_references(text: str) -> list[Reference]:
    """Find file-referencing commands in LaTeX source `text` (not resolved)."""
    masked = mask_non_code(text)
    index = _LineIndex(text)
    refs: list[Reference] = []
    for m in _CMD_RE.finditer(masked):
        name = m.group(1)
        if name not in _ALL_NAMES:
            continue
        # An odd number of backslashes before the match means this backslash is the
        # second half of "\\" (line break), so "includegraphics" is plain text.
        b = m.start()
        while b > 0 and masked[b - 1] == "\\":
            b -= 1
        if (m.start() - b) % 2 == 1:
            continue
        try:
            # Targets are read from the masked text too: a %-comment inside an
            # argument is not part of what TeX sees.
            ref = _parse_command(masked, masked, name, m.start(), m.end(), index)
        except _Unclosed:
            line, col = index.pos(m.start())
            ref = Reference(command=name, category=_category_of(name), target="", kind=MALFORMED,
                            line=line, column=col, start=m.start(), end=m.end(),
                            note="argument group opened but not closed")
        if ref is not None:
            refs.append(ref)
    return refs


def _category_of(name: str) -> str:
    if name in _SIMPLE:
        return _SIMPLE[name].category
    if name == "pgfplotstableread" or name == "addplot":
        return DATA
    return TEX_SOURCE


def _make(name, category, raw, spec_exts, table_content, start, end, index, original,
          options=(), bound_macro=None, note="") -> Reference:
    target = _clean_target(raw)
    kind = _classify(target, table_content)
    line, col = index.pos(start)
    return Reference(
        command=name, category=category, target=target, kind=kind, line=line, column=col,
        start=start, end=end, options=tuple(o.strip() for o in options),
        candidates=_candidates(target, spec_exts) if kind == PATH else (),
        bound_macro=(target if kind == TABLE_REF else bound_macro), note=note,
    )


def _parse_command(s: str, original: str, name: str, start: int, i: int, index: _LineIndex):
    if name == "addplot":
        return _parse_addplot(s, original, start, i, index)
    if name == "pgfplotstableread":
        return _parse_pgfplotstableread(s, original, start, i, index)
    if name in _IMPORT:
        return _parse_import(s, original, name, start, i, index)

    spec = _SIMPLE[name]
    if spec.star and i < len(s) and s[i] == "*":
        i += 1
    opts, i = _read_optionals(s, i, spec.max_optional)
    k = _skip_ws(s, i)  # a braced argument may follow on a later line
    if name == "input" and (k >= len(s) or s[k] != "{"):
        # TeX primitive syntax: \input file.tex (same line, after a space).
        k = _skip_ws(s, i, newlines=False)
        um = _UNBRACED_INPUT_RE.match(s, k)
        if not um or k == i:  # require at least one space after \input
            return None
        return _make(name, spec.category, original[um.start():um.end()], spec.extensions, False,
                     start, um.end(), index, original, note="unbraced \\input syntax")
    groups: list[tuple[str, int, int]] = []
    for _ in range(spec.n_mandatory):
        k = _skip_ws(s, i)
        g = _read_group(s, k, "{")
        if g is None:
            break
        groups.append((g[0], k + 1, g[1] - 1))
        i = g[1]
    if len(groups) <= spec.path_arg:
        return None  # not used with a file argument here (e.g. \let\x\includegraphics)
    _, a, b = groups[spec.path_arg]
    note = "" if len(groups) == spec.n_mandatory else "fewer mandatory arguments than expected"
    return _make(name, spec.category, original[a:b], spec.extensions, spec.table_content,
                 start, i, index, original, options=opts, note=note)


def _parse_addplot(s, original, start, i, index):
    if i < len(s) and s[i] == "3":
        i += 1
    if i < len(s) and s[i] == "+":
        i += 1
    opts, i = _read_optionals(s, i, 1)
    k = _skip_ws(s, i)
    m = _ADDPLOT_SOURCE_RE.match(s, k)
    if not m:
        return None  # coordinates / expression / gnuplot: no external file
    source = m.group(1)
    more, i = _read_optionals(s, m.end(), 1)
    k = _skip_ws(s, i)
    g = _read_group(s, k, "{")
    if g is None:
        return None
    category = VISUAL if source == "graphics" else DATA
    exts = GRAPHICS_EXTS if source == "graphics" else ()
    return _make(f"addplot {source}", category, original[k + 1:g[1] - 1], exts, source == "table",
                 start, g[1], index, original, options=opts + more)


def _parse_pgfplotstableread(s, original, start, i, index):
    opts, i = _read_optionals(s, i, 1)
    k = _skip_ws(s, i)
    g = _read_group(s, k, "{")
    if g is None:
        return None
    a, b, end = k + 1, g[1] - 1, g[1]
    # Target macro: either {\macro} or \macro
    bound = None
    k2 = _skip_ws(s, end)
    g2 = _read_group(s, k2, "{")
    if g2 is not None and _MACRO_ONLY_RE.fullmatch(g2[0].strip()):
        bound, end = g2[0].strip(), g2[1]
    else:
        mm = _MACRO_ONLY_RE.match(s, k2)
        if mm:
            bound, end = mm.group(0), mm.end()
    ref = _make("pgfplotstableread", DATA, original[a:b], (), True, start, end, index, original,
                options=opts)
    # For a TABLE_REF source (\pgfplotstableread{\other}\x) keep the source macro in note.
    if ref.kind == TABLE_REF:
        return replace(ref, bound_macro=bound, note=f"reads from table macro {ref.target}")
    return replace(ref, bound_macro=bound)


def _parse_import(s, original, name, start, i, index):
    groups = []
    for _ in range(2):
        k = _skip_ws(s, i)
        g = _read_group(s, k, "{")
        if g is None:
            return None
        groups.append(original[k + 1:g[1] - 1].strip())
        i = g[1]
    d, f = groups
    joined = f"{d}/{f}" if d and not d.endswith("/") else f"{d}{f}"
    return _make(name, TEX_SOURCE, joined, TEX_EXTS, False, start, i, index, original,
                 note="directory and file arguments joined")


def find_graphicspath(text: str) -> list[str]:
    """Directories declared with \\graphicspath{{a/}{b/}} (last declaration wins)."""
    masked = mask_non_code(text)
    dirs: list[str] = []
    for m in re.finditer(r"\\graphicspath(?![A-Za-z@])", masked):
        k = _skip_ws(masked, m.end())
        try:
            g = _read_group(masked, k, "{")
        except _Unclosed:
            continue
        if g is None:
            continue
        inner, pos, found = g[0], 0, []
        while True:
            pos = _skip_ws(inner, pos)
            try:
                gg = _read_group(inner, pos, "{")
            except _Unclosed:
                break
            if gg is None:
                break
            found.append(gg[0].strip())
            pos = gg[1]
        dirs = found
    return dirs


def table_bindings(refs: Iterable[Reference]) -> dict[str, Reference]:
    """Map macro name -> the \\pgfplotstableread reference that defines it."""
    return {r.bound_macro: r for r in refs
            if r.command == "pgfplotstableread" and r.bound_macro}


# ---------------------------------------------------------------------------
# Resolution against a directory
# ---------------------------------------------------------------------------

def _is_absolute(target: str) -> bool:
    return target.startswith(("/", "\\")) or bool(re.match(r"^[A-Za-z]:", target))


def _exists_exact_case(path: str, root: str) -> bool:
    """True if `path` (inside `root`) is a file whose every component matches
    case exactly, as on the Linux systems TeX archives are compiled on."""
    rel = os.path.relpath(path, root)
    cur = root
    for part in Path(rel).parts:
        try:
            if part not in os.listdir(cur):
                return False
        except OSError:
            return False
        cur = os.path.join(cur, part)
    return os.path.isfile(cur)


def _inside(path: str, root: str) -> bool:
    try:
        return os.path.commonpath([path, root]) == root
    except ValueError:  # different drives on Windows
        return False


def resolve_references(refs: Iterable[Reference], base_dir: str | os.PathLike,
                       root: str | os.PathLike | None = None,
                       graphics_paths: Sequence[str] = ()) -> list[Reference]:
    """Check which literal references exist on disk.

    base_dir: directory TeX would run in (the main document's directory).
              Relative paths in LaTeX resolve against it, NOT against the
              directory of an \\input-ed file.
    root:     project root; nothing outside it is ever looked at (default base_dir).
    graphics_paths: \\graphicspath entries, tried for \\includegraphics after base_dir.
    """
    base = os.path.normpath(os.path.abspath(base_dir))
    root_s = os.path.normpath(os.path.abspath(root)) if root is not None else base
    real_root = os.path.realpath(root_s)
    out = []
    for r in refs:
        if r.kind != PATH:
            out.append(replace(r, status=r.kind))
            continue
        if _is_absolute(r.target):
            out.append(replace(r, status=OUTSIDE_ROOT, note=_join_note(r.note, "absolute path")))
            continue
        dirs = [base]
        if r.command == "includegraphics":
            dirs += [os.path.normpath(os.path.join(base, gp)) for gp in graphics_paths]
        status, resolved, any_inside, escaped = MISSING, None, False, False
        for d in dirs:
            for cand in r.candidates:
                p = os.path.normpath(os.path.join(d, cand))
                if not _inside(p, root_s):
                    continue
                # Symlinks (file or directory) must not lead out of the root.
                if not _inside(os.path.realpath(p), real_root):
                    escaped = True
                    continue
                any_inside = True
                if _exists_exact_case(p, root_s):
                    status = FOUND
                    resolved = PurePosixPath(*Path(os.path.relpath(p, root_s)).parts).as_posix()
                    break
            if status == FOUND:
                break
        note = r.note
        if status != FOUND and (escaped or not any_inside):
            status = OUTSIDE_ROOT
            if escaped:
                note = _join_note(note, "symlink leads outside root")
        out.append(replace(r, status=status, resolved=resolved, note=note))
    return out


def _join_note(a: str, b: str) -> str:
    return f"{a}; {b}" if a else b


def scan_file(path: str | os.PathLike, base_dir: str | os.PathLike | None = None,
              root: str | os.PathLike | None = None) -> list[Reference]:
    """Detect and resolve references in one file.

    By default base_dir is the file's own directory; for a file that is
    \\input-ed by a main document, pass the main document's directory.
    """
    p = Path(path)
    text = p.read_text(encoding="utf-8", errors="replace")
    base = Path(base_dir) if base_dir is not None else p.parent
    return resolve_references(detect_references(text), base, root if root is not None else base,
                              find_graphicspath(text))
