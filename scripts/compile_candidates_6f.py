"""Phase 6F Part 1: compile the four Stage 1b candidate figures in the pinned sandbox and run controlled one-asset ablations.

    python scripts/compile_candidates_6f.py [case ...] [--no-ablation]      cases: a2 a0 a1 s0 (default: all)

Per case: safe extraction (figdeps.ingest) of the local archive; wrapper = the author's preamble (everything before \\begin{document}) copied
VERBATIM + \\begin{document}\\input{fig_extract.tex}\\end{document}; fig_extract.tex = the figure float copied verbatim (nearest enclosing
\\begin{figure}..\\end{figure} of the TikZ environment). The author's files are never edited. Staged unmodified: every other file of the archive except the
main .tex, .bbl, .bib, .bst and any PDF named like the main file. Same sandbox flags as Phases 3A-6E (no network, no shell escape).
Baseline: up to 4 passes; the TeX recorder (.fls) gives the dependencies actually opened. Ablation: for every project asset file the baseline
opened (csv/dat/txt/json/png/jpg/pdf/eps) and for the local definitions file shared.tex, the stage is rebuilt WITHOUT that one file and compiled
(<= 2 passes); outcome = first error / identical render / different render. Restore check: a fresh full stage recompiled must give the baseline PNG.
Outputs: results/real_world/candidates_6f/<case>/ (case.tex, fig_extract.tex, logs, PNG/PDF, run.json, ablation/*.json)."""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import compile_clima as cc  # noqa: E402

from figdeps.ingest import ingest_archive  # noqa: E402

RAW = cc.ROOT / "data" / "raw_stage1b"
WORK = cc.ROOT / "data" / "realworld_work" / "candidates_6f"
OUT = cc.ROOT / "results" / "real_world" / "candidates_6f"
CASES = {  # key: (archive file, main tex, first/last line of the TikZ environment (Stage 1b manifest), figure id)
    "a2": ("arXiv-2306.14600v3.src", "article.tex", (1502, 1587), "2306.14600v3:article.tex:2"),
    "a0": ("arXiv-2306.14600v3.src", "article.tex", (1265, 1334), "2306.14600v3:article.tex:0"),
    "a1": ("arXiv-2306.14600v3.src", "article.tex", (1380, 1388), "2306.14600v3:article.tex:1"),
    "s0": ("arXiv-2309.00519v2.src", "semi.tex", (187, 192), "2309.00519v2:semi.tex:0"),
}
ASSET_EXT = (".csv", ".dat", ".txt", ".json", ".png", ".jpg", ".jpeg", ".pdf", ".eps")
SKIP_STAGE = (".bbl", ".bib", ".bst")
RERUN = re.compile(r"Label\(s\) may have changed|Rerun to get")


def read_lines(p: Path) -> list[str]:
    return p.read_text(encoding="utf-8", errors="replace").splitlines()


def build(case: str, ex: Path):
    arch, main, (a, b), fid = CASES[case]
    lines = read_lines(ex / main)
    doc = next(i for i, l in enumerate(lines) if l.strip().startswith("\\begin{document}"))
    fb = max(i for i in range(0, a - 1) if re.search(r"\\begin\{figure", lines[i]))
    fe = min(i for i in range(b - 1, len(lines)) if re.search(r"\\end\{figure", lines[i]))
    assert fb < a - 1 and fe >= b - 1 and fb > doc
    wrapper = "\n".join([f"% GENERATED wrapper (Phase 6F): lines 1-{doc} of {main} verbatim (author preamble), then the figure float only."]
                        + lines[:doc] + ["\\begin{document}", "\\input{fig_extract.tex}", "\\end{document}", ""])
    extract = "\n".join(lines[fb:fe + 1]) + "\n"
    return wrapper, extract, {"preamble_lines": [1, doc], "float_lines": [fb + 1, fe + 1], "tikz_env_lines": [a, b]}


