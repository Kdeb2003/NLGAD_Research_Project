"""Phase 6B Part 2 (Stage 0): build a candidate list of recent arXiv papers from PUBLIC METADATA ONLY.

    python scripts/stage0_arxiv_metadata.py [--seed 20261218] [--per-stratum 5] [--reserve 2]

Never downloads e-prints/sources/PDFs. Uses only the official arXiv API (export.arxiv.org/api/query) and OAI-PMH
(oaipmh.arxiv.org/oai, for the per-paper licence). Follows the arXiv API Terms of Use (read 2026-12-18): one request
at a time, >= 3.1 s between requests, no retry loop (the first HTTP error stops the run and is recorded), raw
responses cached under data/stage0_cache/ (git-ignored). Generic User-Agent without personal details.

Sampling (fixed before any result was seen): strata = 10 primary categories; for each stratum a seeded RNG picks a
random day in 2025-07-01..2026-11-30, asks for the number of submissions that day in that category (max_results=1),
then fetches one random one. Records whose PRIMARY category differs from the stratum (cross-lists) are rejected and
logged. The first `per-stratum` valid records are candidates, the next `reserve` valid ones are reserves.
Outputs: results/stage0/{candidates.csv, selection_log.json}.
"""
from __future__ import annotations

import argparse
import csv
import datetime
import hashlib
import json
import random
import re
import sys
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "data" / "stage0_cache"
OUT = ROOT / "results" / "stage0"
UA = "nlgad-stage0-metadata/0.1 (academic research; metadata only)"
MIN_GAP = 3.1
STRATA = [("cs.LG", "machine learning (architecture diagrams)"), ("cs.LO", "logic / programming languages"),
          ("eess.SY", "control / systems"), ("quant-ph", "quantum (circuit diagrams)"), ("math.CT", "category theory (tikz-cd)"),
          ("math.CO", "combinatorics (graphs)"), ("hep-th", "high-energy theory (Feynman diagrams)"),
          ("stat.ME", "statistics methodology (pgfplots)"), ("eess.SP", "signal processing (plots)"),
          ("cond-mat.stat-mech", "statistical mechanics")]
START, END = datetime.date(2025, 7, 1), datetime.date(2026, 11, 30)
NS = {"a": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom", "os": "http://a9.com/-/spec/opensearch/1.1/"}
_last = [0.0]
LOG: list[dict] = []


def fetch(url: str, timeout: int = 60) -> str:
    key = hashlib.sha256(url.encode()).hexdigest()[:24]
    f = CACHE / f"{key}.xml"
    if f.exists():
        LOG.append({"url": url, "cached": True})
        return f.read_text(encoding="utf-8")
    wait = MIN_GAP - (time.time() - _last[0])
    if wait > 0:
        time.sleep(wait)
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    t = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            body, status = r.read().decode("utf-8"), r.status
    except urllib.error.HTTPError as e:
        LOG.append({"url": url, "status": e.code, "retry_after": e.headers.get("Retry-After")})
        raise
    _last[0] = time.time()
    LOG.append({"url": url, "status": status, "bytes": len(body), "seconds": round(time.time() - t, 2),
                "utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")})
    CACHE.mkdir(parents=True, exist_ok=True)
    f.write_text(body, encoding="utf-8")
    return body


def api(cat: str, day: datetime.date, start: int, n: int) -> ET.Element:
    d = day.strftime("%Y%m%d")
    q = f"cat:{cat}+AND+submittedDate:[{d}0000+TO+{d}2359]"
    return ET.fromstring(fetch(f"https://export.arxiv.org/api/query?search_query={q}&start={start}&max_results={n}&sortBy=submittedDate&sortOrder=ascending"))


def entry_row(e: ET.Element, stratum: str) -> dict:
    g = lambda p: (e.findtext(p, namespaces=NS) or "").strip()
    aid = re.sub(r"^https?://arxiv.org/abs/", "", g("a:id"))
    prim = e.find("arxiv:primary_category", NS)
    return {"arxiv_id": re.sub(r"v\d+$", "", aid), "version_seen": (re.search(r"v(\d+)$", aid) or [None, ""])[1],
            "stratum": stratum, "primary_category": prim.get("term") if prim is not None else "",
            "categories": ";".join(c.get("term") for c in e.findall("a:category", NS)),
            "published_v1": g("a:published"), "updated": g("a:updated"), "title": re.sub(r"\s+", " ", g("a:title")),
            "comment": re.sub(r"\s+", " ", g("arxiv:comment")), "journal_ref": g("arxiv:journal_ref")}


