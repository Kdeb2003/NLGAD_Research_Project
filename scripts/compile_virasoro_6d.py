"""Phase 6D Part 1: compile 2602.22335v2 virasoro.tex figure :10 (fig:veff-VMS, lines 1772-1783) in the pinned sandbox.

    python scripts/compile_virasoro_6d.py

Author sources are never edited. Derived files (generated, hashed, listed in run.json):
  * case.tex      = lines 1-325 of virasoro.tex (the whole preamble, verbatim; line 326 is \\begin{document}) + a minimal document
  * fig10_extract.tex = lines 1772-1783 of virasoro.tex copied verbatim (the figure float, \\begin{figure} ... \\end{figure})
Staged unmodified (sha256-checked): jheppub-nosort.sty, ReVeff.pdf, ImVeff.pdf, stokeslines.pdf.
Same sandbox/flags as Phases 3A-6B (no network, no shell escape). Outputs: results/real_world/virasoro_fig10/.
"""
from __future__ import annotations

import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import compile_clima as cc  # noqa: E402

from figdeps.ingest import ingest_archive  # noqa: E402

ARCH = cc.ROOT / "data" / "raw_stage1" / "arXiv-2602.22335v2.src"
WORK = cc.ROOT / "data" / "realworld_work" / {"full": "virasoro_fig10", "minimal": "virasoro_fig10_minimal", "probe": "virasoro_fig10_probe", "harness": "virasoro_fig10_harness"}[sys.argv[1] if len(sys.argv) > 1 else "full"]
MODE = sys.argv[1] if len(sys.argv) > 1 else "full"   # "full" = paper preamble verbatim; "minimal" = only what the figure needs
assert MODE in ("full", "minimal", "probe", "harness")
OUT = cc.ROOT / "results" / "real_world" / {"full": "virasoro_fig10", "minimal": "virasoro_fig10_minimal", "probe": "virasoro_fig10_probe", "harness": "virasoro_fig10_harness"}[MODE]
SRC = "virasoro.tex"
FIG = (1772, 1783)
PRE_END = 325
STAGED = ["jheppub-nosort.sty", "ReVeff.pdf", "ImVeff.pdf", "stokeslines.pdf"]
MINIMAL_PREAMBLE = ["\\documentclass[11pt,a4paper]{article}", "\\usepackage{xcolor}   % orange, red, blue in the figure and caption",
                    "\\usepackage{graphicx}  % \\includegraphics", "\\usepackage{caption}  % the paper loads caption; \\caption works without it",
                    "\\usepackage{tikz}", "\\usetikzlibrary{decorations.pathmorphing}   % virasoro.tex line 14",
                    "\\tikzset{snake it/.style={decorate, decoration=snake}}   % virasoro.tex line 16"]
RERUN = re.compile(r"Label\(s\) may have changed|Rerun to get")


