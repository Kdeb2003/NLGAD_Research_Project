"""Phase 6A: consolidated inventory of candidate TikZ figures and their external dependencies.

    python scripts/build_inventory.py [--raw data/raw data/raw_structured] [--out results/inventory]
                                      [--work data/inventory_work]

Reads ONLY local archives (no network, no TeX, no model inference). Re-uses `figdeps` read-only and adds,
as clearly labelled HEURISTICS: nested `\\input` following (depth <= 3), macro-wrapped file references,
definition dependencies (macros / colours / TikZ styles defined outside the figure and used inside it),
distinct-figure hashing, source dates, and a static compile-feasibility class (NOT a compile result).

Outputs (results/inventory/): archives.csv, figures.csv, dependencies.csv, inventory_summary.json,
shortlist.json. Everything is heuristic unless listed in docs/phase6a_verification.json (evidence level R/C).
"""
from __future__ import annotations

import argparse
import csv
import datetime
import hashlib
import json
import re
import shutil
import sys
import tarfile
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from figdeps.detector import (_read_group, _Unclosed, detect_references, mask_non_code,  # noqa: E402
                              resolve_references)
from figdeps.manifest import build_manifest  # noqa: E402

TEXT_SUFFIXES = (".tex", ".pgf", ".tikz", ".sty", ".cls")
MACRO_STOP = {"x", "y", "z", "i", "j", "k", "n", "m", "a", "b", "c", "t",
              # LaTeX built-ins that class/style files redefine (false positives seen in the first run)
              "tiny", "scriptsize", "footnotesize", "small", "normalsize", "large", "Large", "LARGE", "huge",
              "Huge", "centering", "section", "subsection", "paragraph", "maketitle", "title", "author"}
STYLE_STOP = {"line", "empty", "arrow", "input", "node", "text", "draw", "fill", "label", "every"}
_NEWCMD = re.compile(r"\\(?:re|provide)?newcommand\*?\s*(?:\{\s*\\([A-Za-z@]+)\s*\}|\\([A-Za-z@]+))")
_DEF = re.compile(r"\\[eg]?def\s*\\([A-Za-z@]+)\s*(?:#\d)*\s*(?=\{)")
_NEWDOC = re.compile(r"\\(?:New|Renew|Provide|Declare)DocumentCommand\s*\{?\s*\\([A-Za-z@]+)\s*\}?\s*(?=\{)")
_COLOR = re.compile(r"\\(?:definecolor|colorlet)\s*\{([A-Za-z0-9_ -]+)\}")
_STYLE = re.compile(r"([A-Za-z][A-Za-z0-9 _-]*?)\s*/\.(?:append |prefix )?style(?: 2 args| n args)?\s*=")
_TIKZSTYLE = re.compile(r"\\tikzstyle\s*\{([A-Za-z0-9 _-]+)\}")
_MACRO_USE = re.compile(r"\\([A-Za-z@]+)")


def spans_body(text: str, i: int) -> tuple[int, int] | None:
    """After a macro name at i: skip [..] optionals/whitespace, return span of the {body}."""
    n = len(text)
    while i < n:
        while i < n and text[i] in " \t\r\n":
            i += 1
        if i < n and text[i] == "[":
            try:
                _, i = _read_group(text, i, "[")
            except _Unclosed:
                return None
            continue
        break
    if i < n and text[i] == "{":
        try:
            _, j = _read_group(text, i, "{")
        except _Unclosed:
            return None
        return i, j
    return None


def read_text(p: Path) -> str:
    return p.read_bytes().decode("utf-8", errors="replace")


def arxiv_date(aid: str):
    m = re.match(r"arXiv-(\d{2})(\d{2})\.\d+v(\d+)", aid)
    if not m:
        return None, None
    return f"20{m.group(1)}-{m.group(2)}", int(m.group(3))


def tar_mtimes(path: Path):
    try:
        with tarfile.open(path) as t:
            ts = [m.mtime for m in t.getmembers() if m.isfile()]
        f = lambda x: datetime.datetime.fromtimestamp(x, datetime.timezone.utc).strftime("%Y-%m-%d")
        return f(min(ts)), f(max(ts))
    except Exception:  # noqa: BLE001
        return None, None


def norm_hash(masked_code: str) -> str:
    return hashlib.sha256(re.sub(r"\s+", "", masked_code).encode("utf-8", "replace")).hexdigest()


def in_spans(pos: int, spans) -> bool:
    return any(a <= pos < b for a, b in spans)


