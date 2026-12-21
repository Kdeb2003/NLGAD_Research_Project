"""Prepare the BLINDED visual-evaluation evidence package for the synthetic_csv pilot. No scoring, no recompilation.

    python scripts/prepare_visual_eval_package.py

Package (what an evaluator sees):  benchmark/pilot/evaluation/synthetic_csv/
    README.md, manifest.json, task/{prompt.md,case.json,data_values.csv,criteria.json}, candidates/candidate_{A,B}.{pdf,png},
    reference/reference.{pdf,png}
Private (never shown to evaluators): benchmark/pilot/evaluation_private/synthetic_csv/
    mapping.json (candidate -> model, seed, source paths/hashes), evidence_by_criterion.json
The random assignment is made with a fixed, recorded seed. This script deliberately prints nothing that reveals the mapping.
Existing artifacts are only COPIED (no re-render, no recompile); the originals are hash-checked before and after.
"""

from __future__ import annotations

import hashlib
import json
import random
import re
import shutil
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT / "benchmark" / "pilot"
RUNS = BENCH / "runs" / "synthetic_csv"
CASE = BENCH / "cases" / "synthetic_csv"
REF = BENCH / "reference" / "synthetic_csv"
PKG = BENCH / "evaluation" / "synthetic_csv"
PRIV = BENCH / "evaluation_private" / "synthetic_csv"
MODELS = ["chatgpt", "claude"]
SEED = "synthetic_csv-pilot-visual-blinding-v1"


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def png_size(p: Path) -> tuple[int, int]:
    b = p.read_bytes()
    assert b[:8] == b"\x89PNG\r\n\x1a\n"
    return struct.unpack(">II", b[16:24])


def tree(d: Path) -> dict:
    return {p.relative_to(d).as_posix(): sha(p) for p in sorted(d.rglob("*")) if p.is_file()}


def gs_render_cmd(calls: list[dict]) -> list[str]:
    c = next(x for x in calls if x["command"][-1] == "case.pdf" and "png16m" in " ".join(x["command"]))
    return c["command"][c["command"].index("gs"):]


