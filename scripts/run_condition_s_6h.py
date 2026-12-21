"""Supplementary condition S for the Maneage task (frozen protocol v1.1, section 6) and the anonymous VISUAL REVIEW package.
    PYTHONPATH=src python scripts/run_condition_s_6h.py
Uses each candidate's UNCHANGED figure.tex (private evidence copy, hash-checked), the held-out semi-synthetic data file, the unchanged harness and the
pinned sandbox. Prints only letter-keyed results. Private material -> evaluation_private/evidence_conditionS/; anonymous package -> evaluation_visual_review/.
No visual scoring, no unblinding; the existing evaluation/ package is not modified."""
from __future__ import annotations
import hashlib, json, re, shutil, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import compile_clima as cc  # noqa: E402

ROOT = cc.ROOT
PK = ROOT / "benchmark" / "real_world" / "maneage_v1"
PILOT = ROOT / "benchmark" / "pilot"
PRIV = PK / "evaluation_private"
PUB0 = PK / "evaluation"
OUT = PK / "evaluation_visual_review"
WORK = ROOT / "data" / "realworld_work" / "maneage_eval_S"
DATA_REL = "tex/build/to-publish/tools-per-year.txt"
SEMI = PK / "evaluator_only" / "modified_tools_per_year_semisynthetic.txt"
sha = lambda b: hashlib.sha256(b).hexdigest()
shf = lambda p: sha(Path(p).read_bytes())

# ---- integrity gates (nothing is opened that would reveal the mapping; only hashes)
m2 = json.loads((PK / "package_manifest_v2.json").read_text(encoding="utf-8"))
m1 = json.loads((PK / "package_manifest.json").read_text(encoding="utf-8"))
gates = {"protocol_v1_1": shf(PK / "protocol/maneage_qualitative_protocol_v1_1.md") == m2["protocol_for_prompt_v2"]["sha256"],
         "prompt_v2": shf(PK / "model_tasks/task_prompt_v2.txt") == m2["prompt_v2"]["sha256"],
         "semi_synthetic_file": shf(SEMI) == m1["hashes_sha256"]["evaluator_only modified data (semi-synthetic, condition S)"],
         "original_data": shf(PILOT / "cases/maneage/inputs" / DATA_REL) == m1["hashes_sha256"]["permitted input tools-per-year.txt"],
         "harness": shf(PILOT / "cases/maneage/harness/case.tex") == m1["hashes_sha256"]["pilot harness/case.tex (frozen, verbatim)"],
         "mapping_json_unchanged": shf(PRIV / "mapping.json") == "79d2bf34a50764b861a6f3fc165eafea7334dc71bbc6b1e8d289ff4789138d72",
         "evaluation_manifest_unchanged": shf(PUB0 / "manifest.json") == "935545c5b2302a1e927c9899542ab803980b12029b91b1fe9a32c34c81296697"}
if not all(gates.values()):
    sys.exit(f"STOP: gate failed {gates}")
if OUT.exists():
    sys.exit("STOP: evaluation_visual_review/ exists; refusing to overwrite")
orig = json.loads((PUB0 / "compile_results.json").read_text(encoding="utf-8"))["results"]
deps0 = json.loads((PUB0 / "dependency_evidence.json").read_text(encoding="utf-8"))["evidence"]