def process_archive(path: Path, work: Path) -> tuple[dict, list[dict], list[dict]]:
    aid = path.name
    for s in (".tar.gz", ".tgz", ".tar", ".gz", ".src"):  # ".src" added in Phase 6C (Stage 1 downloads)
        if aid.lower().endswith(s):
            aid = aid[: -len(s)]
            break
    dest = work / aid
    if dest.exists():
        shutil.rmtree(dest)
    m = build_manifest(path, dest, aid)
    ym, ver = arxiv_date(aid)
    t0, t1 = tar_mtimes(path)
    arch = {"archive_id": aid, "status": m["status"], "reason": m["reason"], "format": m["format"],
            "arxiv_month": ym, "arxiv_version": ver, "member_mtime_min": t0, "member_mtime_max": t1,
            "n_files": len(m["files"]), "sha256": m["archive_sha256"]}
    if m["status"] != "ok":
        return arch, [], []
    files = [f["path"] for f in m["files"] if f["path"].lower().endswith(TEXT_SUFFIXES)]
    texts = {p: read_text(dest.joinpath(*p.split("/"))) for p in files}
    masked = {p: mask_non_code(t) for p, t in texts.items()}
    gp = m.get("graphics_paths", [])
    fig_spans = defaultdict(list)
    for f in m["figures"]:
        fig_spans[f["source_path"]].append((f["start"], f["end"]))

    refs_of = {p: resolve_references(detect_references(texts[p]), dest, dest, gp) for p in files}
    # --- definitions outside figure spans
    macros, colours, styles = {}, {}, {}
    for p in files:
        mt, sp = masked[p], fig_spans.get(p, [])
        for rx in (_NEWCMD, _DEF, _NEWDOC):
            for mm in rx.finditer(mt):
                if in_spans(mm.start(), sp):
                    continue
                name = next(g for g in mm.groups() if g)
                if len(name) < 2 or name in MACRO_STOP or name in macros:
                    continue
                body = spans_body(mt, mm.end()) if rx is not _DEF else spans_body(mt, mm.end())
                line = texts[p].count("\n", 0, mm.start()) + 1
                macros[name] = {"file": p, "line": line, "body": body}
        for mm in _COLOR.finditer(mt):
            if not in_spans(mm.start(), sp):
                colours.setdefault(mm.group(1).strip(), (p, texts[p].count("\n", 0, mm.start()) + 1))
        for rx in (_STYLE, _TIKZSTYLE):
            for mm in rx.finditer(mt):
                if in_spans(mm.start(), sp):
                    continue
                nm = mm.group(1).strip().split("/")[-1].strip()
                if len(nm) >= 3 and nm not in STYLE_STOP and not nm.startswith("every "):
                    styles.setdefault(nm, (p, texts[p].count("\n", 0, mm.start()) + 1))
    macro_refs = defaultdict(list)  # macro -> refs located inside its body
    for name, d in macros.items():
        if d["body"]:
            a, b = d["body"]
            macro_refs[name] = [r for r in refs_of[d["file"]] if a <= r.start < b and r.kind != "inline_data"]
    macro_refs = {k: v for k, v in macro_refs.items() if v}

    def nested(rel: str, depth: int, seen: set):
        out = []
        if depth > 3 or rel in seen or rel not in texts:
            return out
        seen.add(rel)
        for r in refs_of.get(rel, []):
            if r.kind in ("inline_data", "empty", "malformed"):
                continue
            out.append((depth, rel, r))
            if r.category == "tex_source" and r.status == "found" and r.resolved:
                out += nested(r.resolved, depth + 1, seen)
        return out

    fig_rows, dep_rows = [], []
    for f in m["figures"]:
        p = f["source_path"]
        code = texts[p][f["start"]:f["end"]]
        mcode = masked[p][f["start"]:f["end"]]
        fid = f["figure_id"]
        deps = []  # (scope, via, dict)
        for d in f["dependencies"]:
            deps.append(("direct", "", d))
            if d["category"] == "tex_source" and d["status"] == "found" and d.get("resolved"):
                for depth, rel, r in nested(d["resolved"], 1, {p}):
                    deps.append((f"nested{depth}", rel, {
                        "command": r.command, "category": r.category, "target": r.target, "kind": r.kind,
                        "status": r.status, "resolved": r.resolved, "line": r.line, "external": True}))
        used = set(_MACRO_USE.findall(mcode))
        for name in sorted(used & set(macro_refs)):
            for r in macro_refs[name]:
                deps.append(("via_macro", "\\" + name, {
                    "command": r.command, "category": r.category, "target": r.target, "kind": r.kind,
                    "status": r.status, "resolved": r.resolved, "line": r.line, "external": True}))
        defs = []
        for name in sorted(used & set(macros)):
            defs.append(("macro", "\\" + name, macros[name]["file"], macros[name]["line"]))
        for name, (fp, ln) in colours.items():
            if re.search(r"(?<![\w-])" + re.escape(name) + r"(?![\w-])", mcode):
                defs.append(("colour", name, fp, ln))
        for name, (fp, ln) in styles.items():
            if re.search(r"(?<![\w-])" + re.escape(name) + r"(?![\w-])", mcode):
                defs.append(("style", name, fp, ln))
        cats = Counter(d["category"] for _, _, d in deps if d.get("external", True))
        statuses = Counter(d["status"] for _, _, d in deps if d.get("external", True))
        for scope, via, d in deps:
            dep_rows.append({"archive_id": aid, "figure_id": fid, "scope": scope, "via": via,
                             "category": d["category"], "command": d["command"], "target": d["target"],
                             "kind": d["kind"], "status": d["status"], "resolved": d.get("resolved") or "",
                             "line": d.get("line", ""), "external": d.get("external", True)})
        for kind, name, fp, ln in defs:
            dep_rows.append({"archive_id": aid, "figure_id": fid, "scope": "definition", "via": name,
                             "category": "definitions", "command": kind, "target": f"{fp}:{ln}",
                             "kind": "local_definition", "status": "defined_in_archive",
                             "resolved": fp, "line": ln, "external": True})
        bad = {"missing", "outside_root"} & set(statuses) or any(
            d["kind"] == "dynamic" for _, _, d in deps if d.get("external", True))
        unb = any(d["kind"] == "table_ref" and not d.get("bound_to") for _, _, d in deps)
        n_ext = sum(cats.values())
        if n_ext == 0:
            feas = "none"
        elif bad:
            feas = "C"      # a reference is missing/dynamic/outside the root
        elif unb or any(s == "table_ref" for s in statuses):
            feas = "B"      # all found except unbound table macros
        else:
            feas = "A"      # every counted reference found in the archive
        dcats = {"visual": cats.get("visual", 0), "data": cats.get("data", 0), "typeset": cats.get("typeset", 0),
                 "tex_source": cats.get("tex_source", 0)}
        fig_rows.append({
            "archive_id": aid, "figure_id": fid, "source_path": p, "top_dir": p.split("/")[0] if "/" in p else ".",
            "env": f["env"], "status": f["status"], "line_start": f["line_start"], "line_end": f["line_end"],
            "chars": f["chars"], "sha256": f["sha256"], "norm_sha256": norm_hash(mcode),
            "n_visual": dcats["visual"], "n_data": dcats["data"], "n_typeset": dcats["typeset"],
            "n_tex_source": dcats["tex_source"], "n_direct": sum(1 for s, _, d in deps if s == "direct" and d["external"]),
            "n_nested": sum(1 for s, _, _ in deps if s.startswith("nested")),
            "n_via_macro": sum(1 for s, _, _ in deps if s == "via_macro"),
            "n_def_macro": sum(1 for d in defs if d[0] == "macro"), "n_def_colour": sum(1 for d in defs if d[0] == "colour"),
            "n_def_style": sum(1 for d in defs if d[0] == "style"),
            "statuses": ";".join(f"{k}={v}" for k, v in sorted(statuses.items())),
            "inline_data": sum(1 for _, _, d in deps if d["kind"] == "inline_data") + sum(
                1 for d in f["dependencies"] if d["kind"] == "inline_data"),
            "feasibility_static": feas, "evidence": "heuristic"})
    # archive-level construct counts (masked, outside comments/verbatim)
    allm = "\n".join(masked.values())
    arch.update({
        "n_tex_like_files": len(files), "n_figures": len(m["figures"]),
        "envs": dict(Counter(f["env"] for f in m["figures"])),
        "n_unterminated": sum(1 for f in m["figures"] if f["status"] != "ok"),
        "n_inline_tikz": len(re.findall(r"\\tikz(?![A-Za-z@])", allm)),
        "n_axis_env": len(re.findall(r"\\begin\s*\{(?:axis|semilogyaxis|semilogxaxis|loglogaxis|groupplot)\}", allm)),
        "n_includegraphics_total": len(re.findall(r"\\includegraphics", allm)),
        "n_includestandalone": len(re.findall(r"\\includestandalone", allm)),
        "n_tikzexternalize": len(re.findall(r"\\tikzexternalize", allm)),
        "n_tikz_files": sum(1 for p in files if p.endswith((".tikz", ".pgf"))),
        "n_macro_defs_outside_figs": len(macros), "n_colour_defs": len(colours), "n_style_defs": len(styles),
        "n_macros_wrapping_file_refs": len(macro_refs),
        "main_candidates": [p for p in files if re.search(r"\\begin\s*\{document\}", masked[p])],
        "documentclasses": sorted({x.strip() for p in files for x in re.findall(r"\\documentclass(?:\[[^\]]*\])?\{([^}]*)\}", masked[p])}),
        "tikz_libraries": sorted({x.strip() for p in files for g in re.findall(r"\\usetikzlibrary\s*\{([^}]*)\}", masked[p]) for x in g.split(",") if x.strip()}),
        "top_dirs": dict(Counter(r["top_dir"] for r in fig_rows).most_common()),
    })
    return arch, fig_rows, dep_rows


