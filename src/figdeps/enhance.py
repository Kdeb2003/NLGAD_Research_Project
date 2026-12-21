"""Phase 6C: two minimal, heuristic enhancements on top of the figure manifest (no LaTeX parsing beyond masking).

1. `classify_files`: is a TeX file an *author* file, a *sample* (example output, secondary complete document) or *unreached*?
     rule 1  a path segment named example(s)/sample(s)/demo(s)                      -> sample
     rule 2  a complete document (\\documentclass + \\begin{document}) outside rule 1:
             the shallowest ones are the main document(s) -> author, deeper ones   -> sample (secondary complete document)
     rule 3  any other file whose name stem (>= 4 characters) is mentioned, outside comments/verbatim, in a file already
             classed author (transitively)                                          -> author
     otherwise                                                                      -> unreached
2. `file_level_dependencies`: file-name tokens (extension whitelist) anywhere in the FILE that holds a figure, e.g.
   macro arguments (`\\model{picture.pdf}{...}`) or `\\sbox` definitions outside the environment. A token counts only
   if it resolves to an existing file inside the archive root; tokens already found by the detector are not repeated.
   These are *possible context-level* dependencies (tier "context"), never "direct".
   v2 rule: outside the figure itself, tokens are attributed only if the file is figure-unit-like (no document body,
   section or caption), otherwise they are paper-level and ignored.

Limits (deliberate): names built at run time are invisible; a token that is not really read by TeX (a file name in
prose or in a commented-out line is excluded, one in an unused macro is not) still counts as "possible"; the stem rule
can link unrelated files with the same stem; nothing here is verified.
"""
from __future__ import annotations

import os
import re
from typing import Iterable

from .detector import mask_non_code

SAMPLE_SEGMENT = re.compile(r"(?i)(^|/)(examples?|samples?|demos?)(/|$)")
_DOC_BEGIN = re.compile(r"\\begin\s*\{document\}")
_DOC_CLASS = re.compile(r"\\documentclass")
VISUAL_EXT = (".pdf", ".png", ".jpg", ".jpeg", ".eps", ".svg", ".mps")
DATA_EXT = (".csv", ".tsv", ".dat", ".json", ".txt")
TEX_EXT = (".tex", ".tikz", ".pgf")
_EXT_ALT = "pdf|png|jpe?g|eps|svg|mps|csv|tsv|dat|json|txt|tex|tikz|pgf"
FILE_TOKEN = re.compile(r"(?<![\\\w./-])([A-Za-z0-9_][\w./-]*\.(?:" + _EXT_ALT + r"))(?![\w])")


def is_complete_document(masked: str) -> bool:
    return bool(_DOC_CLASS.search(masked) and _DOC_BEGIN.search(masked))


_PAPER_TEXT = re.compile(r"\\begin\s*\{document\}|\\(?:sub)*section\s*[\[{*]|\\caption\s*[\[{]")


def is_figure_unit_file(masked: str) -> bool:
    """False for files that look like paper text (document body, sections, captions): tokens outside the figure in such a
    file cannot be attributed to the figure (v2 rule, added in Phase 6C after the first pass over-counted)."""
    return not _PAPER_TEXT.search(masked)


def classify_files(texts: dict[str, str]) -> dict[str, dict]:
    """texts: archive-relative POSIX path -> raw TeX text. Returns path -> {"kind", "reason"}."""
    masked = {p: mask_non_code(t) for p, t in texts.items()}
    out: dict[str, dict] = {}
    for p in texts:
        if SAMPLE_SEGMENT.search(p):
            out[p] = {"kind": "sample", "reason": "path segment example/sample/demo"}
    complete = [p for p in texts if p not in out and is_complete_document(masked[p])]
    if complete:
        depth = min(p.count("/") for p in complete)
        for p in complete:
            if p.count("/") == depth:
                out[p] = {"kind": "author", "reason": "main document (shallowest complete document)"}
            else:
                out[p] = {"kind": "sample", "reason": "secondary complete document"}
    changed = True
    while changed:
        changed = False
        blob = {p: masked[p] for p, v in out.items() if v["kind"] == "author"}
        for p in texts:
            if p in out:
                continue
            stem = os.path.splitext(os.path.basename(p))[0]
            if len(stem) < 4:
                continue
            pat = re.compile(r"(?<![\w-])" + re.escape(stem) + r"(?![\w-])")
            src = next((q for q, m in blob.items() if q != p and pat.search(m)), None)
            if src:
                out[p] = {"kind": "author", "reason": f"name mentioned in {src}"}
                changed = True
    for p in texts:
        out.setdefault(p, {"kind": "unreached", "reason": "no main document mentions this file"})
    return out


def category_of(token: str) -> str:
    t = token.lower()
    if t.endswith(VISUAL_EXT):
        return "visual"
    if t.endswith(DATA_EXT):
        return "data"
    return "tex_source"


def _inside(root: str, path: str) -> bool:
    r = os.path.realpath(root)
    p = os.path.realpath(path)
    return p == r or p.startswith(r + os.sep)


