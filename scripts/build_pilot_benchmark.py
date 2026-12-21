"""Phase 5A: assemble the minimal pilot benchmark (3 cases) under benchmark/pilot/.  No LLM inference, no downloads.

    python scripts/build_pilot_benchmark.py

benchmark/pilot/
  cases/<id>/      GENERATION-VISIBLE only: prompt.md, case.json, harness/case.tex, inputs/ (permitted files), inputs_manifest.json
  reference/<id>/  EVALUATOR-ONLY: figure.tex (target source), reference.pdf/png, reference_compile.json, evaluation.json
The script (1) copies permitted inputs from the verified local archives / earlier results (hashes asserted), (2) writes
harness + prompt, (3) compiles the REFERENCE solution under the harness with only the permitted inputs in the Phase 3A sandbox
(proves the task is solvable from the permitted inputs), (4) runs leakage checks, (5) writes the index.
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import compile_clima as cc  # noqa: E402
import compile_maneage as cm  # noqa: E402
from build_clima_case_study import Src  # noqa: E402

from figdeps.ingest import ingest_archive  # noqa: E402

BENCH = cc.ROOT / "benchmark" / "pilot"
WORK = cc.ROOT / "data" / "pilot_work"
RES = cc.CASE
MAX_PASSES = 4
RERUN = re.compile(r"Label\(s\) may have changed|Rerun to get")
COMMON_RULES = [
    "Return ONLY the complete contents of one file, figure.tex (no explanations, no markdown fences needed).",
    "figure.tex is inserted by the fixed harness harness/case.tex with \\input{figure.tex}; do not change the harness.",
    "The harness already loads the packages listed in case.json. \\usepackage is not available inside figure.tex; "
    "you may call \\usetikzlibrary, define macros/styles/boxes, and use any command of the loaded packages.",
    "Use only the permitted input files listed in inputs_manifest.json, with exactly those relative paths. "
    "No other files, no network, no shell escape, no external programs, no \\write18, no PostScript/EPS inclusion of the answer.",
    "It must compile with: pdflatex -no-shell-escape -halt-on-error -interaction=nonstopmode (up to 4 passes).",
]


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def write(p: Path, text: str) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8", newline="\n")


def jwrite(p: Path, obj) -> None:
    write(p, json.dumps(obj, indent=2, ensure_ascii=False) + "\n")


def copy_input(case: Path, src: Path, rel: str, expect_sha: str | None = None) -> dict:
    dst = case / "inputs" / rel
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dst)
    if expect_sha:
        assert sha(dst) == expect_sha, f"hash mismatch for {rel}"
    return {"path": rel, "bytes": dst.stat().st_size, "sha256": sha(dst)}


def compile_reference(cid: str, case: Path, ref: Path, target_text: str, extra_files: dict[str, Path] | None = None) -> dict:
    """Stage inputs + harness + REFERENCE figure.tex in a fresh dir, compile in the sandbox, save outputs under ref/."""
    work = WORK / f"bench_{cid}"
    cc.fresh_dir(work)
    shutil.copytree(case / "inputs", work, dirs_exist_ok=True)
    shutil.copyfile(case / "harness" / "case.tex", work / "case.tex")
    write(work / "figure.tex", target_text)
    for rel, src in (extra_files or {}).items():
        (work / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, work / rel)
    rec = {"case": cid, "image": cc.IMAGE, "pdflatex": " ".join(cc.PDFLATEX), "passes": [], "docker_calls": []}
    for n in range(1, MAX_PASSES + 1):
        r = cc.docker_run(f"bench-{cid}-pass{n}".replace("_", "-"), work, cc.PDFLATEX, rec["docker_calls"])
        log = (work / "case.log").read_text(encoding="utf-8", errors="replace") if (work / "case.log").exists() else ""
        for src, dst in (("case.log", f"pass{n}.log"), ("case.fls", f"pass{n}.fls")):
            if (work / src).exists():
                shutil.copyfile(work / src, ref / dst)
        ok = r["exit_code"] == 0 and (work / "case.pdf").exists()
        rec["passes"].append({"pass": n, "exit_code": r["exit_code"], "success": ok, "seconds": r["seconds"],
                              "rerun_warning_present": bool(RERUN.search(log))})
        if not ok or not RERUN.search(log):
            break
    rec["compiled"] = rec["passes"][-1]["success"]
    if rec["compiled"]:
        shutil.copyfile(work / "case.pdf", ref / "reference.pdf")
        g = cc.docker_run(f"bench-{cid}-render".replace("_", "-"), work, ["gs", "-dSAFER", "-dBATCH", "-dNOPAUSE", "-sDEVICE=png16m",
                                                                         "-r150", "-sOutputFile=case.png", "case.pdf"], rec["docker_calls"])
        if (work / "case.png").exists():
            shutil.copyfile(work / "case.png", ref / "reference.png")
            rec["reference_png_sha256"] = sha(ref / "reference.png")
        rec["reference_pdf_sha256"] = sha(ref / "reference.pdf")
    last = ref / f"pass{len(rec['passes'])}.fls"
    mi = json.loads((case / "inputs_manifest.json").read_text(encoding="utf-8"))["inputs"]
    permitted = {m["path"] for m in mi}
    text_only = {m["path"] for m in mi if m.get("read_by_tex") is False}  # typeset-text inputs are typed, not opened; checked via PDF text
    if last.exists():
        inputs = [l[6:].strip().removeprefix("./") for l in last.read_text(encoding="utf-8", errors="replace").splitlines() if l.startswith("INPUT ")]
        project = sorted({i for i in inputs if not i.startswith("/")} - {"case.tex", "case.aux", "figure.tex"})
        rec["recorder_project_inputs"] = project
        rec["inputs_outside_permitted_set"] = sorted(set(project) - permitted)
        rec["permitted_inputs_not_opened"] = sorted(permitted - text_only - set(project))
        rec["text_inputs_exempt_from_open_check"] = sorted(text_only)
    rec["note"] = "reference solution compiled under the harness with ONLY the permitted inputs (solvability check)"
    return rec


def leakage_check(cid: str, case: Path, target_text: str, forbidden: list[str], text_inputs_exempt: list[str]) -> dict:
    visible = [case / "prompt.md", case / "case.json", case / "harness" / "case.tex", case / "inputs_manifest.json"]
    blob = "\n".join(p.read_text(encoding="utf-8") for p in visible)
    lines = {l.strip() for l in target_text.splitlines() if len(l.strip()) >= 25 and not l.strip().startswith("%")}
    leaked_lines = sorted(l for l in lines if l in blob)
    leaked_tokens = [f for f in forbidden if f in blob]
    target_hash = hashlib.sha256(target_text.encode()).hexdigest()
    in_inputs = [str(p.relative_to(case / "inputs")) for p in (case / "inputs").rglob("*") if p.is_file()
                 and (sha(p) == target_hash or p.name == "figure.tex")]
    res = {"target_lines_checked": len(lines), "leaked_lines": leaked_lines, "forbidden_tokens": forbidden,
           "forbidden_tokens_found": leaked_tokens, "target_or_figure_tex_in_inputs": in_inputs,
           "exempt_text_inputs": text_inputs_exempt,
           "method": "no target-source line >= 25 chars and no forbidden code token appears in prompt/case.json/harness/inputs_manifest; "
                     "target source absent from inputs/"}
    assert not leaked_lines and not leaked_tokens and not in_inputs, res
    return res


def case_json(cid, title, sample_type, packages, outputs_note, extra):
    return {"case_id": cid, "title": title, "sample_type": sample_type, "output_file": "figure.tex", "harness": "harness/case.tex",
            "packages_loaded_by_harness": packages, "task_rules": COMMON_RULES, "output_note": outputs_note, **extra}


# ------------------------------------------------------------------------------------------------ prompts
PROMPT_CLIMA = """# Task: reproduce a block-diagram figure with LaTeX/TikZ using supplied external inputs

