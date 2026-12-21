"""Manifest of candidate TikZ figures and their external dependencies for one local archive.

    python -m figdeps.manifest ARCHIVE DEST_DIR [--id ID] [--out manifest.json]

`DEST_DIR` receives the safely extracted files (see ingest.py) and must be new
or empty. The manifest is JSON; a rejected archive still produces a manifest
(status "rejected" plus the reason), so failures are counted, not lost.

Conventions and assumptions (see docs/detector_scope.md):
  * Paths are POSIX paths relative to the archive root.
  * Dependencies are resolved against the archive root, i.e. TeX is assumed to
    run at the top level, as arXiv does. A main document in a subdirectory
    will show spurious `missing` statuses.
  * Offsets (`start`, `end`) index the UTF-8 text decoded with errors="replace";
    `utf8_clean` says whether replacement happened.
  * A figure is a tikzpicture / circuitikz / tikzcd environment found outside
    comments and verbatim blocks; the first matching \\end closes it (nested
    environments of the same name are not handled). An unterminated one is kept
    with status "unterminated".
  * Dependencies of a figure are the references lying inside it. References
    elsewhere in the same file are listed as `unattached_references`.
  * A `table_ref` (\\addplot table {\\macro}) is linked to the first \\pgfplotstableread
    that binds that macro anywhere in the archive (`bound_to`); rebinding is not tracked.
  * `inline_data`, `empty` and `malformed` references are listed but flagged `external: false` and excluded
    from all dependency counts. All counts are over *literal-syntax detection*, not verified correctness.
  * Nothing is followed recursively (no scanning of \\input-ed files).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

from .detector import (TABLE_REF, _LineIndex, detect_references, find_graphicspath, mask_non_code,
                       resolve_references, table_bindings)
from .ingest import IngestResult, Limits, ingest_archive

FIGURE_ENVS = ("tikzpicture", "circuitikz", "tikzcd")
_BEGIN = re.compile(r"\\begin\s*\{(" + "|".join(FIGURE_ENVS) + r")\}")
TEX_SUFFIXES = (".tex", ".pgf", ".tikz")
# Reference kinds that are NOT external-file dependencies. They stay listed (flagged
# `external: false`) but are excluded from every dependency count.
NON_EXTERNAL_KINDS = ("inline_data", "empty", "malformed")
_REF_FIELDS = ("command", "category", "target", "kind", "line", "status", "resolved", "note")


def _slim(ref) -> dict:
    d = {k: getattr(ref, k) for k in _REF_FIELDS}
    d["external"] = ref.kind not in NON_EXTERNAL_KINDS
    if ref.options:
        d["options"] = list(ref.options)
    return d


def _find_figures(masked: str) -> list[tuple[str, int, int, str]]:
    figs = []
    pos = 0
    while True:
        m = _BEGIN.search(masked, pos)
        if not m:
            return figs
        env = m.group(1)
        end_m = re.compile(r"\\end\s*\{" + env + r"\}").search(masked, m.end())
        if end_m:
            figs.append((env, m.start(), end_m.end(), "ok"))
            pos = end_m.end()
        else:
            figs.append((env, m.start(), len(masked), "unterminated"))
            return figs


def _read_text(path: Path) -> tuple[str, bool]:
    raw = path.read_bytes()
    try:
        return raw.decode("utf-8"), True
    except UnicodeDecodeError:
        return raw.decode("utf-8", errors="replace"), False


def build_manifest(archive: str | Path, dest: str | Path, archive_id: str | None = None,
                   limits: Limits = Limits()) -> dict:
    aid = archive_id or Path(archive).name
    res: IngestResult = ingest_archive(archive, dest, limits)
    try:
        h = hashlib.sha256()
        with open(archive, "rb") as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b""):
                h.update(chunk)
        digest = h.hexdigest()
    except OSError:
        digest = None
    manifest = {"archive_id": aid, "archive_file": Path(archive).name, "archive_sha256": digest,
                "status": res.status,
                "reason": res.reason, "format": res.format, "files": [], "figures": [],
                "summary": {}}
    if res.status != "ok":
        manifest["summary"] = {"figures": 0}
        return manifest

    root = Path(dest)
    tex_paths = [f["path"] for f in res.files if f["path"].lower().endswith(TEX_SUFFIXES)]
    texts = {p: _read_text(root.joinpath(*p.split("/"))) for p in tex_paths}
    graphics_paths: list[str] = []
    for p in tex_paths:
        graphics_paths += [g for g in find_graphicspath(texts[p][0]) if g not in graphics_paths]

    status_counts: dict[str, int] = {}
    non_external: dict[str, int] = {}
    n_fig = 0
    file_entries = {f["path"]: {**f, "is_tex": f["path"] in texts, "figures": 0} for f in res.files}
    all_refs = {p: resolve_references(detect_references(texts[p][0]), root, root, graphics_paths)
                for p in tex_paths}
    bindings: dict = {}  # macro -> (file, \\pgfplotstableread ref); first binding in archive order wins
    for p in tex_paths:
        for macro, ref in table_bindings(all_refs[p]).items():
            bindings.setdefault(macro, (p, ref))
    for p in tex_paths:
        text, clean = texts[p]
        file_entries[p]["utf8_clean"] = clean
        masked = mask_non_code(text)
        index = _LineIndex(text)
        refs = all_refs[p]
        used = set()
        for k, (env, a, b, st) in enumerate(_find_figures(masked)):
            deps = []
            for i, r in enumerate(refs):
                if a <= r.start and r.end <= b:
                    used.add(i)
                    d = _slim(r)
                    if r.kind == TABLE_REF and r.bound_macro in bindings:
                        src_file, src = bindings[r.bound_macro]
                        d["bound_to"] = {"file": src_file, "line": src.line, "target": src.target,
                                         "status": src.status, "resolved": src.resolved}
                    deps.append(d)
                    if d["external"]:
                        status_counts[r.status] = status_counts.get(r.status, 0) + 1
                    else:
                        non_external[r.kind] = non_external.get(r.kind, 0) + 1
            code = text[a:b]
            manifest["figures"].append({
                "figure_id": f"{aid}:{p}:{k}", "source_path": p, "env": env, "status": st,
                "line_start": index.pos(a)[0], "line_end": index.pos(max(b - 1, a))[0],
                "start": a, "end": b, "chars": len(code),
                "sha256": hashlib.sha256(code.encode("utf-8", errors="replace")).hexdigest(),
                "dependencies": deps,
            })
            n_fig += 1
            file_entries[p]["figures"] += 1
        file_entries[p]["unattached_references"] = [_slim(r) for i, r in enumerate(refs)
                                                    if i not in used]
    manifest["files"] = list(file_entries.values())
    manifest["graphics_paths"] = graphics_paths
    manifest["summary"] = {
        "figures": n_fig,
        "figures_with_dependencies": sum(1 for f in manifest["figures"]
                                         if any(d["external"] for d in f["dependencies"])),
        "dependency_status_counts": dict(sorted(status_counts.items())),
        "non_external_references_in_figures": dict(sorted(non_external.items())),
        "tex_files": len(tex_paths),
    }
    return manifest


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="figdeps.manifest", description=__doc__.splitlines()[0])
    ap.add_argument("archive")
    ap.add_argument("dest", help="new or empty directory for the extracted files")
    ap.add_argument("--id", help="archive id (default: file name)")
    ap.add_argument("--out", help="write JSON here (default: stdout)")
    a = ap.parse_args(argv)
    m = build_manifest(a.archive, a.dest, a.id)
    text = json.dumps(m, indent=2, ensure_ascii=False) + "\n"
    if a.out:
        Path(a.out).write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    print(f"[manifest] {m['archive_id']}: {m['status']}"
          f"{' (' + m['reason'] + ')' if m['reason'] else ''}; {m['summary']}", file=sys.stderr)
    return 0 if m["status"] == "ok" else 1


if __name__ == "__main__":
    raise SystemExit(main())
