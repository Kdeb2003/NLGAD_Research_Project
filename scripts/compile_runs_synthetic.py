"""Controlled normal compilation (original CSV only) of the two synthetic_csv model runs: chatgpt and claude.

    python scripts/compile_runs_synthetic.py

Identical for both runs (helpers from compile_clima.py): pinned image by digest (never pulled), same pdflatex command,
same sandbox flags/limits, up to 4 passes (stop on failure or when the "Label(s) may have changed" warning is gone).
Compiled in place in each run directory (the only mounted directory). case.tex, figure.tex and data/ are hash-checked before and
after; benchmark cases/ and reference/ are hash-checked too. No missing-file test, no modified-data test, no scoring.
Artifacts: runs/synthetic_csv/<model>/{case.pdf,case.log,case.aux,case.fls,case.png} + compile/ (per-pass logs, stdout, recorder, compile.json);
summary: runs/synthetic_csv/compile_summary.json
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

BENCH = cc.ROOT / "benchmark" / "pilot"
RUNS = BENCH / "runs" / "synthetic_csv"
CASE = BENCH / "cases" / "synthetic_csv"
MODELS = ["chatgpt", "claude"]
MAX_PASSES = 4
RERUN = re.compile(r"Label\(s\) may have changed|Rerun to get")
GENERATED = ["case.pdf", "case.log", "case.aux", "case.fls", "case.png"]


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def tree(d: Path, skip=()) -> dict:
    out = {}
    for p in sorted(d.rglob("*")):
        rel = p.relative_to(d).as_posix()  # POSIX separators on every OS
        if p.is_file() and rel not in skip and not rel.startswith("compile/"):
            out[rel] = sha(p)
    return out


def diagnostics(log: str) -> dict:
    lines = log.splitlines()
    errors = []
    for i, l in enumerate(lines):
        if l.startswith("!") or re.match(r"^\S+:\d+: ", l):
            errors.append("\n".join(lines[i:i + 6]))
    warnings = [l.strip() for l in lines if "Warning" in l]
    return {"errors": errors[:5], "n_error_blocks": len(errors), "warning_lines": warnings,
            "overfull_underfull": [l.strip() for l in lines if l.startswith(("Overfull", "Underfull"))]}


def main() -> int:
    insp = cc.subprocess.run(["docker", "image", "inspect", cc.IMAGE], capture_output=True, text=True)
    if insp.returncode != 0 or cc.IMAGE_DIGEST not in insp.stdout:
        print("[runs] pinned image not available locally; not pulling", file=sys.stderr)
        return 2
    cleaning = json.loads((RUNS / "provenance" / "cleaning_report.json").read_text(encoding="utf-8"))
    originals_before = {"cases": tree(BENCH / "cases"), "reference": tree(BENCH / "reference")}
    harness_sha, data_sha = sha(CASE / "harness" / "case.tex"), tree(CASE / "inputs" / "data")
    summary = {"phase": "synthetic_csv normal compile", "image": cc.IMAGE, "command": cc.PDFLATEX, "max_passes": MAX_PASSES,
               "sandbox_flags": cc.SECURITY, "timeout_seconds": cc.TIMEOUT_S, "scope": "original CSV only; no missing/modified-data test, no scoring",
               "originals_sha256": {"harness": harness_sha, "data": data_sha}, "models": {}}
    for m in MODELS:
        d = RUNS / m
        for g in GENERATED + ["compile"]:  # fresh state; only generated artifacts, never inputs
            t = d / g
            if t.is_dir():
                shutil.rmtree(t)
            elif t.exists():
                t.unlink()
        (d / "compile").mkdir()
        inputs_before = tree(d)
        expect = {"case.tex": harness_sha, "figure.tex": cleaning[m]["figure_tex_sha256"], **{f"data/{k}": v for k, v in data_sha.items()}}
        assert inputs_before == expect, f"{m}: run directory differs from the verified setup: {inputs_before}"
        rec = {"model": m, "inputs_sha256_before": inputs_before, "passes": [], "docker_calls": [], "stopped_because": "max_passes_reached"}
        for n in range(1, MAX_PASSES + 1):
            r = cc.docker_run(f"runs-{m}-pass{n}", d, cc.PDFLATEX, rec["docker_calls"])
            log = (d / "case.log").read_text(encoding="utf-8", errors="replace") if (d / "case.log").exists() else ""
            (d / "compile" / f"pass{n}.stdout.txt").write_text(r["stdout"] + ("\n--- stderr ---\n" + r["stderr"] if r["stderr"] else ""), encoding="utf-8")
            for src, dst in (("case.log", f"pass{n}.log"), ("case.fls", f"pass{n}.fls")):
                if (d / src).exists():
                    shutil.copyfile(d / src, d / "compile" / dst)
            ok = r["exit_code"] == 0 and (d / "case.pdf").exists()
            ps = {"pass": n, "command": rec["docker_calls"][-1]["command"], "exit_code": r["exit_code"], "timed_out": r["timed_out"],
                  "seconds": r["seconds"], "pdf_present": (d / "case.pdf").exists(), "success": ok,
                  "rerun_warning_present": bool(RERUN.search(log)), **diagnostics(log)}
            rec["passes"].append(ps)
            print(f"[runs] {m} pass {n}: exit={r['exit_code']} pdf={ps['pdf_present']} rerun_warning={ps['rerun_warning_present']} {r['seconds']}s", file=sys.stderr)
            if not ok:
                rec["stopped_because"] = "failure"
                break
            if not ps["rerun_warning_present"]:
                rec["stopped_because"] = "rerun_warning_gone"
                break
        last = rec["passes"][-1]
        rec["compiled"] = last["success"]
        rec["total_seconds"] = round(sum(p["seconds"] for p in rec["passes"]), 2)
        if last["success"]:
            mm = re.search(r"Output written on case\.pdf \((\d+) pages?, (\d+) bytes\)", (d / "compile" / f"pass{last['pass']}.log").read_text(errors="replace"))
            rec["pdf"] = {"pages": int(mm.group(1)) if mm else None, "bytes": int(mm.group(2)) if mm else None, "sha256": sha(d / "case.pdf")}
            g = cc.docker_run(f"runs-{m}-render", d, ["gs", "-dSAFER", "-dBATCH", "-dNOPAUSE", "-sDEVICE=png16m", "-r150", "-sOutputFile=case.png", "case.pdf"],
                              rec["docker_calls"])
            rec["png"] = {"rendered": (d / "case.png").exists(), "render_exit": g["exit_code"], "note": "artifact only; not scored"}
            if (d / "case.png").exists():
                rec["png"]["sha256"] = sha(d / "case.png")
        fls = d / "compile" / f"pass{last['pass']}.fls"
        if fls.exists():
            f = cc.fls_summary(fls)
            rec["recorder"] = {"file": fls.name, "project_inputs": f["project_inputs"],
                               "csv_opened": any(i.endswith("values.csv") for i in f["project_inputs"]),
                               "distribution_inputs_outside_texlive": f["distribution_inputs_outside_texlive"]}
        inputs_after = tree(d, skip=set(GENERATED))
        rec["inputs_sha256_after"] = inputs_after
        rec["inputs_unchanged"] = inputs_after == inputs_before == expect
        rec["extra_generated_files"] = sorted(p.name for p in d.iterdir() if p.is_file() and p.name not in expect)
        (d / "compile" / "compile.json").write_text(json.dumps(rec, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        summary["models"][m] = rec
    originals_after = {"cases": tree(BENCH / "cases"), "reference": tree(BENCH / "reference")}
    summary["benchmark_originals_unchanged"] = originals_before == originals_after
    def norm(cmd):  # drop container name and run-directory mount source; everything else must match
        out, skip = [], False
        for c in cmd:
            if c == "--name":
                skip = True
            elif skip:
                skip = False
            else:
                out.append(re.sub(r"source=[^,]+", "source=<RUNDIR>", c))
        return out

    per_model = [[norm(c["command"]) for c in summary["models"][m]["docker_calls"] if c["command"][-1] == "case.tex"] for m in MODELS]
    summary["identical_commands_for_both"] = per_model[0] == per_model[1]
    summary["normalised_compile_command"] = per_model[0][0]
    (RUNS / "compile_summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"[runs] wrote {RUNS / 'compile_summary.json'}; originals_unchanged={summary['benchmark_originals_unchanged']}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
