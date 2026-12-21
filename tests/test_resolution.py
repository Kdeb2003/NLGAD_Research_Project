"""Resolution tests against the synthetic mini project tests/fixtures/synthetic/project_a."""

import json
import os
from pathlib import Path

import pytest

from figdeps import FOUND, MISSING, OUTSIDE_ROOT, TABLE_REF, detect_references, resolve_references, scan_file
from figdeps.cli import main as cli_main

PROJECT = Path(__file__).parent / "fixtures" / "synthetic" / "project_a"

# (line, target) -> (status, resolved). Written by hand from the fixture's intent, not
# copied from program output.
EXPECTED_MAIN = {
    (9, "data/results.csv"): (FOUND, "data/results.csv"),          # \pgfplotstableread
    (15, "figs/logo.png"): (FOUND, "figs/logo.png"),
    (16, "figs/logo"): (FOUND, "figs/logo.png"),                    # extension inference (.pdf absent)
    (17, "photo"): (FOUND, "img/photo.jpg"),                        # via \graphicspath
    (18, "figs/casetest.png"): (MISSING, None),                     # file is figs/CaseTest.png
    (19, "figs/does_not_exist.png"): (MISSING, None),
    (20, "sections/../figs/diagram"): (FOUND, "figs/diagram.pdf"),
    (21, "../../outside.png"): (OUTSIDE_ROOT, None),
    (22, "/etc/abs.png"): (OUTSIDE_ROOT, None),
    (30, "data/results.csv"): (FOUND, "data/results.csv"),          # \addplot[..] table[..]
    (31, "\\loadedtable"): (TABLE_REF, None),
    (32, "data/missing.csv"): (MISSING, None),
    (36, "data/results.csv"): (FOUND, "data/results.csv"),          # \csvreader
    (37, "sections/plot"): (FOUND, "sections/plot.tex"),
    (38, "listings/code.py"): (FOUND, "listings/code.py"),
    (39, "figs/diagram.pdf"): (FOUND, "figs/diagram.pdf"),          # \includepdf
}


def test_main_tex_statuses_exactly_as_expected():
    got = {(r.line, r.target): (r.status, r.resolved) for r in scan_file(PROJECT / "main.tex")}
    assert got == EXPECTED_MAIN


def test_commented_reference_absent():
    targets = [r.target for r in scan_file(PROJECT / "main.tex")]
    assert "figs/commented_out.png" not in targets


def test_nested_input_resolves_relative_to_main_document():
    # LaTeX resolves paths in an \input-ed file against the compile directory (main.tex's).
    refs = scan_file(PROJECT / "sections" / "plot.tex", base_dir=PROJECT)
    assert [(r.target, r.status) for r in refs] == [("figs/logo.png", FOUND), ("data/results.csv", FOUND)]


def test_nested_input_scanned_alone_reports_missing():
    # Scanned with its own directory as base, the same references do not resolve: this is
    # why callers must pass the main document's directory (documented limitation).
    refs = scan_file(PROJECT / "sections" / "plot.tex")
    assert {r.status for r in refs} == {MISSING}


def test_root_prevents_escaping(tmp_path):
    (tmp_path / "secret.png").write_text("x")
    proj = tmp_path / "proj"
    proj.mkdir()
    refs = resolve_references(detect_references("\\includegraphics{../secret.png}"), proj)
    assert refs[0].status == OUTSIDE_ROOT


def test_dotdot_inside_wider_root_is_allowed(tmp_path):
    (tmp_path / "shared").mkdir()
    (tmp_path / "shared" / "a.png").write_text("x")
    (tmp_path / "paper").mkdir()
    refs = resolve_references(detect_references("\\includegraphics{../shared/a.png}"),
                              tmp_path / "paper", root=tmp_path)
    assert (refs[0].status, refs[0].resolved) == (FOUND, "shared/a.png")


def test_directory_is_not_a_file(tmp_path):
    (tmp_path / "figs").mkdir()
    refs = resolve_references(detect_references("\\lstinputlisting{figs}"), tmp_path)
    assert refs[0].status == MISSING