cols = {}
rows = [l.split() for l in SEMI.read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")]
years = [int(r[0]) for r in rows]; wt = [float(r[1]) for r in rows]; npap = [int(r[2]) for r in rows]

cc.fresh_dir(WORK); WORK.mkdir(parents=True)
evS = PRIV / "evidence_conditionS"; evS.mkdir(exist_ok=True)
res, dep = {}, {}
for L in "AB":
    src_path = PRIV / "evidence" / f"candidate_{L}" / "figure.tex"
    src = src_path.read_bytes()
    ext = json.loads((PRIV / "evidence" / f"candidate_{L}" / "extraction.json").read_text())
    st = WORK / L
    (st / "tex/build/to-publish").mkdir(parents=True)
    shutil.copyfile(PILOT / "cases/maneage/harness/case.tex", st / "case.tex")
    (st / "figure.tex").write_bytes(src)
    shutil.copyfile(SEMI, st / DATA_REL)
    hashes = {"case.tex": cc.sha(st / "case.tex"), "figure.tex": cc.sha(st / "figure.tex"), DATA_REL: cc.sha(st / DATA_REL)}
    assert hashes["figure.tex"] == sha(src)
    ev = evS / f"candidate_{L}"; ev.mkdir(exist_ok=True)
    (ev / "figure_sha256.txt").write_text(sha(src) + "\n", encoding="utf-8")   # the source itself stays in evidence/ (unchanged)
    log, passes = [], []
    for n in range(1, 5):
        r = cc.docker_run(f"meS-{L}-p{n}", st, cc.PDFLATEX, log)
        txt = (st / "case.log").read_text(encoding="utf-8", errors="replace") if (st / "case.log").exists() else ""
        ok = r["exit_code"] == 0 and (st / "case.pdf").exists()
        passes.append({"pass": n, "exit_code": r["exit_code"], "timed_out": r["timed_out"], "success": ok, "rerun_warning": bool(re.search(r"Label\(s\) may have changed|Rerun to get", txt))})
        for s_, d_ in (("case.log", f"pass{n}.log"), ("case.fls", f"pass{n}.fls")):
            if (st / s_).exists():
                shutil.copyfile(st / s_, ev / d_)
        if not ok or not passes[-1]["rerun_warning"]:
            break
    txt = (st / "case.log").read_text(encoding="utf-8", errors="replace") if (st / "case.log").exists() else ""
    compiled = passes[-1]["success"]
    first = re.search(r"^(?:! .*|\S+:\d+: .*)$", txt, re.M)
    mm = re.search(r"Output written on case\.pdf \((\d+) pages?", txt)
    res[L] = {"S1_compiles": compiled, "n_passes": len(passes), "pass_exit_codes": [p["exit_code"] for p in passes], "timed_out": any(p["timed_out"] for p in passes),
              "error_lines_count": len(re.findall(r"^!.*$", txt, re.M)), "first_error_line": first.group(0).strip() if (first and not compiled) else None,
              "warning_lines_count": len(re.findall(r"Warning", txt)), "pages": int(mm.group(1)) if mm else None, "inputs_unchanged_after_run": all(cc.sha(st / k) == v for k, v in hashes.items())}
    fls = ev / f"pass{len(passes)}.fls"
    proj = sorted({(i[2:] if i.startswith("./") else i) for i in (l[6:].strip() for l in fls.read_text(encoding="utf-8", errors="replace").splitlines() if l.startswith("INPUT ")) if not i.startswith("/")}) if fls.exists() else []
    dep[L] = {"S2_data_file_opened": DATA_REL in proj, "project_files_opened_other_than_case_figure_and_data": [x for x in proj if x not in ("case.tex", "figure.tex", DATA_REL, "case.aux")]}
    if compiled:
        for nm, args in (("render", ["-sDEVICE=png16m", "-r150", "-sOutputFile=case.png", "case.pdf"]), ("txt", ["-sDEVICE=txtwrite", "-sOutputFile=case.txt", "case.pdf"])):
            cc.docker_run(f"meS-{L}-{nm}", st, ["gs", "-dSAFER", "-dBATCH", "-dNOPAUSE", *args], log)
        for fn in ("case.pdf", "case.png", "case.txt"):
            shutil.copyfile(st / fn, ev / fn)
        o_png = PRIV / "evidence" / f"candidate_{L}" / "case.png"
        res[L]["render_differs_from_original_data_render"] = (cc.sha(ev / "case.png") != cc.sha(o_png)) if o_png.exists() else None
    # attribution of a failure: capture artifact vs model generation
    if not compiled:
        cap = json.loads((PRIV / "evidence" / f"candidate_{L}" / "capture_formatting.json").read_text())
        err_line = int(re.search(r":(\d+):", first.group(0)).group(1)) if first and re.search(r":(\d+):", first.group(0)) else None
        line_txt = src.decode("utf-8").splitlines()[err_line - 1] if err_line else ""
        at_artifact = bool(re.search(r"&#?\w+;", line_txt)) or bool(re.search(r"(?<!\\)\\\r?$", line_txt))
        res[L]["failure_attribution"] = {
            "failure_of_the_captured_response_as_saved": True,
            "first_error_line_contains_capture_style_artifact": at_artifact,
            "capture_style_artifacts_in_file": {"html_entity_like_sequences": cap["html_entities"], "lines_ending_in_single_backslash": len(cap["lines_ending_in_single_backslash"]) if isinstance(cap["lines_ending_in_single_backslash"], list) else cap["lines_ending_in_single_backslash"], "escaped_star_occurrences": cap["escaped_star_occurrences"]},
            "model_generation_failure_demonstrated": False,
            "reason": "the saved text fails at a capture-style artifact; whether the artifact came from the chat interface, from copying/export or from the model itself cannot be established from the saved file. Only the original conversation (or a provider export) could show it. No repair was attempted."}
(WORK / "done").write_text("ok")

# ---- anonymous visual review package
OUT.mkdir()
(OUT / "reference").mkdir()
shutil.copyfile(PUB0 / "reference/reference.png", OUT / "reference/reference_original_data.png")
shutil.copyfile(ROOT / "results/real_world_prep/maneage_v1_gate/semi_synthetic_S/case.png", OUT / "reference/reference_conditionS_data.png")
avail = {}
for L in "AB":
    d = OUT / f"candidate_{L}"; d.mkdir()
    a = {"original_data_render": False, "conditionS_render": False}
    if orig[L].get("compiled"):
        shutil.copyfile(PUB0 / f"candidate_{L}.png", d / "original_data.png"); a["original_data_render"] = True
    if res[L]["S1_compiles"]:
        shutil.copyfile(PRIV / "evidence_conditionS" / f"candidate_{L}" / "case.png", d / "conditionS_data.png"); a["conditionS_render"] = True
    if not a["original_data_render"] or not a["conditionS_render"]:
        (d / "NO_RENDER_AVAILABLE.txt").write_text("No render exists for: " + ", ".join(k for k, v in a.items() if not v) + ". The candidate's compilation failed; see ../compile_results_original_and_conditionS.json. The visual items that need the missing render are UNRESOLVED (no render), not failed.\n", encoding="utf-8")
    avail[L] = a
proto = (PK / "protocol/maneage_qualitative_protocol_v1_1.md").read_bytes().decode("utf-8").replace("\r\n", "\n")
sec5 = proto[proto.index("## 5. Data correctness"):proto.index("## 6. Supplementary condition S")]
sec6 = proto[proto.index("## 6. Supplementary condition S"):proto.index("## 7. Reporting")]
imax = max(range(len(wt)), key=lambda i: wt[i]); imin = min(range(len(wt)), key=lambda i: wt[i])
sfacts = (f"* **Condition S data facts (computed from the held-out file; semi-synthetic):** `WITH_TOOLS'` = 100 - `WITH_TOOLS`: starts at {wt[0]:.3f} ({years[0]}), equals "
          f"{min(wt):.3f} in {', '.join(str(y) for y, v in zip(years, wt) if v == min(wt))}, has its maximum {wt[imax]:.3f} in {years[imax]}, ends near {wt[-1]:.1f} (last three rows: {', '.join(f'{v:.3f}' for v in wt[-3:])}); "
          f"`NUM_PAPERS` is unchanged (same as in the original data facts above).\n")
(OUT / "rubric_and_data_facts.md").write_text(
    "# Applicable rubric and data facts (verbatim from the frozen protocol v1.1; for human reviewers)\n\nSource: `protocol/maneage_qualitative_protocol_v1_1.md` (sha256 in `manifest.json`). **No scores, no aggregate, no ranking.** Labels: YES / PARTLY / NO / CANNOT TELL; where no render exists the answer is UNRESOLVED (no render). The data facts in Section 5 describe the ORIGINAL data; the Condition S facts below the Section 6 text describe the held-out semi-synthetic file.\n\n"
    + sec5 + "\n" + sec6 + "\n" + sfacts + "\n## Availability of renders (anonymous)\n\n| candidate | original-data render | condition S render |\n|---|---|---|\n"
    + "\n".join(f"| {L} | {'yes' if avail[L]['original_data_render'] else 'NO (compilation failed)'} | {'yes' if avail[L]['conditionS_render'] else 'NO (compilation failed)'} |" for L in "AB") + "\n", encoding="utf-8")
sheet = {"_instructions": "Fill one block per candidate and per render; do not average reviewers; leave a field empty rather than guess; UNRESOLVED where no render exists. No scores.",
         "protocol": "maneage_qualitative_protocol_v1_1", "reviewer": "", "date_utc": "",
         "items_original_data": {L: {k: {"label": "UNRESOLVED (no render)" if not avail[L]["original_data_render"] else "", "evidence": ""} for k in ("V1", "V2", "V3", "V4", "V5")} for L in "AB"},
         "items_conditionS": {L: {k: {"label": "UNRESOLVED (no render)" if not avail[L]["conditionS_render"] else "", "evidence": ""} for k in ("S3", "S4")} for L in "AB"},
         "mechanical_items_already_recorded_in": ["compile_results_original_and_conditionS.json (S1, C1-C3)", "dependency_evidence_original_and_conditionS.json (D1-D4, S2)"]}
(OUT / "review_sheet_template.json").write_text(json.dumps(sheet, indent=1) + "\n", encoding="utf-8")
(OUT / "compile_results_original_and_conditionS.json").write_text(json.dumps({"protocol": "maneage_qualitative_protocol_v1_1", "command": " ".join(cc.PDFLATEX), "image": cc.IMAGE,
    "original_data": orig, "conditionS_semi_synthetic_data": res}, indent=1) + "\n", encoding="utf-8")
(OUT / "dependency_evidence_original_and_conditionS.json").write_text(json.dumps({"original_data": deps0, "conditionS": dep, "note": "evidence only; labels belong to the evaluators"}, indent=1) + "\n", encoding="utf-8")
(OUT / "README.md").write_text("""# Anonymous visual review package (Maneage, Candidate A / Candidate B)
Contents: `reference/` (reference render with the original data and with the condition S data; both reconstructions made from the author's own source lines), `candidate_X/original_data.png` and `candidate_X/conditionS_data.png` where compilation succeeded, `rubric_and_data_facts.md` (verbatim items and data facts), `review_sheet_template.json`, `compile_results_original_and_conditionS.json`, `dependency_evidence_original_and_conditionS.json`, `manifest.json` (hashes).
A candidate whose compilation failed has no render: its visual items are UNRESOLVED (no render), which is not a verdict on the model. Whether a failure belongs to the captured response or to the model's generation is stated in the compile results (`failure_attribution`).
Not included: figure.tex sources, TeX logs, raw responses, run records, model names, the letter-to-model mapping (private, unopened). No visual scoring has been done by the preparer.
The held-out data of condition S is semi-synthetic (derived from CC BY-SA data) and is reported separately from the natural-asset results.
""", encoding="utf-8")
man = {"protocol_v1_1_sha256": m2["protocol_for_prompt_v2"]["sha256"], "prompt_v2_sha256": m2["prompt_v2"]["sha256"], "semi_synthetic_data_sha256": shf(SEMI), "original_data_sha256": shf(PILOT / "cases/maneage/inputs" / DATA_REL),
       "gates_passed": gates, "files_sha256": {str(p.relative_to(OUT)).replace("\\", "/"): shf(p) for p in sorted(OUT.rglob("*")) if p.is_file() and p.name != "manifest.json"}}
(OUT / "manifest.json").write_text(json.dumps(man, indent=1) + "\n", encoding="utf-8")
print(json.dumps({"gates": gates, "conditionS_compile": res, "conditionS_dependency": dep, "render_availability": avail}, indent=1))
