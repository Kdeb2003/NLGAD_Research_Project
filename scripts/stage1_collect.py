"""Phase 6C Stage 1 pilot collection: select 20 archives (2 per stratum) by a fixed rule, then download them.

    python scripts/stage1_collect.py --select-only     # writes results/stage1/selection.json (+ .sha256); no network
    python scripts/stage1_collect.py --download        # sequential download of the selected archives (max 20 in total)

SELECTION RULE (fixed before any download; rule id stage1-v1): from results/stage0/candidates.csv take the rows with
role == "candidate" (primary candidates only, never reserves). Within each of the 10 strata, order them by
sha256("stage1-v1|" + arxiv_id) ascending and take the first two. The other 30 primary candidates and all reserves are
NOT collected in this phase.

DOWNLOAD RULES (researchers' instruction): official programmatic route (export.arxiv.org/e-print/<id>v<version>), ONE
connection, strictly sequential, >= 12 s between the end of one request and the start of the next (instruction: >= 10 s),
no retries, stop the whole run on HTTP 429 or 403 (partial results kept), a failed download is recorded and is never
replaced by a reserve, never more than 20 archives in total (counted over all runs from downloads.jsonl), size cap 50 MiB
(larger responses are aborted and recorded). Every attempt is appended to results/stage1/downloads.jsonl at once.
Downloaded files are untrusted data: they go to data/raw_stage1/ (git-ignored) and are never executed or compiled here.
"""
from __future__ import annotations

import argparse
import csv
import datetime
import hashlib
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CAND = ROOT / "results" / "stage0" / "candidates.csv"
OUT = ROOT / "results" / "stage1"
RAW = ROOT / "data" / "raw_stage1"
UA = "nlgad-stage1-pilot/0.1 (academic research; sequential e-print retrieval, 20 archives)"
RULE_ID = "stage1-v1"
GAP_S = 12.0
CAP = 50 * 2**20
MAX_ARCHIVES = 20
STRATA = ["cs.LG", "cs.LO", "eess.SY", "quant-ph", "math.CT", "math.CO", "hep-th", "stat.ME", "eess.SP", "cond-mat.stat-mech"]


def utc() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def select() -> dict:
    rows = [r for r in csv.DictReader(open(CAND, encoding="utf-8")) if r["role"] == "candidate"]
    picks, rest = [], []
    for s in STRATA:
        rs = sorted((r for r in rows if r["stratum"] == s), key=lambda r: hashlib.sha256(f"{RULE_ID}|{r['arxiv_id']}".encode()).hexdigest())
        assert len(rs) == 5, (s, len(rs))
        for i, r in enumerate(rs):
            d = {"stratum": s, "arxiv_id": r["arxiv_id"], "version": r["version_seen"], "published_v1": r["published_v1"][:10],
                 "categories": r["categories"], "rank_by_hash": i + 1,
                 "url": f"https://export.arxiv.org/e-print/{r['arxiv_id']}v{r['version_seen']}"}
            (picks if i < 2 else rest).append(d)
    return {"rule_id": RULE_ID, "rule": __doc__.split("SELECTION RULE")[1].split("DOWNLOAD RULES")[0].strip(),
            "candidates_csv_sha256": sha_file(CAND), "selected": picks, "not_collected_primary": rest}


def sniff(b: bytes) -> str:
    if b[:2] == b"\x1f\x8b":
        return "gzip"
    if b[:4] == b"%PDF":
        return "pdf"
    if b[:5] in (b"<!DOC", b"<html", b"<HTML") or b[:6] == b"<?xml ":
        return "html_or_xml"
    return "other"


