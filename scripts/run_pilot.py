"""Process locally downloaded arXiv source archives: manifest + CSV summaries. No network, no TeX.

    python scripts/run_pilot.py [--raw data/raw] [--out results/pilot] [--work data/pilot_work] [--keep-extracted]

Inputs:  every regular file directly inside --raw (sorted by name; hidden files skipped).
Outputs (under --out):
    pilot_manifest.json   run metadata + one entry per archive (full per-archive manifests inside)
    archives.csv          one row per archive (id, sha256, status, reason, counts)
    references.csv        one row per detected reference inside a candidate figure (for hand review)

Every archive gets a row, including rejected ones and ones that raise an unexpected error; nothing is skipped
silently. Output is deterministic for the same inputs (timestamp only in the `run` block).

CAVEAT (also written into the manifest): dependency statuses come from static detection plus archive-wide
heuristics (archive-root resolution, union of \\graphicspath, first-binding table macros). They are NOT verified
against ground truth; no accuracy of any kind is claimed.
"""

from __future__ import annotations

import argparse
import csv
import datetime
import json
import platform
import shutil
import subprocess
import sys
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from figdeps import __version__  # noqa: E402
from figdeps.ingest import Limits  # noqa: E402
from figdeps.manifest import NON_EXTERNAL_KINDS, build_manifest  # noqa: E402

CAVEAT = ("Heuristic, statically detected dependencies. Resolution assumes TeX runs at the archive root, "
          "unions all \\graphicspath declarations, links table macros to the first binding in the archive, and "
          "does not follow \\input recursively. Not verified against ground truth; no accuracy is claimed. "
          "LaTeX was not compiled.")
STATUSES = ("found", "missing", "outside_root", "dynamic", "table_ref", "unchecked")
ARCHIVE_SUFFIXES = (".tar.gz", ".tgz", ".tar", ".gz")


def archive_id(path: Path) -> str:
    n = path.name
    for suf in ARCHIVE_SUFFIXES:
        if n.lower().endswith(suf):
            return n[: -len(suf)]
    return path.stem


def git_sha() -> str | None:
    try:
        out = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True)
        return out.stdout.strip() or None
    except OSError:
        return None


def error_manifest(path: Path, aid: str, exc: BaseException) -> dict:
    return {"archive_id": aid, "archive_file": path.name, "archive_sha256": None, "status": "error",
            "reason": f"{type(exc).__name__}: {exc}", "format": "", "files": [], "figures": [],
            "summary": {"figures": 0}, "traceback": traceback.format_exc()}


def row_for(m: dict) -> dict:
    s = m.get("summary", {})
    counts = s.get("dependency_status_counts", {})
    non_ext = s.get("non_external_references_in_figures", {})
    row = {"archive_id": m["archive_id"], "archive_file": m["archive_file"],
           "sha256": m.get("archive_sha256") or "", "status": m["status"], "reason": m.get("reason", ""),
           "format": m.get("format", ""), "n_files": len(m.get("files", [])),
           "n_tex_files": s.get("tex_files", 0), "n_figures": s.get("figures", 0),
           "n_figures_unterminated": sum(1 for f in m.get("figures", []) if f["status"] != "ok"),
           "n_figures_with_external_refs": s.get("figures_with_dependencies", 0),
           "n_external_refs": sum(counts.values())}
    row.update({f"refs_{k}": counts.get(k, 0) for k in STATUSES})
    row.update({f"non_external_{k}": non_ext.get(k, 0) for k in NON_EXTERNAL_KINDS})
    return row


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--raw", default=str(ROOT / "data" / "raw"))
    ap.add_argument("--out", default=str(ROOT / "results" / "pilot"))
    ap.add_argument("--work", default=str(ROOT / "data" / "pilot_work"))
    ap.add_argument("--keep-extracted", action="store_true", help="keep extracted archives under --work")
    a = ap.parse_args(argv)

    raw, out, work = Path(a.raw), Path(a.out), Path(a.work)
    if not raw.is_dir():
        print(f"[pilot] input directory not found: {raw}", file=sys.stderr)
        return 2
    archives = sorted((p for p in raw.iterdir() if p.is_file() and not p.name.startswith(".")),
                      key=lambda p: p.name)
    if not archives:
        print(f"[pilot] no archives in {raw}; nothing processed and no output written", file=sys.stderr)
        return 3
    ids = [archive_id(p) for p in archives]
    dup = sorted({i for i in ids if ids.count(i) > 1})
    if dup:
        print(f"[pilot] duplicate archive ids {dup}; rename the files", file=sys.stderr)
        return 2

    out.mkdir(parents=True, exist_ok=True)
    manifests = []
    for p, aid in zip(archives, ids):
        dest = work / aid
        if dest.exists():
            shutil.rmtree(dest)  # leftover from an earlier run of this script
        try:
            m = build_manifest(p, dest, aid, Limits())
        except Exception as e:  # noqa: BLE001 - recorded, never skipped
            m = error_manifest(p, aid, e)
        finally:
            if not a.keep_extracted and dest.exists():
                shutil.rmtree(dest, ignore_errors=True)
        manifests.append(m)
        print(f"[pilot] {aid}: {m['status']}{' - ' + m['reason'] if m['reason'] else ''}", file=sys.stderr)

    rows = [row_for(m) for m in manifests]
    totals = {k: sum(r[k] for r in rows) for k in rows[0] if isinstance(rows[0][k], int)}
    run = {"generated_at_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "figdeps_version": __version__, "git_head": git_sha(), "python": platform.python_version(),
           "platform": platform.platform(), "raw_dir": str(raw), "limits": Limits().__dict__,
           "n_archives": len(rows), "n_ok": sum(r["status"] == "ok" for r in rows),
           "n_rejected": sum(r["status"] == "rejected" for r in rows),
           "n_error": sum(r["status"] == "error" for r in rows), "totals": totals, "caveat": CAVEAT}
    (out / "pilot_manifest.json").write_text(
        json.dumps({"run": run, "archives": manifests}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    with open(out / "archives.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)

    ref_cols = ["archive_id", "figure_id", "source_path", "env", "figure_status", "line", "command", "category",
                "kind", "external", "target", "status", "resolved", "note"]
    with open(out / "references.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=ref_cols, lineterminator="\n")
        w.writeheader()
        for m in manifests:
            for f in m["figures"]:
                for d in f["dependencies"]:
                    w.writerow({"archive_id": m["archive_id"], "figure_id": f["figure_id"],
                                "source_path": f["source_path"], "env": f["env"], "figure_status": f["status"],
                                **{k: d.get(k) if d.get(k) is not None else "" for k in
                                   ("line", "command", "category", "kind", "external", "target", "status",
                                    "resolved", "note")}})
    print(f"[pilot] {run['n_archives']} archives: ok={run['n_ok']} rejected={run['n_rejected']} "
          f"error={run['n_error']}; wrote {out}", file=sys.stderr)
    return 0 if run["n_rejected"] + run["n_error"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