def shortlist(rows: list[dict], reg: dict, k: int = 12) -> list[dict]:
    """Rule fixed in code: candidates = distinct (first-occurrence) figures with >= 1 external file
    dependency (direct/nested/via-macro) or inline data or a local definition. Score: 4*[feas A or B]
    + 2*#file categories (visual, data, typeset) + 1*[any definition] - 1*[chars<200 or >15000].
    Greedy pick: score + 3*#new categories vs. already picked + 2*[new archive]; ties by figure_id."""
    def cats(r):
        c = {n for n in ("visual", "data", "typeset") if r[f"n_{n}"]}
        if r["n_def_macro"] + r["n_def_colour"] + r["n_def_style"]:
            c.add("definitions")
        if r["inline_data"]:
            c.add("inline_data")
        return c
    cand = [r for r in rows if r["first_occurrence"] and r["status"] == "ok" and
            (r["n_direct"] + r["n_nested"] + r["n_via_macro"] > 0 or r["inline_data"]
             or r["n_def_macro"] + r["n_def_colour"] + r["n_def_style"] > 0)]
    def base(r):
        c = cats(r) - {"definitions", "inline_data"}
        return (4 * (r["feasibility_static"] in ("A", "B")) + 2 * len(c)
                + (1 if r["n_def_macro"] + r["n_def_colour"] + r["n_def_style"] else 0)
                - (1 if r["chars"] < 200 or r["chars"] > 15000 else 0))
    picked, have, seen_arch = [], set(), set()
    pool = sorted(cand, key=lambda r: r["figure_id"])
    while pool and len(picked) < k:
        best = max(pool, key=lambda r: (base(r) + 3 * len(cats(r) - have) + 2 * (r["archive_id"] not in seen_arch)))
        score = base(best) + 3 * len(cats(best) - have) + 2 * (best["archive_id"] not in seen_arch)
        if score <= 0:
            break
        picked.append({"figure_id": best["figure_id"], "score": score, "categories": sorted(cats(best)),
                       "feasibility_static": best["feasibility_static"], "chars": best["chars"],
                       "evidence": reg.get(best["figure_id"], {}).get("evidence", "heuristic")})
        have |= cats(best)
        seen_arch.add(best["archive_id"])
        pool.remove(best)
    return picked


