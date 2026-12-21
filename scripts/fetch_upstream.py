"""Clone upstream TikZilla at the pinned commit into external/TikZilla (read-only reference copy).

Usage: python scripts/fetch_upstream.py [--dest external/TikZilla]

The clone is git-ignored. Never edit files inside it; if upstream code must be
changed, copy the relevant function into src/ with a provenance comment.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

REPO = "https://github.com/NL2G/TikZilla.git"
PINNED_SHA = "edd9eaabf34f80c28304f44c0390d43e9532feba"
ROOT = Path(__file__).resolve().parents[1]


def git(*args: str) -> str:
    return subprocess.run(["git", *args], capture_output=True, text=True, check=True).stdout.strip()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dest", default=str(ROOT / "external" / "TikZilla"))
    dest = Path(ap.parse_args().dest)
    if not dest.exists():
        dest.parent.mkdir(parents=True, exist_ok=True)
        git("clone", REPO, str(dest))
    git("-C", str(dest), "checkout", "--quiet", PINNED_SHA)
    head = git("-C", str(dest), "rev-parse", "HEAD")
    dirty = git("-C", str(dest), "status", "--porcelain")
    print(f"upstream at {dest}: HEAD={head} pinned={PINNED_SHA} clean={'yes' if not dirty else 'NO'}")
    return 0 if head == PINNED_SHA and not dirty else 1


if __name__ == "__main__":
    sys.exit(main())
