"""Command line: python -m figdeps FILE [FILE ...] [--base-dir DIR] [--root DIR]

Prints one JSON object per input file (JSON Lines) to stdout and a status
summary to stderr. Files that cannot be read are reported, not skipped.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter

from .detector import scan_file


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="figdeps", description=__doc__.splitlines()[0])
    ap.add_argument("files", nargs="+", help="LaTeX/TikZ source files")
    ap.add_argument("--base-dir", help="directory TeX would compile in (default: each file's directory)")
    ap.add_argument("--root", help="project root; references outside it are never followed (default: base dir)")
    args = ap.parse_args(argv)

    totals: Counter[str] = Counter()
    errors = 0
    for f in args.files:
        try:
            refs = scan_file(f, base_dir=args.base_dir, root=args.root)
        except OSError as e:
            errors += 1
            print(json.dumps({"file": f, "error": f"{type(e).__name__}: {e}"}))
            continue
        totals.update(r.status for r in refs)
        print(json.dumps({"file": f, "references": [r.to_dict() for r in refs]}, ensure_ascii=False))
    summary = ", ".join(f"{k}={v}" for k, v in sorted(totals.items())) or "no references"
    print(f"[figdeps] {len(args.files)} file(s), {errors} unreadable; {summary}", file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
