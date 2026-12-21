"""Pins the upstream behaviours cited in docs/upstream_audit.md.

Runs upstream function source (extracted verbatim with `ast`) on synthetic
snippets. Skipped if the upstream checkout is absent; run
`python scripts/fetch_upstream.py` first.
"""

from pathlib import Path

import pytest

from figdeps import detect_references
from figdeps.upstream_audit import (EXTRACTOR, PINNED_SHA, audit_preamble, audit_tarball_formats,
                                    load_cases, load_constants, load_rem_ext, undefined_globals,
                                    upstream_sha, upstream_strip, FINDER)

ROOT = Path(__file__).resolve().parents[1]
UPSTREAM = ROOT / "external" / "TikZilla"
FIXTURES = ROOT / "tests" / "fixtures" / "synthetic"

pytestmark = pytest.mark.skipif(not (UPSTREAM / "DaTikZ-V4").is_dir(),
                                reason="upstream TikZilla checkout missing (scripts/fetch_upstream.py)")


@pytest.fixture(scope="module")
def ns():
    return load_rem_ext(UPSTREAM)


@pytest.fixture(scope="module")
def cases():
    return {c["id"]: c["code"] for c in load_cases(FIXTURES / "rem_ext_cases.tex")}


def test_upstream_is_at_pinned_sha():
    assert upstream_sha(UPSTREAM) == PINNED_SHA


def test_flags_enable_removal():
    flags = load_constants(UPSTREAM / FINDER, {"SAME_ENV", "REM_EXT"})
    assert flags == {"SAME_ENV": True, "REM_EXT": True}


@pytest.mark.parametrize("case, expected", [
    ("graphics_basic", "\\node at (0,0) {};"),
    ("input_braced", ""),
    ("includepdf", ""),
    ("addplot_table_plain", ";"),                                # dangling ';'
    ("addplot_table_inline_data", ";"),                          # inline data removed too
    ("pgfplotstableread_then_use", "\\loadedtable\n;"),          # dangling macro token
    ("csvreader", "{}{\\node at (\\x,\\y) {\\name};}"),          # only 1st of 3 args removed
    ("graphics_braced_name", "\\node {.png}};"),                 # unbalanced residue
])
def test_upstream_removes_with_exact_residue(ns, cases, case, expected):
    assert upstream_strip(cases[case], ns) == expected


@pytest.mark.parametrize("case", [
    "graphics_star", "graphics_two_optionals", "input_unbraced",
    "addplot_table_with_plot_options", "addplot_plus_table", "addplot3_table",
    "pgfimage", "includestandalone", "lstinputlisting",
])
def test_upstream_leaves_dependency_in_place(ns, cases, case):
    code = cases[case]
    assert upstream_strip(code, ns) == ns["remove_empty_lines"](code)
    # ... while figdeps reports a literal path for every one of them.
    assert [r.kind for r in detect_references(code)] == ["path"]


def test_definitions_lost_in_rebuilt_preamble():
    p = audit_preamble(UPSTREAM, FIXTURES / "preamble_case.tex")
    fate = {t["line"]: t["fate"] for t in p["trace"]}
    assert fate["\\newcommand{\\vect}[1]{\\mathbf{#1}}"].startswith("DROPPED: excluded")
    assert fate["\\pgfplotsset{compat=1.18}"].startswith("DROPPED")
    assert fate["\\usepackage{csvsimple}"].startswith("DROPPED")
    # colour is used in the TikZ body (fill=utnblue) but still not re-added (L108 regex).
    assert fate["\\definecolor{utnblue}{RGB}{0,90,160}"].startswith("DROPPED")
    assert fate["\\usepackage{tikz}"] == "kept in rebuilt preamble"
    assert p["expand_macros_output"] == ""
    # Control: TexDemacro does return the definitions once they are not excluded.
    assert "\\newcommand{\\vect}" in p["control_expand_macros_with_newcommands_restored"]


def test_single_file_gzip_submission_rejected():
    rows = {r["input"]: r for r in audit_tarball_formats(UPSTREAM)}
    assert rows["gzipped tar (multi-file submission)"]["safe_extract_tarball_returned"] is True
    assert rows["gzipped single .tex (single-file submission)"]["safe_extract_tarball_returned"] is False


def test_extractor_reads_undefined_root_dir():
    assert ("ROOT_DIR", 158) in undefined_globals(UPSTREAM / EXTRACTOR)
