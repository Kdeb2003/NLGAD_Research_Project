"""Safe local ingestion of arXiv source archives (no network access).

Accepted inputs (bytes already on disk):
  * tar archive, plain or gzip-compressed (arXiv multi-file submissions);
  * gzip-compressed single TeX file (arXiv single-file submissions);
  * a plain text TeX file (treated as a single-file submission).

The whole archive is validated BEFORE anything is written. Any unsafe or
oversized member rejects the archive as a whole; the rejection and its reason
are returned, never swallowed. Files are written by this module (regular files
only, exclusive creation); `tarfile.extract*` is never used, and no link or
device is ever created.
"""

from __future__ import annotations

import hashlib
import io
import os
import re
import shutil
import tarfile
import zlib
from dataclasses import dataclass
from pathlib import Path

SINGLE_FILE_NAME = "source.tex"  # arXiv's gzip carries no usable file name
_WIN_BAD = re.compile(r'[:<>"|?*\x00-\x1f]')


@dataclass(frozen=True)
class Limits:
    max_archive_bytes: int = 50 * 2**20    # size of the file on disk (compressed)
    max_total_bytes: int = 256 * 2**20     # sum of member sizes after decompression
    max_file_bytes: int = 64 * 2**20       # any single member
    max_members: int = 5000


@dataclass
class IngestResult:
    status: str                  # "ok" | "rejected"
    reason: str = ""             # set when rejected
    format: str = ""             # "tar" | "tar.gz" | "gzip-single-file" | "plain-single-file"
    files: list[dict] = None     # [{"path", "size", "sha256"}] in archive order (ok only)
    dest: str | None = None


class Rejected(Exception):
    pass


_RESERVED = re.compile(r"^(con|prn|aux|nul|conin\$|conout\$|(com|lpt)[0-9\u00b9\u00b2\u00b3])(\..*)?$", re.I)


def _is_link(path: Path) -> bool:
    """Symlink, or a Windows reparse point (junction etc.)."""
    if path.is_symlink():
        return True
    try:
        return bool(os.lstat(path).st_file_attributes & 0x400)  # FILE_ATTRIBUTE_REPARSE_POINT
    except (AttributeError, OSError):
        return False


def _check_name(name: str) -> str:
    """Return the normalised relative POSIX path, or raise Rejected."""
    n = name
    while n.startswith("./"):
        n = n[2:]
    n = n.rstrip("/")
    if not n:
        raise Rejected(f"empty member name {name!r}")
    if n.startswith("/") or n.startswith("\\") or re.match(r"^[A-Za-z]:", n):
        raise Rejected(f"absolute path {name!r}")
    if "\\" in n:
        raise Rejected(f"backslash in path {name!r}")
    if _WIN_BAD.search(n):
        raise Rejected(f"disallowed character in path {name!r}")
    parts = n.split("/")
    if any(p in ("", ".", "..") for p in parts):
        raise Rejected(f"unsafe path component in {name!r}")
    if any(_RESERVED.match(p) for p in parts):
        raise Rejected(f"Windows reserved device name in {name!r}")
    if any(p.endswith((" ", ".")) for p in parts):
        raise Rejected(f"trailing dot/space in path component of {name!r}")
    return n


def _decompress_gzip(data: bytes, cap: int) -> bytes:
    d = zlib.decompressobj(wbits=31)  # gzip container
    try:
        out = d.decompress(data, cap + 1)  # max_length bounds memory (decompression bombs)
    except zlib.error as e:
        raise Rejected(f"corrupt gzip stream: {e}") from e
    if len(out) > cap:
        raise Rejected(f"decompressed size exceeds {cap} bytes")
    if not d.eof:
        raise Rejected("truncated gzip stream")
    if d.unused_data:
        raise Rejected("trailing data after gzip stream (concatenated members not supported)")
    return out


def _entry(path: str, content: bytes) -> dict:
    return {"path": path, "size": len(content), "sha256": hashlib.sha256(content).hexdigest()}