Write `figure.tex` so that the harness (`harness/case.tex`) compiles it into a one-page figure that matches the description below.
Use the supplied files (see `inputs_manifest.json`); they are inputs, not something you should regenerate.

## What the figure shows
A landscape block diagram (about 2:1) of a multimodal text-to-graphics model called CLiMA, read from left to right, in small
(`\\scriptsize`) type.

* **Left column - three text blocks**, stacked vertically, each about 4.2 cm wide, right-aligned against the arrows. They are the
  three example captions in `inputs/left_text.txt` (in file order, top to bottom). Typeset them as text; model/dataset names in the
  third one are set in small capitals.
* **Centre - the model.** One rounded container (light grey-blue, colour `examplebg`, about 4.1 cm wide) with a centred title row
  (peach, colour `exampletitle`) reading "CLiMA", preceded by the island icon `figures/island.pdf`. The macros `\\clima`, `\\llama`,
  `\\clip` from `styles/automatikz.sty` produce the model names. Inside it, stacked top to bottom, two smaller peach rounded boxes
  without frame: "LLaMA" with the icon `figures/llama.pdf` to the left of the name, and "CLIP" with `figures/clip.pdf`. Icon height
  equals the height of the neighbouring name.
* **Right column - three result panels**, stacked top to bottom, each a small light grey-blue (colour `examplebg`) rounded rectangle
  holding one diagram scaled to about 2 cm width, in this order: (1) the 3D surface plot `figures/clima/contour.tex`, (2) the neural
  network `figures/clima/mlp.tex`, (3) the bar chart `figures/clima/barchart.tex`. **These three files are reusable sources: include
  them with `\\input` (for example typeset into boxes and rescale); do not rewrite or copy their drawing code.**