def _exists_case_exact(root: str, rel: str) -> bool:
    cur = root
    for part in rel.split("/"):
        if part in ("", "."):
            continue
        try:
            if part not in os.listdir(cur):
                return False
        except OSError:
            return False
        cur = os.path.join(cur, part)
    return os.path.isfile(cur)


def resolve_token(token: str, file_path: str, root: str, graphics_paths: Iterable[str] = ()) -> str | None:
    """Candidate locations: archive root, the directory of the file, each \\graphicspath entry. Case-exact, inside root."""
    if token.startswith(("/", "~")) or ".." in token.split("/"):
        return None
    bases = ["", os.path.dirname(file_path)] + [g.strip("/") for g in graphics_paths]
    for b in bases:
        rel = "/".join(x for x in (b, token) if x)
        rel = os.path.normpath(rel).replace("\\", "/")
        if rel.startswith("..") or rel == file_path:
            continue
        if _exists_case_exact(root, rel) and _inside(root, os.path.join(root, rel)):
            return rel
    return None


def file_level_dependencies(file_path: str, text: str, root: str, graphics_paths: Iterable[str],
                            span_lines: tuple[int, int], known_resolved: set[str]) -> list[dict]:
    """Tokens of the whole file (comments/verbatim masked). `span_lines` = (first, last) line of the figure."""
    masked = mask_non_code(text)
    unit = is_figure_unit_file(masked)
    deps, seen = [], set()
    for m in FILE_TOKEN.finditer(masked):
        tok = m.group(1)
        line = masked.count("\n", 0, m.start()) + 1
        res = resolve_token(tok, file_path, root, graphics_paths)
        if not unit and not (span_lines[0] <= line <= span_lines[1]):
            continue  # paper-text file: only tokens inside the figure itself are attributed to it
        if res is None or res in known_resolved or res in seen:
            continue
        seen.add(res)
        deps.append({"token": tok, "resolved": res, "line": line, "category": category_of(tok),
                     "scope": "in_figure" if span_lines[0] <= line <= span_lines[1] else "file_level", "tier": "context"})
    return deps


# --- container kind (added in Phase 6C after reading virasoro.tex: most of its tikzpictures are math glyphs, not floats) -------
from .detector import _read_group, _Unclosed  # noqa: E402

_FLOAT_BEGIN = re.compile(r"\\begin\s*\{(figure\*?|wrapfigure|sidewaysfigure|subfigure|SCfigure)\}")
_MATH_BEGIN = re.compile(r"\\begin\s*\{(equation\*?|align\*?|eqnarray\*?|gather\*?|multline\*?|displaymath|flalign\*?)\}")
_MACRO_DEF = re.compile(r"\\(?:re|provide)?newcommand\*?\s*(?:\{\s*\\[A-Za-z@]+\s*\}|\\[A-Za-z@]+)|\\[eg]?def\s*\\[A-Za-z@]+\s*(?:#\d)*(?=\{)"
                        r"|\\(?:New|Renew|Provide|Declare)DocumentCommand\s*\{?\s*\\[A-Za-z@]+\s*\}?\s*\{[^}]*\}(?=\s*\{)")


def _env_spans(masked: str, begin: "re.Pattern[str]") -> list[tuple[int, int]]:
    spans = []
    for m in begin.finditer(masked):
        end = re.compile(r"\\end\s*\{" + re.escape(m.group(1)) + r"\}").search(masked, m.end())
        spans.append((m.start(), end.end() if end else len(masked)))
    return spans


def _macro_body_spans(masked: str) -> list[tuple[int, int]]:
    spans = []
    for m in _MACRO_DEF.finditer(masked):
        i = m.end()
        while i < len(masked):
            while i < len(masked) and masked[i] in " \t\r\n":
                i += 1
            if i < len(masked) and masked[i] == "[":
                try:
                    _, i = _read_group(masked, i, "[")
                except _Unclosed:
                    break
                continue
            break
        if i < len(masked) and masked[i] == "{":
            try:
                _, j = _read_group(masked, i, "{")
            except _Unclosed:
                continue
            spans.append((i, j))
    return spans


def container_kind(text: str, line_start: int, line_end: int) -> str:
    """'macro_body' (figure defined inside a \\newcommand/\\def: used as a glyph or snippet), 'float' (inside a figure-like
    float), 'math' (inside equation/align/...), else 'inline'. Priority: macro_body > float > math."""
    masked = mask_non_code(text)
    starts = [0]
    for ln in masked.splitlines(True):
        starts.append(starts[-1] + len(ln))
    a = starts[min(max(line_start - 1, 0), len(starts) - 1)]
    b = max(a, starts[min(line_end, len(starts) - 1)] - 1)  # end of the last line, newline excluded
    for kind, spans in (("macro_body", _macro_body_spans(masked)), ("float", _env_spans(masked, _FLOAT_BEGIN)),
                        ("math", _env_spans(masked, _MATH_BEGIN))):
        if any(s <= a and b <= e for s, e in spans):
            return kind
    return "inline"
