"""Phase 6C: version-specific licence lookup for SHORTLISTED papers only, from the official arXiv abstract page of the exact version.

    python scripts/stage1_licence.py            # reads results/stage1/shortlist.json (list of {"arxiv_id","version",...})

One request per paper (https://arxiv.org/abs/<id>v<version>), strictly sequential, >= 12 s apart, no retry, stop on 429/403.
The licence link in the page ("Rights to this article") is recorded verbatim; if the page or link is unavailable the licence
stays "unknown". Writes results/stage1/licences.json. Nothing else is downloaded."""
from __future__ import annotations

import datetime
import json
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "stage1"
UA = "nlgad-stage1-pilot/0.1 (academic research; licence check of shortlisted papers)"
GAP = 12.0


def utc() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def main() -> int:
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else OUT / "shortlist.json"   # Phase 6D: optional list file and output file
    dst = Path(sys.argv[2]) if len(sys.argv) > 2 else OUT / "licences.json"
    sl = json.loads(src.read_text(encoding="utf-8"))["papers"]
    res, last = [], 0.0
    for p in sl:
        if last and GAP - (time.time() - last) > 0:
            time.sleep(GAP - (time.time() - last))
        url = f"https://arxiv.org/abs/{p['arxiv_id']}v{p['version']}"
        r = {"arxiv_id": p["arxiv_id"], "version": p["version"], "url": url, "utc": utc(), "licence": "unknown"}
        stop = False
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=60) as h:
                html = h.read().decode("utf-8", "replace")
                r["http_status"] = h.status
            m = re.search(r'<a[^>]*href="(https?://[^"]*licen[sc]es?[^"]*)"[^>]*>', html)
            if m and "Rights to this article" in html[max(0, m.start() - 200): m.end() + 200]:
                r["licence"] = m.group(1)
            else:
                r["note"] = "no licence link found on the version page"
        except urllib.error.HTTPError as e:
            r.update({"http_status": e.code, "note": f"HTTP {e.code}"})
            stop = e.code in (429, 403)
        except Exception as e:  # noqa: BLE001
            r["note"] = f"{type(e).__name__}: {e}"[:200]
        last = time.time()
        res.append(r)
        print(f"[licence] {p['arxiv_id']}v{p['version']}: {r['licence']} {r.get('note', '')}", file=sys.stderr)
        if stop:
            print("[licence] STOP on 429/403; partial results kept", file=sys.stderr)
            break
    dst.write_text(json.dumps({"method": __doc__.splitlines()[0], "results": res}, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
