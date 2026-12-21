"""Ingestion tests. Every archive is built in memory from synthetic bytes (no downloads)."""

import gzip
import io
import os
import tarfile
from pathlib import Path

import pytest

from figdeps.ingest import SINGLE_FILE_NAME, Limits, ingest_archive

TEX = b"% SYNTHETIC\n\\documentclass{article}\\begin{document}\\end{document}\n"


def make_tar(members, compress=False):
    """members: list of (name, kind, payload). kind in file|dir|sym|hard|fifo|chr."""
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as tf:
        for name, kind, payload in members:
            ti = tarfile.TarInfo(name)
            if kind == "file":
                ti.size = len(payload)
                tf.addfile(ti, io.BytesIO(payload))
            elif kind == "dir":
                ti.type = tarfile.DIRTYPE
                tf.addfile(ti)
            else:
                ti.type = {"sym": tarfile.SYMTYPE, "hard": tarfile.LNKTYPE,
                           "fifo": tarfile.FIFOTYPE, "chr": tarfile.CHRTYPE}[kind]
                ti.linkname = payload or ""
                tf.addfile(ti)
    data = buf.getvalue()
    return gzip.compress(data) if compress else data


def run(tmp_path, data, **limits):
    arch = tmp_path / "a.bin"
    arch.write_bytes(data)
    dest = tmp_path / "out"
    return ingest_archive(arch, dest, Limits(**limits)), dest


def assert_rejected(tmp_path, data, needle, **limits):
    res, dest = run(tmp_path, data, **limits)
    assert res.status == "rejected" and needle in res.reason, res
    assert not dest.exists() or not any(dest.iterdir())  # nothing left behind
    return res


# ------------------------------------------------------------------ accepted

@pytest.mark.parametrize("compress, fmt", [(False, "tar"), (True, "tar.gz")])
def test_tar_roundtrip_preserves_paths(tmp_path, compress, fmt):
    data = make_tar([("./", "dir", None), ("./main.tex", "file", TEX),
                     ("figs/", "dir", None), ("figs/a.png", "file", b"PNG")], compress)
    res, dest = run(tmp_path, data)
    assert (res.status, res.format) == ("ok", fmt)
    assert [f["path"] for f in res.files] == ["main.tex", "figs/a.png"]
    assert (dest / "figs" / "a.png").read_bytes() == b"PNG"
    assert res.files[0]["size"] == len(TEX) and len(res.files[0]["sha256"]) == 64


def test_single_file_gzip_submission(tmp_path):
    res, dest = run(tmp_path, gzip.compress(TEX))
    assert (res.status, res.format) == ("ok", "gzip-single-file")
    assert [f["path"] for f in res.files] == [SINGLE_FILE_NAME]
    assert (dest / SINGLE_FILE_NAME).read_bytes() == TEX


def test_plain_single_tex(tmp_path):
    res, _ = run(tmp_path, TEX)
    assert (res.status, res.format) == ("ok", "plain-single-file")


def test_extracts_into_existing_empty_dir(tmp_path):
    (tmp_path / "out").mkdir()
    res, dest = run(tmp_path, make_tar([("m.tex", "file", TEX)]))
    assert res.status == "ok" and (dest / "m.tex").exists()


# ------------------------------------------------------------------ rejected

@pytest.mark.parametrize("kind, needle", [("sym", "symlink"), ("hard", "hardlink"),
                                          ("fifo", "non-regular"), ("chr", "non-regular")])
def test_links_and_devices_rejected(tmp_path, kind, needle):
    data = make_tar([("main.tex", "file", TEX), ("evil", kind, "main.tex")])
    assert_rejected(tmp_path, data, needle)


def test_symlink_pointing_outside_rejected(tmp_path):
    assert_rejected(tmp_path, make_tar([("l", "sym", "../../etc/passwd")]), "symlink")


@pytest.mark.parametrize("name", ["../evil.tex", "a/../../evil.tex", "/abs.tex", "\\abs.tex",
                                  "C:/evil.tex", "a\\b.tex", "a/./b.tex", "a//b.tex",
                                  "a:stream.tex", "bad.tex ", "dir./f.tex"])
def test_unsafe_names_rejected(tmp_path, name):
    res = assert_rejected(tmp_path, make_tar([("ok.tex", "file", TEX), (name, "file", b"x")]), "")
    assert res.reason  # a reason is always given
    assert not (tmp_path.parent / "evil.tex").exists()


def test_unsafe_directory_name_rejected(tmp_path):
    assert_rejected(tmp_path, make_tar([("../d", "dir", None), ("m.tex", "file", TEX)]), "unsafe")


def test_oversized_member(tmp_path):
    assert_rejected(tmp_path, make_tar([("big.dat", "file", b"x" * 100)]), "limit 50", max_file_bytes=50)


def test_oversized_total(tmp_path):
    data = make_tar([("a", "file", b"x" * 60), ("b", "file", b"x" * 60)])
    assert_rejected(tmp_path, data, "total size", max_total_bytes=100)


