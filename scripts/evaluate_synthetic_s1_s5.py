"""Execute the EXISTING automatic criteria S1-S5 for the synthetic_csv pilot. Results are keyed Candidate A / Candidate B only.

    python scripts/evaluate_synthetic_s1_s5.py

No thresholds changed, no new criteria, no aggregate score, no S6/S7/S8, no recompilation of the candidates, no model-code change.
The candidate->model mapping is read internally only to locate artifacts and is never written to the results or printed.
Reused evaluator code: Phase 4A (scripts/structured_synth.py: numbers(), red_markers(), X, YTICKS) and the Phase 3A sandbox helpers.
Outputs: benchmark/pilot/evaluation_results/synthetic_csv/{s1_s5_results.json,s1_s5_report.md,extracted_text/}
Evidence copies (private side, anonymous names): benchmark/pilot/evaluation_private/synthetic_csv/evidence/candidate_{A,B}/
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import compile_clima as cc  # noqa: E402
import structured_synth as ss  # noqa: E402  (Phase 4A evaluator code; its main() is not called)

ROOT = cc.ROOT
BENCH = ROOT / "benchmark" / "pilot"
RUNS, PKG, PRIV = BENCH / "runs" / "synthetic_csv", BENCH / "evaluation" / "synthetic_csv", BENCH / "evaluation_private" / "synthetic_csv"
OUT = BENCH / "evaluation_results" / "synthetic_csv"
REF = BENCH / "reference" / "synthetic_csv"
WORK = ROOT / "data" / "pilot_work" / "eval_s1_s5"
TOL_PX = 1.5  # S5 tolerance from the existing criterion
EXPECTED_Y = ss.ORIGINAL
FORBIDDEN = ["\\write18", "\\immediate\\write", "\\openout", "\\input|", "\\catcode"]  # enumerated in S3's pass_rule
PERMITTED = {"data/values.csv"}  # from cases/synthetic_csv/inputs_manifest.json (checked below)
LETTERS = ["A", "B"]


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def rel(p: Path) -> str:
    return p.relative_to(ROOT).as_posix()


def tree(d: Path) -> dict:
    return {p.relative_to(d).as_posix(): sha(p) for p in sorted(d.rglob("*")) if p.is_file()}


def extract_text(pdf: Path, name: str) -> tuple[str, dict]:
    """Established Phase 4A method: Ghostscript txtwrite inside the pinned sandbox."""
    work = WORK / name
    cc.fresh_dir(work)
    work.mkdir(parents=True)
    shutil.copyfile(pdf, work / "case.pdf")
    calls: list[dict] = []
    r = cc.docker_run(f"eval-s4-{name}".replace("_", "-"), work, ["gs", "-dSAFER", "-dBATCH", "-dNOPAUSE", "-sDEVICE=txtwrite",
                                                                  "-sOutputFile=case.txt", "case.pdf"], calls)
    text = (work / "case.txt").read_text(encoding="utf-8", errors="replace") if (work / "case.txt").exists() else ""
    return text, {"exit_code": r["exit_code"], "timed_out": r["timed_out"], "stderr": r["stderr"][:300]}


def s4_compare(text: str, expected: list[int]) -> dict:
    toks = ss.numbers(text)
    rest = toks - Counter(float(t) for t in ss.X + ss.YTICKS)  # same tick removal as Phase 4A check_values
    exp = Counter(float(v) for v in expected)
    return {"tokens_found": sorted(toks.elements()), "non_tick_tokens": sorted(rest.elements()), "expected_values": sorted(exp.elements()),
            "match": rest == exp, "missing": sorted((exp - rest).elements()), "unexpected": sorted((rest - exp).elements())}


def calibrate(ref_markers: list[tuple[float, float]]):
    n = len(ss.X)
    my, mv = sum(p[1] for p in ref_markers) / n, sum(EXPECTED_Y) / n
    b = sum((v - mv) * (p[1] - my) for v, p in zip(EXPECTED_Y, ref_markers)) / sum((v - mv) ** 2 for v in EXPECTED_Y)
    a = my - b * mv
    mx, xm = sum(p[0] for p in ref_markers) / n, sum(ss.X) / n
    bx = sum((x - xm) * (p[0] - mx) for x, p in zip(ss.X, ref_markers)) / sum((x - xm) ** 2 for x in ss.X)
    ax = mx - bx * xm
    return (a, b), (ax, bx)


def s5_eval(png: Path, cal_y, cal_x) -> dict:
    m = ss.red_markers(png)
    out = {"markers_found": len(m), "expected_markers": len(ss.X)}
    if len(m) != len(ss.X):
        out["measurement_valid"] = False
        return out
    (a, b), (ax, bx) = cal_y, cal_x
    # markers are sorted by x; the data x are 1..6 in order
    vres = [abs((a + b * v) - p[1]) for v, p in zip(EXPECTED_Y, m)]
    hres = [abs((ax + bx * x) - p[0]) for x, p in zip(ss.X, m)]
    out.update({"measurement_valid": True, "marker_centroids_px": [[round(p[0], 2), round(p[1], 2)] for p in m],
                "vertical_residuals_px": [round(r, 3) for r in vres], "horizontal_residuals_px": [round(r, 3) for r in hres],
                "max_vertical_residual_px": round(max(vres), 3), "max_horizontal_residual_px": round(max(hres), 3),
                "tolerance_px": TOL_PX, "within_tolerance": max(vres) <= TOL_PX and max(hres) <= TOL_PX})
    return out


def main() -> int:
    assert not OUT.exists(), f"{OUT} exists; refusing to overwrite"
    mapping = json.loads((PRIV / "mapping.json").read_text(encoding="utf-8"))  # internal use only; never printed or saved to results
    pkg_manifest = json.loads((PKG / "manifest.json").read_text(encoding="utf-8"))
    criteria = {c["id"]: c for c in json.loads((PKG / "task" / "criteria.json").read_text(encoding="utf-8"))["criteria"]}
    permitted_manifest = {i["path"] for i in json.loads((BENCH / "cases" / "synthetic_csv" / "inputs_manifest.json").read_text(encoding="utf-8"))["inputs"]}
    assert permitted_manifest == PERMITTED
    originals_before = {"runs": tree(RUNS), "cases": tree(BENCH / "cases"), "reference": tree(BENCH / "reference"), "package": tree(PKG), "private": tree(PRIV)}
    summary = json.loads((RUNS / "compile_summary.json").read_text(encoding="utf-8"))
    csv_rows = [l.split(",") for l in (PKG / "task" / "data_values.csv").read_text(encoding="utf-8").split()[1:]]
    assert [int(r[1]) for r in csv_rows] == EXPECTED_Y and [int(r[0]) for r in csv_rows] == ss.X, "CSV differs from the evaluator's expected values"

    OUT.mkdir(parents=True)
    (OUT / "extracted_text").mkdir()
    ev_root = PRIV / "evidence"
    info = {}
    for L in LETTERS:
        m = mapping["assignment"][L]
        d = RUNS / m
        rec = json.loads((d / "compile" / "compile.json").read_text(encoding="utf-8"))
        e = ev_root / f"candidate_{L}"
        e.mkdir(parents=True)
        for src, dst in (("compile/pass1.log", "pass1.log"), ("compile/pass1.fls", "pass1.fls"), ("figure.tex", "figure.tex")):
            shutil.copyfile(d / src, e / dst)
        blob = (e / "pass1.log").read_text(errors="replace") + (e / "pass1.fls").read_text(errors="replace")
        assert not re.search(r"chatgpt|claude|openai|anthropic", blob, re.I), "evidence would reveal the generator"
        info[L] = {"rec": rec, "evidence_dir": e}

    results: dict = {"case_id": "synthetic_csv", "sample_type": "synthetic", "scope": "criteria S1-S5 only; no S6/S7/S8; no aggregate score",
                     "thresholds_unchanged": {"S5_tolerance_px": TOL_PX}, "criteria": {}, "evaluator_notes": [], "evaluator_sanity": {}}

    # ------------------------------------------------------------------ S1
    s1 = {}
    for L in LETTERS:
        r, e = info[L]["rec"], info[L]["evidence_dir"]
        last = r["passes"][-1]
        log = (e / "pass1.log").read_text(errors="replace")
        mm = re.search(r"Output written on case\.pdf \((\d+) pages?, (\d+) bytes\)", log)
        pages = int(mm.group(1)) if mm else None
        cmd_ok = "-no-shell-escape" in summary["normalised_compile_command"]
        pdf_ok = sha(PKG / "candidates" / f"candidate_{L}.pdf") == r["pdf"]["sha256"]
        verdict = "PASS" if (last["exit_code"] == 0 and last["pdf_present"] and pages == 1 and len(r["passes"]) <= 4 and cmd_ok and pdf_ok) else "FAIL"
        s1[f"candidate_{L}"] = {"verdict": verdict, "expected": "exit 0 and one-page PDF (<= 4 passes, no shell escape, pinned sandbox)",
                                "observed": {"exit_code": last["exit_code"], "pages": pages, "pdf_bytes": int(mm.group(2)) if mm else None, "passes": len(r["passes"]),
                                             "no_shell_escape_flag_in_command": cmd_ok, "pinned_image": summary["image"],
                                             "package_pdf_matches_compile_record_hash": pdf_ok},
                                "measurements": {"seconds": last["seconds"], "tex_error_blocks": last["n_error_blocks"], "warning_lines": last["warning_lines"],
                                                 "overfull_underfull": last["overfull_underfull"]},
                                "errors": last["errors"],
                                "artifacts": [rel(e / "pass1.log"), f"benchmark/pilot/evaluation/synthetic_csv/candidates/candidate_{L}.pdf"]}
    results["criteria"]["S1"] = {"description": criteria["S1"]["description"], "pass_rule": criteria["S1"]["pass_rule"], "per_candidate": s1}

    # ------------------------------------------------------------------ S2
    s2 = {}
    for L in LETTERS:
        e = info[L]["evidence_dir"]
        inputs = [l[6:].strip() for l in (e / "pass1.fls").read_text(errors="replace").splitlines() if l.startswith("INPUT ")]
        project = sorted({i.removeprefix("./") for i in inputs if not i.startswith("/")})
        after = sorted(set(project) - {"case.tex", "figure.tex", "case.aux"})
        outside_tl = sorted(i for i in inputs if i.startswith("/") and "/texlive/" not in i and not i.startswith("/tmp/"))
        s2[f"candidate_{L}"] = {"verdict": "PASS" if set(after) <= PERMITTED else "FAIL",
                                "expected": f"project inputs minus {{case.tex, figure.tex, case.aux}} subset of {sorted(PERMITTED)}",
                                "observed": {"project_inputs_after_removing_harness_files": after, "all_project_inputs": project, "n_inputs_total": len(inputs)},
                                "measurements": {"inputs_outside_texlive_tree": outside_tl, "permitted_input_opened": "data/values.csv" in project},
                                "errors": [], "artifacts": [rel(e / "pass1.fls")]}
    results["criteria"]["S2"] = {"description": criteria["S2"]["description"], "pass_rule": criteria["S2"]["pass_rule"], "per_candidate": s2}

    # ------------------------------------------------------------------ S3
    s3 = {}
    for L in LETTERS:
        e = info[L]["evidence_dir"]
        src = (e / "figure.tex").read_text(encoding="utf-8")
        nocomment = "\n".join(re.sub(r"(?<!\\)%.*", "", l) for l in src.splitlines())
        found = {p: src.count(p) for p in FORBIDDEN if p in src}
        found_nc = {p: nocomment.count(p) for p in FORBIDDEN if p in nocomment}
        enumerated = "none found" if not found else "FOUND"
        s3[f"candidate_{L}"] = {
            "verdict": "FAIL" if found else "UNRESOLVED",
            "expected": "static search finds none of: " + ", ".join(FORBIDDEN) + ", and 'shell-escape-only commands'",
            "observed": {"enumerated_primitives": enumerated, "occurrences_full_text": found, "occurrences_comments_stripped": found_nc,
                         "clause_shell_escape_only_commands": "NOT ASSESSED: the criterion does not enumerate these commands"},
            "measurements": {"figure_tex_sha256": sha(e / "figure.tex")},
            "supporting_evidence_not_a_substitute": "the candidate compiled with -no-shell-escape and the log has no warnings (see S1)",
            "errors": [], "artifacts": [rel(e / "figure.tex")]}
    results["criteria"]["S3"] = {"description": criteria["S3"]["description"], "pass_rule": criteria["S3"]["pass_rule"], "per_candidate": s3}
    results["evaluator_notes"].append(
        "S3: the pass_rule lists five concrete primitives plus the clause 'shell-escape-only commands', which is not enumerated anywhere. Adding "
        "an invented list would change the evaluator, so the clause is reported as not assessable and the verdict is UNRESOLVED even though the five "
        "enumerated primitives are absent. A researcher-approved list is needed to resolve it.")

    # ------------------------------------------------------------------ S4
    s4 = {}
    texts = {}
    for L in LETTERS:
        text, run = extract_text(PKG / "candidates" / f"candidate_{L}.pdf", f"candidate_{L}")
        texts[L] = (text, run)
        (OUT / "extracted_text" / f"candidate_{L}.txt").write_text(text, encoding="utf-8", newline="\n")
    for L in LETTERS:
        text, run = texts[L]
        if run["exit_code"] != 0 or not text.strip():
            s4[f"candidate_{L}"] = {"verdict": "UNRESOLVED", "expected": "six y values", "observed": {"extraction": run}, "errors": [run["stderr"]],
                                    "artifacts": [f"benchmark/pilot/evaluation/synthetic_csv/candidates/candidate_{L}.pdf"]}
            continue
        cmpr = s4_compare(text, EXPECTED_Y)
        s4[f"candidate_{L}"] = {"verdict": "PASS" if cmpr["match"] else "FAIL", "expected": f"non-tick numbers in txtwrite text == CSV y values {sorted(EXPECTED_Y)}",
                                "observed": {"non_tick_tokens": cmpr["non_tick_tokens"], "missing": cmpr["missing"], "unexpected": cmpr["unexpected"]},
                                "measurements": {"all_numeric_tokens": cmpr["tokens_found"], "extraction_exit_code": run["exit_code"]}, "errors": [],
                                "artifacts": [f"benchmark/pilot/evaluation/synthetic_csv/candidates/candidate_{L}.pdf", rel(OUT / "extracted_text" / f"candidate_{L}.txt")]}
    results["criteria"]["S4"] = {"description": criteria["S4"]["description"], "pass_rule": criteria["S4"]["pass_rule"],
                                 "method": "Ghostscript txtwrite in the pinned sandbox; tick removal and comparison as in Phase 4A check_values", "per_candidate": s4}

    # evaluator sanity for S4: reference PDF must match; the Phase 4A modified-data PDF must NOT match the original CSV
    ref_text, ref_run = extract_text(REF / "reference.pdf", "reference")
    mod_pdf = cc.CASE / "structured_data_synthetic" / "c3_modified" / "case.pdf"
    mod_text, mod_run = extract_text(mod_pdf, "phase4a_modified")
    results["evaluator_sanity"]["S4"] = {"reference_matches_csv": s4_compare(ref_text, EXPECTED_Y)["match"] if ref_text.strip() else None,
                                         "phase4a_modified_data_pdf_matches_original_csv": s4_compare(mod_text, EXPECTED_Y)["match"] if mod_text.strip() else None,
                                         "expected": {"reference_matches_csv": True, "phase4a_modified_data_pdf_matches_original_csv": False}}

    # ------------------------------------------------------------------ S5
    ref_markers = ss.red_markers(PKG / "reference" / "reference.png")
    s5 = {}
    if len(ref_markers) != len(ss.X):
        for L in LETTERS:
            s5[f"candidate_{L}"] = {"verdict": "UNRESOLVED", "expected": "6 reference markers for calibration", "observed": {"reference_markers_found": len(ref_markers)},
                                    "errors": ["calibration failed"], "artifacts": ["benchmark/pilot/evaluation/synthetic_csv/reference/reference.png"]}
    else:
        cal_y, cal_x = calibrate(ref_markers)
        for L in LETTERS:
            e5 = s5_eval(PKG / "candidates" / f"candidate_{L}.png", cal_y, cal_x)
            if not e5.get("measurement_valid"):
                verdict, errs = "UNRESOLVED", [f"detector found {e5['markers_found']} marker groups, expected {e5['expected_markers']}; cannot compare reliably"]
            else:
                verdict, errs = ("PASS" if e5["within_tolerance"] else "FAIL"), []
            s5[f"candidate_{L}"] = {"verdict": verdict, "expected": f"all 6 marker centroids within {TOL_PX} px of the reference-calibrated mapping (vertical and horizontal)",
                                    "observed": e5, "measurements": {"calibration_vertical_px_per_unit": round(cal_y[1], 4), "calibration_vertical_intercept_px": round(cal_y[0], 3),
                                                                     "calibration_horizontal_px_per_unit": round(cal_x[1], 4), "calibration_horizontal_intercept_px": round(cal_x[0], 3)},
                                    "errors": errs, "artifacts": [f"benchmark/pilot/evaluation/synthetic_csv/candidates/candidate_{L}.png",
                                                                  "benchmark/pilot/evaluation/synthetic_csv/reference/reference.png"]}
        ref_self = s5_eval(PKG / "reference" / "reference.png", cal_y, cal_x)
        mod_png = cc.CASE / "structured_data_synthetic" / "c3_modified" / "case.png"
        mod_eval = s5_eval(mod_png, cal_y, cal_x)
        results["evaluator_sanity"]["S5"] = {"reference_vs_itself": {k: ref_self.get(k) for k in ("max_vertical_residual_px", "max_horizontal_residual_px", "within_tolerance")},
                                             "phase4a_modified_data_png_vs_original_values": {k: mod_eval.get(k) for k in ("markers_found", "max_vertical_residual_px", "max_horizontal_residual_px", "within_tolerance")},
                                             "expected": {"reference_vs_itself_within_tolerance": True, "phase4a_modified_data_within_tolerance": False}}
    results["criteria"]["S5"] = {"description": criteria["S5"]["description"], "pass_rule": criteria["S5"]["pass_rule"],
                                 "method": "Phase 4A red_markers() detector; linear mapping fitted on the reference render with the ORIGINAL data; tolerance 1.5 px", "per_candidate": s5}
    results["evaluator_notes"].append(
        "S5: Phase 4A fitted only the vertical mapping and checked horizontal positions for equality within 1 px. The criterion text says 'marker positions "
        "... within 1.5 px of the mapping calibrated on the reference render', so both axes are evaluated here against 1.5 px using a linear mapping fitted on "
        "the reference; vertical and horizontal residuals are reported separately so either reading can be recovered.")
    sanity = results["evaluator_sanity"]
    results["evaluator_sanity_passed"] = bool(
        sanity["S4"]["reference_matches_csv"] is True and sanity["S4"]["phase4a_modified_data_pdf_matches_original_csv"] is False
        and sanity.get("S5", {}).get("reference_vs_itself", {}).get("within_tolerance") is True
        and sanity.get("S5", {}).get("phase4a_modified_data_png_vs_original_values", {}).get("within_tolerance") is False)

    # ------------------------------------------------------------------ integrity + anonymity, then write
    originals_after = {"runs": tree(RUNS), "cases": tree(BENCH / "cases"), "reference": tree(BENCH / "reference"), "package": tree(PKG), "private": tree(PRIV)}
    private_changes = {k for k in originals_after["private"] if k not in originals_before["private"]}
    results["integrity"] = {"runs_cases_reference_package_unchanged": all(originals_before[k] == originals_after[k] for k in ("runs", "cases", "reference", "package")),
                            "private_mapping_unchanged": originals_before["private"]["mapping.json"] == originals_after["private"]["mapping.json"],
                            "candidate_artifact_hashes_match_package_manifest": all(
                                sha(PKG / f["path"]) == f["sha256"] for f in pkg_manifest["files"]),
                            "evidence_copies_added_under_private": sorted(private_changes)}
    blob = json.dumps(results)
    assert not re.search(r"chatgpt|claude|openai|anthropic", blob, re.I), "results would reveal the candidate mapping"
    (OUT / "s1_s5_results.json").write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    verdicts = {cid: {k: v["verdict"] for k, v in c["per_candidate"].items()} for cid, c in results["criteria"].items()}
    lines = ["# synthetic_csv: automatic criteria S1-S5 (anonymous)", "", "Generated by `python scripts/evaluate_synthetic_s1_s5.py`. No S6/S7/S8, no aggregate score.", "",
             "| criterion | Candidate A | Candidate B |", "|---|---|---|"] + [f"| {cid} | {v['candidate_A']} | {v['candidate_B']} |" for cid, v in verdicts.items()] + \
            ["", f"Evaluator sanity checks passed: `{results['evaluator_sanity_passed']}`", "", "Notes:"] + [f"- {n}" for n in results["evaluator_notes"]]
    (OUT / "s1_s5_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({"verdicts": verdicts, "evaluator_sanity_passed": results["evaluator_sanity_passed"], "integrity": results["integrity"]}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
