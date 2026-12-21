"""Phase 3A: baseline compilation of the CLiMA figure (AutomaTikZ arXiv:2310.00367v2, fig:clima) in Docker.

    python scripts/compile_clima.py

Steps: verify archive hash -> safe extraction (figdeps.ingest) -> stage ONLY the 8 required files (hashes checked
against results/case_studies/clima_manifest.json) -> write the wrapper taken verbatim from the plan
(results/case_studies/clima_compile_plan.md) -> pdflatex pass 1 (and pass 2 only if pass 1 succeeds) in a locked-down
container -> re-verify input hashes -> save artefacts to results/case_studies/clima_baseline/.

Container: pinned image by digest (never pulled: --pull never), --network none, non-root, --cap-drop ALL,
no-new-privileges, read-only root fs + bounded tmpfs, memory/CPU/pids/file-size/time limits, shell escape disabled,
TeX file access restricted (openin_any=p, openout_any=p). Only the disposable work directory is mounted.
The original latexmkrc is never run and the repository is never mounted. Nothing is downloaded.
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from figdeps.ingest import ingest_archive  # noqa: E402

IMAGE_DIGEST = "sha256:3d914d7a71f700f1f77a6f4a4b357f05254218befd0e2c3fed14e872475f63c5"
IMAGE = f"texlive/texlive@{IMAGE_DIGEST}"
CASE = ROOT / "results" / "case_studies"
MANIFEST = CASE / "clima_manifest.json"
PLAN = CASE / "clima_compile_plan.md"
OUT = CASE / "clima_baseline"
ARCHIVE = ROOT / "data" / "raw" / "arXiv-2310.00367v2.tar.gz"
EXTRACT = ROOT / "data" / "pilot_work" / "clima_extract"
STAGE = ROOT / "data" / "pilot_work" / "clima_stage"
REQUIRED = ["figures/clima.tex", "figures/clima/contour.tex", "figures/clima/barchart.tex", "figures/clima/mlp.tex",
            "figures/island.pdf", "figures/llama.pdf", "figures/clip.pdf", "styles/automatikz.sty"]
TIMEOUT_S = 180
PDFLATEX = ["pdflatex", "-no-shell-escape", "-halt-on-error", "-interaction=nonstopmode", "-file-line-error",
            "-recorder", "case.tex"]
SECURITY = ["--network", "none", "--user", "1000:1000", "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
            "--read-only", "--tmpfs", "/tmp:rw,noexec,nosuid,size=256m", "--memory", "2g", "--memory-swap", "2g",
            "--cpus", "2", "--pids-limit", "256", "--ulimit", "fsize=268435456", "--ulimit", "nofile=1024",
            "--pull", "never", "-e", "HOME=/tmp", "-e", "TEXMFVAR=/tmp/texmf-var", "-e", "TEXMFCONFIG=/tmp/texmf-config",
            "-e", "TEXMFHOME=/tmp/texmf-home", "-e", "openin_any=p", "-e", "openout_any=p"]


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def rel(cmd: list[str]) -> list[str]:  # keep host user paths out of the saved record
    return [c.replace(str(ROOT), "<repo>") for c in cmd]


def fresh_dir(d: Path) -> None:
    if d.exists():
        assert (ROOT / "data") in d.resolve().parents or (ROOT / "results") in d.resolve().parents, d
        shutil.rmtree(d)


def docker_run(name: str, work: Path, args: list[str], log: list[dict]) -> dict:
    cmd = ["docker", "run", "--rm", "--name", name, *SECURITY, "--mount",
           f"type=bind,source={work},target=/work", "-w", "/work", IMAGE, *args]
    t0 = time.time()
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=TIMEOUT_S, errors="replace")
        rec = {"exit_code": p.returncode, "timed_out": False, "stdout": p.stdout, "stderr": p.stderr}
    except subprocess.TimeoutExpired as e:
        subprocess.run(["docker", "kill", name], capture_output=True)
        rec = {"exit_code": None, "timed_out": True, "stdout": (e.stdout or b"").decode(errors="replace"),
               "stderr": (e.stderr or b"").decode(errors="replace")}
    rec.update({"name": name, "command": rel(cmd), "seconds": round(time.time() - t0, 2)})
    log.append({k: v for k, v in rec.items() if k not in ("stdout", "stderr")})
    return rec


def wrapper_from_plan() -> str:
    m = re.search(r"Proposed `case\.tex`[^\n]*\n\s*```latex\n(.*?)```", PLAN.read_text(encoding="utf-8"), re.S)
    assert m, "wrapper block not found in plan"
    return m.group(1)


def fls_summary(fls: Path) -> dict:
    inputs = sorted({l[6:].strip() for l in fls.read_text(encoding="utf-8", errors="replace").splitlines()
                     if l.startswith("INPUT ")})
    project = [i for i in inputs if not i.startswith("/")]
    dist = [i for i in inputs if i.startswith("/")]
    return {"n_inputs": len(inputs), "project_inputs": project, "n_distribution_inputs": len(dist),
            "distribution_inputs_outside_texlive": [i for i in dist if "/texlive/" not in i and not i.startswith("/tmp/")]}


def log_counts(logp: Path) -> dict:
    t = logp.read_text(encoding="utf-8", errors="replace")
    return {"error_lines(^!)": len(re.findall(r"^!", t, re.M)), "warning_lines": len(re.findall(r"Warning", t)),
            "overfull_hbox": t.count("Overfull \\hbox"), "file_not_found": len(re.findall(r"not found", t)),
            "note": "simple text counts of the log, not an assessment of correctness"}


def main() -> int:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    expect = {f["path"]: f["sha256"] for f in manifest["source_files"]}
    assert all(p in expect for p in REQUIRED), "required file missing from manifest"
    run: dict = {"phase": "3A", "image": IMAGE, "required_files": REQUIRED, "docker_calls": [], "problems": []}

    # --- image: must already be local (no pull)
    insp = subprocess.run(["docker", "image", "inspect", IMAGE], capture_output=True, text=True)
    if insp.returncode != 0:
        print(f"[clima] pinned image not available locally; not pulling. {insp.stderr.strip()}", file=sys.stderr)
        return 2
    info = json.loads(insp.stdout)[0]
    run["image_info"] = {"id": info["Id"], "repo_tags": info.get("RepoTags"), "repo_digests": info.get("RepoDigests"),
                         "created": info.get("Created"), "os_arch": f"{info.get('Os')}/{info.get('Architecture')}"}
    assert IMAGE_DIGEST in " ".join(info.get("RepoDigests") or []), "local image digest mismatch"

    # --- archive, extraction, staging
    run["archive"] = {"file": ARCHIVE.name, "sha256": sha(ARCHIVE), "manifest_sha256": manifest["case_study"]["archive_sha256"]}
    assert run["archive"]["sha256"] == run["archive"]["manifest_sha256"], "archive hash differs from manifest"
    fresh_dir(EXTRACT), fresh_dir(STAGE)
    res = ingest_archive(ARCHIVE, EXTRACT)
    run["ingest"] = {"status": res.status, "reason": res.reason, "format": res.format, "n_files": len(res.files or [])}
    if res.status != "ok":
        print(f"[clima] ingestion rejected: {res.reason}", file=sys.stderr)
        return 1
    for p in REQUIRED:
        src, dst = EXTRACT / p, STAGE / p
        assert sha(src) == expect[p], f"hash mismatch after extraction: {p}"
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
        assert sha(dst) == expect[p], f"hash mismatch after staging: {p}"
    wrapper = wrapper_from_plan()
    (STAGE / "case.tex").write_text(wrapper, encoding="utf-8", newline="\n")
    run["wrapper_sha256"] = sha(STAGE / "case.tex")
    run["staged"] = {p: expect[p] for p in REQUIRED}
    assert sorted(str(q.relative_to(STAGE)).replace("\\", "/") for q in STAGE.rglob("*") if q.is_file()) == sorted(REQUIRED + ["case.tex"])

    fresh_dir(OUT)
    OUT.mkdir(parents=True)
    shutil.copyfile(STAGE / "case.tex", OUT / "case.tex")

    # --- engine versions (same container restrictions)
    v = docker_run("clima-baseline-version", STAGE, ["sh", "-c", "pdflatex --version | head -n 2; kpsewhich -var-value=SELFAUTOPARENT; "
                                                      "id -u; gs --version"], run["docker_calls"])
    (OUT / "versions.txt").write_text(v["stdout"] + v["stderr"], encoding="utf-8")

    # --- passes
    ok = True
    for n in (1, 2):
        if not ok:
            break
        r = docker_run(f"clima-baseline-pass{n}", STAGE, PDFLATEX, run["docker_calls"])
        (OUT / f"pass{n}.stdout.txt").write_text(r["stdout"] + ("\n--- stderr ---\n" + r["stderr"] if r["stderr"] else ""), encoding="utf-8")
        for src, dst in (("case.log", f"pass{n}.log"), ("case.fls", f"pass{n}.fls")):
            if (STAGE / src).exists():
                shutil.copyfile(STAGE / src, OUT / dst)
        ok = r["exit_code"] == 0 and (STAGE / "case.pdf").exists()
        run["docker_calls"][-1]["success"] = ok
        print(f"[clima] pass {n}: exit={r['exit_code']} timed_out={r['timed_out']} pdf={(STAGE / 'case.pdf').exists()}", file=sys.stderr)
        if not ok:
            run["problems"].append(f"pass {n} failed (exit {r['exit_code']}, timed_out={r['timed_out']}); see pass{n}.log / stdout")

    # --- results
    run["both_passes_succeeded"] = ok and (OUT / "pass2.log").exists()
    if (STAGE / "case.pdf").exists() and run["both_passes_succeeded"]:
        shutil.copyfile(STAGE / "case.pdf", OUT / "case.pdf")
        run["pdf_sha256"] = sha(OUT / "case.pdf")
        m = re.search(r"Output written on case\.pdf \((\d+) pages?, (\d+) bytes\)", (OUT / "pass2.log").read_text(errors="replace"))
        run["pdf_pages_from_log"] = int(m.group(1)) if m else None
        # image has no pdfinfo; render with Ghostscript (same sandbox) for a HUMAN visual check
        g = docker_run("clima-baseline-render", STAGE, ["gs", "-dSAFER", "-dBATCH", "-dNOPAUSE", "-sDEVICE=png16m", "-r150",
                                                        "-sOutputFile=case.png", "case.pdf"], run["docker_calls"])
        (OUT / "render.stdout.txt").write_text(g["stdout"] + g["stderr"], encoding="utf-8")
        if g["exit_code"] == 0 and (STAGE / "case.png").exists():
            shutil.copyfile(STAGE / "case.png", OUT / "case.png")
            run["png_sha256"] = sha(OUT / "case.png")
        else:
            run["problems"].append("PNG render failed; see render.stdout.txt")
    for n in (1, 2):
        if (OUT / f"pass{n}.log").exists():
            run[f"pass{n}_log_counts"] = log_counts(OUT / f"pass{n}.log")
    last = max((OUT / f"pass{n}.fls" for n in (1, 2) if (OUT / f"pass{n}.fls").exists()), default=None, key=lambda p: p.name)
    if last:
        s = fls_summary(last)
        s["recorder_file"] = last.name
        s["required_files_not_in_recorder"] = [p for p in REQUIRED if p not in s["project_inputs"] and "./" + p not in s["project_inputs"]]
        run["recorder"] = s
    run["inputs_unchanged_after_run"] = all(sha(STAGE / p) == expect[p] for p in REQUIRED)
    if not run["inputs_unchanged_after_run"]:
        run["problems"].append("a staged input file changed during the run")
    run["extra_files_in_work_dir"] = sorted(str(q.relative_to(STAGE)).replace("\\", "/") for q in STAGE.rglob("*")
                                            if q.is_file() and str(q.relative_to(STAGE)).replace("\\", "/") not in REQUIRED + ["case.tex"])
    (OUT / "run.json").write_text(json.dumps(run, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"[clima] wrote {OUT / 'run.json'}; both_passes_succeeded={run['both_passes_succeeded']}", file=sys.stderr)
    return 0 if run["both_passes_succeeded"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
