"""Run the upstream TikZilla dependency audit and write results/upstream_audit.{json,md}.

Usage (from the repository root):
    python scripts/fetch_upstream.py          # once, clones the pinned commit into external/TikZilla
    python scripts/audit_upstream.py [--upstream external/TikZilla] [--out results]

Does not import upstream modules and never modifies the upstream checkout.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from figdeps.upstream_audit import render_markdown, run_all  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--upstream", default=str(ROOT / "external" / "TikZilla"))
    ap.add_argument("--fixtures", default=str(ROOT / "tests" / "fixtures" / "synthetic"))
    ap.add_argument("--out", default=str(ROOT / "results"))
    a = ap.parse_args()

    up = Path(a.upstream)
    if not (up / "DaTikZ-V4").is_dir():
        print(f"[audit] upstream checkout not found at {up}; run scripts/fetch_upstream.py", file=sys.stderr)
        return 2
    report = run_all(up, Path(a.fixtures))
    if not report["sha_matches_pin"]:
        print(f"[audit] WARNING: upstream SHA {report['upstream_sha']} != pinned {report['pinned_sha']}",
              file=sys.stderr)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "upstream_audit.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n",
                                             encoding="utf-8")
    (out / "upstream_audit.md").write_text(render_markdown(report), encoding="utf-8")
    print(f"[audit] wrote {out / 'upstream_audit.json'} and {out / 'upstream_audit.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