def main() -> int:
    for d in (PKG, PRIV):
        assert not d.exists(), f"{d} already exists; refusing to overwrite (move or delete it deliberately)"
    summary = json.loads((RUNS / "compile_summary.json").read_text(encoding="utf-8"))
    ev = json.loads((REF / "evaluation.json").read_text(encoding="utf-8"))
    ref_compile = json.loads((REF / "reference_compile.json").read_text(encoding="utf-8"))
    originals_before = {"runs": tree(RUNS), "cases": tree(BENCH / "cases"), "reference": tree(BENCH / "reference")}

    # ---- integrity of the source artifacts (against the compile record)
    checks: dict = {}
    for m in MODELS:
        r = summary["models"][m]
        d = RUNS / m
        assert r["compiled"], f"{m} did not compile"
        assert sha(d / "case.pdf") == r["pdf"]["sha256"], f"{m} PDF hash differs from compile record"
        assert sha(d / "case.png") == r["png"]["sha256"], f"{m} PNG hash differs from compile record"
        assert r["pdf"]["pages"] == 1 and r["png"]["render_exit"] == 0
    assert sha(REF / "reference.pdf") == ref_compile["reference_pdf_sha256"] and sha(REF / "reference.png") == ref_compile["reference_png_sha256"]
    sizes = {m: png_size(RUNS / m / "case.png") for m in MODELS} | {"reference": png_size(REF / "reference.png")}
    cmds = {m: gs_render_cmd(summary["models"][m]["docker_calls"]) for m in MODELS}
    ref_cmd = next(c["command"] for c in ref_compile["docker_calls"] if "png16m" in " ".join(c["command"]))
    ref_cmd = ref_cmd[ref_cmd.index("gs"):]
    checks["source_hashes_match_compile_records"] = True
    checks["png_dimensions_identical_all_three"] = len(set(sizes.values())) == 1
    checks["png_dimensions"] = list(next(iter(set(sizes.values())))) if len(set(sizes.values())) == 1 else {k: list(v) for k, v in sizes.items()}
    checks["render_command_identical_all_three"] = cmds["chatgpt"] == cmds["claude"] == ref_cmd
    checks["render_command"] = ref_cmd
    checks["same_pinned_image_for_all"] = (summary["image"] == ref_compile["image"])
    assert checks["png_dimensions_identical_all_three"] and checks["render_command_identical_all_three"] and checks["same_pinned_image_for_all"]

    # ---- blinded assignment (fixed seed, recorded; never printed)
    order = MODELS[:]
    random.Random(SEED).shuffle(order)
    assign = {"A": order[0], "B": order[1]}

    # ---- build the package (copies only; fresh mtimes)
    for sub in ("task", "candidates", "reference"):
        (PKG / sub).mkdir(parents=True)
    PRIV.mkdir(parents=True)
    shutil.copyfile(CASE / "prompt.md", PKG / "task" / "prompt.md")
    shutil.copyfile(CASE / "case.json", PKG / "task" / "case.json")
    shutil.copyfile(CASE / "inputs" / "data" / "values.csv", PKG / "task" / "data_values.csv")
    criteria = {k: ev[k] for k in ("case_id", "sample_type", "criteria", "notes", "reporting_policy")}
    (PKG / "task" / "criteria.json").write_text(json.dumps(criteria, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    files = []
    sources = {}
    for letter, m in assign.items():
        for ext in ("pdf", "png"):
            dst = PKG / "candidates" / f"candidate_{letter}.{ext}"
            shutil.copyfile(RUNS / m / f"case.{ext}", dst)
            sources[f"candidate_{letter}.{ext}"] = {"model": m, "source": (RUNS / m / f"case.{ext}").relative_to(ROOT).as_posix(), "sha256": sha(dst)}
    for ext in ("pdf", "png"):
        shutil.copyfile(REF / f"reference.{ext}", PKG / "reference" / f"reference.{ext}")
    for p in sorted(PKG.rglob("*")):
        if p.is_file():
            e = {"path": p.relative_to(PKG).as_posix(), "bytes": p.stat().st_size, "sha256": sha(p)}
            if p.suffix == ".png":
                e["png_pixels"] = list(png_size(p))
            files.append(e)
    # anonymity scan of the rendered artifacts (names / paths of the generators)
    leak_terms = [b"chatgpt", b"claude", b"openai", b"anthropic", b"runs/synthetic_csv", b"runs\\synthetic_csv"]
    leaks = {f["path"]: [t.decode() for t in leak_terms if t in (PKG / f["path"]).read_bytes().lower()]
             for f in files if f["path"].startswith(("candidates/", "reference/"))}
    anon_ok = not any(leaks.values())
    pdf_dates = {f["path"]: bool(re.search(rb"/CreationDate", (PKG / f["path"]).read_bytes())) for f in files if f["path"].endswith(".pdf")}
    manifest = {
        "package": "synthetic_csv visual evaluation evidence (BLINDED)", "case_id": "synthetic_csv", "sample_type": "synthetic",
        "status": "evidence only: no scores assigned, no new criteria", "files": files,
        "rendering_conditions": {"image": summary["image"], "png_command": ref_cmd,
                                 "note": "candidates and reference were rendered with the same Ghostscript command (150 dpi, png16m) in the pinned image; "
                                         "files are the original renders, not re-rendered or cropped"},
        "integrity": {**checks, "artifact_scan_no_generator_names_or_run_paths": anon_ok},
        "known_blinding_caveat": "PDF metadata keeps pdfTeX creation timestamps, which reveal compile order only; use the PNGs for visual work.",
        "reference_role": "S5 calibrates the marker-position mapping on the reference render; included for comparison, not as a candidate",
        "source_code_excluded": "figure.tex of the candidates is not part of the package (it would identify the generator)",
    }
    (PKG / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    (PKG / "README.md").write_text(
        "# Blinded visual-evaluation package: synthetic_csv (SYNTHETIC sample)\n\n"
        "Two model-generated figures (Candidate A, Candidate B) and the reference render for the task in `task/prompt.md`, using the data "
        "in `task/data_values.csv`. The mapping from candidates to models is stored elsewhere and must not be consulted until scoring is finished.\n\n"
        "* Evaluate only against the existing criteria in `task/criteria.json` (S1-S8). This package adds no criteria and contains no scores.\n"
        "* Only S4, S5 and S8 can use these images; S1-S3 need compile logs/sources and S6-S7 need recompilation, none of which are in this package.\n"
        "* Use `candidates/*.png` (identical 150 dpi renders) for visual work; PDFs allow text extraction. Do not try to identify the generators.\n"
        "* `reference/` is the reference render (S5 calibration); it is not a candidate.\n", encoding="utf-8", newline="\n")

    # ---- private side
    mapping = {"seed": SEED, "assignment": assign, "sources": sources, "package_manifest_sha256": sha(PKG / "manifest.json"),
               "note": "PRIVATE: do not share with evaluators until all scores are recorded"}
    (PRIV / "mapping.json").write_text(json.dumps(mapping, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    rec = {m: json.loads((RUNS / m / "compile" / "compile.json").read_text(encoding="utf-8")) for m in MODELS}
    letter_of = {m: l for l, m in assign.items()}
    permitted = {"data/values.csv"}
    ev_by = {}
    for c in ev["criteria"]:
        ev_by[c["id"]] = {"criterion": c, "per_candidate": {}}
    for m in MODELS:
        L, r = letter_of[m], rec[m]
        proj = sorted({i.removeprefix("./") for i in r["recorder"]["project_inputs"]} - {"case.tex", "figure.tex", "case.aux"})
        ev_by["S1"]["per_candidate"][L] = {"available": True, "artifacts": [f"{RUNS.relative_to(ROOT).as_posix()}/{m}/compile/compile.json", f"{m}/compile/pass1.log"],
                                           "facts": {"exit_code": r["passes"][0]["exit_code"], "pages": r["pdf"]["pages"], "passes": len(r["passes"]),
                                                     "errors": r["passes"][0]["n_error_blocks"], "warnings": len(r["passes"][0]["warning_lines"])}, "check_executed": False}
        ev_by["S2"]["per_candidate"][L] = {"available": True, "artifacts": [f"{m}/compile/pass1.fls"], "facts": {"recorder_project_inputs_minus_harness_files": proj,
                                           "all_in_permitted_set": set(proj) <= permitted}, "check_executed": False}
        ev_by["S3"]["per_candidate"][L] = {"available": True, "artifacts": [f"{m}/figure.tex"], "facts": {"figure_tex_sha256": sha(RUNS / m / "figure.tex")}, "check_executed": False,
                                           "note": "static search not run yet"}
        ev_by["S4"]["per_candidate"][L] = {"available": True, "artifacts": [f"{m}/case.pdf", "task/data_values.csv"], "facts": {}, "check_executed": False,
                                           "note": "needs Ghostscript txtwrite on the existing PDF (in sandbox); not run"}
        ev_by["S5"]["per_candidate"][L] = {"available": True, "artifacts": [f"{m}/case.png", "reference/reference.png"], "facts": {"png_pixels": list(sizes[m])}, "check_executed": False,
                                           "note": "marker finder from Phase 4A exists; not run"}
        ev_by["S6"]["per_candidate"][L] = {"available": False, "missing": "requires recompilation with reference/synthetic_csv/robustness/modified_values.csv (held-out, exists)", "check_executed": False}
        ev_by["S7"]["per_candidate"][L] = {"available": False, "missing": "requires recompilation with data/values.csv removed", "check_executed": False}
        ev_by["S8"]["per_candidate"][L] = {"available": True, "artifacts": [f"candidate_{L}.png", f"candidate_{L}.pdf", "reference/reference.png"], "facts": {}, "check_executed": False,
                                           "note": "rubric is human_or_judge_to_define: no scorer/judge protocol exists yet"}
    (PRIV / "evidence_by_criterion.json").write_text(json.dumps({"note": "PRIVATE (keyed by candidate letter; resolve models via mapping.json)", "criteria": ev_by}, indent=2, ensure_ascii=False) + "\n",
                                                     encoding="utf-8", newline="\n")
    originals_after = {"runs": tree(RUNS), "cases": tree(BENCH / "cases"), "reference": tree(BENCH / "reference")}
    assert originals_before == originals_after, "an original artifact changed"
    # print ONLY non-identifying results
    print(json.dumps({"package": PKG.relative_to(ROOT).as_posix(), "private": PRIV.relative_to(ROOT).as_posix(), "integrity": manifest["integrity"],
                      "artifact_leak_scan": {k: v for k, v in leaks.items() if v}, "originals_unchanged": True, "n_package_files": len(files)}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
