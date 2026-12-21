"""Manifest tests on small synthetic archives (built in memory; no downloads)."""

import gzip
import io
import json
import tarfile

from figdeps.manifest import build_manifest
from figdeps.manifest import main as manifest_main

MAIN = rb"""% SYNTHETIC
\documentclass{article}
\graphicspath{{img/}}
\pgfplotstableread[col sep=comma]{data/r.csv}\tbl
\begin{document}
% \begin{tikzpicture}\includegraphics{commented.png}\end{tikzpicture}
\begin{tikzpicture}
  \node {\includegraphics{logo.png}};
  \node {\includegraphics{photo}};
  \node {\includegraphics{gone.png}};
\end{tikzpicture}
\input{sections/fig}
\begin{tikzpicture}
  \draw (0,0) -- (1,1);
\end{tikzpicture}
\end{document}
"""
SUB = rb"""\begin{circuitikz}
  \addplot table {\tbl};
  \addplot[red] table {data/r.csv};
\end{circuitikz}
\begin{tikzcd}
  A \arrow[r] & B
"""


def archive(members, tmp_path):
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as tf:
        for name, payload in members:
            ti = tarfile.TarInfo(name)
            ti.size = len(payload)
            tf.addfile(ti, io.BytesIO(payload))
    p = tmp_path / "2401.00001.gz"
    p.write_bytes(gzip.compress(buf.getvalue()))
    return p


def sample(tmp_path):
    return archive([("main.tex", MAIN), ("sections/fig.tex", SUB), ("logo.png", b"x"),
                    ("img/photo.jpg", b"x"), ("data/r.csv", b"a,b\n1,2\n")], tmp_path)


def test_figures_paths_and_dependencies(tmp_path):
    m = build_manifest(sample(tmp_path), tmp_path / "x", "2401.00001")
    assert m["status"] == "ok" and m["format"] == "tar.gz"
    figs = {(f["source_path"], f["env"], f["status"]): f for f in m["figures"]}
    assert set(figs) == {("main.tex", "tikzpicture", "ok"),            # commented-out one is absent
                         ("sections/fig.tex", "circuitikz", "ok"),
                         ("sections/fig.tex", "tikzcd", "unterminated")}
    # the second tikzpicture in main.tex has no dependencies, but is still listed
    mains = [f for f in m["figures"] if f["source_path"] == "main.tex"]
    assert [len(f["dependencies"]) for f in mains] == [3, 0]
    deps = {d["target"]: (d["status"], d["resolved"]) for d in mains[0]["dependencies"]}
    assert deps == {"logo.png": ("found", "logo.png"), "photo": ("found", "img/photo.jpg"),
                    "gone.png": ("missing", None)}
    assert mains[0]["figure_id"] == "2401.00001:main.tex:0"
    assert mains[0]["line_start"] == 7 and mains[0]["line_end"] == 11


def test_table_ref_is_linked_to_its_pgfplotstableread(tmp_path):
    m = build_manifest(sample(tmp_path), tmp_path / "x", "id")
    circ = next(f for f in m["figures"] if f["env"] == "circuitikz")
    ref = next(d for d in circ["dependencies"] if d["kind"] == "table_ref")
    # \tbl is bound in main.tex but used in sections/fig.tex: the lookup is archive-wide.
    assert ref["bound_to"] == {"file": "main.tex", "line": 4, "target": "data/r.csv",
                               "status": "found", "resolved": "data/r.csv"}


def test_files_listed_with_hashes_and_unattached_refs(tmp_path):
    m = build_manifest(sample(tmp_path), tmp_path / "x", "id")
    files = {f["path"]: f for f in m["files"]}
    assert set(files) == {"main.tex", "sections/fig.tex", "logo.png", "img/photo.jpg", "data/r.csv"}
    assert files["main.tex"]["is_tex"] and not files["logo.png"]["is_tex"]
    assert files["main.tex"]["figures"] == 2 and files["main.tex"]["utf8_clean"] is True
    un = [(r["command"], r["target"]) for r in files["main.tex"]["unattached_references"]]
    assert ("pgfplotstableread", "data/r.csv") in un and ("input", "sections/fig") in un
    assert m["graphics_paths"] == ["img/"]