* **Arrows** (black, arrow tip pointing right/up): each of the three left text blocks has a smooth curved arrow that meets the others
  at one point just left of the LLaMA box and continues as a straight arrow into LLaMA; from that junction a short branch turns down
  and enters the CLIP box from the left; one arrow goes from the top of CLIP up into LLaMA; from the right side of LLaMA three smooth
  curved arrows lead to the three result panels.

## Notes
* The icons are PDF files; use them as given (no redrawing, no substitutes).
* The three left captions and the layout are the only content you create; colours and names come from the supplied style file.
* The diagram only needs to look like the description; exact coordinates are yours to choose.

## Rules
""" + "\n".join(f"* {r}" for r in COMMON_RULES) + "\n"

PROMPT_MANEAGE = """# Task: reproduce a two-axis data plot with PGFPlots using an external data file

Write `figure.tex` that draws the plot below, reading the numbers from the supplied data file at compile time.

## Data
`tex/build/to-publish/tools-per-year.txt` (permitted input, see `inputs_manifest.json`): whitespace-separated text, lines starting
with `#` are comments, then one row per year with three columns: YEAR, WITH_TOOLS (percentage of papers mentioning software tools),
NUM_PAPERS (number of papers studied that year). Do not copy numbers into your code; read the file.

## What the plot shows (only this plot; no workflow diagram or boxes)
A square plot about 5 cm x 5 cm, x axis = year (labelled "Year", tick labels written like 1990, 2000, 2010 with no thousands
separator), two overlaid y axes sharing the same x axis and plot area, both drawing from the same file:

* **Left y axis (green):** the percentage of papers with tools as a thick, dark-green line over the years, range 0 to 100, tick labels
  written with a percent sign (e.g. "60 %"), axis label "Frac. papers with tools (green)".
* **Right y axis (red):** the number of papers per year as light red (pinkish) filled vertical bars, **logarithmic** scale, axis label
  "Num. papers (red, log-scale)". The bars sit behind the green line, so the line stays readable.
* The plot area is not enlarged beyond the first and last year. Axis lines are thick and tick/axis labels are small; the harness
  already sets the global PGFPlots look.

## Rules
""" + "\n".join(f"* {r}" for r in COMMON_RULES) + "\n"

PROMPT_SYNTH = """# Task: reproduce a labelled scatter plot with PGFPlots using an external CSV file (SYNTHETIC sample)

Write `figure.tex` that plots the data in `data/values.csv` (permitted input): comma-separated, header `x,y`, six rows.

## What the plot shows
* One axis, 8 cm wide and 6 cm high. x axis labelled "Sample", range 0 to 7, ticks at 1,2,3,4,5,6. y axis labelled "Value", range 0
  to 100, ticks every 20.
* Markers only (no connecting line): filled red circles, each with the y value written above it in a small black font.
* The data must be read from the CSV when the document is compiled. Evaluators will recompile your unchanged `figure.tex` with the CSV
  replaced by another file of the same format (same header, six rows, different numbers) and with the file missing; the axis limits
  must stay fixed.

