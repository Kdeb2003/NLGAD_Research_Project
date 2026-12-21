"""Build the S8 evaluator negative controls (SYNTHETIC, derived from the REFERENCE source only; no candidate code or render is ever used).

    python scripts/build_s8_negative_controls.py [--only ID ...]

For each control in benchmark/pilot/evaluator_validation/controls_spec.json (pre-registered; its sha256 is checked against controls_spec.sha256):
reference figure.tex + the listed text edits (each `old` must occur exactly once) -> compiled with the unchanged harness and the unchanged CSV in the
pinned Docker sandbox (same image/flags/command as every other phase, 1..3 passes) -> PDF + 150 dpi PNG (Ghostscript png16m, same sandbox).
Outputs per control: benchmark/pilot/evaluator_validation/controls/<id>/{figure.tex,case.tex,data/values.csv,figure.diff,pass*.log,pass1.fls,case.pdf,case.png,build.json}.
Nothing here reads runs/, evaluation/, evaluation_private/ or any candidate result.
"""

from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import compile_clima as cc  # noqa: E402

ROOT = cc.ROOT
VAL = ROOT / "benchmark" / "pilot" / "evaluator_validation"
SPEC = VAL / "controls_spec.json"
REF = ROOT / "benchmark" / "pilot" / "reference" / "synthetic_csv" / "figure.tex"
HARNESS = ROOT / "benchmark" / "pilot" / "cases" / "synthetic_csv" / "harness" / "case.tex"
CSV = ROOT / "benchmark" / "pilot" / "cases" / "synthetic_csv" / "inputs" / "data" / "values.csv"
WORK = ROOT / "data" / "pilot_work" / "s8_controls"
RERUN = re.compile(r"Label\(s\) may have changed|Rerun to get")
MAX_PASSES = 3


def build(c: dict, ref_text: str) -> dict:
    cid = c["id"]
    out, work = VAL / "controls" / cid, WORK / cid
    cc.fresh_dir(work)
    if out.exists():
        shutil.rmtree(out)
    (work / "data").mkdir(parents=True)
    (out / "data").mkdir(parents=True)
    src = ref_text
    for e in c["edits"]:
        assert src.count(e["old"]) == 1, (cid, e["old"])
        src = src.replace(e["old"], e["new"])
    for d in (work, out):
        (d / "figure.tex").write_text(src, encoding="utf-8", newline="\n")
        shutil.copyfile(HARNESS, d / "case.tex")
        shutil.copyfile(CSV, d / "data" / "values.csv")
    (out / "figure.diff").write_text("".join(difflib.unified_diff(ref_text.splitlines(True), src.splitlines(True), "reference/figure.tex", f"controls/{cid}/figure.tex")), encoding="utf-8", newline="\n")
    rec = {"id": cid, "synthetic_negative_control": True, "derived_from": "benchmark/pilot/reference/synthetic_csv/figure.tex",
           "figure_tex_sha256": cc.sha(out / "figure.tex"), "harness_sha256": cc.sha(out / "case.tex"), "csv_sha256": cc.sha(out / "data" / "values.csv"),
           "image": cc.IMAGE, "pdflatex": " ".join(cc.PDFLATEX), "passes": [], "docker_calls": []}
    for n in range(1, MAX_PASSES + 1):
        r = cc.docker_run(f"s8ctl-{cid}-p{n}".replace("_", "-"), work, cc.PDFLATEX, rec["docker_calls"])
        log = (work / "case.log").read_text(encoding="utf-8", errors="replace") if (work / "case.log").exists() else ""
        for s, d in (("case.log", f"pass{n}.log"), ("case.fls", f"pass{n}.fls")):
            if (work / s).exists():
                shutil.copyfile(work / s, out / d)
        ok = r["exit_code"] == 0 and (work / "case.pdf").exists()
        ps = {"pass": n, "exit_code": r["exit_code"], "timed_out": r["timed_out"], "seconds": r["seconds"], "success": ok, "rerun_warning_present": bool(RERUN.search(log))}
        if log:
            ps["log_counts"] = cc.log_counts(out / f"pass{n}.log")
        if not ok:
            m = re.search(r"^(?:! .*|\S+:\d+: .*Error.*)$", log, re.M)
            ps["first_error"] = m.group(0).strip() if m else (r["stderr"][:200] if r["stderr"] else "")
        rec["passes"].append(ps)
        if not ok or not ps["rerun_warning_present"]:
            break
    rec["compiled"] = rec["passes"][-1]["success"]
    if rec["compiled"]:
        shutil.copyfile(work / "case.pdf", out / "case.pdf")
        g = cc.docker_run(f"s8ctl-{cid}-png".replace("_", "-"), work, ["gs", "-dSAFER", "-dBATCH", "-dNOPAUSE", "-sDEVICE=png16m", "-r150", "-sOutputFile=case.png", "case.pdf"], rec["docker_calls"])
        if g["exit_code"] == 0 and (work / "case.png").exists():
            shutil.copyfile(work / "case.png", out / "case.png")
            rec["png_sha256"] = cc.sha(out / "case.png")
        else:
            rec["png_failure"] = g["stderr"][:200]
        rec["pdf_sha256"] = cc.sha(out / "case.pdf")
        last_fls = out / f"pass{rec['passes'][-1]['pass']}.fls"
        if last_fls.exists():
            s = cc.fls_summary(last_fls)
            rec["recorder_project_inputs"] = s["project_inputs"]
    (out / "build.json").write_text(json.dumps(rec, indent=2) + "\n", encoding="utf-8", newline="\n")
    return rec


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*")
    a = ap.parse_args()
    want = SPEC.with_suffix(".sha256").read_text().split()[0]
    got = hashlib.sha256(SPEC.read_bytes()).hexdigest()
    if want != got:
        raise SystemExit(f"ABORT: controls_spec.json hash {got} != pre-registered {want}")
    spec = json.loads(SPEC.read_text(encoding="utf-8"))
    ref_text = REF.read_text(encoding="utf-8")
    assert hashlib.sha256(ref_text.encode()).hexdigest() == spec["reference_figure_tex_sha256"] or cc.sha(REF) == spec["reference_figure_tex_sha256"]
    summary = []
    for c in spec["controls"]:
        if a.only and c["id"] not in a.only:
            continue
        rec = build(c, ref_text)
        summary.append({"id": c["id"], "compiled": rec["compiled"], "passes": len(rec["passes"]), "png_sha256": rec.get("png_sha256"),
                        "first_error": rec["passes"][-1].get("first_error"), "log_counts": rec["passes"][-1].get("log_counts")})
        print(f"[controls] {c['id']}: compiled={rec['compiled']} passes={len(rec['passes'])}", file=sys.stderr)
    if not a.only:
        (VAL / "controls_build_summary.json").write_text(json.dumps({"spec_sha256": got, "controls": summary}, indent=2) + "\n", encoding="utf-8", newline="\n")
    return 0 if all(s["compiled"] for s in summary) else 1


if __name__ == "__main__":
    sys.exit(main())
