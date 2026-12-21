"""Phase 4B: real-world structured-data figure (Maneage paper, arXiv:2006.03018v3, fig:datalineage) - baseline compile.

    python scripts/compile_maneage.py

Reconstructs the figure from the archived TikZ code + data (NOT the pre-rendered EPS the paper includes by default):
  * safe extraction (figdeps.ingest) of data/raw_structured/arXiv-2006.03018v3.tar.gz
  * manifest results/case_studies/maneage_real/maneage_manifest.json (hand-authored findings; every cited line is asserted)
  * stage ONLY tex/src/figure-tools-per-year.tex, tex/build/to-publish/tools-per-year.txt and a generated wrapper
  * wrapper = line ranges copied verbatim from tex/src/preamble-pgfplots.tex (tikz libs, pgfplots settings, node styles),
    WITHOUT \\tikzexternalize / external system call; no Makefile, no shell escape
  * pdflatex in the Phase 3A sandbox, up to 4 passes (stop on failure or when the rerun warning is gone)
  * the pre-rendered EPS is rendered ONLY afterwards, in a separate disposable dir, as a reference for comparison.
Nothing is downloaded; the EPS/figure PostScript is only ever opened by Ghostscript inside the sandbox (-dSAFER).
"""

from __future__ import annotations

import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import compile_clima as cc  # noqa: E402
from build_clima_case_study import Src  # noqa: E402

from figdeps import detect_references, resolve_references  # noqa: E402
from figdeps.ingest import ingest_archive  # noqa: E402

ARCHIVE = cc.ROOT / "data" / "raw_structured" / "arXiv-2006.03018v3.tar.gz"
EXTRACT = cc.ROOT / "data" / "pilot_work" / "maneage_extract"
STAGE = cc.ROOT / "data" / "pilot_work" / "maneage_stage"
REFDIR = cc.ROOT / "data" / "pilot_work" / "maneage_ref"
OUT = cc.CASE / "maneage_real"
PAPER, FIG = "paper.tex", "tex/src/figure-tools-per-year.tex"
PRE, PREP = "tex/src/preamble-pgfplots.tex", "tex/src/preamble-project.tex"
DATA, EPS = "tex/build/to-publish/tools-per-year.txt", "tex/tikz/figure-tools-per-year.eps"
STAGED = [FIG, DATA]
MAX_PASSES = 4
RERUN = re.compile(r"Label\(s\) may have changed|Rerun to get")
# preamble line ranges copied verbatim into the wrapper (1-based, inclusive)
RANGES = [(66, 67, "tikz + graphs library"), (69, 69, "positioning library"),
          (113, 123, "pgfplots + settings (groupplots library included)"), (129, 221, "node styles")]


def wrapper_text(s: Src) -> str:
    pre = s.lines(PRE)
    for n, needle in ((66, "\\usepackage{tikz}"), (67, "graphs"), (69, "positioning"), (113, "\\usepackage{pgfplots}"),
                      (114, "compat=newest"), (132, "node-makefile"), (221, "brown!10!white")):
        assert needle in pre[n - 1], (n, pre[n - 1])
    excluded = [68, 70, 71] + list(range(98, 107))  # external library, \tikzexternalize, prefix, system call
    assert any("external" in pre[n - 1] for n in (68, 70, 71, 99))
    parts = ["% GENERATED wrapper (Phase 4B). Reconstructs fig:datalineage from the archived TikZ code and data;",
             "% it does NOT include the paper's pre-rendered EPS. Preamble lines are copied verbatim from",
             f"% {PRE} (ranges below). Externalization (L68, L70-71, L98-106) and shell escape are deliberately omitted.",
             "\\documentclass[journal]{IEEEtran}",
             "\\usepackage{inconsolata}  % as tex/src/preamble-project.tex:70 (\\texttt font); paper also loads courier first",
             "\\pagestyle{empty}"]
    for a, b, what in RANGES:
        parts.append(f"%% ---- {PRE} L{a}-{b}: {what}")
        parts += pre[a - 1:b]
    parts += ["\\begin{document}", "\\noindent", f"\\input{{{FIG}}}", "\\end{document}", ""]
    assert not any(n in range(a, b + 1) for n in excluded for a, b, _ in RANGES)
    return "\n".join(parts)


