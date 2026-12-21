"""Build results/case_studies/clima_manifest.json (Phase 2C: one manually verified figure).

    python scripts/build_clima_case_study.py [--archive data/raw/arXiv-2310.00367v2.tar.gz]

The findings are HAND-AUTHORED from reading the source (no general macro parser, no TeX is run). The script
only (a) safely extracts the local archive, (b) asserts that every cited line really contains the claimed text,
that every cited file exists and that every file basename used is unique in the archive, (c) computes hashes,
and (d) runs the automated detector on the same files for comparison. If a claim no longer matches the source
the script fails instead of writing the manifest.

Evidence levels used in the manifest:
  source_verified  read by a human in the extracted source; the cited line text is asserted by this script.
  assumption       needs TeX execution or outside knowledge of TeX/package behaviour; NOT verified here.
  detector         produced by figdeps (static, heuristic); shown only for comparison.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from figdeps import detect_references, find_graphicspath, resolve_references  # noqa: E402
from figdeps.ingest import ingest_archive  # noqa: E402

MAIN = "automatikz.tex"
STY = "styles/automatikz.sty"
FIG = "figures/clima.tex"
INTRO = "sections/introduction.tex"


class Src:
    def __init__(self, root: Path):
        self.root = root
        self._lines: dict[str, list[str]] = {}

    def lines(self, rel: str) -> list[str]:
        if rel not in self._lines:
            self._lines[rel] = (self.root / rel).read_text(encoding="utf-8").splitlines()
        return self._lines[rel]

    def a(self, rel: str, line: int, contains: str) -> dict:
        """Anchor: assert that line `line` of `rel` contains `contains`; return {file, line, text}."""
        text = self.lines(rel)[line - 1]
        assert contains in text, f"{rel}:{line} does not contain {contains!r}: {text!r}"
        return {"file": rel, "line": line, "text": text.strip()}

    def sha(self, rel: str) -> dict:
        b = (self.root / rel).read_bytes()
        return {"sha256": hashlib.sha256(b).hexdigest(), "bytes": len(b)}

    def uses(self, rel: str, macro: str) -> list[int]:
        pat = re.compile(re.escape(macro) + r"(?![A-Za-z@])")
        return [i + 1 for i, l in enumerate(self.lines(rel)) if pat.search(l.split("%")[0])]


def build(s: Src, archive: Path, extracted: list[dict]) -> dict:
    paths = {f["path"] for f in extracted}
    base_count: dict[str, int] = {}
    for p in paths:
        base_count[p.rsplit("/", 1)[-1]] = base_count.get(p.rsplit("/", 1)[-1], 0) + 1

    def file_entry(rel: str, role: str) -> dict:
        assert rel in paths, f"{rel} not in archive"
        return {"path": rel, "role": role, **s.sha(rel),
                "basename_unique_in_archive": base_count[rel.rsplit("/", 1)[-1]] == 1}

    # ---------------------------------------------------------------- source files
    files = [
        file_entry(INTRO, "contains \\begin{figure}...\\label{fig:clima}; \\input{clima.tex} at line 74"),
        file_entry(FIG, "figure body: one tikzpicture + 3 \\sbox{\\input{...}} + tcolorbox definitions"),
        file_entry("figures/clima/contour.tex", "sub-figure (pgfplots surface), shown in a node via \\usebox"),
        file_entry("figures/clima/barchart.tex", "sub-figure (pgfplots bar chart), shown in a node via \\usebox"),
        file_entry("figures/clima/mlp.tex", "sub-figure (TikZ neural network), shown in a node via \\usebox"),
        file_entry("figures/island.pdf", "visual asset: icon inside the CLiMA box"),
        file_entry("figures/llama.pdf", "visual asset: icon inside the LLaMA component"),
        file_entry("figures/clip.pdf", "visual asset: icon inside the CLIP component"),
        file_entry(MAIN, "main document: preamble, \\graphicspath, \\input@path"),
        file_entry(STY, "custom package: macros \\clima \\llama \\clip \\bleu \\tikzname and colours"),
        file_entry("latexmkrc", "build config: TEXINPUTS search path used by latexmk"),
    ]

    # ---------------------------------------------------------------- direct dependencies
    def direct(dep_id, kind, anchor, target, resolved, note=""):
        return {"id": dep_id, "kind": kind, "reference": anchor, "target_as_written": target,
                "resolved_path": resolved, "exists_in_archive": resolved in paths,
                "sha256": s.sha(resolved)["sha256"],
                "basename_unique_in_archive": base_count[resolved.rsplit("/", 1)[-1]] == 1,
                "evidence": {"reference_and_file": "source_verified",
                             "how_tex_finds_it": "assumption (A1, A2)"}, "note": note}

    in_sbox = "referenced inside \\sbox{...}, OUTSIDE any tikzpicture; the box is used inside the tikzpicture at line "
    dd = [
        direct("D1", "included_tex", s.a(FIG, 9, "\\sbox{\\contour}{\\input{contour.tex}}"), "contour.tex",
               "figures/clima/contour.tex", in_sbox + str(s.a(FIG, 81, "\\usebox{\\contour}")["line"])),
        direct("D2", "included_tex", s.a(FIG, 10, "\\sbox{\\barchart}{\\input{barchart.tex}}"), "barchart.tex",
               "figures/clima/barchart.tex", in_sbox + str(s.a(FIG, 83, "\\usebox{\\barchart}")["line"])),
        direct("D3", "included_tex", s.a(FIG, 11, "\\sbox{\\mlp}{\\input{mlp.tex}}"), "mlp.tex",
               "figures/clima/mlp.tex", in_sbox + str(s.a(FIG, 82, "\\usebox{\\mlp}")["line"])),
        direct("D4", "visual_asset", s.a(FIG, 53, "{island.pdf}"), "island.pdf", "figures/island.pdf",
               "vector PDF, 1 page, MediaBox 0 0 46.88 35.29, no fonts, no embedded raster image (header/regex inspection only)"),
        direct("D5", "visual_asset", s.a(FIG, 55, "{llama.pdf}"), "llama.pdf", "figures/llama.pdf",
               "vector PDF, 1 page, MediaBox 0 0 38.5 38.04, no fonts, no embedded raster image"),
        direct("D6", "visual_asset", s.a(FIG, 59, "{clip.pdf}"), "clip.pdf", "figures/clip.pdf",
               "vector PDF, 1 page, MediaBox 0 0 37.5 30, no fonts, no embedded raster image"),
        direct("D7", "included_tex", s.a(INTRO, 74, "\\input{clima.tex}"), "clima.tex", FIG,
               "the figure body itself is an \\input from the paper section"),
    ]

    # ---------------------------------------------------------------- indirect dependencies
    def macro(dep_id, name, sty_line, sty_contains, used_in):
        uses = {f: s.uses(f, name) for f in used_in}
        assert all(uses.values()), f"{name} not used where claimed: {uses}"
        return {"id": dep_id, "kind": "macro_definition", "macro": name,
                "definition": s.a(STY, sty_line, sty_contains), "used_at": uses,
                "defined_in_sha256": s.sha(STY)["sha256"], "evidence": "source_verified"}

    ind = [
        macro("I1", "\\clima", 50, "\\newcommand{\\clima}", [FIG, INTRO]),
        macro("I2", "\\llama", 48, "\\newcommand{\\llama}", [FIG, INTRO]),
        macro("I3", "\\clip", 69, "\\newcommand{\\clip}[", [FIG, INTRO]),
        macro("I4", "\\bleu", 79, "\\newcommand{\\bleu}", [FIG]),
        macro("I5", "\\tikzname", 53, "\\newcommand{\\tikzname}", [INTRO]),
        {"id": "I6", "kind": "color_definition", "name": "examplebg", "definition": s.a(STY, 20, "{examplebg}"),
         "used_at": {FIG: [18, 49]}, "evidence": "source_verified"},
        {"id": "I7", "kind": "color_definition", "name": "exampletitle", "definition": s.a(STY, 21, "{exampletitle}"),
         "used_at": {FIG: [19, 33]}, "evidence": "source_verified"},
        {"id": "I8", "kind": "search_path_config", "name": "\\graphicspath + \\input@path",
         "definition": [s.a(MAIN, 18, "\\graphicspath{{figures}{figures/clima}"), s.a(MAIN, 19, "\\let\\input@path\\Ginput@path")],
         "note": "entries have NO trailing slash; see A1", "evidence": "source_verified (text); effect = assumption A1/A2"},
        {"id": "I9", "kind": "search_path_config", "name": "latexmkrc TEXINPUTS",
         "definition": [s.a("latexmkrc", 21, "glob('figures/*/')"), s.a("latexmkrc", 42, "ensure_path('TEXINPUTS', @figures")],
         "note": "adds figures/, figures/clima/, figures/examples/, figures/python/ and build/figures/ to the TeX search path "
                 "when built with latexmk; the main file's own comment at line 17 says the \\graphicspath is "
                 "'not required when using latexmk'", "evidence": "source_verified (text); effect = assumption A1"},
        {"id": "I10", "kind": "figure_local_definitions", "definition": [
            s.a(FIG, 6, "\\newsavebox{\\contour}"), s.a(FIG, 13, "\\newtcolorbox{model}"),
            s.a(FIG, 31, "\\newtcolorbox{component}"), s.a("figures/clima/mlp.tex", 1, "\\def\\layersep")],
            "note": "defined inside the figure files (self-contained); \\begingroup at line 1 / \\endgroup at line 96 scope them",
            "evidence": "source_verified"},
    ]
    s.a(FIG, 1, "\\begingroup"), s.a(FIG, 96, "\\endgroup")

    # ---------------------------------------------------------------- checked: NOT dependencies
    not_deps = [
        {"claim": "no CSV/TSV/JSON/DAT data file is read by the figure",
         "basis": "contour.tex line 3 plots an inline expression, barchart.tex lines 16-18 use inline \\addplot coordinates, "
                  "mlp.tex has no file access", "anchors": [s.a("figures/clima/contour.tex", 3, "\\addplot3 [surf]"),
                                                           s.a("figures/clima/barchart.tex", 16, "coordinates")],
         "evidence": "source_verified (full read of the 3 files)"},
        {"claim": "the python-generated PDFs in build/figures and the data in figures/python are NOT used by this figure",
         "basis": "they are on \\graphicspath but no clima file mentions them", "evidence": "source_verified (full read)"},
    ]

    # ---------------------------------------------------------------- preamble context
    preamble = {
        "needed_by_figure": [
            {"what": "\\usepackage{styles/automatikz} (macros, colours; pulls in xstring, xspace, xcolor, fonts)",
             "anchor": s.a(MAIN, 6, "\\usepackage{styles/automatikz}"), "evidence": "source_verified"},
            {"what": "\\usepackage{graphicx}", "anchor": s.a(MAIN, 8, "graphicx"), "evidence": "source_verified (\\includegraphics, \\resizebox)"},
            {"what": "\\usepackage{tikz,pgfplots,calc} (\\heightof comes from calc)", "anchor": s.a(MAIN, 11, "tikz,pgfplots,calc"), "evidence": "source_verified"},
            {"what": "\\usepackage[most,minted]{tcolorbox} (minted option NOT needed by the figure)", "anchor": s.a(MAIN, 13, "tcolorbox"),
             "evidence": "source_verified that the figure uses tcolorbox; that 'most' suffices for `enhanced jigsaw` and `remember as` = assumption A4"},
            {"what": "\\usetikzlibrary{calc} (also repeated in clima.tex line 5)", "anchor": s.a(MAIN, 14, "calc"), "evidence": "source_verified"},
            {"what": "\\pgfplotsset{compat=1.18}", "anchor": s.a(MAIN, 15, "compat=1.18"), "evidence": "source_verified (needed by contour/barchart pgfplots)"},
        ],
        "loaded_but_assumed_not_needed": [
            {"what": "xcolor options dvipsnames,table", "anchor": s.a(MAIN, 2, "dvipsnames,table"), "evidence": "assumption: figure uses no named dvips colours or table colour commands (grep of 4 files)"},
            {"what": "minted/shell-escape setup", "anchor": s.a(MAIN, 3, "minted"), "evidence": "assumption: no minted use in figure"},
            {"what": "ICLR style, hyperref, enumitem, csquotes, booktabs, wrapfig, subcaption", "anchor": s.a(MAIN, 5, "iclr2024_conference"),
             "evidence": "assumption: layout of the figure body does not depend on them; the caption width/font may (A5)"},
        ],
        "style_file_loads": [s.a(STY, n, c) for n, c in [(6, "fontenc"), (7, "inputenc"), (8, "newtx"), (9, "inconsolata"),
                                                          (10, "microtype"), (11, "xstring"), (12, "xspace"), (13, "xparse"), (14, "xcolor")]],
        "unused_in_figure_but_loaded_by_style": ["dcolumn", "lineno"],
    }

    # ---------------------------------------------------------------- detector comparison (automated, heuristic)
    gp = find_graphicspath((s.root / MAIN).read_text(encoding="utf-8"))
    cmp_rows = []
    for rel in (FIG, INTRO):
        refs = resolve_references(detect_references((s.root / rel).read_text(encoding="utf-8")), s.root, s.root, gp)
        for r in refs:
            if rel == INTRO and r.target != "clima.tex":
                continue
            cmp_rows.append({"file": rel, "line": r.line, "command": r.command, "target": r.target, "kind": r.kind,
                             "status": r.status, "resolved": r.resolved})
    detector = {"evidence": "detector (static, heuristic; resolves against archive root, joins \\graphicspath entries "
                            "as directories, does not search \\input via any path)",
                "graphicspath_parsed": gp, "references": cmp_rows,
                "observations": [
                    "includegraphics x3 are reported 'found' because the resolver joins the slash-less \\graphicspath entries as "
                    "directories; real TeX concatenates them to the file name (A1), so 'found' is right for a possibly wrong reason.",
                    "All 4 \\input references (contour, barchart, mlp, clima.tex) are reported 'missing' (no path search for "
                    "\\input), although the files exist under figures/: a false 'missing' for 4 of 7 direct dependencies.",
                    "In the pilot-style manifest these \\input references sit outside the tikzpicture (in \\sbox), so an "
                    "environment-scoped manifest would attribute none of them to the figure.",
                    "The three sub-files are separate candidate figures in an environment-level manifest, although in the paper "
                    "they are parts of one figure."]}

    assumptions = [
        {"id": "A1", "text": "\\graphicspath entries without trailing slash ({figures}) are concatenated by graphicx directly with the "
                             "file name, so they do not locate island.pdf; the assets are actually found through the TEXINPUTS "
                             "search path set by latexmkrc (I9), i.e. the paper builds only with latexmk or an equivalent TEXINPUTS.",
         "basis": "outside knowledge of graphicx behaviour + comment at automatikz.tex:17", "verify": "compile with and without TEXINPUTS and compare -recorder (.fls) output"},
        {"id": "A2", "text": "\\let\\input@path\\Ginput@path makes the LaTeX kernel search \\graphicspath entries for \\input files; "
                             "with slash-less entries this has the same limitation as A1.", "verify": "same as A1"},
        {"id": "A3", "text": "Every basename used by the figure is unique in the archive, so any search order finds the same file "
                             "(this part IS source_verified by this script; the assumption is only that no other directory "
                             "outside the archive, e.g. the TeX tree, shadows them).", "verify": ".fls file list"},
        {"id": "A4", "text": "tcolorbox option 'most' provides `enhanced jigsaw` and `remember as` in the TeX Live version used.",
         "verify": "compile in the pinned TeX Live 2023 image"},
        {"id": "A5", "text": "The figure's rendered size/appearance (\\heightof{\\clima} icon heights, 4.2cm caption nodes, \\resizebox) "
                             "does not depend on the ICLR style or hyperref, only on the fonts from automatikz.sty.",
         "verify": "compare standalone-wrapper PDF with the figure in the full paper build"},
    ]
    uncertainties = [
        "No TeX was executed: nothing about compilation, rendered appearance or warnings is verified.",
        "The archive contains no compiled PDF of the paper, so the rendered figure could not be compared with the source.",
        "The three PDFs were inspected via header/regex only (page count, MediaBox, producer, absence of fonts/images); "
        "their visual content was not rendered or viewed.",
        "Which of the two search mechanisms (graphicspath vs latexmkrc TEXINPUTS) the authors relied on is not established (A1/A2).",
        "arXiv v2 source may differ from the published camera-ready; not checked.",
        "Paper/figure license not checked; do not redistribute the archive contents.",
    ]

    caption_raw = " ".join(l.strip() for l in s.lines(INTRO)[74:77])
    caption_raw = re.sub(r"^\\caption\{|\}%$", "", caption_raw)
    return {
        "case_study": {
            "id": "clima", "paper": "AutomaTikZ: Text-Guided Synthesis of Scientific Vector Graphics with TikZ",
            "arxiv_id": "2310.00367", "version": "v2", "archive_file": archive.name,
            "archive_sha256": hashlib.sha256(archive.read_bytes()).hexdigest(),
            "extracted_with": "figdeps.ingest.ingest_archive (limits: defaults)", "latex_executed": False,
            "generated_by": "scripts/build_clima_case_study.py",
            "evidence_levels": {"source_verified": "read in extracted source; cited line text asserted by the generating script",
                                "assumption": "needs TeX execution or outside knowledge; NOT verified",
                                "detector": "figdeps static heuristic output, comparison only"}},
        "figure": {
            "label": "fig:clima", "environment": "figure (single column), no subfigure environment",
            "location": {"file": INTRO, "begin_line": s.a(INTRO, 72, "\\begin{figure}")["line"],
                         "input_line": s.a(INTRO, 74, "\\input{clima.tex}")["line"],
                         "caption_lines": [75, 77], "label_line": s.a(INTRO, 78, "\\label{fig:clima}")["line"],
                         "end_line": s.a(INTRO, 79, "\\end{figure}")["line"],
                         "first_reference_line": s.a(INTRO, 61, "\\figref{fig:clima}")["line"]},
            "caption_raw_latex": caption_raw,
            "caption_note": "macros \\clima \\clip \\llama \\tikzname expand per styles/automatikz.sty (I1-I5); the expanded text is not verified",
            "body_file": FIG,
            "body_structure": "1 tikzpicture (lines 43-94): 3 caption nodes (text inside the figure), 1 tcolorbox 'model' with 2 "
                              "'component' boxes containing the 3 PDF icons, 3 nodes holding \\resizebox'ed \\usebox of the 3 sub-files, "
                              "arrows via \\foreach; remember picture/remember as used (needs 2 compile passes, assumption)",
            "in_figure_text_includes_macros": True},
        "source_files": files,
        "dependencies": {"direct": dd, "indirect": ind, "checked_not_dependencies": not_deps},
        "preamble_context": preamble,
        "detector_comparison": detector,
        "assumptions": assumptions,
        "unresolved_uncertainties": uncertainties,
        "compile_plan": "docs/clima_compile_plan.md (not executed)",
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--archive", default=str(ROOT / "data" / "raw" / "arXiv-2310.00367v2.tar.gz"))
    ap.add_argument("--work", default=str(ROOT / "data" / "pilot_work" / "case_clima_extract"))
    ap.add_argument("--out", default=str(ROOT / "results" / "case_studies" / "clima_manifest.json"))
    a = ap.parse_args()
    archive, work = Path(a.archive), Path(a.work)
    if work.exists():
        assert (ROOT / "data") in work.resolve().parents, "refusing to delete a directory outside data/"
        shutil.rmtree(work)
    res = ingest_archive(archive, work)
    if res.status != "ok":
        print(f"[clima] ingestion rejected: {res.reason}", file=sys.stderr)
        return 1
    manifest = build(Src(work), archive, res.files)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"[clima] wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