def licence(aid: str) -> str:
    x = ET.fromstring(fetch(f"https://oaipmh.arxiv.org/oai?verb=GetRecord&identifier=oai:arXiv.org:{aid}&metadataPrefix=arXiv", timeout=20))
    el = x.find(".//{http://arxiv.org/OAI/arXiv/}license")
    return el.text.strip() if el is not None and el.text else ""


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--seed", type=int, default=20261218)
    ap.add_argument("--per-stratum", type=int, default=5)
    ap.add_argument("--reserve", type=int, default=2)
    ap.add_argument("--gap", type=float, default=3.1, help="seconds between network requests (arXiv ToU minimum 3)")
    ap.add_argument("--skip-licence", action="store_true", help="no OAI-PMH call; licence recorded as unknown")
    a = ap.parse_args()
    global MIN_GAP
    MIN_GAP = max(a.gap, 3.1)
    days = [START + datetime.timedelta(d) for d in range((END - START).days + 1)]
    cands, rejects, empties, err = [], [], [], None
    seen: set[str] = set()
    try:
        for cat, _ in STRATA:
            rng = random.Random(f"{a.seed}-{cat}")
            got, attempts = [], 0
            while len(got) < a.per_stratum + a.reserve and attempts < 40:
                attempts += 1
                day = rng.choice(days)
                root = api(cat, day, 0, 1)
                total = int(root.findtext("os:totalResults", namespaces=NS) or 0)
                if total == 0:
                    empties.append({"stratum": cat, "day": day.isoformat()})
                    continue
                k = rng.randrange(total)
                root = api(cat, day, k, 1) if total > 1 else root
                e = root.find("a:entry", NS)
                if e is None:
                    rejects.append({"stratum": cat, "day": day.isoformat(), "why": "no entry returned"})
                    continue
                row = entry_row(e, cat)
                row.update({"sampled_day": day.isoformat(), "pool_size_that_day": total, "sample_index": k})
                if row["primary_category"] != cat:
                    rejects.append({"stratum": cat, "arxiv_id": row["arxiv_id"], "why": f"primary category {row['primary_category']} (cross-list)"})
                    continue
                if row["arxiv_id"] in seen or re.search(r"withdrawn", row["comment"] + row["title"], re.I):
                    rejects.append({"stratum": cat, "arxiv_id": row["arxiv_id"], "why": "duplicate or withdrawn"})
                    continue
                seen.add(row["arxiv_id"])
                row["role"] = "candidate" if len(got) < a.per_stratum else "reserve"
                got.append(row)
            cands += got
            print(f"[stage0] {cat}: {len(got)} records after {attempts} draws", file=sys.stderr)
        lic_error = None
        for r in cands:
            if lic_error or a.skip_licence:
                r["licence"] = "unknown"
                continue
            try:
                r["licence"] = licence(r["arxiv_id"])
            except Exception as e:  # noqa: BLE001 - one attempt only; the OAI-PMH host timed out in the smoke test
                lic_error = f"{type(e).__name__}: {e} (first licence lookup; remaining lookups skipped)"
                LOG.append({"licence_lookup_error": lic_error})
                r["licence"] = "unknown"
    except urllib.error.HTTPError as e:
        err = f"HTTP {e.code} on {LOG[-1]['url']}; stopped, nothing retried"
        print("[stage0] ERROR", err, file=sys.stderr)
    except Exception as e:  # noqa: BLE001
        err = f"{type(e).__name__}: {e}"
        print("[stage0] ERROR", err, file=sys.stderr)
    OUT.mkdir(parents=True, exist_ok=True)
    cols = ["role", "stratum", "arxiv_id", "version_seen", "published_v1", "sampled_day", "pool_size_that_day", "sample_index",
            "primary_category", "categories", "licence", "title", "comment", "journal_ref", "updated"]
    with open(OUT / "candidates.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, lineterminator="\n")
        w.writeheader()
        for r in cands:
            w.writerow({c: r.get(c, "") for c in cols})
    (OUT / "selection_log.json").write_text(json.dumps({
        "script": "scripts/stage0_arxiv_metadata.py", "seed": a.seed, "window": [START.isoformat(), END.isoformat()],
        "strata": STRATA, "per_stratum": a.per_stratum, "reserve": a.reserve, "user_agent": UA, "min_gap_s": MIN_GAP,
        "n_requests_network": sum(1 for l in LOG if not l.get("cached") and "status" in l), "n_cached": sum(1 for l in LOG if l.get("cached")),
        "error": err, "licence_lookup_error": locals().get("lic_error"), "n_candidates": sum(r["role"] == "candidate" for r in cands), "n_reserve": sum(r["role"] == "reserve" for r in cands),
        "empty_days": empties, "rejected": rejects, "requests": LOG}, indent=1) + "\n", encoding="utf-8")
    print(f"[stage0] wrote {OUT}; candidates={sum(r['role']=='candidate' for r in cands)} error={err}", file=sys.stderr)
    return 1 if err else 0


if __name__ == "__main__":
    raise SystemExit(main())