def build_manifest(s: Src, archive_sha: str, extracted: list[dict], wrapper: str) -> dict:
    paths = {f["path"] for f in extracted}

    def fe(rel, role):
        assert rel in paths
        return {"path": rel, "role": role, **s.sha(rel)}

    data_lines = s.lines(DATA)
    rows = [l for l in data_lines if l.strip() and not l.startswith("#")]
    assert len(rows) == 31 and all(len(r.split()) == 3 for r in rows), "data shape differs from review"
    comment_n = sum(1 for l in data_lines if l.startswith("#"))
    refs = []
    for rel in (FIG, PRE):
        for r in resolve_references(detect_references((s.root / rel).read_text(encoding="utf-8")), s.root, s.root, []):
            refs.append({"file": rel, "line": r.line, "command": r.command, "target": r.target, "kind": r.kind,
                         "status": r.status, "resolved": r.resolved})
    used_styles = {n: s.uses(FIG, "node-" + n) or [i + 1 for i, l in enumerate(s.lines(FIG)) if f"node-{n}" in l.split("%")[0]]
                   for n in ("makefile", "terminal", "nonterminal", "point")}
    assert all(used_styles.values())
    unused = [n for n in ("dirbox", "bbox", "rbox", "gbox", "node-nonterminal-thin")
              if not any(n in l.split("%")[0] for l in s.lines(FIG))]
    assert set(unused) == {"dirbox", "bbox", "rbox", "gbox", "node-nonterminal-thin"}
    return {
        "case_study": {"id": "maneage_real", "paper": "Toward Long-Term and Archivable Reproducibility (Maneage)", "arxiv_id": "2006.03018",
                       "version": "v3", "archive_file": ARCHIVE.name, "archive_sha256": archive_sha,
                       "latex_executed_for_manifest": False, "generated_by": "scripts/compile_maneage.py",
                       "evidence_levels": {"source_verified": "read in the extracted source; cited line text asserted by the script",
                                           "assumption": "needs TeX execution or outside knowledge; NOT verified",
                                           "detector": "figdeps static heuristic output, comparison only"}},
        "figure": {
            "label": "fig:datalineage", "environment": "figure* (two-column wide); left half = the plot we reconstruct, right half "
                                                       "(data lineage boxes) is part of the same TikZ picture",
            "location": {"file": PAPER, "begin_line": s.a(PAPER, 349, "\\begin{figure*}")["line"],
                         "includetikz_line": s.a(PAPER, 351, "\\includetikz{figure-tools-per-year}")["line"],
                         "caption_start_line": s.a(PAPER, 355, "\\label{fig:datalineage}")["line"],
                         "end_line": s.a(PAPER, 369, "\\end{figure*}")["line"]},
            "caption_raw_latex": " ".join(l.strip() for l in s.lines(PAPER)[354:368]),
            "default_paper_behaviour": {"anchor": s.a(PAPER, 26, "%\\newcommand{\\makepdf}{}"),
                                        "text": "\\makepdf is commented out, so the paper includes the pre-rendered EPS "
                                                f"{EPS} through \\includetikz (preamble-pgfplots.tex L82-89)",
                                        "evidence": "source_verified"}},
        "source_files": [
            fe(PAPER, "contains the figure float and the \\includetikz call"),
            fe(FIG, "TikZ/PGFPlots source of the figure (compiled by us, unmodified)"),
            fe(DATA, "external data read twice by the figure (compiled by us, unmodified)"),
            fe(PRE, "PGFPlots/TikZ settings and node styles (lines copied into the wrapper), externalization (NOT used)"),
            fe(PREP, "font packages (inconsolata L70) used by the paper"),
            fe(EPS, "pre-rendered reference rendering; used ONLY for post-hoc comparison, never staged for compilation")],
        "dependencies": {
            "direct": [
                {"id": "D1", "kind": "structured_data", "reference": s.a(FIG, 44, "tex/build/to-publish/tools-per-year.txt"),
                 "context": s.a(FIG, 43, "\\addplot+ [ybar"), "target_as_written": DATA, "resolved_path": DATA, "exists": DATA in paths,
                 "sha256": s.sha(DATA)["sha256"], "columns_used": "x index=0 (YEAR), y index=2 (NUM_PAPERS), red log-scale bars",
                 "evidence": "source_verified"},
                {"id": "D2", "kind": "structured_data", "reference": s.a(FIG, 64, "tex/build/to-publish/tools-per-year.txt"),
                 "context": s.a(FIG, 63, "\\addplot+ [mark=none"), "target_as_written": DATA, "resolved_path": DATA, "exists": DATA in paths,
                 "sha256": s.sha(DATA)["sha256"], "columns_used": "default (first two columns: YEAR, WITH_TOOLS), green line; "
                                                                  "`table` keyword is on the line after \\addplot+",
                 "evidence": "source_verified (default-column rule = assumption A2)"}],
            "indirect": [
                {"id": "I1", "kind": "custom_macro_include", "definition": [s.a(PRE, 82, "\\newcommand{\\includetikz}[2]"),
                                                                              s.a(PRE, 85, "\\input{tex/src/#1.tex}"),
                                                                              s.a(PRE, 87, "tex/tikz/#1.eps")],
                 "call": s.a(PAPER, 351, "\\includetikz{figure-tools-per-year}"),
                 "note": "the figure file is reached only through a macro that builds the path from #1; with \\makepdf undefined "
                         "(default) it includes tex/tikz/figure-tools-per-year.eps instead", "evidence": "source_verified"},
                {"id": "I2", "kind": "style_definitions", "styles_used_in_figure": {k: v for k, v in used_styles.items()},
                 "definitions": [s.a(PRE, 132, "node-makefile"), s.a(PRE, 142, "node-nonterminal"), s.a(PRE, 154, "node-terminal"),
                                 s.a(PRE, 180, "node-point")],
                 "evidence": "source_verified", "note": "definitions copied into the wrapper (L129-221)"},
                {"id": "I3", "kind": "pgfplots_settings", "definition": [s.a(PRE, 113, "\\usepackage{pgfplots}"), s.a(PRE, 114, "compat=newest"),
                                                                           s.a(PRE, 116, "\\pgfplotsset{")],
                 "evidence": "source_verified (copied into the wrapper); effect of compat=newest on TeX Live 2025 vs the 2022 build = assumption A3"},
                {"id": "I4", "kind": "macro_stubs_in_figure", "definition": s.a(FIG, 2, "\\newcommand{\\paperpdf}{}"),
                 "note": "14 empty \\newcommand lines at the top define \\paperpdf, \\papertex, ... so every \\ifdefined branch (all boxes) is drawn",
                 "evidence": "source_verified"},
                {"id": "I5", "kind": "fonts", "definition": s.a(PREP, 70, "\\usepackage{inconsolata}"),
                 "note": "\\ttfamily nodes use Inconsolata; body font comes from IEEEtran (assumed Times: the EPS lists NimbusRomNo9L)",
                 "evidence": "inconsolata source_verified; IEEEtran->Times = assumption A4"}],
            "not_needed_or_excluded": [
                {"what": "unused node styles dirbox, bbox, rbox, gbox, node-nonterminal-thin (defined in preamble, never used in the figure file)",
                 "evidence": "source_verified (text search of the figure file)", "copied_into_wrapper": True},
                {"what": "\\usetikzlibrary{external}, \\tikzexternalize, external prefix, external/system call (latex, dvips, ps2eps via shell escape)",
                 "anchors": [s.a(PRE, 68, "external"), s.a(PRE, 70, "\\tikzexternalize"), s.a(PRE, 99, "external/system call")],
                 "evidence": "source_verified; deliberately NOT reproduced"},
                {"what": "Makefile (`latex -shell-escape`), reproduce/ scripts", "anchor": s.a("Makefile", 2, "-shell-escape"),
                 "evidence": "source_verified; never executed"}]},
        "data_file": {"path": DATA, **s.sha(DATA), "comment_lines": comment_n, "data_rows": len(rows), "columns": 3,
                      "header_comment_columns": [l for l in data_lines if l.startswith("# Column")],
                      "license_header": [l for l in data_lines if "Creative Commons" in l or "License URL" in l],
                      "years_first_last": [rows[0].split()[0], rows[-1].split()[0]],
                      "note": "genuine data, not synthetic; comment lines start with '#', whether pgfplots skips them is checked by the compile (A1)"},
        "wrapper": {"sha256": cc.hashlib.sha256(wrapper.encode()).hexdigest(), "preamble_line_ranges_copied": RANGES,
                    "additions": ["\\documentclass[journal]{IEEEtran}", "\\usepackage{inconsolata}", "\\pagestyle{empty}", "\\noindent\\input{...}"],
                    "omitted": "externalization and system-call lines; paper.tex, project.tex macros, bibliography, other packages"},
        "detector_comparison": {"evidence": "detector (static, heuristic)", "references": refs,
                                "expected_reading": "the two addplot table references are literal paths and should resolve; the "
                                                    "\\includetikz-generated paths in the preamble are macro (#1) paths and are 'dynamic'; the "
                                                    "\\includetikz call in paper.tex is not a command the detector knows"},
        "assumptions": [
            {"id": "A1", "text": "pgfplots skips the '#' comment lines of the data file by default", "verify": "compile succeeds and plots 31 points"},
            {"id": "A2", "text": "`table {file}` without options uses columns 1 and 2 as x and y", "verify": "compile; green line values"},
            {"id": "A3", "text": "compat=newest on TeX Live 2025 renders like the 2022 build that produced the EPS", "verify": "visual comparison with the EPS"},
            {"id": "A4", "text": "IEEEtran [journal] selects Times for text; fonts in the EPS (NimbusRomNo9L, CMR8/6, Inconsolata) are matched", "verify": "recorder font files"},
            {"id": "A5", "text": "\\noindent\\input at natural size reproduces the figure geometry of the standalone external job", "verify": "bounding boxes vs EPS"}],
        "unresolved_uncertainties": [
            "The EPS was produced by dvips/ps2eps in 2022 from this source; its exact build inputs (menke20.xlsx -> txt) were not re-run.",
            "The right half of the figure (data lineage) is drawn from the same TikZ file; it contains no external data.",
            "Archive licence: code GPL (COPYING); data header states CC BY-SA 4.0. Paper text licence not checked."],
        "not_done": "no figure-level ablation (asset removal / data modification) in this phase"}


