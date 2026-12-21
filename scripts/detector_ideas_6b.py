"""Phase 6B Part 3: measure four SMALL detector-improvement ideas on the 5 local archives (read-only, no compile, no network).

    python scripts/detector_ideas_6b.py     # needs data/inventory_work/ from scripts/build_inventory.py

I1 author vs example figures:   rule A = path contains /examples/ ; rule B = file is a complete document (\\documentclass ...
                                \\begin{document}) ; rule C = file stem is mentioned in a file reachable from a main document
                                that is itself not under an examples directory.
I2 wrapper-macro dependencies:  filename-token scan of figure code (plus the file head for macro/\\sbox definitions) vs. the
                                files TeX actually opened for DeTikZify architecture.tex (recorder, results/real_world).
I3 preamble context:            can `main preamble verbatim` be taken mechanically? count \\input/\\usepackage[local] in preambles
                                and shell-escape-dependent constructs that must be stripped.
I4 typeset content:             classify \\input targets by CONTENT (tabular / equation / listing) instead of by command name.
Output: results/detector_ideas/summary.json (numbers only; interpretation in docs/phase6b_report.md).
"""
from __future__ import annotations

import csv
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from figdeps.detector import mask_non_code  # noqa: E402

W = ROOT / "data" / "inventory_work"
RW = ROOT / "results" / "real_world"
OUT = ROOT / "results" / "detector_ideas"
TEXT = (".tex", ".sty", ".cls", ".pgf", ".tikz")
FILE_TOKEN = re.compile(r"(?<![\\\w./-])([A-Za-z0-9_][\w./-]*\.(?:pdf|png|jpe?g|eps|svg|csv|tsv|txt|dat|json|tex|tikz))(?![\w])")
INPUT = re.compile(r"\\(?:input|include|subfile)\s*\{([^}]+)\}")


def load(aid: str) -> dict[str, tuple[str, str]]:
    root = W / aid
    out = {}
    for p in sorted(root.rglob("*")):
        if p.is_file() and p.suffix.lower() in TEXT:
            t = p.read_bytes().decode("utf-8", "replace")
            out[p.relative_to(root).as_posix()] = (t, mask_non_code(t))
    return out


def figures(aid: str) -> list[dict]:
    return [r for r in csv.DictReader(open(ROOT / "results" / "inventory" / "figures.csv", encoding="utf-8")) if r["archive_id"] == aid]


