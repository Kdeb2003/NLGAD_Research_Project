"""Phase 6D Part 2: targeted candidate pool from the TikZilla repository's own metadata (no archive download).

    python scripts/stage1b_select_targeted.py [--fetch-categories]

Evidence used (pinned external/TikZilla, read-only): DaTikZ-V4/ArXiv/license_per_paper.json (arXiv id -> licence of the papers
TikZilla extracted TikZ from) and DaTikZ-V4/ArXiv/tikz_per_paper.json (arXiv id -> number of TikZ snippets extracted).
RULE (stage1b-v1, fixed before any asset evidence): new-style ids YYMM.NNNNN; licence in {CC BY 4.0, CC BY-SA 4.0, CC0 1.0};
year >= 2021; 3 <= snippets <= 40 (not just 1-2 stray figures, not tikz-cd collections); for each year 2021..2025 take the
first 12 ids ordered by sha256("stage1b-v1|"+id). --fetch-categories asks the arXiv API ONCE (id_list, <= 100 ids) for the
primary category and dates of the selected ids (metadata only). Outputs: results/stage1b/{pool_summary.json,candidates.csv}.
No source archive is downloaded by this script."""
from __future__ import annotations

import argparse, csv, hashlib, json, re, sys, urllib.request, xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
D = ROOT / "external" / "TikZilla" / "DaTikZ-V4" / "ArXiv"
OUT = ROOT / "results" / "stage1b"
PERM = {"http://creativecommons.org/licenses/by/4.0/": "CC BY 4.0", "http://creativecommons.org/licenses/by-sa/4.0/": "CC BY-SA 4.0",
        "http://creativecommons.org/publicdomain/zero/1.0/": "CC0 1.0"}
RULE = "stage1b-v1"
NS = {"a": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--fetch-categories", action="store_true")
    a = ap.parse_args()
    lic = json.loads((D / "license_per_paper.json").read_text(encoding="utf-8"))
    tk = json.loads((D / "tikz_per_paper.json").read_text(encoding="utf-8"))
    ids = [i for i in lic if re.match(r"^\d{4}\.\d{4,5}$", i)]
    pool = [i for i in ids if lic[i] in PERM and int(i[:2]) >= 21 and 3 <= int(tk[i]) <= 40]
    picks = []
    for yy in ("21", "22", "23", "24", "25"):
        ys = sorted((i for i in pool if i[:2] == yy), key=lambda i: hashlib.sha256(f"{RULE}|{i}".encode()).hexdigest())
        picks += ys[:12]
    rows = [{"arxiv_id": i, "year": "20" + i[:2], "licence": PERM[lic[i]], "licence_url": lic[i], "tikz_snippets": int(tk[i]),
             "primary_category": "", "published_v1": "", "latest_version": ""} for i in picks]
    if a.fetch_categories:
        url = "https://export.arxiv.org/api/query?id_list=" + ",".join(picks) + f"&max_results={len(picks)}"
        req = urllib.request.Request(url, headers={"User-Agent": "nlgad-stage1b-select/0.1 (academic research; metadata only)"})
        with urllib.request.urlopen(req, timeout=90) as r:
            root = ET.fromstring(r.read().decode("utf-8"))
        meta = {}
        for e in root.findall("a:entry", NS):
            eid = re.sub(r"^https?://arxiv.org/abs/", "", e.findtext("a:id", namespaces=NS) or "")
            m = re.match(r"(.+?)v(\d+)$", eid)
            pc = e.find("arxiv:primary_category", NS)
            meta[m.group(1)] = (pc.get("term") if pc is not None else "", (e.findtext("a:published", namespaces=NS) or "")[:10], m.group(2))
        for r_ in rows:
            r_["primary_category"], r_["published_v1"], r_["latest_version"] = meta.get(r_["arxiv_id"], ("", "", ""))
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / "candidates.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    summary = {"rule_id": RULE, "rule": __doc__.split("RULE")[1].split("Outputs")[0].strip(),
               "inputs_sha256": {"license_per_paper.json": sha(D / "license_per_paper.json"), "tikz_per_paper.json": sha(D / "tikz_per_paper.json")},
               "n_ids_in_files": len(lic), "n_new_style": len(ids), "n_pool": len(pool),
               "pool_by_year": dict(sorted(Counter("20" + i[:2] for i in pool).items())),
               "pool_by_licence": dict(Counter(PERM[lic[i]] for i in pool)), "selected": len(picks),
               "selected_by_licence": dict(Counter(r["licence"] for r in rows)),
               "selected_by_primary_category": dict(Counter(r["primary_category"] for r in rows).most_common()) if a.fetch_categories else "not fetched",
               "note": "the id files end at 2506.22431: no overlap with the Stage 0/1 window (2025-07 .. 2026-11); the papers were TikZilla training sources (contamination for TikZilla-family models, not for other models)"}
    (OUT / "pool_summary.json").write_text(json.dumps(summary, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({k: summary[k] for k in ("n_pool", "pool_by_year", "selected", "selected_by_licence", "selected_by_primary_category")}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
