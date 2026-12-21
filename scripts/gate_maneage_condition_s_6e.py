"""Phase 6E gate (reference only, no candidate): the reference figure.tex compiles under the frozen harness with (a) the original data
and (b) the semi-synthetic data of condition S; also a string-level leakage check of the generation package against the reference.
    python scripts/gate_maneage_condition_s_6e.py -> results/real_world_prep/maneage_v1_gate/"""
import json, shutil, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import compile_clima as cc  # noqa: E402
P = cc.ROOT / "benchmark" / "pilot"
PK = cc.ROOT / "benchmark" / "real_world" / "maneage_v1"
OUT = cc.ROOT / "results" / "real_world_prep" / "maneage_v1_gate"
WORK = cc.ROOT / "data" / "realworld_work" / "maneage_gate"
DATA = "tex/build/to-publish/tools-per-year.txt"
cc.fresh_dir(WORK); cc.fresh_dir(OUT); OUT.mkdir(parents=True)
res = {"phase": "6E", "image": cc.IMAGE, "conditions": {}}
for name, src in (("original", P / "cases/maneage/inputs" / DATA), ("semi_synthetic_S", PK / "evaluator_only/modified_tools_per_year_semisynthetic.txt")):
    d = WORK / name
    (d / "tex/build/to-publish").mkdir(parents=True)
    shutil.copyfile(P / "cases/maneage/harness/case.tex", d / "case.tex")
    shutil.copyfile(P / "reference/maneage/figure.tex", d / "figure.tex")
    shutil.copyfile(src, d / DATA)
    log = []
    r = cc.docker_run(f"6e-gate-{name}", d, cc.PDFLATEX, log)
    ok = r["exit_code"] == 0 and (d / "case.pdf").exists()
    entry = {"exit_code": r["exit_code"], "compiled": ok, "data_sha256": cc.sha(d / DATA)}
    if ok:
        cc.docker_run(f"6e-gate-{name}-png", d, ["gs", "-dSAFER", "-dBATCH", "-dNOPAUSE", "-sDEVICE=png16m", "-r150", "-sOutputFile=case.png", "case.pdf"], log)
        (OUT / name).mkdir()
        shutil.copyfile(d / "case.png", OUT / name / "case.png")
        shutil.copyfile(d / "case.log", OUT / name / "case.log")
        fls = (d / "case.fls").read_text(errors="replace").splitlines()
        entry["data_file_opened"] = any(l.startswith("INPUT") and l.endswith("tools-per-year.txt") for l in fls)
        entry["png_sha256"] = cc.sha(OUT / name / "case.png")
    res["conditions"][name] = entry
ref = [l.strip() for l in (P / "reference/maneage/figure.tex").read_text(encoding="utf-8").splitlines() if len(l.strip()) >= 25]
pk = (PK / "generation_package/model_prompt.txt").read_text(encoding="utf-8")
res["leakage_check"] = {"reference_lines_ge_25_chars": len(ref), "leaked_into_package": [l for l in ref if l in pk]}
(OUT / "gate.json").write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")
print(json.dumps(res, indent=1))