def main() -> int:
    manifest_in_dir = OUT / "maneage_manifest.json"
    cc.fresh_dir(OUT), cc.fresh_dir(EXTRACT), cc.fresh_dir(STAGE), cc.fresh_dir(REFDIR)
    OUT.mkdir(parents=True)
    insp = cc.subprocess.run(["docker", "image", "inspect", cc.IMAGE], capture_output=True, text=True)
    if insp.returncode != 0 or cc.IMAGE_DIGEST not in insp.stdout:
        print("[maneage] pinned image not available locally; not pulling", file=sys.stderr)
        return 2
    res = ingest_archive(ARCHIVE, EXTRACT)
    if res.status != "ok":
        print(f"[maneage] ingestion rejected: {res.reason}", file=sys.stderr)
        return 1
    s = Src(EXTRACT)
    wrapper = wrapper_text(s)
    manifest = build_manifest(s, cc.sha(ARCHIVE), res.files, wrapper)
    manifest_in_dir.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # stage exactly: figure source, data, wrapper
    hashes = {}
    for p in STAGED:
        (STAGE / p).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(EXTRACT / p, STAGE / p)
        hashes[p] = cc.sha(STAGE / p)
        assert hashes[p] == cc.sha(EXTRACT / p) == s.sha(p)["sha256"]
    (STAGE / "case.tex").write_text(wrapper, encoding="utf-8", newline="\n")
    assert sorted(str(q.relative_to(STAGE)).replace("\\", "/") for q in STAGE.rglob("*") if q.is_file()) == sorted(STAGED + ["case.tex"])
    shutil.copyfile(STAGE / "case.tex", OUT / "case.tex")

    run = {"phase": "4B", "image": cc.IMAGE, "pdflatex": " ".join(cc.PDFLATEX), "archive_sha256": cc.sha(ARCHIVE),
           "staged_sha256": hashes, "wrapper_sha256": cc.sha(STAGE / "case.tex"), "manifest_sha256": cc.sha(manifest_in_dir),
           "passes": [], "docker_calls": [], "problems": []}
    stop = "max_passes_reached"
    for n in range(1, MAX_PASSES + 1):
        r = cc.docker_run(f"maneage-pass{n}", STAGE, cc.PDFLATEX, run["docker_calls"])
        (OUT / f"pass{n}.stdout.txt").write_text(r["stdout"] + ("\n--- stderr ---\n" + r["stderr"] if r["stderr"] else ""), encoding="utf-8")
        log = ""
        for src, dst in (("case.log", f"pass{n}.log"), ("case.fls", f"pass{n}.fls")):
            if (STAGE / src).exists():
                shutil.copyfile(STAGE / src, OUT / dst)
        if (STAGE / "case.log").exists():
            log = (STAGE / "case.log").read_text(encoding="utf-8", errors="replace")
        ok = r["exit_code"] == 0 and (STAGE / "case.pdf").exists()
        ps = {"pass": n, "exit_code": r["exit_code"], "timed_out": r["timed_out"], "seconds": r["seconds"], "success": ok,
              "rerun_warning_present": bool(RERUN.search(log))}
        if log:
            ps["log_counts"] = cc.log_counts(OUT / f"pass{n}.log")
        if not ok:
            m = re.search(r"^(?:! .*|\S+:\d+: .*Error.*)$", log, re.M)
            ps["first_error"] = m.group(0).strip() if m else ""
            run["problems"].append(f"pass {n} failed: exit {r['exit_code']}, timed_out={r['timed_out']}; see pass{n}.log")
        run["passes"].append(ps)
        print(f"[maneage] pass {n}: exit={r['exit_code']} rerun_warning={ps['rerun_warning_present']}", file=sys.stderr)
        if not ok:
            stop = "failure"
            break
        if not ps["rerun_warning_present"]:
            stop = "rerun_warning_gone"
            break
    run["stopped_because"] = stop
    run["compiled"] = run["passes"][-1]["success"]

    if run["compiled"]:
        shutil.copyfile(STAGE / "case.pdf", OUT / "case.pdf")
        run["pdf_sha256"] = cc.sha(OUT / "case.pdf")
        m = re.search(r"Output written on case\.pdf \((\d+) pages?", (OUT / f"pass{len(run['passes'])}.log").read_text(errors="replace"))
        run["pdf_pages"] = int(m.group(1)) if m else None
        for name, args, fn in (("render", ["-sDEVICE=png16m", "-r150", "-sOutputFile=case.png", "case.pdf"], "case.png"),
                               ("bbox", ["-sDEVICE=bbox", "-sOutputFile=/dev/null", "case.pdf"], None)):
            g = cc.docker_run(f"maneage-{name}", STAGE, ["gs", "-dSAFER", "-dBATCH", "-dNOPAUSE", *args], run["docker_calls"])
            if fn and (STAGE / fn).exists():
                shutil.copyfile(STAGE / fn, OUT / fn)
                run["png_sha256"] = cc.sha(OUT / fn)
            if name == "bbox":
                run["pdf_bbox"] = re.findall(r"%%(?:HiRes)?BoundingBox: .*", g["stderr"] + g["stdout"])
        # text extraction (axis labels etc.)
        t = cc.docker_run("maneage-txt", STAGE, ["gs", "-dSAFER", "-dBATCH", "-dNOPAUSE", "-sDEVICE=txtwrite", "-sOutputFile=case.txt", "case.pdf"],
                          run["docker_calls"])
        if (STAGE / "case.txt").exists():
            shutil.copyfile(STAGE / "case.txt", OUT / "case.txt")
    last = OUT / f"pass{len(run['passes'])}.fls"
    if last.exists():
        f = cc.fls_summary(last)
        inputs = [l[6:].strip() for l in last.read_text(encoding="utf-8", errors="replace").splitlines() if l.startswith("INPUT ")]
        run["recorder"] = {"file": last.name, "project_inputs": f["project_inputs"],
                           "data_file_opened": any(i.endswith("tools-per-year.txt") for i in inputs),
                           "eps_opened": any(i.endswith(".eps") for i in inputs),
                           "required_files_not_in_recorder": [p for p in STAGED if p not in f["project_inputs"] and "./" + p not in f["project_inputs"]],
                           "distribution_inputs_outside_texlive": f["distribution_inputs_outside_texlive"],
                           "font_metric_files": sorted({Path(i).name for i in inputs if i.endswith(".tfm")})}
    run["inputs_unchanged_after_run"] = all(cc.sha(STAGE / p) == hashes[p] for p in STAGED)
    run["extra_files_in_work_dir"] = sorted(str(q.relative_to(STAGE)).replace("\\", "/") for q in STAGE.rglob("*")
                                            if q.is_file() and str(q.relative_to(STAGE)).replace("\\", "/") not in STAGED + ["case.tex"])

    # reference rendering of the paper's pre-rendered EPS: separate disposable dir, post-hoc only
    REFDIR.mkdir(parents=True)
    shutil.copyfile(EXTRACT / EPS, REFDIR / "ref.eps")
    assert cc.sha(REFDIR / "ref.eps") == s.sha(EPS)["sha256"]
    g = cc.docker_run("maneage-ref", REFDIR, ["gs", "-dSAFER", "-dBATCH", "-dNOPAUSE", "-dEPSCrop", "-sDEVICE=png16m", "-r150",
                                              "-sOutputFile=ref.png", "ref.eps"], run["docker_calls"])
    run["reference"] = {"note": "post-hoc only; the EPS was never staged for or read by the compile", "eps_sha256": s.sha(EPS)["sha256"],
                        "eps_bbox_header": re.findall(r"%%(?:HiRes)?BoundingBox: .*", (EXTRACT / EPS).read_text(errors="replace")[:600]),
                        "render_exit": g["exit_code"]}
    if (REFDIR / "ref.png").exists():
        shutil.copyfile(REFDIR / "ref.png", OUT / "reference_eps.png")
        run["reference"]["png_sha256"] = cc.sha(OUT / "reference_eps.png")
    (OUT / "run.json").write_text(json.dumps(run, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (OUT / "README.md").write_text(
        "# Maneage fig:datalineage: real-world structured-data baseline (Phase 4B)\n\nReal archive (arXiv:2006.03018v3), reconstructed from "
        "the archived TikZ code and data; the paper's pre-rendered EPS is used only as a post-hoc reference image "
        "(`reference_eps.png`). Regenerate with `python scripts/compile_maneage.py`. Files: `maneage_manifest.json` (dependencies, "
        "hashes, assumptions), `case.tex` (wrapper), `pass*.log/.fls`, `case.pdf/png/txt`, `run.json`. No ablation done yet.\n", encoding="utf-8")
    print(f"[maneage] wrote {OUT}; compiled={run['compiled']} stopped_because={stop}", file=sys.stderr)
    return 0 if run["compiled"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