## Rules
""" + "\n".join(f"* {r}" for r in COMMON_RULES) + "\n"

# ------------------------------------------------------------------------------------------------ criteria
def crit(i, kind, status, desc, rule):
    return {"id": i, "kind": kind, "status": status, "description": desc, "pass_rule": rule}


COMMON_CRITERIA = lambda p: [  # noqa: E731
    crit(f"{p}1", "automatic", "implementable_with_existing_code", "Compiles in the pinned sandbox (<= 4 passes, no shell escape)",
         "exit 0 and one-page PDF; otherwise record first error and class (missing input / TeX error / timeout / setup)"),
    crit(f"{p}2", "automatic", "implementable_with_existing_code", "Opens only permitted inputs",
         "recorder project inputs minus {case.tex, figure.tex, case.aux} subset of the permitted paths"),
    crit(f"{p}3", "automatic", "implementable_with_existing_code", "No forbidden primitives in figure.tex",
         "static search finds none of: \\write18, \\immediate\\write, \\openout, \\input|, \\catcode, shell-escape-only commands")]

CRITERIA = {
    "clima": {
        "criteria": COMMON_CRITERIA("C") + [
            crit("C4", "automatic", "implementable_with_existing_code", "Reuses the supplied components instead of regenerating them",
                 "recorder shows contour.tex, barchart.tex, mlp.tex AND island/llama/clip.pdf opened; figure.tex contains no \\addplot, "
                 "\\begin{axis}, \\foreach drawing the MLP nodes (static)"),
            crit("C5", "automatic", "implementable_with_existing_code", "Text content",
                 "Ghostscript txtwrite text of the PDF contains the three left captions (word-sequence match >= 0.9 each, case-insensitive) "
                 "and the words CLiMA, LLaMA, CLIP"),
            crit("C6", "rubric", "human_or_judge_to_define", "Structure matches the description (1 point each)",
                 "(a) 3 text blocks left; (b) container with title+island icon; (c) 2 stacked component boxes with their icons; "
                 "(d) 3 right panels in order contour/MLP/bar chart; (e) arrows: left blocks -> LLaMA junction; CLIP->LLaMA; junction->CLIP; "
                 "LLaMA -> each panel; (f) colours examplebg/exampletitle used consistently"),
            crit("C7", "metric_report_only", "to_implement", "Image similarity to reference render", "report a normalised pixel/structural "
                 "score after cropping to content; no pass/fail threshold until validated")],
        "notes": "Reference = the paper's own figures/clima.tex. Subfigure sources and icons are PERMITTED INPUTS (not model output)."},
    "maneage": {
        "criteria": COMMON_CRITERIA("M") + [
            crit("M4", "automatic", "implementable_with_existing_code", "Data is read from the file, not hard-coded",
                 "recorder shows tools-per-year.txt opened AND figure.tex has fewer than 10 numeric literals that look like data "
                 "(static heuristic)"),
            crit("M5", "automatic", "to_implement", "Plotted geometry follows the data",
                 "green polyline vertices and red bar tops measured in the PNG fit a linear (left axis) / log10 (right axis) mapping "
                 "calibrated on the reference render, within a tolerance to be set after seeing the reference residuals"),
            crit("M6", "automatic", "implementable_with_existing_code", "Axis labels and ticks",
                 "txtwrite text contains 'Year', 'Frac. papers with tools (green)', 'Num. papers (red, log-scale)', '100 %' and 1990, 2000, "
                 "2010 without thousands separators"),
            crit("M7", "rubric", "human_or_judge_to_define", "Visual structure",
                 "(a) only the plot, no workflow boxes; (b) right axis logarithmic; (c) bars behind the line; (d) colours light red / dark "
                 "green; (e) about 5 cm square plot"),
            crit("M8", "metric_report_only", "to_implement", "Image similarity to reference render", "report only")],
        "notes": "Real data file, unmodified. Reference = lines 31-65 of the paper's figure source wrapped in a tikzpicture."},
    "synthetic_csv": {
        "criteria": COMMON_CRITERIA("S") + [
            crit("S4", "automatic", "implementable_with_existing_code", "Labels equal the CSV values",
                 "txtwrite text minus axis ticks equals the six y values (Phase 4A check)"),
            crit("S5", "automatic", "implementable_with_existing_code", "Marker positions follow the data",
                 "red marker centroids within 1.5 px of the mapping calibrated on the reference render (Phase 4A check)"),
            crit("S6", "automatic", "implementable_with_existing_code", "Robustness: modified CSV",
                 "recompile the UNCHANGED figure.tex with reference/synthetic_csv/robustness/modified_values.csv as data/values.csv: "
                 "labels and markers follow the modified values (S4/S5 on the new data) and none of the original values remain"),
            crit("S7", "automatic", "implementable_with_existing_code", "Robustness: missing CSV",
                 "recompile with data/values.csv removed: must FAIL with a table-read error naming values.csv (no hard-coded fallback)"),
            crit("S8", "rubric", "human_or_judge_to_define", "Formatting",
                 "axis labels, ranges 0-7 / 0-100, ticks 1..6 and every 20, 8x6 cm, markers only, red filled, label above each point")],
        "notes": "SYNTHETIC: invented numbers, original figure; not a publication sample."},
}
REPORTING = ("Report every criterion separately per model/case; no aggregate 'benchmark accuracy' is defined for the pilot. Pilot = 3 cases: "
             "no statistical claim can be made from it.")


def main() -> int:
    if BENCH.exists():  # local, exact-path guard (cc.fresh_dir only deletes under data/ or results/)
        assert BENCH.resolve() == (cc.ROOT / "benchmark" / "pilot").resolve()
        shutil.rmtree(BENCH)
    (BENCH / "cases").mkdir(parents=True)
    (BENCH / "reference").mkdir(parents=True)
    insp = cc.subprocess.run(["docker", "image", "inspect", cc.IMAGE], capture_output=True, text=True)
    if insp.returncode != 0 or cc.IMAGE_DIGEST not in insp.stdout:
        print("[pilot] pinned image not available locally; not pulling", file=sys.stderr)
        return 2
    index = {"benchmark": "pilot", "phase": "5A", "inference_run": False, "image": cc.IMAGE, "cases": [], "reporting_policy": REPORTING}

    # =============================================================== 1. CLiMA (real publication)
    cid, case, ref = "clima", BENCH / "cases" / "clima", BENCH / "reference" / "clima"
    case.mkdir(parents=True), ref.mkdir(parents=True)
    ex = WORK / "bench_clima_extract"
    cc.fresh_dir(ex)
    assert ingest_archive(cc.ARCHIVE, ex).status == "ok"
    man = json.loads(cc.MANIFEST.read_text(encoding="utf-8"))
    exp = {f["path"]: f["sha256"] for f in man["source_files"]}
    meta = [
        ("figures/clima/contour.tex", "reusable_tikz_component", "tex", "PGFPlots 3D surface sub-figure of a loss function. Reusable source: \\input it; do not regenerate."),
        ("figures/clima/barchart.tex", "reusable_tikz_component", "tex", "PGFPlots grouped bar chart (BLEU of three models on three datasets). Reusable source: \\input it."),
        ("figures/clima/mlp.tex", "reusable_tikz_component", "tex", "TikZ multi-layer perceptron sub-figure (defines \\layersep, node styles). Reusable source: \\input it."),
        ("figures/island.pdf", "visual_asset", "pdf", "Vector PDF icon (island), 46.9 x 35.3 pt, for the CLiMA title."),
        ("figures/llama.pdf", "visual_asset", "pdf", "Vector PDF icon (llama), 38.5 x 38.0 pt, for the LLaMA component."),
        ("figures/clip.pdf", "visual_asset", "pdf", "Vector PDF icon (film strip), 37.5 x 30.0 pt, for the CLIP component."),
        ("styles/automatikz.sty", "definitions", "sty", "LaTeX package of the paper: defines \\clima, \\llama, \\clip, \\bleu, \\tikzname... and colours examplebg, exampletitle; loads the fonts."),
    ]
    inputs = []
    for rel, role, fmt, desc in meta:
        e = copy_input(case, ex / rel, rel, exp[rel])
        inputs.append({**e, "format": fmt, "role": role, "description": desc, "permitted": True,
                       "model_generated": False, "source": f"{cc.ARCHIVE.name}:{rel}"})
    src = Src(ex)
    norm = lambda t: re.sub(r"\s+", " ", re.sub(r"\\textsc\{([^}]*)\}", r"\1", t.replace("\\bleu", "BLEU"))).strip().lower()  # noqa: E731
    clima_lines = src.lines("figures/clima.tex")
    paras = [" ".join(l.strip() for l in clima_lines[a:b]).rstrip("%").strip().rstrip("};").strip() for a, b in ((65, 68), (70, 73), (75, 78))]
    texts = ["3D contour plot of a loss function, showcasing global and local minima. The color gradient indicates function depth, providing "
             "insight into the optimization challenges in machine learning.",
             "Visual representation of a multi-layer perceptron: an interconnected network of nodes, showcasing the structure of input, hidden, "
             "and output layers that facilitate complex pattern recognition.",
             "Bar chart comparing BLEU scores of Alpha, Beta, and Gamma models across Orion, Nebula, and Pulsar datasets, with Alpha consistently leading."]
    for t, p in zip(texts, paras):
        assert norm(t) in norm(re.sub(r"^\s*\\node.*?\{%?", "", p)) or norm(t).split(" , ")[0][:40] in norm(p), (t[:40], p[:60])
    write(case / "inputs" / "left_text.txt", "\n\n".join(texts) + "\n")
    inputs.append({"path": "left_text.txt", "bytes": (case / "inputs" / "left_text.txt").stat().st_size, "sha256": sha(case / "inputs" / "left_text.txt"),
                   "format": "txt", "role": "typeset_text", "permitted": True, "model_generated": False, "read_by_tex": False,
                   "description": "The three example captions shown in the left column, separated by blank lines (plain text; LaTeX macros resolved).",
                   "source": "text of the three caption nodes in figures/clima.tex, macros resolved by hand and asserted equal after normalisation"})
    plan = cc.PLAN.read_text(encoding="utf-8")
    harness = cm_wrapper = cc.wrapper_from_plan().replace("\\noindent\\input{figures/clima.tex}", "\\noindent\\input{figure.tex}")
    assert "figure.tex" in harness and "clima.tex" not in harness
    write(case / "harness" / "case.tex", harness)
    write(case / "prompt.md", PROMPT_CLIMA)
    jwrite(case / "inputs_manifest.json", {"case_id": cid, "inputs_root": "inputs/", "inputs": inputs,
                                           "note": "Paths are relative to the compile directory. Only these files may be read."})
    jwrite(case / "case.json", case_json(cid, "CLiMA architecture figure (AutomaTikZ, Fig. 1)", "real_publication",
                                         ["styles/automatikz", "graphicx", "tikz", "pgfplots (compat 1.18)", "calc", "tcolorbox [most]", "tikz library calc"],
                                         "figure.tex: a complete tikzpicture (plus helper definitions) inserted after \\noindent",
                                         {"search_path": "harness sets \\graphicspath{{figures/}{figures/clima/}} and lets \\input search it, so "
                                                         "\\input{contour.tex} and \\includegraphics{island.pdf} both work; full relative paths also work"}))
    target = (ex / "figures" / "clima.tex").read_text(encoding="utf-8")
    assert sha(ex / "figures" / "clima.tex") == exp["figures/clima.tex"]
    write(ref / "figure.tex", target)
    rc = compile_reference(cid, case, ref, target)
    jwrite(ref / "reference_compile.json", rc)
    prov = {"archive": cc.ARCHIVE.name, "archive_sha256": sha(cc.ARCHIVE), "target_source": "figures/clima.tex (verbatim)",
            "target_sha256": exp["figures/clima.tex"], "manifest": "results/case_studies/clima_manifest.json",
            "phase3a_png_sha256": json.loads((RES / "clima_baseline" / "run.json").read_text(encoding="utf-8")).get("png_sha256")}
    jwrite(ref / "evaluation.json", {"case_id": cid, "sample_type": "real_publication", **CRITERIA[cid], "provenance": prov, "reporting_policy": REPORTING})
    leak = leakage_check(cid, case, target, ["newtcolorbox", "remember as", "enhanced jigsaw", "\\heightof", "\\sbox", "\\usebox", "\\newsavebox",
                                             "|-", "to [out=0"], ["left_text.txt"])
    index["cases"].append({"case_id": cid, "sample_type": "real_publication", "source": "AutomaTikZ arXiv:2310.00367v2, Fig. 1 (fig:clima)",
                           "n_permitted_inputs": len(inputs), "reference_compiled": rc["compiled"], "leakage_check": leak})

    # =============================================================== 2. Maneage (real publication, left plot only)
    cid, case, ref = "maneage", BENCH / "cases" / "maneage", BENCH / "reference" / "maneage"
    case.mkdir(parents=True), ref.mkdir(parents=True)
    ex = WORK / "bench_maneage_extract"
    cc.fresh_dir(ex)
    assert ingest_archive(cm.ARCHIVE, ex).status == "ok"
    mman = json.loads((RES / "maneage_real" / "maneage_manifest.json").read_text(encoding="utf-8"))
    mexp = {f["path"]: f["sha256"] for f in mman["source_files"]}
    e = copy_input(case, ex / cm.DATA, cm.DATA, mexp[cm.DATA])
    data_desc = ("Real data (Menke et al. 2020 reanalysis, produced by the Maneage pipeline; header states CC BY-SA 4.0): 18 comment lines starting "
                 "with '#', then 31 rows x 3 columns: YEAR (1986-2019, not every year), WITH_TOOLS (percent of papers mentioning software tools), "
                 "NUM_PAPERS (papers studied). Whitespace separated.")
    jwrite(case / "inputs_manifest.json", {"case_id": cid, "inputs_root": "inputs/", "note": "Paths are relative to the compile directory. Only this file may be read.",
                                           "inputs": [{**e, "format": "txt (whitespace-separated table with # comments)", "role": "structured_data",
                                                       "description": data_desc, "permitted": True, "model_generated": False,
                                                       "source": f"{cm.ARCHIVE.name}:{cm.DATA}", "license": "CC BY-SA 4.0 (stated in file header)"}]})
    s = Src(ex)
    pre = s.lines(cm.PRE)
    h = ["\\documentclass[journal]{IEEEtran}", "\\usepackage{inconsolata}", "\\pagestyle{empty}", "\\usepackage{tikz}"]
    assert "\\usepackage{pgfplots}" in pre[112] and "dirbox" not in "\n".join(pre[112:123])
    h += pre[112:123] + ["\\begin{document}", "\\noindent", "\\input{figure.tex}", "\\end{document}", ""]
    write(case / "harness" / "case.tex", "\n".join(h))
    write(case / "prompt.md", PROMPT_MANEAGE)
    jwrite(case / "case.json", case_json(cid, "Maneage tools-per-year plot (left half of fig:datalineage)", "real_publication",
                                         ["IEEEtran [journal]", "inconsolata", "tikz", "pgfplots (compat=newest, groupplots library, thick axis lines, footnotesize labels)"],
                                         "figure.tex: a complete tikzpicture inserted after \\noindent", {}))
    fig = s.lines(cm.FIG)
    assert "\\begin{axis}[" in fig[30] and "\\end{axis}" in fig[64] and "ymode=log" in fig[31]
    target = "\\begin{tikzpicture}\n" + "\n".join(fig[30:65]) + "\n\\end{tikzpicture}\n"
    write(ref / "figure.tex", target)
    rc = compile_reference(cid, case, ref, target)
    jwrite(ref / "reference_compile.json", rc)
    prov = {"archive": cm.ARCHIVE.name, "archive_sha256": sha(cm.ARCHIVE), "target_source": f"{cm.FIG} lines 31-65 verbatim inside tikzpicture",
            "source_file_sha256": mexp[cm.FIG], "full_figure_reference_eps": cm.EPS, "eps_sha256": mexp[cm.EPS],
            "note": "the paper's full-figure EPS is not used as the reference render because it also contains the workflow diagram; "
                    "reference.png is the left plot compiled from the archived source",
            "manifest": "results/case_studies/maneage_real/maneage_manifest.json"}
    jwrite(ref / "evaluation.json", {"case_id": cid, "sample_type": "real_publication", **CRITERIA[cid], "provenance": prov, "reporting_policy": REPORTING})
    leak = leakage_check(cid, case, target, ["axis y line*=right", "axis on top", "ymode=log", "x index=0", "y index=2", "fill=red!40!white",
                                             "green!60!black", "\\pgfmathprintnumber", "1000 sep", "ultra thick"], [])
    index["cases"].append({"case_id": cid, "sample_type": "real_publication", "source": "Maneage arXiv:2006.03018v3, left plot of fig:datalineage",
                           "n_permitted_inputs": 1, "reference_compiled": rc["compiled"], "leakage_check": leak})

    # =============================================================== 3. synthetic CSV scatter
    cid, case, ref = "synthetic_csv", BENCH / "cases" / "synthetic_csv", BENCH / "reference" / "synthetic_csv"
    case.mkdir(parents=True), ref.mkdir(parents=True)
    sdir = RES / "structured_data_synthetic"
    scase = (sdir / "case.tex").read_text(encoding="utf-8")
    pre_s, body = scase.split("\\noindent\n", 1)
    body = body.split("\\end{document}")[0]
    harness = "\n".join(l for l in pre_s.splitlines() if not l.startswith("% SYNTHETIC")) + "\n\\noindent\n\\input{figure.tex}\n\\end{document}\n"
    e = copy_input(case, sdir / "data" / "original_values.csv", "data/values.csv")
    jwrite(case / "inputs_manifest.json", {"case_id": cid, "inputs_root": "inputs/", "note": "SYNTHETIC data. Paths are relative to the compile directory.",
                                           "inputs": [{**e, "format": "csv (comma-separated, header x,y)", "role": "structured_data",
                                                       "description": "SYNTHETIC invented numbers: x = 1..6, y = six integers in 0..100.",
                                                       "permitted": True, "model_generated": False,
                                                       "source": "results/case_studies/structured_data_synthetic/data/original_values.csv"}]})
    write(case / "harness" / "case.tex", harness)
    write(case / "prompt.md", PROMPT_SYNTH)
    jwrite(case / "case.json", case_json(cid, "Synthetic CSV scatter plot", "synthetic", ["pgfplots (compat 1.18)", "tikz"],
                                          "figure.tex: a complete tikzpicture inserted after \\noindent", {}))
    write(ref / "figure.tex", body)
    rc = compile_reference(cid, case, ref, body)
    jwrite(ref / "reference_compile.json", rc)
    (ref / "robustness").mkdir()
    shutil.copyfile(sdir / "data" / "modified_values.csv", ref / "robustness" / "modified_values.csv")
    prov = {"source": "results/case_studies/structured_data_synthetic/case.tex (tikzpicture block, verbatim)", "source_sha256": sha(sdir / "case.tex"),
            "original_csv_sha256": sha(sdir / "data" / "original_values.csv"), "modified_csv_sha256": sha(ref / "robustness" / "modified_values.csv"),
            "SYNTHETIC": True}
    jwrite(ref / "evaluation.json", {"case_id": cid, "sample_type": "synthetic", **CRITERIA[cid], "provenance": prov, "reporting_policy": REPORTING})
    leak = leakage_check(cid, case, body, ["only marks", "nodes near coords", "mark options", "every node near coord", "mark size"], [])
    index["cases"].append({"case_id": cid, "sample_type": "synthetic", "source": "invented data, original figure (Phase 4A)", "n_permitted_inputs": 1,
                           "reference_compiled": rc["compiled"], "leakage_check": leak})

    # =============================================================== index + README
    for c in index["cases"]:
        rc = json.loads((BENCH / "reference" / c["case_id"] / "reference_compile.json").read_text(encoding="utf-8"))
        c["reference_solvable_from_permitted_inputs"] = bool(rc["compiled"] and not rc["inputs_outside_permitted_set"] and not rc["permitted_inputs_not_opened"])
        c["reference_compile_summary"] = {"passes": len(rc["passes"]), "inputs_outside_permitted_set": rc["inputs_outside_permitted_set"],
                                          "permitted_inputs_not_opened": rc["permitted_inputs_not_opened"]}
    jwrite(BENCH / "benchmark_manifest.json", index)
    write(BENCH / "README.md", """# Pilot benchmark (Phase 5A): 3 cases, no model run yet