def main() -> int:
    res: dict = {"note": "heuristic measurements on 5 local archives; no accuracy claim beyond these archives"}
    archives = sorted(p.name for p in W.iterdir() if p.is_dir())
    # ---------------- I1
    i1 = {}
    for aid in archives:
        files = load(aid)
        figs = figures(aid)
        mains = [p for p, (_, m) in files.items() if re.search(r"\\begin\s*\{document\}", m) and "example" not in p.lower()]
        reach = set(mains)
        changed = True
        while changed:
            changed = False
            blob = "\n".join(files[p][1] for p in reach)
            for p in files:
                if p in reach or not p.endswith(".tex"):
                    continue
                stem = Path(p).stem
                if len(stem) >= 5 and re.search(r"(?<![\w-])" + re.escape(stem) + r"(?![\w-])", blob):
                    reach.add(p)
                    changed = True
        n = len(figs)
        A = sum("/examples/" in f["source_path"] for f in figs)
        B = sum(bool(re.search(r"\\begin\s*\{document\}", files[f["source_path"]][1])) for f in figs)
        C = sum(f["source_path"] in reach for f in figs)
        both = [f for f in figs if f["source_path"] in reach and "/examples/" not in f["source_path"] and
                not re.search(r"\\begin\s*\{document\}", files[f["source_path"]][1])]
        i1[aid] = {"figures": n, "main_documents_not_in_examples": mains, "A_in_examples_path": A, "B_complete_document_file": B,
                   "C_reachable_from_main": C, "author_candidates_C_and_not_A_and_not_B": len(both),
                   "author_candidate_files": sorted({f["source_path"] for f in both})}
    res["I1_author_vs_example"] = i1
    # ---------------- I2
    arch = "arXiv-2405.15306v3"
    files = load(arch)
    ground = set()
    run = json.load(open(RW / "detikzify_architecture_patched" / "run.json", encoding="utf-8"))
    for e in (".pdf", ".png", ".jpg", ".eps"):
        ground |= {Path(x).name for x in run["recorder"]["assets_opened_by_extension"].get(e, [])}
    ground |= {Path(x).name for x in run["recorder"]["assets_opened_by_extension"].get(".tex", []) if "examples/" in x}
    t, m = files["graphics/architecture.tex"]
    found = {Path(x).name for x in FILE_TOKEN.findall(m)}
    allfiles = {Path(p).name for p in (W / arch).rglob("*") if p.is_file()}
    present = {n for n in found if n in allfiles}
    i2 = {"ground_truth_files_opened_by_TeX": sorted(ground), "n_ground_truth": len(ground),
          "token_scan_whole_file_found": sorted(found), "token_scan_exist_in_archive": sorted(present),
          "recall_vs_ground_truth": f"{len(ground & present)}/{len(ground)}",
          "missed": sorted(ground - present), "extra_not_opened": sorted(present - ground),
          "detector_figdeps_phase6a_found": 6}
    # ground-truth names given to macros without extension? e.g. \model{picture.pdf} has extension; listing tokens '0.075}{graphics/examples/output3_tex.tex'
    # false-positive scan over all archives: tokens that look like files but do not exist
    fp = {}
    for aid in archives:
        fs = load(aid)
        names = {Path(p).name for p in (W / aid).rglob("*") if p.is_file()}
        tot = miss = 0
        for p, (_, mm) in fs.items():
            for tok in FILE_TOKEN.findall(mm):
                tot += 1
                miss += Path(tok).name not in names
        fp[aid] = {"tokens": tot, "tokens_without_file_in_archive": miss}
    i2["all_archives_token_counts"] = fp
    res["I2_wrapper_macros_token_scan"] = i2
    # ---------------- I3
    i3 = {}
    for aid in archives:
        fs = load(aid)
        mains = [p for p, (_, mm) in fs.items() if re.search(r"\\begin\s*\{document\}", mm) and "example" not in p.lower()]
        rows = []
        for p in mains:
            t, mm = fs[p]
            pre = mm.split("\\begin{document}")[0]
            inputs = INPUT.findall(pre)
            local_sty = [x for g in re.findall(r"\\usepackage(?:\[[^\]]*\])?\{([^}]*)\}", pre) for x in g.split(",")
                         if f"{x.strip()}.sty" in {Path(q).as_posix() for q in fs} or any(q.endswith(f"/{x.strip()}.sty") for q in fs)]
            rows.append({"main": p, "preamble_chars": len(pre), "preamble_inputs": inputs, "local_sty_packages": local_sty,
                         "needs_shell_escape_constructs": sorted(set(re.findall(r"\\tikzexternalize|usetikzlibrary\{external\}|\\write18|minted|\\immediate\\write", pre + "".join(fs[q][1] for q in fs if any(q == i or q == i + ".tex" for i in inputs))))),
                         "tikz_libraries_in_preamble": len(re.findall(r"\\usetikzlibrary", pre))})
        i3[aid] = rows
    res["I3_preamble_context"] = i3
    # ---------------- I4
    i4 = {}
    for aid in archives:
        fs = load(aid)
        names = {p: t for p, (t, _) in fs.items()}
        cls = Counter()
        ex = []
        for p, (_, mm) in fs.items():
            for tgt in INPUT.findall(mm):
                cand = [q for q in names if q == tgt or q == tgt + ".tex" or q.endswith("/" + tgt) or q.endswith("/" + tgt + ".tex")]
                if not cand:
                    cls["unresolved"] += 1
                    continue
                body = fs[cand[0]][1]
                if re.search(r"\\begin\s*\{(tabular|tabularx|longtable|table)\*?\}", body):
                    kind = "table"
                elif re.search(r"\\begin\s*\{(equation|align|gather|multline)\*?\}", body):
                    kind = "equation"
                elif re.search(r"\\begin\s*\{(tikzpicture|circuitikz|tikzcd)\}", body):
                    kind = "figure_source"
                elif re.search(r"\\(newcommand|def|definecolor|tikzset|pgfplotsset|usepackage)\b", body):
                    kind = "definitions"
                else:
                    kind = "text/other"
                cls[kind] += 1
                if kind in ("table", "equation") and len(ex) < 4:
                    ex.append(f"{p} -> {cand[0]}")
        i4[aid] = {"input_targets_by_content": dict(cls), "examples": ex}
    res["I4_typeset_by_content"] = i4
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "summary.json").write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print("wrote", OUT / "summary.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