def stage(ex: Path, st: Path, main: str, wrapper: str, extract: str, drop: str | None = None) -> list[str]:
    cc.fresh_dir(st)
    st.mkdir(parents=True)
    names = []
    stem = Path(main).stem
    for p in sorted(ex.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(ex).as_posix()
        if rel == main or rel.endswith(SKIP_STAGE) or rel == f"{stem}.pdf" or rel == drop:
            continue
        (st / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(p, st / rel)
        names.append(rel)
    (st / "case.tex").write_text(wrapper, encoding="utf-8", newline="\n")
    (st / "fig_extract.tex").write_text(extract, encoding="utf-8", newline="\n")
    return names


def compile_stage(tag: str, st: Path, max_passes: int, log: list) -> dict:
    res = {"passes": []}
    for n in range(1, max_passes + 1):
        r = cc.docker_run(f"6f-{tag}-p{n}", st, cc.PDFLATEX, log)
        txt = (st / "case.log").read_text(encoding="utf-8", errors="replace") if (st / "case.log").exists() else ""
        ok = r["exit_code"] == 0 and (st / "case.pdf").exists()
        ps = {"pass": n, "exit_code": r["exit_code"], "seconds": r["seconds"], "success": ok, "rerun": bool(RERUN.search(txt))}
        if not ok:
            m = re.search(r"^(?:! .*|\S+:\d+: .*)$", txt, re.M)
            ps["first_error"] = m.group(0).strip() if m else ""
            fm = re.search(r"File `([^']+)' not found|Package pgfplots Error: Could not read table file '([^']+)'|Could not read the table file '([^']+)'", txt)
            ps["missing_file_named"] = next((g for g in (fm.groups() if fm else ()) if g), None)
        res["passes"].append(ps)
        if not ok or not ps["rerun"]:
            break
    res["compiled"] = res["passes"][-1]["success"]
    res["n_passes"] = len(res["passes"])
    return res


def render(st: Path, log: list) -> dict:
    info = {}
    g = cc.docker_run("6f-render", st, ["gs", "-dSAFER", "-dBATCH", "-dNOPAUSE", "-sDEVICE=png16m", "-r150", "-sOutputFile=case.png", "case.pdf"], log)
    if (st / "case.png").exists():
        info["png_sha256"] = cc.sha(st / "case.png")
    b = cc.docker_run("6f-bbox", st, ["gs", "-dSAFER", "-dBATCH", "-dNOPAUSE", "-sDEVICE=bbox", "-sOutputFile=/dev/null", "case.pdf"], log)
    info["bbox"] = re.findall(r"%%HiResBoundingBox: .*", b["stderr"] + b["stdout"])
    return info


def recorder_inputs(st: Path) -> list[str]:
    f = st / "case.fls"
    ins = sorted({l[6:].strip() for l in f.read_text(encoding="utf-8", errors="replace").splitlines() if l.startswith("INPUT ")})
    return sorted({i[2:] if i.startswith("./") else i for i in ins if not i.startswith("/")})


def run_case(case: str, ablate: bool) -> int:
    arch, main, span, fid = CASES[case]
    ex, st, out = WORK / case / "extract", WORK / case / "stage", OUT / case
    cc.fresh_dir(WORK / case), cc.fresh_dir(out)
    out.mkdir(parents=True)
    insp = cc.subprocess.run(["docker", "image", "inspect", cc.IMAGE], capture_output=True, text=True)
    if insp.returncode != 0 or cc.IMAGE_DIGEST not in insp.stdout:
        print("pinned image missing", file=sys.stderr)
        return 2
    res = ingest_archive(RAW / arch, ex)
    assert res.status == "ok", res.reason
    wrapper, extract, geo = build(case, ex)
    run = {"phase": "6F", "case": case, "figure_id": fid, "image": cc.IMAGE, "archive": arch, "archive_sha256": cc.sha(RAW / arch),
           "main_sha256": cc.sha(ex / main), **geo, "docker_calls": [], "wrapper_sha256": hashlib.sha256(wrapper.encode()).hexdigest(),
           "extract_sha256": hashlib.sha256(extract.encode()).hexdigest()}
    names = stage(ex, st, main, wrapper, extract)
    run["staged_files"] = len(names)
    (out / "case.tex").write_text(wrapper, encoding="utf-8", newline="\n")
    (out / "fig_extract.tex").write_text(extract, encoding="utf-8", newline="\n")
    base = compile_stage(f"{case}-base", st, 4, run["docker_calls"])
    run["baseline"] = base
    for s_, d_ in (("case.log", "case.log"), ("case.fls", "case.fls")):
        if (st / s_).exists():
            shutil.copyfile(st / s_, out / d_)
    print(f"[6f] {case} baseline compiled={base['compiled']} passes={base['n_passes']} {base['passes'][-1].get('first_error', '')}", file=sys.stderr)
    if base["compiled"]:
        shutil.copyfile(st / "case.pdf", out / "case.pdf")
        info = render(st, run["docker_calls"])
        shutil.copyfile(st / "case.png", out / "case.png")
        run["render"] = info
        proj = recorder_inputs(st)
        assets = [p for p in proj if p.lower().endswith(ASSET_EXT) and p != "case.pdf" and p in names]
        run["recorder"] = {"project_inputs_opened": proj, "asset_files_opened": assets,
                           "local_tex_style_files_opened": [p for p in proj if p.endswith((".sty", ".cls")) or (p.endswith(".tex") and p not in ("case.tex", "fig_extract.tex"))],
                           "staged_not_opened_count": len(set(names) - set(proj))}
        if ablate:
            abl = {}
            targets = list(assets) + [p for p in run["recorder"]["local_tex_style_files_opened"] if p.endswith(".tex")]
            for t in targets:
                st2 = WORK / case / "abl"
                stage(ex, st2, main, wrapper, extract, drop=t)
                r = compile_stage(f"{case}-abl", st2, 2, run["docker_calls"])
                entry = {"compiled": r["compiled"], "first_error": r["passes"][-1].get("first_error"), "missing_file_named": r["passes"][-1].get("missing_file_named")}
                if r["compiled"]:
                    entry["render"] = render(st2, run["docker_calls"])
                    entry["render_identical_to_baseline"] = entry["render"].get("png_sha256") == info.get("png_sha256")
                abl[t] = entry
                print(f"[6f]   ablate {t}: compiled={entry['compiled']} {entry.get('first_error') or ''}"[:200], file=sys.stderr)
            run["ablation"] = abl
            st3 = WORK / case / "restore"
            stage(ex, st3, main, wrapper, extract)
            r3 = compile_stage(f"{case}-restore", st3, 4, run["docker_calls"])
            ri = render(st3, run["docker_calls"]) if r3["compiled"] else {}
            run["restore_check"] = {"compiled": r3["compiled"], "png_sha256": ri.get("png_sha256"), "identical_to_baseline": ri.get("png_sha256") == info.get("png_sha256")}
    run["author_sources_unchanged"] = cc.sha(ex / main) == run["main_sha256"]
    (out / "run.json").write_text(json.dumps(run, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0 if base["compiled"] else 1


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    rc = 0
    for c in (args or list(CASES)):
        rc |= run_case(c, "--no-ablation" not in sys.argv)
    raise SystemExit(rc)