def download() -> int:
    sel_path = OUT / "selection.json"
    assert sel_path.exists() and (OUT / "selection.sha256").read_text().split()[0] == sha_file(sel_path), "selection.json changed or missing"
    sel = json.loads(sel_path.read_text(encoding="utf-8"))["selected"]
    assert len(sel) <= MAX_ARCHIVES
    log = OUT / "downloads.jsonl"
    done = {}
    if log.exists():
        for l in log.read_text(encoding="utf-8").splitlines():
            r = json.loads(l)
            done[r["arxiv_id"]] = r
    assert len(done) <= MAX_ARCHIVES
    RAW.mkdir(parents=True, exist_ok=True)
    last_end, consecutive_fail = 0.0, 0
    for p in sel:
        if p["arxiv_id"] in done:
            print(f"[stage1] {p['arxiv_id']}: already attempted ({done[p['arxiv_id']]['retrieval_status']}); not repeated", file=sys.stderr)
            continue
        wait = GAP_S - (time.time() - last_end)
        if last_end and wait > 0:
            time.sleep(wait)
        rec = {"arxiv_id": p["arxiv_id"], "stratum": p["stratum"], "version": p["version"], "url": p["url"], "utc_start": utc()}
        t0 = time.time()
        stop = False
        try:
            req = urllib.request.Request(p["url"], headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=120) as r:
                body = r.read(CAP + 1)
                rec.update({"http_status": r.status, "final_url": r.geturl(), "content_type": r.headers.get("Content-Type"),
                            "content_disposition": r.headers.get("Content-Disposition"), "content_length_header": r.headers.get("Content-Length"),
                            "last_modified": r.headers.get("Last-Modified")})
            if len(body) > CAP:
                rec.update({"retrieval_status": "aborted_over_size_cap", "bytes": None})
            else:
                kind = sniff(body)
                rec.update({"bytes": len(body), "sha256": hashlib.sha256(body).hexdigest(), "sniffed_format": kind})
                if kind in ("html_or_xml", "other") or len(body) == 0:
                    rec["retrieval_status"] = f"unexpected_content_{kind}"
                else:
                    f = RAW / f"arXiv-{p['arxiv_id']}v{p['version']}.src"
                    f.write_bytes(body)
                    rec.update({"saved_as": f.relative_to(ROOT).as_posix(),
                                "retrieval_status": "ok" if kind == "gzip" else "ok_but_pdf_only_no_source"})
        except urllib.error.HTTPError as e:
            rec.update({"http_status": e.code, "retrieval_status": f"http_error_{e.code}", "retry_after": e.headers.get("Retry-After")})
            stop = e.code in (429, 403)
        except Exception as e:  # noqa: BLE001 - recorded, not retried
            rec.update({"retrieval_status": f"error_{type(e).__name__}", "note": str(e)[:200]})
        last_end = time.time()
        rec.update({"utc_end": utc(), "seconds": round(last_end - t0, 2)})
        with open(log, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec) + "\n")
        print(f"[stage1] {p['arxiv_id']}v{p['version']}: {rec['retrieval_status']} {rec.get('bytes')}", file=sys.stderr)
        done[p["arxiv_id"]] = rec
        if stop:
            print(f"[stage1] STOP: HTTP {rec['http_status']}; partial results preserved, nothing retried", file=sys.stderr)
            return 3
        consecutive_fail = consecutive_fail + 1 if not rec["retrieval_status"].startswith("ok") else 0
        if consecutive_fail >= 3:
            print("[stage1] STOP: 3 consecutive failures; reporting instead of continuing", file=sys.stderr)
            return 4
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--select-only", action="store_true")
    ap.add_argument("--download", action="store_true")
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    if a.select_only:
        sp = OUT / "selection.json"
        if sp.exists():
            print("[stage1] selection.json already exists; not overwritten", file=sys.stderr)
            return 1
        sp.write_text(json.dumps(select(), indent=1) + "\n", encoding="utf-8")
        (OUT / "selection.sha256").write_text(f"{sha_file(sp)}  selection.json\n", encoding="utf-8")
        print(f"[stage1] wrote {sp}", file=sys.stderr)
        return 0
    if a.download:
        return download()
    ap.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