def test_graphicspath_not_applied_to_other_commands(tmp_path):
    (tmp_path / "img").mkdir()
    (tmp_path / "img" / "a.csv").write_text("x")
    tex = "\\graphicspath{{img/}}\\csvreader{a.csv}{}{}"
    (tmp_path / "m.tex").write_text(tex)
    assert scan_file(tmp_path / "m.tex")[0].status == MISSING


def test_cli_jsonl_output(capsys):
    rc = cli_main([str(PROJECT / "main.tex"), str(PROJECT / "nope.tex")])
    out = [json.loads(l) for l in capsys.readouterr().out.splitlines()]
    assert rc == 1  # one unreadable file -> non-zero, and it is reported, not skipped
    assert len(out[0]["references"]) == len(EXPECTED_MAIN)
    assert "error" in out[1]


# ------------------------------------------------- Phase 2A regression tests

def _symlink_or_skip(link, target, is_dir=False):
    try:
        os.symlink(target, link, target_is_directory=is_dir)
    except (OSError, NotImplementedError, AttributeError) as e:
        pytest.skip(f"cannot create symlinks here: {e}")


def test_file_symlink_escaping_root_is_outside_root(tmp_path):
    (tmp_path / "secret.png").write_text("x")
    proj = tmp_path / "proj"
    proj.mkdir()
    _symlink_or_skip(proj / "logo.png", tmp_path / "secret.png")
    r = resolve_references(detect_references("\\includegraphics{logo.png}"), proj)[0]
    assert (r.status, r.resolved) == (OUTSIDE_ROOT, None)
    assert "symlink" in r.note


def test_directory_symlink_escaping_root_is_outside_root(tmp_path):
    (tmp_path / "outside").mkdir()
    (tmp_path / "outside" / "a.csv").write_text("x")
    proj = tmp_path / "proj"
    proj.mkdir()
    _symlink_or_skip(proj / "data", tmp_path / "outside", is_dir=True)
    r = resolve_references(detect_references("\\csvautotabular{data/a.csv}"), proj)[0]
    assert r.status == OUTSIDE_ROOT


def test_symlink_staying_inside_root_is_found(tmp_path):
    (tmp_path / "real").mkdir()
    (tmp_path / "real" / "a.png").write_text("x")
    _symlink_or_skip(tmp_path / "alias", tmp_path / "real", is_dir=True)
    r = resolve_references(detect_references("\\includegraphics{alias/a.png}"), tmp_path)[0]
    assert r.status == FOUND


def test_symlink_escape_logic_without_real_symlinks(tmp_path, monkeypatch):
    # Same check as above, but simulates the OS resolving the link, so it runs where
    # creating symlinks is not permitted (e.g. Windows without developer mode).
    proj = tmp_path / "proj"
    proj.mkdir()
    (proj / "logo.png").write_text("x")
    outside = str(tmp_path / "elsewhere" / "secret.png")
    real = os.path.realpath

    def fake(p, *a, **k):
        return outside if os.path.basename(str(p)) == "logo.png" else real(p, *a, **k)

    monkeypatch.setattr(os.path, "realpath", fake)
    r = resolve_references(detect_references("\\includegraphics{logo.png}"), proj)[0]
    assert r.status == OUTSIDE_ROOT


def test_escaped_candidate_does_not_hide_a_valid_one(tmp_path, monkeypatch):
    # \includegraphics{a}: a.pdf escapes (symlink), a.png is a normal file -> found.
    (tmp_path / "a.pdf").write_text("x")
    (tmp_path / "a.png").write_text("x")
    real = os.path.realpath
    monkeypatch.setattr(os.path, "realpath",
                        lambda p, *a, **k: "/nowhere/a.pdf" if str(p).endswith("a.pdf") else real(p, *a, **k))
    r = resolve_references(detect_references("\\includegraphics{a}"), tmp_path)[0]
    assert (r.status, r.resolved) == (FOUND, "a.png")
