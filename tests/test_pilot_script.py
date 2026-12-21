"""run_pilot.py on synthetic archives in a temp dir (never data/raw)."""

import csv
import gzip
import importlib.util
import io
import json
import tarfile
from pathlib import Path

import pytest

SPEC = importlib.util.spec_from_file_location("run_pilot", Path(__file__).parents[1] / "scripts" / "run_pilot.py")
run_pilot = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(run_pilot)


def tgz(members):
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as tf:
        for name, payload in members:
            ti = tarfile.TarInfo(name)
            ti.size = len(payload)
            tf.addfile(ti, io.BytesIO(payload))
    return gzip.compress(buf.getvalue())


FIG = (b"\\begin{tikzpicture}\\node{\\includegraphics{a.png}};\\addplot table {d.csv};"
       b"\\addplot table {\n x y\n 1 2\n};\\end{tikzpicture}")


@pytest.fixture
def raw(tmp_path):
    d = tmp_path / "raw"
    d.mkdir()
    (d / "2401.00001.tar.gz").write_bytes(tgz([("main.tex", FIG), ("a.png", b"x")]))
    (d / "2401.00002.gz").write_bytes(gzip.compress(b"\\begin{tikzcd}\\end{tikzcd}"))   # single file
    (d / "2401.00003.tar.gz").write_bytes(tgz([("../evil.tex", b"x")]))                 # rejected
    (d / "2401.00004.bin").write_bytes(b"PK\x03\x04" + bytes(64))                       # rejected
    (d / ".hidden").write_text("ignored")
    return d


def go(raw, tmp_path, name="out"):
    out = tmp_path / name
    rc = run_pilot.main(["--raw", str(raw), "--out", str(out), "--work", str(tmp_path / "work")])
    return rc, out


def test_every_archive_has_a_row_including_failures(raw, tmp_path):
    rc, out = go(raw, tmp_path)
    assert rc == 1  # non-zero because some archives were rejected
    rows = list(csv.DictReader(open(out / "archives.csv", encoding="utf-8")))
    assert [r["archive_id"] for r in rows] == ["2401.00001", "2401.00002", "2401.00003", "2401.00004"]
    assert [r["status"] for r in rows] == ["ok", "ok", "rejected", "rejected"]
    assert all(len(r["sha256"]) == 64 for r in rows)
    assert "unsafe" in rows[2]["reason"] and rows[2]["reason"] != rows[3]["reason"]
    r0 = rows[0]
    assert (r0["n_figures"], r0["n_external_refs"], r0["refs_found"], r0["refs_missing"],
            r0["non_external_inline_data"]) == ("1", "2", "1", "1", "1")
    assert rows[1]["format"] == "gzip-single-file" and rows[1]["n_figures"] == "1"


def test_references_csv_and_manifest_content(raw, tmp_path):
    _, out = go(raw, tmp_path)
    refs = list(csv.DictReader(open(out / "references.csv", encoding="utf-8")))
    assert [(r["kind"], r["external"], r["status"]) for r in refs] == [
        ("path", "True", "found"), ("path", "True", "missing"), ("inline_data", "False", "inline_data")]
    pm = json.loads((out / "pilot_manifest.json").read_text(encoding="utf-8"))
    assert pm["run"]["n_archives"] == 4 and (pm["run"]["n_ok"], pm["run"]["n_rejected"]) == (2, 2)
    assert "no accuracy is claimed" in pm["run"]["caveat"]
    assert pm["archives"][0]["archive_sha256"] == pm["archives"][0]["archive_sha256"].lower()


def test_reproducible_apart_from_timestamp(raw, tmp_path):
    _, a = go(raw, tmp_path, "a")
    _, b = go(raw, tmp_path, "b")
    for name in ("archives.csv", "references.csv"):
        assert (a / name).read_bytes() == (b / name).read_bytes()
    ja, jb = (json.loads((x / "pilot_manifest.json").read_text(encoding="utf-8")) for x in (a, b))
    ja["run"].pop("generated_at_utc"), jb["run"].pop("generated_at_utc")
    assert ja == jb


def test_unexpected_exception_is_recorded_not_skipped(raw, tmp_path, monkeypatch):
    real = run_pilot.build_manifest

    def flaky(path, dest, aid, limits):
        if aid == "2401.00002":
            raise RuntimeError("boom")
        return real(path, dest, aid, limits)

    monkeypatch.setattr(run_pilot, "build_manifest", flaky)
    _, out = go(raw, tmp_path)
    rows = {r["archive_id"]: r for r in csv.DictReader(open(out / "archives.csv", encoding="utf-8"))}
    assert rows["2401.00002"]["status"] == "error" and "boom" in rows["2401.00002"]["reason"]
    assert rows["2401.00001"]["status"] == "ok"


def test_work_dir_cleaned_unless_kept(raw, tmp_path):
    go(raw, tmp_path)
    assert not (tmp_path / "work" / "2401.00001").exists()
    run_pilot.main(["--raw", str(raw), "--out", str(tmp_path / "o2"), "--work", str(tmp_path / "work"),
                    "--keep-extracted"])
    assert (tmp_path / "work" / "2401.00001" / "main.tex").exists()


def test_empty_raw_dir_processes_nothing_and_writes_nothing(tmp_path, capsys):
    empty = tmp_path / "raw"
    empty.mkdir()
    rc, out = go(empty, tmp_path)
    assert rc == 3 and not out.exists()
    assert "nothing processed" in capsys.readouterr().err


def test_duplicate_ids_refused(tmp_path):
    d = tmp_path / "raw"
    d.mkdir()
    (d / "x.tar.gz").write_bytes(b"1")
    (d / "x.tgz").write_bytes(b"2")
    assert go(d, tmp_path)[0] == 2
