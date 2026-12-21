"""Phase 6C: ingest the Stage 1 archives, run the BASELINE detector, add the ENHANCEMENTS, compare, rank candidates.

    python scripts/run_stage1_extract.py [--raw data/raw_stage1] [--out results/stage1] [--work data/stage1_work]

Baseline  = figdeps manifest (direct, literal references inside the figure environment), as in Phase 6A.
Enhanced  = baseline + figdeps.enhance: author/sample/unreached file classification + file-level filename tokens
            (tier "context": POSSIBLE dependencies, never "direct").
Definitions are listed as context only; only definitions made in the figure's own file are *counted*; shared
(preamble/.sty) definitions are listed with counted=False. Paper-level tables/equations are not looked at at all.
No LaTeX is compiled. Nothing leaves data/ except counts, paths, hashes and statuses.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_inventory as bi  # noqa: E402
from figdeps.detector import find_graphicspath  # noqa: E402
from figdeps.enhance import classify_files, container_kind, file_level_dependencies  # noqa: E402

FILE_CATS = ("visual", "data", "typeset", "tex_source")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default=str(ROOT / "results" / "stage1"))
    ap.add_argument("--work", default=str(ROOT / "data" / "stage1_work"))
    ap.add_argument("--registry", default=str(ROOT / "docs" / "phase6c_verification.json"))
    a = ap.parse_args()
    out, work = Path(a.out), Path(a.work)
    work.mkdir(parents=True, exist_ok=True)
    dl = [json.loads(l) for l in (out / "downloads.jsonl").read_text(encoding="utf-8").splitlines()]
    archs, figs, deps = [], [], []
    for d in dl:
        base = {"arxiv_id": d["arxiv_id"], "version": d["version"], "stratum": d["stratum"], "retrieval_status": d["retrieval_status"],
                "bytes": d.get("bytes"), "sha256": d.get("sha256")}
        if not d["retrieval_status"] == "ok":
            archs.append({**base, "ingest_status": "not_attempted", "ingest_reason": d["retrieval_status"]})
            continue
        path = ROOT / d["saved_as"]
        try:
            ar, fr, dr = bi.process_archive(path, work)
        except Exception as e:  # noqa: BLE001 - recorded
            archs.append({**base, "ingest_status": "error", "ingest_reason": f"{type(e).__name__}: {e}"})
            continue
        aid = ar["archive_id"]
        row = {**base, "ingest_status": ar["status"], "ingest_reason": ar.get("reason", ""), "format": ar.get("format"),
               "n_files": ar.get("n_files"), "n_tex_like_files": ar.get("n_tex_like_files"), "n_figures": len(fr),
               "n_inline_tikz": ar.get("n_inline_tikz"), "n_axis_env": ar.get("n_axis_env"),
               "n_tikzexternalize": ar.get("n_tikzexternalize"), "documentclasses": ";".join(ar.get("documentclasses", []))}
        archs.append(row)
        if ar["status"] != "ok":
            continue
        root = work / aid
        texts = {p.relative_to(root).as_posix(): p.read_bytes().decode("utf-8", "replace") for p in sorted(root.rglob("*"))
                 if p.is_file() and p.suffix.lower() in bi.TEXT_SUFFIXES}
        gp: list[str] = []
        for t in texts.values():
            gp += [g for g in find_graphicspath(t) if g not in gp]
        kinds = classify_files(texts)
        by_fig: dict[str, list[dict]] = {}
        for x in dr:
            by_fig.setdefault(x["figure_id"], []).append(x)
        for f in fr:
            ds = by_fig.get(f["figure_id"], [])
            direct = [x for x in ds if x["scope"] == "direct" and x["external"] in (True, "True")]
            known = {x["resolved"] for x in direct if x["resolved"]}
            span = (f["line_start"], f["line_end"])
            ctx = file_level_dependencies(f["source_path"], texts[f["source_path"]], str(root), gp, span, known)
            k = kinds[f["source_path"]]
            defs = [x for x in ds if x["scope"] == "definition"]
            same = [x for x in defs if x["resolved"] == f["source_path"]]
            for x in direct:
                deps.append({"archive_id": aid, "figure_id": f["figure_id"], "tier": "direct", "scope": "in_figure", "category": x["category"],
                             "via": x["command"], "target": x["target"], "resolved": x["resolved"], "status": x["status"],
                             "line": x["line"], "counted": True})
            for c in ctx:
                deps.append({"archive_id": aid, "figure_id": f["figure_id"], "tier": "context", "scope": c["scope"], "category": c["category"],
                             "via": "filename token", "target": c["token"], "resolved": c["resolved"], "status": "found",
                             "line": c["line"], "counted": True})
            for x in defs:
                deps.append({"archive_id": aid, "figure_id": f["figure_id"], "tier": "context", "scope": "definition_same_file" if x in same else "definition_shared",
                             "category": "definitions", "via": f"{x['command']} {x['via']}", "target": x["target"], "resolved": x["resolved"],
                             "status": "defined_in_archive", "line": x["line"], "counted": x in same})
            cats_direct = {c for c in FILE_CATS if any(x["category"] == c for x in direct)}
            cats_ctx = {c["category"] for c in ctx}
            figs.append({
                "archive_id": aid, "figure_id": f["figure_id"], "source_path": f["source_path"], "file_kind": k["kind"], "kind_reason": k["reason"],
                "container": container_kind(texts[f["source_path"]], f["line_start"], f["line_end"]),
                "chars": f["chars"], "norm_sha256": f["norm_sha256"], "baseline_n_direct": len(direct),
                "baseline_missing": sum(x["status"] in ("missing", "outside_root") for x in direct),
                "baseline_dynamic": sum(x["kind"] == "dynamic" for x in direct), "baseline_inline_data": f["inline_data"],
                "ctx_files": len(ctx), "ctx_in_figure": sum(c["scope"] == "in_figure" for c in ctx),
                "ctx_file_level": sum(c["scope"] == "file_level" for c in ctx),
                "cats_baseline": ";".join(sorted(cats_direct)), "cats_enhanced": ";".join(sorted(cats_direct | cats_ctx)),
                "n_def_same_file": len(same), "n_def_shared_not_counted": len(defs) - len(same),
                "evidence": "heuristic"})
    seen = set()
    for r in figs:
        r["first_occurrence"] = r["norm_sha256"] not in seen
        seen.add(r["norm_sha256"])
    reg = json.load(open(a.registry, encoding="utf-8")).get("figures", {}) if Path(a.registry).exists() else {}
    bad = []
    for fid, e in reg.items():
        for c in e.get("claims", []):
            fp = work / c["archive"] / c["file"]
            ls = fp.read_text(encoding="utf-8", errors="replace").splitlines() if fp.exists() else []
            if c["line"] > len(ls) or c["contains"] not in ls[c["line"] - 1]:
                bad.append((fid, c))
    if bad:
        print("[stage1] REGISTRY ASSERTION FAILED", bad, file=sys.stderr)
        return 1
    for r in figs:
        if r["figure_id"] in reg:
            r["evidence"] = reg[r["figure_id"]]["evidence"]

    def has_base(r): return r["baseline_n_direct"] > 0
    def has_enh(r): return r["baseline_n_direct"] + r["ctx_files"] > 0
    def stats(rs):
        return {"figures": len(rs), "baseline_with_direct_file_dep": sum(map(has_base, rs)),
                "enhanced_with_direct_or_context_file_dep": sum(map(has_enh, rs)),
                "added_by_enhancement": sum(has_enh(r) and not has_base(r) for r in rs),
                "with_inline_data": sum(r["baseline_inline_data"] > 0 for r in rs),
                "with_same_file_definition": sum(r["n_def_same_file"] > 0 for r in rs),
                "baseline_category_figures": {c: sum(c in r["cats_baseline"].split(";") for r in rs) for c in FILE_CATS},
                "enhanced_category_figures": {c: sum(c in r["cats_enhanced"].split(";") for r in rs) for c in FILE_CATS},
                "baseline_missing_refs": sum(r["baseline_missing"] for r in rs), "dynamic_refs": sum(r["baseline_dynamic"] for r in rs)}
    dist = [r for r in figs if r["first_occurrence"]]
    comp = {"archives_attempted": len(dl), "retrieval_status": dict(Counter(d["retrieval_status"] for d in dl)),
            "ingest_status": dict(Counter(x["ingest_status"] for x in archs)),
            "figures_all": stats(figs), "figures_distinct": stats(dist),
            "container_distinct": dict(Counter(r["container"] for r in dist)),
            "float_only_distinct": stats([r for r in dist if r["container"] == "float"]),
            "float_or_inline_distinct": stats([r for r in dist if r["container"] in ("float", "inline")]),
            "archives_with_float_tikz": len({r["archive_id"] for r in figs if r["container"] == "float"}),
            "file_kind_occurrences": dict(Counter(r["file_kind"] for r in figs)), "file_kind_distinct": dict(Counter(r["file_kind"] for r in dist)),
            "author_only_distinct": stats([r for r in dist if r["file_kind"] == "author"]),
            "author_only_all": stats([r for r in figs if r["file_kind"] == "author"]),
            "context_dependency_counts": dict(Counter((x["scope"], x["category"]) for x in deps if x["tier"] == "context" and x["counted"]
                                                     ).most_common()) and {f"{k[0]}/{k[1]}": v for k, v in Counter((x["scope"], x["category"]) for x in deps if x["tier"] == "context" and x["counted"]).items()},
            "archives_with_any_tikz_env": sum(1 for x in archs if (x.get("n_figures") or 0) > 0),
            "archives_with_author_figure_with_file_dep": len({r["archive_id"] for r in figs if r["file_kind"] != "sample" and has_enh(r)}),
            "archives_with_author_figure_with_file_dep_baseline": len({r["archive_id"] for r in figs if r["file_kind"] != "sample" and has_base(r)}),
            "tiers": "direct = detector literal reference in the environment (heuristic); context = filename token elsewhere in the same file "
                     "(possible); manual = only the figures in docs/phase6c_verification.json (assistant reading, not researcher-verified)"}
    out.mkdir(parents=True, exist_ok=True)
    bi.write_csv(out / "archives.csv", archs, cols=sorted({k for x in archs for k in x}, key=lambda k: ["arxiv_id", "version", "stratum"].index(k) if k in ("arxiv_id", "version", "stratum") else 9))
    bi.write_csv(out / "figures.csv", figs)
    bi.write_csv(out / "dependencies.csv", deps)
    (out / "comparison.json").write_text(json.dumps(comp, indent=1) + "\n", encoding="utf-8")

    # ranking for manual reading (rule fixed here): distinct, non-sample figures with >= 1 file dependency, no missing/dynamic direct ref
    def cats(r): return set(filter(None, r["cats_enhanced"].split(";")))
    cand = [r for r in dist if r["file_kind"] != "sample" and r["container"] in ("float", "inline") and has_enh(r) and not r["baseline_missing"] and not r["baseline_dynamic"]]
    def base(r): return 3 * len(cats(r)) + (1 if r["n_def_same_file"] else 0) - (1 if r["chars"] > 15000 or r["chars"] < 200 else 0) + (1 if r["file_kind"] == "author" else 0)
    picked, have, arch_seen, pool = [], set(), set(), sorted(cand, key=lambda r: r["figure_id"])
    while pool and len(picked) < 12:
        b = max(pool, key=lambda r: base(r) + 3 * len(cats(r) - have) + 2 * (r["archive_id"] not in arch_seen))
        picked.append({"figure_id": b["figure_id"], "file_kind": b["file_kind"], "categories": sorted(cats(b)), "direct": b["baseline_n_direct"],
                       "context_files": b["ctx_files"], "chars": b["chars"]})
        have |= cats(b)
        arch_seen.add(b["archive_id"])
        pool.remove(b)
    (out / "ranking_for_manual_reading.json").write_text(json.dumps({"rule": "distinct non-sample figures not inside a macro body or math environment, with >=1 file dependency (direct or context), "
        "no missing/dynamic direct reference; score 3*#categories +1 same-file definition +1 author -1 size outlier; greedy diversity "
        "(+3 per new category, +2 per new archive)", "ranked": picked}, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({k: comp[k] for k in ("archives_attempted", "retrieval_status", "ingest_status", "file_kind_distinct")}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