def test_summary_counts(tmp_path):
    m = build_manifest(sample(tmp_path), tmp_path / "x", "id")
    s = m["summary"]
    assert s["figures"] == 4 and s["tex_files"] == 2
    assert s["figures_with_dependencies"] == 2
    assert sum(s["dependency_status_counts"].values()) == 5


def test_single_file_gzip_archive(tmp_path):
    p = tmp_path / "s.gz"
    p.write_bytes(gzip.compress(b"\\begin{tikzpicture}\\includegraphics{a.png}\\end{tikzpicture}\n"))
    m = build_manifest(p, tmp_path / "x", "single")
    assert m["format"] == "gzip-single-file"
    assert [f["source_path"] for f in m["figures"]] == ["source.tex"]
    assert m["figures"][0]["dependencies"][0]["status"] == "missing"


def test_rejected_archive_still_yields_a_manifest(tmp_path):
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as tf:
        ti = tarfile.TarInfo("../evil.tex")
        ti.size = 1
        tf.addfile(ti, io.BytesIO(b"x"))
    p = tmp_path / "bad.tar"
    p.write_bytes(buf.getvalue())
    m = build_manifest(p, tmp_path / "x", "bad")
    assert m["status"] == "rejected" and "unsafe" in m["reason"] and m["figures"] == []


def test_manifest_is_json_serialisable_and_cli_writes_it(tmp_path, capsys):
    out = tmp_path / "m.json"
    rc = manifest_main([str(sample(tmp_path)), str(tmp_path / "x"), "--id", "cli", "--out", str(out)])
    assert rc == 0
    assert json.loads(out.read_text(encoding="utf-8"))["archive_id"] == "cli"
    assert "[manifest] cli: ok" in capsys.readouterr().err
    rc = manifest_main([str(tmp_path / "missing.gz"), str(tmp_path / "y"), "--out", str(out)])
    assert rc == 1 and json.loads(out.read_text(encoding="utf-8"))["status"] == "rejected"


# ------------------------------------------------- Phase 2B targeted changes

def test_non_external_references_excluded_from_counts_but_listed(tmp_path):
    src = (b"\\begin{tikzpicture}\n"
           b"\\addplot table {\n x y\n 0 0\n};\n"                 # inline_data
           b"\\node {\\includegraphics{}};\n"                       # empty
           b"\\node {\\includegraphics{ok.png}};\n"                 # external, missing
           b"\\end{tikzpicture}\n"
           b"\\begin{tikzpicture}\\includegraphics{broken.png\\end{tikzpicture}\n")  # malformed
    p = tmp_path / "s.gz"
    p.write_bytes(gzip.compress(src))
    m = build_manifest(p, tmp_path / "x", "t")
    f0, f1 = m["figures"]
    assert [(d["kind"], d["external"]) for d in f0["dependencies"]] == [
        ("inline_data", False), ("empty", False), ("path", True)]
    assert [d["kind"] for d in f1["dependencies"]] == ["malformed"]
    s = m["summary"]
    assert s["figures"] == 2 and s["figures_with_dependencies"] == 1   # f1 has only a malformed ref
    assert s["dependency_status_counts"] == {"missing": 1}
    assert s["non_external_references_in_figures"] == {"empty": 1, "inline_data": 1, "malformed": 1}


def test_tikz_files_are_scanned(tmp_path):
    p = archive([("main.tex", b"\\input{fig}"), ("fig.tikz", b"\\begin{tikzpicture}\\end{tikzpicture}"),
                 ("FIG2.TIKZ", b"\\begin{tikzcd}\\end{tikzcd}")], tmp_path)
    m = build_manifest(p, tmp_path / "x", "t")
    assert sorted(f["source_path"] for f in m["figures"]) == ["FIG2.TIKZ", "fig.tikz"]
    assert m["summary"]["tex_files"] == 3


def test_manifest_records_archive_sha256(tmp_path):
    import hashlib
    p = sample(tmp_path)
    m = build_manifest(p, tmp_path / "x", "t")
    assert m["archive_sha256"] == hashlib.sha256(p.read_bytes()).hexdigest()
    assert build_manifest(tmp_path / "nope", tmp_path / "y", "n")["archive_sha256"] is None