def _plan_tar(tf: tarfile.TarFile, lim: Limits) -> list[tuple[str, tarfile.TarInfo]]:
    plan, seen, total = [], set(), 0
    members = tf.getmembers()
    if len(members) > lim.max_members:
        raise Rejected(f"{len(members)} members exceeds limit {lim.max_members}")
    for m in members:
        if m.issym() or m.islnk():
            raise Rejected(f"{'symlink' if m.issym() else 'hardlink'} member {m.name!r}")
        if m.isdir():
            if m.name.rstrip("/") in (".", ""):  # root entry written by `tar -c .`
                continue
            _check_name(m.name)
            continue
        if not m.isreg() or m.issparse():
            raise Rejected(f"non-regular member {m.name!r} (type {m.type!r})")
        path = _check_name(m.name)
        if m.size > lim.max_file_bytes:
            raise Rejected(f"member {path!r} is {m.size} bytes, limit {lim.max_file_bytes}")
        total += m.size
        if total > lim.max_total_bytes:
            raise Rejected(f"total size exceeds {lim.max_total_bytes} bytes")
        key = path.casefold()  # case-insensitive filesystems would merge these
        if key in seen:
            raise Rejected(f"duplicate path (case-insensitive) {path!r}")
        seen.add(key)
        plan.append((path, m))
    if not plan:
        raise Rejected("archive contains no regular files")
    paths = {p.casefold() for p, _ in plan}
    for p in paths:  # a file may not also be a directory
        parts = p.split("/")
        if any("/".join(parts[:k]) in paths for k in range(1, len(parts))):
            raise Rejected(f"file/directory name conflict at {p!r}")
    return plan


def ingest_archive(archive: str | os.PathLike, dest: str | os.PathLike,
                   limits: Limits = Limits()) -> IngestResult:
    """Validate `archive` and, if safe, extract it into the new/empty directory `dest`.

    On rejection nothing remains in `dest` and the reason is returned.
    """
    dest = Path(dest)
    try:
        size = os.path.getsize(archive)
        if size > limits.max_archive_bytes:
            raise Rejected(f"archive is {size} bytes, limit {limits.max_archive_bytes}")
        if _is_link(dest):
            raise Rejected(f"destination {dest} is a symlink or reparse point")
        if dest.exists() and (not dest.is_dir() or any(dest.iterdir())):
            raise Rejected(f"destination {dest} exists and is not an empty directory")
        data = Path(archive).read_bytes()
        cap = limits.max_total_bytes + 1024 * limits.max_members + 2**20  # tar headers/padding
        compressed = data[:2] == b"\x1f\x8b"
        raw = _decompress_gzip(data, cap) if compressed else data
        files: list[tuple[str, bytes]]
        try:
            with tarfile.open(fileobj=io.BytesIO(raw), mode="r:") as tf:
                plan = _plan_tar(tf, limits)
                files = [(p, tf.extractfile(m).read()) for p, m in plan]
            fmt = "tar.gz" if compressed else "tar"
        except tarfile.ReadError:
            if b"\x00" in raw[:8192]:
                raise Rejected("not a tar archive and not a text TeX file")
            if len(raw) > limits.max_file_bytes:
                raise Rejected(f"single file is {len(raw)} bytes, limit {limits.max_file_bytes}")
            files = [(SINGLE_FILE_NAME, raw)]
            fmt = "gzip-single-file" if compressed else "plain-single-file"
    except Rejected as e:
        return IngestResult("rejected", reason=str(e), files=None)
    except (OSError, tarfile.TarError, EOFError) as e:
        return IngestResult("rejected", reason=f"{type(e).__name__}: {e}", files=None)

    created = not dest.exists()
    try:
        dest.mkdir(parents=True, exist_ok=True)
        real_dest = os.path.realpath(dest)
        for path, content in files:
            target = dest.joinpath(*path.split("/"))
            if os.path.commonpath([os.path.realpath(target.parent), real_dest]) != real_dest:
                raise Rejected(f"path {path!r} escapes destination")
            target.parent.mkdir(parents=True, exist_ok=True)
            with open(target, "xb") as fh:
                fh.write(content)
    except (Rejected, OSError) as e:
        for child in list(dest.iterdir()) if dest.exists() else []:
            shutil.rmtree(child) if child.is_dir() else child.unlink()
        if created and dest.exists():
            dest.rmdir()
        return IngestResult("rejected", reason=f"extraction failed: {e}", files=None)
    return IngestResult("ok", format=fmt, files=[_entry(p, c) for p, c in files], dest=str(dest))