def test_too_many_members(tmp_path):
    data = make_tar([(f"f{i}.tex", "file", b"x") for i in range(6)])
    assert_rejected(tmp_path, data, "members exceeds", max_members=5)


def test_oversized_archive_on_disk(tmp_path):
    assert_rejected(tmp_path, make_tar([("m.tex", "file", TEX)]), "limit 100", max_archive_bytes=100)


def test_gzip_bomb_rejected_without_expanding(tmp_path):
    bomb = gzip.compress(b"\0" * (20 * 2**20))          # 20 MiB of zeros, a few KiB compressed
    assert len(bomb) < 100_000
    assert_rejected(tmp_path, bomb, "decompressed size exceeds", max_total_bytes=1000, max_members=10)


def test_case_insensitive_duplicate_rejected(tmp_path):
    assert_rejected(tmp_path, make_tar([("A.tex", "file", TEX), ("a.TEX", "file", TEX)]), "duplicate")


def test_file_directory_conflict_rejected(tmp_path):
    assert_rejected(tmp_path, make_tar([("a", "file", b"x"), ("a/b.tex", "file", b"y")]), "conflict")


def test_empty_archive_rejected(tmp_path):
    assert_rejected(tmp_path, make_tar([("d/", "dir", None)]), "no regular files")


def test_corrupt_and_truncated_gzip(tmp_path):
    good = gzip.compress(TEX * 50)
    assert_rejected(tmp_path, good[:-12], "truncated")
    assert_rejected(tmp_path, b"\x1f\x8b" + b"garbage" * 5, "corrupt")


def test_trailing_data_after_gzip_rejected(tmp_path):
    assert_rejected(tmp_path, gzip.compress(TEX) + gzip.compress(TEX), "trailing data")


def test_binary_non_tar_rejected(tmp_path):
    assert_rejected(tmp_path, b"PK\x03\x04\x00\x00\x00" + bytes(100), "not a tar")


def test_nonempty_destination_refused_and_left_untouched(tmp_path):
    (tmp_path / "out").mkdir()
    (tmp_path / "out" / "keep.txt").write_text("keep")
    res, dest = run(tmp_path, make_tar([("m.tex", "file", TEX)]))
    assert res.status == "rejected" and "not an empty directory" in res.reason
    assert (dest / "keep.txt").read_text() == "keep"


def test_missing_archive_is_reported_not_raised(tmp_path):
    res = ingest_archive(tmp_path / "nope.tar", tmp_path / "out")
    assert res.status == "rejected" and "FileNotFoundError" in res.reason


def test_nothing_is_written_when_any_member_is_unsafe(tmp_path):
    data = make_tar([("good.tex", "file", TEX), ("../bad", "file", b"x")])
    res, dest = run(tmp_path, data)
    assert res.status == "rejected" and not dest.exists()


# ------------------------------------------------- Phase 2B targeted changes

@pytest.mark.parametrize("name", ["con.tex", "CON", "nul.txt", "figs/aux.png", "COM1.png", "lpt9",
                                  "Prn.tar.gz", "a/com\u00b2.tex", "CONIN$"])
def test_windows_reserved_device_names_rejected(tmp_path, name):
    assert_rejected(tmp_path, make_tar([("ok.tex", "file", TEX), (name, "file", b"x")]), "reserved")


@pytest.mark.parametrize("name", ["console.tex", "com10.tex", "auxiliary/a.tex", "nulled.png", "lpt.tex"])
def test_similar_but_legal_names_accepted(tmp_path, name):
    res, _ = run(tmp_path, make_tar([(name, "file", TEX)]))
    assert res.status == "ok", res.reason


def test_reserved_name_as_directory_rejected(tmp_path):
    assert_rejected(tmp_path, make_tar([("nul/x.tex", "file", TEX)]), "reserved")


def test_symlink_destination_rejected(tmp_path):
    real = tmp_path / "real"
    real.mkdir()
    link = tmp_path / "link"
    try:
        os.symlink(real, link, target_is_directory=True)
    except (OSError, NotImplementedError) as e:
        pytest.skip(f"cannot create symlinks here: {e}")
    arch = tmp_path / "a.tar"
    arch.write_bytes(make_tar([("m.tex", "file", TEX)]))
    res = ingest_archive(arch, link)
    assert res.status == "rejected" and "symlink" in res.reason
    assert list(real.iterdir()) == []


def test_symlink_destination_rejected_simulated(tmp_path, monkeypatch):
    # Runs where symlinks cannot be created: simulate what _is_link reports.
    from figdeps import ingest
    dest = tmp_path / "out"
    dest.mkdir()
    monkeypatch.setattr(ingest, "_is_link", lambda p: Path(p) == dest)
    arch = tmp_path / "a.tar"
    arch.write_bytes(make_tar([("m.tex", "file", TEX)]))
    res = ingest_archive(arch, dest)
    assert res.status == "rejected" and "symlink" in res.reason and list(dest.iterdir()) == []
