"""Phase 6E Part 1: download 20 of the 60 known-TikZ pool papers (results/stage1b/candidates.csv) by a frozen rule.

    python scripts/stage1b_collect.py --select-only     # no network; writes results/stage1b/selection.json + .sha256
    python scripts/stage1b_collect.py --download        # sequential downloads, same rules as Phase 6C

SELECTION RULE (stage1b-dl-v1, fixed before any download): within each year 2021..2025 of the 60-paper pool order the ids by
sha256("stage1b-dl-v1|" + arxiv_id) ascending and take the first 4 (20 in total); the exact version is the latest version recorded
by the Stage 1b API request. The other 40 pool papers are not collected.
DOWNLOAD RULES (identical to Phase 6C, reused code): export.arxiv.org/e-print/<id>v<version>, one connection, sequential,
>= 12 s between requests, no retries, stop on HTTP 429/403, 50 MiB cap, at most 20 archives, every attempt appended to
results/stage1b/downloads.jsonl, failures never replaced. Files go to data/raw_stage1b/ (git-ignored)."""
import argparse, csv, hashlib, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import stage1_collect as sc  # noqa: E402

ROOT = sc.ROOT
sc.OUT = ROOT / "results" / "stage1b"
sc.RAW = ROOT / "data" / "raw_stage1b"
sc.UA = "nlgad-stage1b-pilot/0.1 (academic research; sequential e-print retrieval, 20 archives)"
CAND = ROOT / "results" / "stage1b" / "candidates.csv"
RULE = "stage1b-dl-v1"


def select() -> dict:
    rows = list(csv.DictReader(open(CAND, encoding="utf-8")))
    assert len(rows) == 60 and all(r["latest_version"] for r in rows), "candidates.csv incomplete"
    picks, rest = [], []
    for y in ("2021", "2022", "2023", "2024", "2025"):
        rs = sorted((r for r in rows if r["year"] == y), key=lambda r: hashlib.sha256(f"{RULE}|{r['arxiv_id']}".encode()).hexdigest())
        assert len(rs) == 12
        for i, r in enumerate(rs):
            d = {"stratum": y, "arxiv_id": r["arxiv_id"], "version": r["latest_version"], "published_v1": r["published_v1"], "licence_pool": r["licence"],
                 "primary_category": r["primary_category"], "tikz_snippets": int(r["tikz_snippets"]), "rank_by_hash": i + 1,
                 "url": f"https://export.arxiv.org/e-print/{r['arxiv_id']}v{r['latest_version']}"}
            (picks if i < 4 else rest).append(d)
    return {"rule_id": RULE, "rule": __doc__.split("SELECTION RULE")[1].split("DOWNLOAD RULES")[0].strip(),
            "candidates_csv_sha256": hashlib.sha256(CAND.read_bytes()).hexdigest(), "selected": picks, "not_collected": rest}


ap = argparse.ArgumentParser()
ap.add_argument("--select-only", action="store_true")
ap.add_argument("--download", action="store_true")
a = ap.parse_args()
sc.OUT.mkdir(parents=True, exist_ok=True)
if a.select_only:
    sp = sc.OUT / "selection.json"
    if sp.exists():
        sys.exit("selection.json exists; not overwritten")
    sp.write_text(json.dumps(select(), indent=1) + "\n", encoding="utf-8")
    (sc.OUT / "selection.sha256").write_text(f"{sc.sha_file(sp)}  selection.json\n", encoding="utf-8")
    print("wrote", sp, file=sys.stderr)
elif a.download:
    sys.exit(sc.download())
else:
    ap.print_help()