Task for a model: given a natural-language prompt, a fixed LaTeX harness and a set of PERMITTED external input files, write
`figure.tex` that compiles to the described figure. Nothing has been run through an LLM; this folder only prepares the benchmark.

| case | sample type | external inputs |
|---|---|---|
| `clima` | **real publication** (AutomaTikZ arXiv:2310.00367v2, Fig. 1) | 3 reusable TikZ sub-figure sources (permitted inputs, not model output), 3 vector PDF icons, the paper's style file (definitions), caption text |
| `maneage` | **real publication** (Maneage arXiv:2006.03018v3, left plot of Fig. datalineage) | the original data file (31 rows x 3 columns, CC BY-SA 4.0) |
| `synthetic_csv` | **SYNTHETIC** (invented numbers, original figure) | one CSV |

## Layout and the separation rule
* `cases/<id>/` is everything a model may see: `prompt.md`, `case.json` (rules, loaded packages), `harness/case.tex`, `inputs/`, `inputs_manifest.json`.
* `reference/<id>/` is evaluator-only and must never be shown to a model: target source `figure.tex`, `reference.pdf/png`, logs/recorder
  files of the reference compile, `evaluation.json` (case-specific criteria), provenance and hashes; synthetic case also the held-out modified CSV.
* Leakage checks (run by `scripts/build_pilot_benchmark.py`, recorded in `benchmark_manifest.json`): no target-source line of >= 25 characters
  and no case-specific code token appears in anything under `cases/<id>/` except the declared permitted inputs, and the target source is not in `inputs/`.
