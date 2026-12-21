"""Phase 6B Part 1: compile two real-world figures in the pinned Docker sandbox (same flags as Phases 3A/4B).

    python scripts/compile_realworld_6b.py {maneage_branching|detikzify_architecture|all}

Method (as in compile_maneage.py): safe extraction (figdeps.ingest) of the local archive -> stage the needed files
UNMODIFIED (sha256 checked against the extraction) -> generated wrapper whose preamble lines are copied verbatim
from the paper (line numbers asserted) -> pdflatex, no shell escape, up to 4 passes -> record what TeX actually
opened (-recorder .fls) and compare with the detector's static findings. Every manual reconstruction step is
listed in run.json. Nothing is downloaded. Original sources are never edited.
Outputs: results/real_world/<case>/ (new directory; results/case_studies/ is untouched).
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

WORK = cc.ROOT / "data" / "realworld_work"
OUT = cc.ROOT / "results" / "real_world"
RERUN = re.compile(r"Label\(s\) may have changed|Rerun to get")
MAN = cc.ROOT / "data" / "raw_structured" / "arXiv-2006.03018v3.tar.gz"
DET = cc.ROOT / "data" / "raw" / "arXiv-2405.15306v3.tar.gz"
ICONS = ["icon-collaboration", "icon-processing", "icon-complete"]


def line_of(ex: Path, rel: str, needle: str, near: int | None = None) -> int:
    ls = (ex / rel).read_text(encoding="utf-8", errors="replace").splitlines()
    hits = [i + 1 for i, l in enumerate(ls) if needle in l]
    assert hits, (rel, needle)
    return min(hits, key=lambda i: abs(i - near)) if near else hits[0]


def verbatim(ex: Path, rel: str, n: int, needle: str) -> str:
    l = (ex / rel).read_text(encoding="utf-8", errors="replace").splitlines()[n - 1]
    assert needle in l, (rel, n, l)
    return l


# ----------------------------------------------------------------------------------------------------------------
def case_maneage(ex: Path, st: Path, run: dict) -> tuple[str, list[str]]:
    fig = "tex/src/figure-branching.tex"
    eps = [f"tex/img/{i}.eps" for i in ICONS]
    pv = verbatim(ex, "tex/build/macros/initialize.tex", 3, "\\newcommand{\\projectversion}{54e4eb2}")
    assert "\\projectversion" in (ex / fig).read_text(encoding="utf-8")
    staged = [fig] + eps
    # relationship between the Maneage figure names and the previously compiled fig:datalineage case study
    P = "paper.tex"
    L = lambda n, near=None: line_of(ex, P, n, near)
    rel = {
        "fig:datalineage": {"float_begin": L("\\begin{figure*}", 349), "includetikz_line": L("\\includetikz{figure-tools-per-year}"),
                            "label_line": L("\\label{fig:datalineage}"),
                            "commented_alternative_line": L("%    \\includetikz{figure-data-lineage}"),
                            "meaning": "paper.tex's fig:datalineage includes figure-tools-per-year.tex (the Phase 4B compiled case); "
                                       "figure-data-lineage is commented out here"},
        "fig:branching": {"includetikz_line": L("\\includetikz{figure-branching}"), "label_line": L("\\label{fig:branching}"),
                          "meaning": "figure-branching.tex is a different float, fig:branching"},
        "figure-data-lineage.tex": {"used_in": [("tex/src/paper-long.tex", line_of(ex, "tex/src/paper-long.tex", "\\includetikz{figure-data-lineage}"))],
                                    "meaning": "only used by the long paper (paper-long.tex); NOT the Phase 4B compiled figure. Its file name invites confusion "
                                               "with label fig:datalineage, which is figure-tools-per-year.tex (see docs/phase6b_report.md, name clarification)"}}
    for n in ("figure-tools-per-year", "figure-data-lineage"):
        p = ex / f"tex/src/{n}.tex"
        t = p.read_text(encoding="utf-8")
        rel[n + ".tex"] = {**rel.get(n + ".tex", {}), "sha256": cc.sha(p), "has_addplot_table": "table" in t and "\\addplot" in t,
                           "has_tools_per_year_txt": "tools-per-year.txt" in t}
    run["relationship_to_phase4b"] = rel
    preview = "tex/tikz/figure-branching.eps"
    run["prerendered_reference_in_archive"] = (ex / preview).exists()
    wrapper = "\n".join([
        "% GENERATED wrapper (Phase 6B). Reconstructs fig:branching from the archived TikZ source. Preamble pieces are copied",
        "% verbatim from tex/src/preamble-project.tex (graphicx L34, inconsolata L70) and tex/build/macros/initialize.tex L3.",
        "\\documentclass[journal]{IEEEtran}",
        "\\usepackage{graphicx}",
        "\\usepackage{epstopdf}   % with -no-shell-escape this uses the pre-converted <name>-eps-converted-to.pdf (manual step M1)",
        "\\usepackage{tikz}",
        "\\usepackage{inconsolata}",
        pv,
        "\\pagestyle{empty}",
        "\\begin{document}",
        "\\noindent\\begin{minipage}{\\textwidth}\\centering   % paper: figure* + center; \\linewidth = \\textwidth",
        f"\\input{{{fig}}}",
        "\\end{minipage}", "\\end{document}", ""])
    verbatim(ex, "tex/src/preamble-project.tex", 34, "\\usepackage{graphicx}")
    verbatim(ex, "tex/src/preamble-project.tex", 70, "\\usepackage{inconsolata}")
    run["manual_steps"] = [
        {"id": "M1", "what": "EPS -> PDF conversion of the 3 icon files in the sandbox (Ghostscript, -dSAFER -dEPSCrop), written as "
                             "tex/img/<name>-eps-converted-to.pdf, i.e. the file name the epstopdf package would create itself; "
                             "needed because the paper's Makefile uses latex+dvips with -shell-escape, which we do not allow",
         "original_files_modified": False},
        {"id": "M2", "what": "wrapper: IEEEtran journal class and graphicx/inconsolata copied from the paper preamble; "
                             "\\projectversion line copied from tex/build/macros/initialize.tex (generated build macro); "
                             "minipage of \\textwidth stands in for the paper's figure*+center (the figure draws a reference line of \\linewidth)",
         "original_files_modified": False},
        {"id": "M3", "what": "paper preamble NOT used: externalization (\\tikzexternalize), \\includetikz macro, bibliography, other packages",
         "original_files_modified": False}]
    run["detector_static_findings"] = {"direct_refs": eps, "note": "the detector found 3 EPS includegraphics (Phase 6A); plus definitions"}
    return wrapper, staged


def case_detikzify(ex: Path, st: Path, run: dict) -> tuple[str, list[str]]:
    D = "detikzify.tex"
    lines = (ex / D).read_text(encoding="utf-8").splitlines()
    assert lines[0].startswith("\\pdfoutput=1") and "minted" in lines[1] and "documentclass{article}" in lines[2]
    assert "neurips_2024" in lines[3] and "styles/detikzify" in lines[10] and "usetikzlibrary" in lines[12]
    assert "graphicspath" in lines[15] and "input@path" in lines[16]
    pre = lines[:17]
    staged = []
    for d in ("graphics", "styles", "minted"):
        for p in sorted((ex / d).rglob("*")):
            if p.is_file():
                staged.append(p.relative_to(ex).as_posix())
    wrapper = "\n".join(["% GENERATED wrapper (Phase 6B). Lines 1-17 of detikzify.tex are copied verbatim (preamble, graphicspath),",
                         "% then the float of sections/introduction.tex L47-48 around \\input{architecture.tex}."] + pre + [
        "\\begin{document}", "\\begin{figure}", "  \\centering", "  \\input{architecture.tex}", "\\end{figure}", "\\end{document}", ""])
    run["relationship_to_phase6a"] = {
        "architecture.tex": "contains TWO tikzpicture environments: :0 (the system box with the model blocks) and :1 (a "
                            "`remember picture,overlay` picture that references nodes of :0 such as detikzify, vision, latex). "
                            ":1 is not a standalone figure; the compilable unit is the whole file inside the paper's figure float",
        "float": {"file": "sections/introduction.tex", "lines": [line_of(ex, "sections/introduction.tex", "\\input{architecture.tex}") - 2,
                                                                  line_of(ex, "sections/introduction.tex", "\\label{fig:detikzify}")]}}
    run["manual_steps"] = [
        {"id": "M1", "what": "wrapper = detikzify.tex lines 1-17 verbatim + figure float around \\input{architecture.tex}", "original_files_modified": False},
        {"id": "M2", "what": "staged the whole directories graphics/, styles/, minted/ unmodified (superset); the TRUE dependencies are taken "
                             "afterwards from the TeX recorder", "original_files_modified": False}]
    run["detector_static_findings"] = {"direct_refs": [f"graphics/examples/{n}" for n in
                                                       ("input1_png.png", "input2_pdf.pdf", "input3_png.png", "output1_pdf.pdf",
                                                        "output2_pdf.pdf", "output3_pdf.pdf")],
                                       "note": "Phase 6A: 6 includegraphics with literal paths inside tikzpicture :1"}
    return wrapper, staged


def case_detikzify_patched(ex: Path, st: Path, run: dict) -> tuple[str, list[str]]:
    """Same as case_detikzify, but the wrapper loads tcolorbox WITHOUT the minted library and run_case stages a patched COPY
    of graphics/architecture.tex (minted keys -> listing engine=listings). Reason: the archive's minted cache is minted 2.x
    format; TeX Live 2025 has a different minted and regenerating the cache needs shell escape (not allowed)."""
    wrapper, staged = case_detikzify(ex, st, run)
    assert "\\usepackage[most,minted]{tcolorbox}" in wrapper
    wrapper = wrapper.replace("\\usepackage[most,minted]{tcolorbox}", "\\usepackage[most]{tcolorbox}  % DEVIATION D1: minted library dropped")
    run["manual_steps"] += [
        {"id": "M3", "what": "DEVIATION D1: tcolorbox loaded without the minted library (line 7 of detikzify.tex changed in the wrapper)",
         "original_files_modified": False},
        {"id": "M4", "what": "DEVIATION D2: staged COPY of graphics/architecture.tex patched: `minted language=latex` -> `listing engine=listings` "
                             "and the `minted options={...}` block removed (diff in patch.diff). Syntax highlighting of the 3 code listings is lost.",
         "original_files_modified": False}]
    return wrapper, staged


PATCH = "graphics/architecture.tex"


def apply_patch(st: Path, out: Path, run: dict, name: str) -> None:
    import difflib
    old = (st / PATCH).read_text(encoding="utf-8")
    extra = LISTING_OPTS["_v1" if name.endswith("_v1") else "_v2" if name.endswith("_v2") else ""]
    new, n1 = re.subn(r"  minted language=latex,%\n", lambda m: "  listing engine=listings,%\n" + extra, old)
    new, n2 = re.subn(r"  minted options=\{%\n(?:    .*\n)*?  \},%\n", "", new)
    assert n1 == 1 and n2 == 1, (n1, n2)
    (st / PATCH).write_text(new, encoding="utf-8", newline="\n")
    diff = "".join(difflib.unified_diff(old.splitlines(True), new.splitlines(True), "a/" + PATCH, "b/" + PATCH))
    (out / "patch.diff").write_text(diff, encoding="utf-8")
    run["patched_copy"] = {"file": PATCH, "original_sha256": cc.sha(WORK / name / "extract" / PATCH),
                           "patched_sha256": cc.sha(st / PATCH), "diff": "patch.diff"}


CASES = {"maneage_branching": (MAN, case_maneage), "detikzify_architecture": (DET, case_detikzify),
         "detikzify_architecture_patched_v1": (DET, case_detikzify_patched),
         "detikzify_architecture_patched_v2": (DET, case_detikzify_patched),
         "detikzify_architecture_patched": (DET, case_detikzify_patched)}
LISTING_OPTS = {  # attempt history: v1 none (overflow), v2 forced \tiny (overflow: overrides fontupper scaling), final (no forced size)
    "_v1": "", "_v2": "  listing options={breaklines=true,breakatwhitespace=false,basicstyle=\\ttfamily\\tiny,columns=fullflexible},%\n",
    "": "  listing options={breaklines=true,breakatwhitespace=false,basicstyle=\\ttfamily,columns=fullflexible},%\n"}


def PATCH_FILE(name: str):
    return PATCH if "_patched" in name else None


def run_case(name: str) -> int:
    archive, builder = CASES[name]
    ex, st, out = WORK / name / "extract", WORK / name / "stage", OUT / name
    cc.fresh_dir(WORK / name), cc.fresh_dir(out)
    out.mkdir(parents=True)
    st.mkdir(parents=True)
    insp = cc.subprocess.run(["docker", "image", "inspect", cc.IMAGE], capture_output=True, text=True)
    if insp.returncode != 0 or cc.IMAGE_DIGEST not in insp.stdout:
        print("[6b] pinned image not available locally; not pulling", file=sys.stderr)
        return 2
    res = ingest_archive(archive, ex)
    if res.status != "ok":
        print("[6b] ingestion rejected:", res.reason, file=sys.stderr)
        return 1
    run = {"phase": "6B", "case": name, "image": cc.IMAGE, "pdflatex": " ".join(cc.PDFLATEX), "archive": archive.name,
           "archive_sha256": cc.sha(archive), "docker_calls": [], "problems": []}
    wrapper, staged = builder(ex, st, run)
    hashes = {}
    for p in staged:
        (st / p).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ex / p, st / p)
        hashes[p] = cc.sha(st / p)
        assert hashes[p] == cc.sha(ex / p)
    if name == "maneage_branching":  # M1: EPS -> PDF in the sandbox
        run["eps_conversion"] = []
        for i in ICONS:
            r = cc.docker_run(f"6b-eps-{i}", st, ["gs", "-q", "-dSAFER", "-dNOPAUSE", "-dBATCH", "-sDEVICE=pdfwrite", "-dEPSCrop",
                                                   "-dCompatibilityLevel=1.4", f"-sOutputFile=tex/img/{i}-eps-converted-to.pdf",
                                                   f"tex/img/{i}.eps"], run["docker_calls"])
            ok = r["exit_code"] == 0 and (st / f"tex/img/{i}-eps-converted-to.pdf").exists()
            run["eps_conversion"].append({"file": i, "exit_code": r["exit_code"], "ok": ok, "stderr": r["stderr"][:300]})
            if not ok:
                run["problems"].append(f"EPS conversion failed for {i}")
    if name.startswith("detikzify_architecture_patched"):
        apply_patch(st, out, run, name)
    (st / "case.tex").write_text(wrapper, encoding="utf-8", newline="\n")
    shutil.copyfile(st / "case.tex", out / "case.tex")
    run["staged_files"] = len(staged)
    run["wrapper_sha256"] = cc.sha(st / "case.tex")
    stop = "max_passes_reached"
    for n in range(1, 5):
        r = cc.docker_run(f"6b-{name}-pass{n}", st, cc.PDFLATEX, run["docker_calls"])
        (out / f"pass{n}.stdout.txt").write_text(r["stdout"][-20000:] + ("\n--- stderr ---\n" + r["stderr"] if r["stderr"] else ""), encoding="utf-8")
        log = ""
        for s_, d_ in (("case.log", f"pass{n}.log"), ("case.fls", f"pass{n}.fls")):
            if (st / s_).exists():
                shutil.copyfile(st / s_, out / d_)
        if (st / "case.log").exists():
            log = (st / "case.log").read_text(encoding="utf-8", errors="replace")
        ok = r["exit_code"] == 0 and (st / "case.pdf").exists()
        ps = {"pass": n, "exit_code": r["exit_code"], "timed_out": r["timed_out"], "seconds": r["seconds"], "success": ok,
              "rerun_warning_present": bool(RERUN.search(log))}
        if log:
            ps["log_counts"] = cc.log_counts(out / f"pass{n}.log")
        if not ok:
            m = re.search(r"^(?:! .*|\S+:\d+: .*)$", log, re.M)
            ps["first_error"] = m.group(0).strip() if m else ""
            run["problems"].append(f"pass {n} failed: exit {r['exit_code']}; first error: {ps['first_error']}")
        run["passes"] = run.get("passes", []) + [ps]
        print(f"[6b] {name} pass {n}: exit={r['exit_code']} rerun={ps['rerun_warning_present']} {ps.get('first_error', '')}", file=sys.stderr)
        if not ok:
            stop = "failure"
            break
        if not ps["rerun_warning_present"]:
            stop = "rerun_warning_gone"
            break
    run["stopped_because"] = stop
    run["compiled"] = run["passes"][-1]["success"]
    last = out / f"pass{len(run['passes'])}.fls"
    if last.exists():
        inputs = sorted({l[6:].strip() for l in last.read_text(encoding="utf-8", errors="replace").splitlines() if l.startswith("INPUT ")})
        proj = [i[2:] if i.startswith("./") else i for i in inputs if not i.startswith("/")]
        opened_staged = [p for p in staged if p in proj]
        run["recorder"] = {"file": last.name, "project_inputs_opened": proj,
                           "staged_but_never_opened": sorted(set(staged) - set(proj)),
                           "n_staged": len(staged), "n_staged_opened": len(opened_staged),
                           "distribution_inputs_outside_texlive": cc.fls_summary(last)["distribution_inputs_outside_texlive"]}
        asset_ext = (".pdf", ".png", ".jpg", ".eps", ".txt", ".csv", ".pygtex", ".pygstyle", ".sty", ".tex")
        run["recorder"]["assets_opened_by_extension"] = {e: [p for p in proj if p.lower().endswith(e) and p != "case.tex"] for e in asset_ext
                                                         if any(p.lower().endswith(e) and p != "case.tex" for p in proj)}
        det = run.get("detector_static_findings", {}).get("direct_refs", [])
        run["detector_vs_actual"] = {"detector_direct_refs": len(det),
                                     "detector_refs_actually_opened": sum(1 for d in det if d in proj or d.replace("tex/img/", "tex/img/") in proj),
                                     "opened_project_files_total": len(proj)}
    if run["compiled"]:
        shutil.copyfile(st / "case.pdf", out / "case.pdf")
        run["pdf_sha256"] = cc.sha(out / "case.pdf")
        m = re.search(r"Output written on case\.pdf \((\d+) pages?", (out / f"pass{len(run['passes'])}.log").read_text(errors="replace"))
        run["pdf_pages"] = int(m.group(1)) if m else None
        for nm, args, fn in (("render", ["-sDEVICE=png16m", "-r150", "-sOutputFile=case.png", "case.pdf"], "case.png"),
                             ("bbox", ["-sDEVICE=bbox", "-sOutputFile=/dev/null", "case.pdf"], None),
                             ("txt", ["-sDEVICE=txtwrite", "-sOutputFile=case.txt", "case.pdf"], "case.txt")):
            g = cc.docker_run(f"6b-{name}-{nm}", st, ["gs", "-dSAFER", "-dBATCH", "-dNOPAUSE", *args], run["docker_calls"])
            if fn and (st / fn).exists():
                shutil.copyfile(st / fn, out / fn)
                if fn.endswith(".png"):
                    run["png_sha256"] = cc.sha(out / fn)
            if nm == "bbox":
                run["pdf_bbox"] = re.findall(r"%%(?:HiRes)?BoundingBox: .*", g["stderr"] + g["stdout"])
    run["inputs_unchanged_after_run"] = all((cc.sha(st / p) == hashes[p] or p == PATCH_FILE(name)) and cc.sha(ex / p) == hashes[p] for p in staged)
    run["staged_sha256_first_20"] = dict(list(hashes.items())[:20])
    (out / "run.json").write_text(json.dumps(run, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"[6b] {name}: compiled={run['compiled']} stopped_because={stop}", file=sys.stderr)
    return 0 if run["compiled"] else 1


if __name__ == "__main__":
    arg = sys.argv[1] if len(sys.argv) > 1 else "all"
    names = [n for n in CASES if "patched" not in n] if arg == "all" else [arg]
    rc = 0
    for n in names:
        rc |= run_case(n)
    raise SystemExit(rc)