def write_csv(path: Path, rows: list[dict], cols=None):
    cols = cols or (list(rows[0]) if rows else [])
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({c: (json.dumps(r[c]) if isinstance(r.get(c), (dict, list)) else r.get(c, "")) for c in cols})


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--raw", nargs="+", default=[str(ROOT / "data" / "raw"), str(ROOT / "data" / "raw_structured")])
    ap.add_argument("--out", default=str(ROOT / "results" / "inventory"))
    ap.add_argument("--work", default=str(ROOT / "data" / "inventory_work"))
    ap.add_argument("--registry", default=str(ROOT / "docs" / "phase6a_verification.json"))
    a = ap.parse_args(argv)
    out, work = Path(a.out), Path(a.work)
    out.mkdir(parents=True, exist_ok=True)
    work.mkdir(parents=True, exist_ok=True)
    reg = {}
    if Path(a.registry).exists():
        reg = json.load(open(a.registry, encoding="utf-8")).get("figures", {})
    archives = sorted((p for d in a.raw for p in Path(d).iterdir() if p.is_file() and not p.name.startswith(".")),
                      key=lambda p: p.name)
    archs, figs, deps = [], [], []
    for p in archives:
        try:
            ar, fr, dr = process_archive(p, work)
        except Exception as e:  # noqa: BLE001 - recorded, never skipped
            ar, fr, dr = {"archive_id": p.name, "status": "error", "reason": f"{type(e).__name__}: {e}"}, [], []
        print(f"[inventory] {ar['archive_id']}: {ar['status']} figures={len(fr)}", file=sys.stderr)
        archs.append(ar), figs.extend(fr), deps.extend(dr)
    seen = set()
    for r in figs:
        r["first_occurrence"] = r["norm_sha256"] not in seen
        seen.add(r["norm_sha256"])
        if r["figure_id"] in reg:
            r["evidence"] = reg[r["figure_id"]]["evidence"]
    bad = []
    for fid, e in reg.items():
        for c in e.get("claims", []):
            fp = work / c["archive"] / c["file"]
            lines = fp.read_text(encoding="utf-8", errors="replace").splitlines() if fp.exists() else []
            if c["line"] > len(lines) or c["contains"] not in lines[c["line"] - 1]:
                bad.append((fid, c))
    if bad:
        print(f"[inventory] REGISTRY ASSERTION FAILED: {bad}", file=sys.stderr)
        return 1
    sl = shortlist(figs, reg)
    write_csv(out / "archives.csv", [{k: (json.dumps(v) if isinstance(v, (dict, list)) else v) for k, v in x.items()} for x in archs])
    write_csv(out / "figures.csv", figs)
    write_csv(out / "dependencies.csv", deps)
    has_file = lambda r: r["n_direct"] + r["n_nested"] + r["n_via_macro"] > 0
    has_def = lambda r: r["n_def_macro"] + r["n_def_colour"] + r["n_def_style"] > 0
    dist = [r for r in figs if r["first_occurrence"]]
    def stats(rs):
        return {"figures": len(rs), "with_file_dependency": sum(has_file(r) for r in rs),
                "with_direct_file_dependency": sum(r["n_direct"] > 0 for r in rs),
                "with_inline_data": sum(r["inline_data"] > 0 for r in rs),
                "with_local_definition": sum(has_def(r) for r in rs),
                "with_any_asset": sum(has_file(r) or has_def(r) or r["inline_data"] > 0 for r in rs),
                "visual": sum(r["n_visual"] > 0 for r in rs), "data": sum(r["n_data"] > 0 for r in rs),
                "typeset": sum(r["n_typeset"] > 0 for r in rs), "tex_source": sum(r["n_tex_source"] > 0 for r in rs),
                "definitions": sum(has_def(r) for r in rs),
                "feasibility_static": dict(Counter(r["feasibility_static"] for r in rs))}
    summary = {
        "generated_by": "scripts/build_inventory.py", "generated_at_utc": datetime.datetime.now(
            datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "caveat": "All counts are heuristic static detections unless a figure is in docs/phase6a_verification.json. "
                  "Nothing was compiled in this phase.",
        "n_archives": len(archs), "n_ok": sum(x["status"] == "ok" for x in archs),
        "all_occurrences": stats(figs), "distinct_figures": stats(dist),
        "per_archive": {x["archive_id"]: {"occurrences": stats([r for r in figs if r["archive_id"] == x["archive_id"]]),
                                          "distinct_first_seen": stats([r for r in dist if r["archive_id"] == x["archive_id"]])}
                        for x in archs},
        "dependency_scope_counts": dict(Counter(d["scope"] for d in deps)),
        "dependency_status_counts_external_files": dict(Counter(d["status"] for d in deps if d["scope"] != "definition")),
        "dependency_category_counts": dict(Counter((d["scope"] == "definition" and "definitions") or d["category"] for d in deps)),
        "evidence_levels": dict(Counter(r["evidence"] for r in figs)),
        "registry_assertions": sum(len(e.get("claims", [])) for e in reg.values()),
        "verified_registry": {k: {"evidence": v["evidence"], "verdict": v["verdict"]} for k, v in reg.items()},
        "shortlist_rule": shortlist.__doc__,
    }
    (out / "inventory_summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (out / "shortlist.json").write_text(json.dumps(sl, indent=2) + "\n", encoding="utf-8")
    print(f"[inventory] wrote {out}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