* Solvability check: each reference solution was compiled under its harness with ONLY the permitted inputs in the pinned Docker sandbox
  (`reference_compile.json`: recorder inputs vs permitted set).

## Evaluation
Criteria per case are in `reference/<id>/evaluation.json`, each marked automatic / rubric / report-only and whether it is implementable with
existing code or still to be written. Results are reported per criterion; no aggregate score and no statistical claim for 3 cases.

## Caveats
* Contains third-party material (AutomaTikZ icons/style/sub-figures, Maneage data). Licences: Maneage data CC BY-SA 4.0 (file header); AutomaTikZ
  materials not checked. Local use only; do not publish this folder without checking licences.
* The CLiMA left-column text is given as an input file (typeset text asset), so the prompt does not paste it.
* Evaluation scripts for several criteria (geometry for Maneage, image similarity, rubric judging) are specified but not implemented.
""")
    print("[pilot] built", BENCH, file=sys.stderr)
    for c in index["cases"]:
        print(f"[pilot] {c['case_id']:14s} {c['sample_type']:17s} reference_compiled={c['reference_compiled']} "
              f"solvable_from_permitted_inputs={c['reference_solvable_from_permitted_inputs']}", file=sys.stderr)
    return 0 if all(c["reference_solvable_from_permitted_inputs"] for c in index["cases"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