def main() -> int:
    ex, st = WORK / "extract", WORK / "stage"
    cc.fresh_dir(WORK), cc.fresh_dir(OUT)
    OUT.mkdir(parents=True)
    st.mkdir(parents=True)
    insp = cc.subprocess.run(["docker", "image", "inspect", cc.IMAGE], capture_output=True, text=True)
    if insp.returncode != 0 or cc.IMAGE_DIGEST not in insp.stdout:
        print("pinned image missing; not pulling", file=sys.stderr)
        return 2
    res = ingest_archive(ARCH, ex)
    assert res.status == "ok", res.reason
    lines = (ex / SRC).read_text(encoding="utf-8", errors="replace").splitlines()
    assert lines[PRE_END].strip() == "\\begin{document}", lines[PRE_END]
    assert lines[FIG[0] - 1].strip() == "\\begin{figure}" and lines[FIG[1] - 1].strip() == "\\end{figure}"
    assert "fig:veff-VMS" in lines[FIG[1] - 2] and "ReVeff.pdf" in lines[FIG[0] + 2]
    assert "snake it/.style={decorate, decoration=snake}" in lines[15] and "decorations.pathmorphing" in lines[13]
    GEOM = ("\\makeatletter\\typeout{GEOM textwidth=\\the\\textwidth columnwidth=\\the\\columnwidth linewidth=\\the\\linewidth "
            "paperwidth=\\the\\paperwidth paperheight=\\the\\paperheight textheight=\\the\\textheight oddsidemargin=\\the\\oddsidemargin "
            "evensidemargin=\\the\\evensidemargin topmargin=\\the\\topmargin headheight=\\the\\headheight headsep=\\the\\headsep "
            "footskip=\\the\\footskip parindent=\\the\\parindent baselineskip=\\the\\baselineskip fontsize=\\f@size pt hoffset=\\the\\hoffset "
            "voffset=\\the\\voffset}\\makeatother")
    if MODE == "harness":
        g = json.loads((cc.ROOT / "results" / "real_world" / "virasoro_fig10_probe" / "geometry.json").read_text(encoding="utf-8"))["pt"]
        wrapper = "\n".join(["% GENERATED case harness (Phase 6E): paper geometry measured from the original wrapper (geometry.json), no author preamble copied.",
                              "\\documentclass[11pt]{article}",
                              f"\\usepackage[paperwidth={g['paperwidth']}pt,paperheight={g['paperheight']}pt,textwidth={g['textwidth']}pt,textheight={g['textheight']}pt,"
                              f"left={72.26999 + g['hoffset'] + g['oddsidemargin']:.5f}pt,top={72.26999 + g['voffset'] + g['topmargin'] + g['headheight'] + g['headsep']:.5f}pt,nohead,nofoot]{{geometry}}",
                              "\\usepackage{xcolor}", "\\usepackage{graphicx}", "\\usepackage{caption}", "\\usepackage{tikz}",
                              "\\usetikzlibrary{decorations.pathmorphing}", "\\tikzset{snake it/.style={decorate, decoration=snake}}",
                              "\\pagestyle{empty}", "\\begin{document}", GEOM, "\\input{fig10_extract.tex}", "\\end{document}", ""])
    elif MODE == "probe":
        wrapper = "\n".join(["% GENERATED PROBE (Phase 6E): the full wrapper plus a \\typeout of the page geometry."]
                            + lines[:PRE_END] + ["\\begin{document}", GEOM, "\\input{fig10_extract.tex}", "\\end{document}", ""])
    elif MODE == "full":
        wrapper = "\n".join(["% GENERATED wrapper (Phase 6D): lines 1-325 of virasoro.tex verbatim (the complete preamble), then a minimal document."]
                            + lines[:PRE_END] + ["\\begin{document}", "\\input{fig10_extract.tex}", "\\end{document}", ""])
    else:
        wrapper = "\n".join(["% GENERATED MINIMAL wrapper (Phase 6D): only the definitions the figure needs; lines 15-16 of virasoro.tex quoted."]
                            + MINIMAL_PREAMBLE + ["\\begin{document}", "\\input{fig10_extract.tex}", "\\end{document}", ""])
    extract = "\n".join(lines[FIG[0] - 1:FIG[1]]) + "\n"
    run = {"phase": "6D", "case": "virasoro_fig10", "mode": MODE, "image": cc.IMAGE, "pdflatex": " ".join(cc.PDFLATEX), "archive": ARCH.name,
           "archive_sha256": cc.sha(ARCH), "source_file": SRC, "source_sha256": cc.sha(ex / SRC), "figure_lines": list(FIG),
           "preamble_lines_copied": [1, PRE_END] if MODE in ("full", "probe") else "none", "docker_calls": [], "problems": []}
    hashes = {}
    if MODE in ("minimal", "harness"):
        STAGED[:] = STAGED[1:]   # the paper's .sty is not needed
    for p in STAGED:
        shutil.copyfile(ex / p, st / p)
        hashes[p] = cc.sha(st / p)
        assert hashes[p] == cc.sha(ex / p)
    (st / "case.tex").write_text(wrapper, encoding="utf-8", newline="\n")
    (st / "fig10_extract.tex").write_text(extract, encoding="utf-8", newline="\n")
    shutil.copyfile(st / "case.tex", OUT / "case.tex")
    shutil.copyfile(st / "fig10_extract.tex", OUT / "fig10_extract.tex")
    run.update({"staged_unmodified_sha256": hashes, "wrapper_sha256": cc.sha(st / "case.tex"), "extract_sha256": cc.sha(st / "fig10_extract.tex"),
                "manual_steps": [
                    {"id": "M1", "what": "wrapper = preamble lines 1-325 verbatim + \\begin{document}\\input{fig10_extract.tex}\\end{document}", "original_files_modified": False},
                    {"id": "M2", "what": "fig10_extract.tex = lines 1772-1783 of virasoro.tex copied verbatim (the figure float), so the rest of the paper is not compiled", "original_files_modified": False},
                    {"id": "M3", "what": "consequences: \\ref targets in the caption (subsection and figure labels of the paper) are unresolved and print as ??; figure number is 1", "original_files_modified": False}]})
    stop = "max_passes"
    for n in range(1, 5):
        r = cc.docker_run(f"6d-virasoro-pass{n}", st, cc.PDFLATEX, run["docker_calls"])
        (OUT / f"pass{n}.stdout.txt").write_text(r["stdout"][-20000:] + ("\n--- stderr ---\n" + r["stderr"] if r["stderr"] else ""), encoding="utf-8")
        for s_, d_ in (("case.log", f"pass{n}.log"), ("case.fls", f"pass{n}.fls")):
            if (st / s_).exists():
                shutil.copyfile(st / s_, OUT / d_)
        log = (st / "case.log").read_text(encoding="utf-8", errors="replace") if (st / "case.log").exists() else ""
        ok = r["exit_code"] == 0 and (st / "case.pdf").exists()
        ps = {"pass": n, "exit_code": r["exit_code"], "seconds": r["seconds"], "success": ok, "rerun_warning_present": bool(RERUN.search(log))}
        if log:
            ps["log_counts"] = cc.log_counts(OUT / f"pass{n}.log")
        if not ok:
            m = re.search(r"^(?:! .*|\S+:\d+: .*)$", log, re.M)
            ps["first_error"] = m.group(0).strip() if m else ""
            run["problems"].append(f"pass {n} failed: {ps['first_error']}")
        run.setdefault("passes", []).append(ps)
        print(f"[6d] pass {n}: exit={r['exit_code']} rerun={ps['rerun_warning_present']} {ps.get('first_error', '')}", file=sys.stderr)
        if not ok:
            stop = "failure"
            break
        if not ps["rerun_warning_present"]:
            stop = "rerun_warning_gone"
            break
    run["stopped_because"] = stop
    run["compiled"] = run["passes"][-1]["success"]
    last = OUT / f"pass{len(run['passes'])}.fls"
    if last.exists():
        inputs = sorted({l[6:].strip() for l in last.read_text(encoding="utf-8", errors="replace").splitlines() if l.startswith("INPUT ")})
        proj = sorted({i[2:] if i.startswith("./") else i for i in inputs if not i.startswith("/")})
        run["recorder"] = {"project_inputs_opened": proj, "staged_not_opened": sorted(set(STAGED) - set(proj)),
                           "distribution_inputs_outside_texlive": cc.fls_summary(last)["distribution_inputs_outside_texlive"]}
    if run["compiled"]:
        shutil.copyfile(st / "case.pdf", OUT / "case.pdf")
        run["pdf_sha256"] = cc.sha(OUT / "case.pdf")
        m = re.search(r"Output written on case\.pdf \((\d+) pages?", (OUT / f"pass{len(run['passes'])}.log").read_text(errors="replace"))
        run["pdf_pages"] = int(m.group(1)) if m else None
        for nm, args, fn in (("render", ["-sDEVICE=png16m", "-r150", "-sOutputFile=case.png", "case.pdf"], "case.png"),
                             ("bbox", ["-sDEVICE=bbox", "-sOutputFile=/dev/null", "case.pdf"], None),
                             ("txt", ["-sDEVICE=txtwrite", "-sOutputFile=case.txt", "case.pdf"], "case.txt")):
            g = cc.docker_run(f"6d-virasoro-{nm}", st, ["gs", "-dSAFER", "-dBATCH", "-dNOPAUSE", *args], run["docker_calls"])
            if fn and (st / fn).exists():
                shutil.copyfile(st / fn, OUT / fn)
            if nm == "bbox":
                run["pdf_bbox"] = re.findall(r"%%(?:HiRes)?BoundingBox: .*", g["stderr"] + g["stdout"])
        # included PDFs: page boxes (sandbox, Ghostscript)
        run["included_pdf_bboxes"] = {}
        for p in [x for x in STAGED if x.endswith(".pdf")]:
            g = cc.docker_run(f"6d-bbox-{p[:6]}", st, ["gs", "-dSAFER", "-dBATCH", "-dNOPAUSE", "-sDEVICE=bbox", "-sOutputFile=/dev/null", p], run["docker_calls"])
            run["included_pdf_bboxes"][p] = re.findall(r"%%(?:HiRes)?BoundingBox: .*", g["stderr"] + g["stdout"])[:2]
    gl = (OUT / f"pass{len(run['passes'])}.log").read_text(encoding="utf-8", errors="replace") if last.exists() else ""
    gm = re.search(r"GEOM (.*?)\n\n|GEOM ([^\n]*(?:\n[^\n]+)*?)\n(?=\S*\n|\n)", gl)
    if "GEOM" in gl:
        txt = gl[gl.index("GEOM"):].split("\n\n")[0].replace("\n", "")
        vals = dict(re.findall(r"(\w+)=(-?[\d.]+)(?:pt| pt)?", txt))
        run["geometry_pt"] = {k: float(v) for k, v in vals.items()}
        (OUT / "geometry.json").write_text(json.dumps({"mode": MODE, "pt": run["geometry_pt"]}, indent=1) + "\n", encoding="utf-8")
    run["inputs_unchanged_after_run"] = all(cc.sha(st / p) == hashes[p] for p in STAGED) and cc.sha(ex / SRC) == run["source_sha256"]
    run["fidelity"] = {"status": "NOT VERIFIED", "why": "no reference rendering of the author's published figure was available (the paper PDF was not downloaded); "
                       "only internal checks (three images present, drawn overlay lines present) can be made from this run"}
    (OUT / "run.json").write_text(json.dumps(run, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"[6d] compiled={run['compiled']} stopped_because={stop}", file=sys.stderr)
    return 0 if run["compiled"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
