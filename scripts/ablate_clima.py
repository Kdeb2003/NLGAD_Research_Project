"""Phase 3B: controlled dependency ablation on the CLiMA baseline (imports helpers from compile_clima.py).

    python scripts/ablate_clima.py

Three conditions, each in its own fresh work directory, same pinned image / wrapper / sandbox / source hashes as the
Phase 3A baseline (which is left untouched and hash-checked before and after):
  c1_all_present : the 8 required files + wrapper
  c2_no_island   : same, then ONLY figures/island.pdf deleted (figure code and wrapper unchanged)
  c3_restored    : same as c2, then island.pdf restored from the verified archive extract (hash checked)
Each condition compiles up to 4 passes, stopping on failure or when the "Label(s) may have changed" warning is gone.
Results: results/case_studies/clima_ablation/{<condition>/, comparison.md, comparison.json, + copies of manifest/plan}.
A failure is classified as "expected missing-asset failure" only if the first error says island.pdf was not found;
anything else (docker/timeouts/other TeX errors) is reported as unrelated.
"""

from __future__ import annotations

import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import compile_clima as cc  # noqa: E402  (helpers only; its main() is not called)

from figdeps.ingest import ingest_archive  # noqa: E402

OUT = cc.CASE / "clima_ablation"
WORK = cc.ROOT / "data" / "pilot_work" / "clima_ablation"
BASELINE = cc.CASE / "clima_baseline"
ASSET = "figures/island.pdf"
MAX_PASSES = 4
RERUN = re.compile(r"Label\(s\) may have changed|Rerun to get")


def tree_hashes(d: Path) -> dict:
    return {str(p.relative_to(d)).replace("\\", "/"): cc.sha(p) for p in sorted(d.rglob("*")) if p.is_file()}


def first_error(log: str, stdout: str) -> str:
    for text in (log, stdout):
        m = re.search(r"^(?:! .*|\S+:\d+: .*Error.*)$", text, re.M)
        if m:
            return m.group(0).strip()
    return ""


def classify(rec: dict, log_text: str) -> str:
    err = first_error(log_text, rec["stdout"])
    if rec["timed_out"] or rec["exit_code"] in (125, 126, 127) or not (log_text or err):
        return "unrelated_setup_error"
    return "expected_missing_asset_failure" if re.search(r"File .island\.pdf. not found", log_text) else "unrelated_tex_error"


def run_condition(name: str, desc: str, extract: Path, expect: dict, wrapper: str, remove: bool, restore: bool) -> dict:
    work, out = WORK / name, OUT / name
    cc.fresh_dir(work), cc.fresh_dir(out)
    out.mkdir(parents=True)
    for p in cc.REQUIRED:  # stage from the verified extract
        assert cc.sha(extract / p) == expect[p]
        (work / p).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(extract / p, work / p)
    (work / "case.tex").write_text(wrapper, encoding="utf-8", newline="\n")
    actions = []
    if remove:
        (work / ASSET).unlink()
        actions.append(f"removed {ASSET}")
    if restore:
        assert cc.sha(extract / ASSET) == expect[ASSET]
        shutil.copyfile(extract / ASSET, work / ASSET)
        actions.append(f"restored {ASSET} from verified archive extract")
    present = sorted(str(p.relative_to(work)).replace("\\", "/") for p in work.rglob("*") if p.is_file())
    exp_files = sorted(cc.REQUIRED + ["case.tex"])
    if remove and not restore:
        exp_files.remove(ASSET)
    assert present == exp_files, present
    inputs_before = tree_hashes(work)
    shutil.copyfile(work / "case.tex", out / "case.tex")

    rec_c = {"condition": name, "description": desc, "actions": actions, "island_present": (work / ASSET).exists(),
             "input_hashes_before": inputs_before, "wrapper_sha256": cc.sha(work / "case.tex"), "passes": [],
             "docker_calls": []}
    stop = "max_passes_reached"
    for n in range(1, MAX_PASSES + 1):
        r = cc.docker_run(f"clima-abl-{name}-pass{n}".replace("_", "-"), work, cc.PDFLATEX, rec_c["docker_calls"])
        (out / f"pass{n}.stdout.txt").write_text(r["stdout"] + ("\n--- stderr ---\n" + r["stderr"] if r["stderr"] else ""),
                                                 encoding="utf-8")
        log_text = ""
        for src, dst in (("case.log", f"pass{n}.log"), ("case.fls", f"pass{n}.fls")):
            if (work / src).exists():
                shutil.copyfile(work / src, out / dst)
        if (work / "case.log").exists():
            log_text = (work / "case.log").read_text(encoding="utf-8", errors="replace")
        ok = r["exit_code"] == 0 and (work / "case.pdf").exists()
        ps = {"pass": n, "exit_code": r["exit_code"], "timed_out": r["timed_out"], "seconds": r["seconds"], "success": ok,
              "rerun_warning_present": bool(RERUN.search(log_text)), "pdf_written": (work / "case.pdf").exists()}
        if log_text:
            ps["log_counts"] = cc.log_counts(out / f"pass{n}.log")
        if not ok:
            ps["first_error"] = first_error(log_text, r["stdout"])
            ps["classification"] = classify(r, log_text)
        rec_c["passes"].append(ps)
        print(f"[ablate] {name} pass {n}: exit={r['exit_code']} rerun_warning={ps['rerun_warning_present']}"
              f"{' ' + ps.get('classification', '') if not ok else ''}", file=sys.stderr)
        if not ok:
            stop = "failure"
            break
        if not ps["rerun_warning_present"]:
            stop = "rerun_warning_gone"
            break
    rec_c["stopped_because"] = stop
    last = rec_c["passes"][-1]
    rec_c["compiled"] = last["success"]
    rec_c["failure_classification"] = last.get("classification")
    rec_c["total_seconds"] = round(sum(p["seconds"] for p in rec_c["passes"]), 2)
    if last["success"]:
        shutil.copyfile(work / "case.pdf", out / "case.pdf")
        rec_c["pdf_sha256"] = cc.sha(out / "case.pdf")
        m = re.search(r"Output written on case\.pdf \((\d+) pages?", (out / f"pass{last['pass']}.log").read_text(errors="replace"))
        rec_c["pdf_pages"] = int(m.group(1)) if m else None
        g = cc.docker_run(f"clima-abl-{name}-render".replace("_", "-"), work,
                          ["gs", "-dSAFER", "-dBATCH", "-dNOPAUSE", "-sDEVICE=png16m", "-r150", "-sOutputFile=case.png", "case.pdf"],
                          rec_c["docker_calls"])
        if g["exit_code"] == 0 and (work / "case.png").exists():
            shutil.copyfile(work / "case.png", out / "case.png")
            rec_c["png_sha256"] = cc.sha(out / "case.png")
        else:
            rec_c["render_failed"] = g["stderr"][:300]
    fls = out / f"pass{last['pass']}.fls"
    if fls.exists():
        s = cc.fls_summary(fls)
        rec_c["recorder"] = {"file": fls.name, "project_inputs": s["project_inputs"],
                             "n_distribution_inputs": s["n_distribution_inputs"],
                             "island_pdf_in_recorder": any(i.endswith("island.pdf") for i in s["project_inputs"]),
                             "distribution_inputs_outside_texlive": s["distribution_inputs_outside_texlive"]}
    inputs_after = {p: cc.sha(work / p) for p in inputs_before if (work / p).exists()}
    rec_c["inputs_unchanged_after_run"] = inputs_after == inputs_before
    rec_c["extra_files_in_work_dir"] = sorted(set(tree_hashes(work)) - set(inputs_before))
    (out / "condition.json").write_text(json.dumps(rec_c, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return rec_c


def table(rows: list[dict], base_png: str | None) -> str:
    hdr = ["", *[r["condition"] for r in rows]]
    lines = [
        ("island.pdf present", lambda r: "yes" if r["island_present"] else "**no**"),
        ("passes run (exit codes)", lambda r: f"{len(r['passes'])} ({', '.join(str(p['exit_code']) for p in r['passes'])})"),
        ("stopped because", lambda r: r["stopped_because"]),
        ("compiled", lambda r: "yes" if r["compiled"] else "**no**"),
        ("outcome class", lambda r: r.get("failure_classification") or "success"),
        ("first error", lambda r: f"`{r['passes'][-1].get('first_error', '')}`" if not r["compiled"] else "-"),
        ("rerun warning after last pass", lambda r: str(r["passes"][-1]["rerun_warning_present"])),
        ("warning lines / overfull / not-found (last pass)", lambda r: "{warning_lines} / {overfull_hbox} / {file_not_found}".format(**r["passes"][-1]["log_counts"])
         if "log_counts" in r["passes"][-1] else "-"),
        ("runtime total (s)", lambda r: str(r["total_seconds"])),
        ("PDF pages", lambda r: str(r.get("pdf_pages", "-"))),
        ("PDF sha256 (first 12)", lambda r: r.get("pdf_sha256", "-")[:12]),
        ("PNG sha256 (first 12)", lambda r: r.get("png_sha256", "-")[:12]),
        ("island.pdf in recorder", lambda r: str(r.get("recorder", {}).get("island_pdf_in_recorder", "n/a"))),
        ("project inputs in recorder", lambda r: str(len(r.get("recorder", {}).get("project_inputs", [])))),
        ("inputs unchanged after run", lambda r: str(r["inputs_unchanged_after_run"])),
        ("wrapper sha256 (first 12)", lambda r: r["wrapper_sha256"][:12]),
    ]
    out = ["| " + " | ".join(hdr) + " |", "|" + "---|" * len(hdr)]
    for label, f in lines:
        out.append(f"| {label} | " + " | ".join(f(r) for r in rows) + " |")
    return "\n".join(out)


def main() -> int:
    manifest_sha, plan_sha = cc.sha(cc.MANIFEST), cc.sha(cc.PLAN)
    base_before = tree_hashes(BASELINE)
    base_run = json.loads((BASELINE / "run.json").read_text(encoding="utf-8"))
    manifest = json.loads(cc.MANIFEST.read_text(encoding="utf-8"))
    expect = {f["path"]: f["sha256"] for f in manifest["source_files"]}
    assert all(p in expect for p in cc.REQUIRED)
    insp = cc.subprocess.run(["docker", "image", "inspect", cc.IMAGE], capture_output=True, text=True)
    if insp.returncode != 0:
        print("[ablate] pinned image not available locally; not pulling", file=sys.stderr)
        return 2
    assert cc.IMAGE_DIGEST in " ".join(json.loads(insp.stdout)[0].get("RepoDigests") or [])
    wrapper = cc.wrapper_from_plan()
    wrapper_sha = cc.hashlib.sha256(wrapper.encode()).hexdigest()
    assert wrapper_sha == base_run["wrapper_sha256"], "wrapper differs from the Phase 3A baseline wrapper"
    assert cc.sha(cc.ARCHIVE) == manifest["case_study"]["archive_sha256"]

    cc.fresh_dir(OUT)
    OUT.mkdir(parents=True)
    shutil.copyfile(cc.MANIFEST, OUT / "clima_manifest.json")
    shutil.copyfile(cc.PLAN, OUT / "clima_compile_plan.md")
    (OUT / "case.tex").write_text(wrapper, encoding="utf-8", newline="\n")

    extract = WORK / "extract"
    cc.fresh_dir(WORK)
    res = ingest_archive(cc.ARCHIVE, extract)
    if res.status != "ok":
        print(f"[ablate] ingestion rejected: {res.reason}", file=sys.stderr)
        return 1

    conds = [("c1_all_present", "all 8 required files present", False, False),
             ("c2_no_island", "only figures/island.pdf removed", True, False),
             ("c3_restored", "island.pdf removed then restored from the verified archive", True, True)]
    rows = [run_condition(n, d, extract, expect, wrapper, rm, rs) for n, d, rm, rs in conds]
    c1, c2, c3 = rows

    base_after = tree_hashes(BASELINE)
    summary = {
        "phase": "3B", "image": cc.IMAGE, "pdflatex": " ".join(cc.PDFLATEX), "max_passes": MAX_PASSES,
        "manifest_sha256": manifest_sha, "plan_sha256": plan_sha, "wrapper_sha256": wrapper_sha,
        "wrapper_equals_phase3a_wrapper": wrapper_sha == base_run["wrapper_sha256"], "archive_sha256": cc.sha(cc.ARCHIVE),
        "source_hashes_verified": {p: expect[p] for p in cc.REQUIRED}, "baseline_preserved": base_before == base_after,
        "baseline_png_sha256": base_run.get("png_sha256"), "conditions": rows,
        "observations": {
            "c1_png_equals_c3_png": c1.get("png_sha256") is not None and c1.get("png_sha256") == c3.get("png_sha256"),
            "c1_png_equals_phase3a_png": c1.get("png_sha256") == base_run.get("png_sha256"),
            "c1_recorder_inputs_equal_c3": c1.get("recorder", {}).get("project_inputs") == c3.get("recorder", {}).get("project_inputs"),
            "c2_failure_class": c2.get("failure_classification"),
        },
        "expected_pattern_observed": bool(c1["compiled"] and not c2["compiled"] and c3["compiled"]
                                          and c2.get("failure_classification") == "expected_missing_asset_failure"),
        "note": "'expected' is the hypothesis stated before the run; the table reports what was observed. PDFs differ in "
                "timestamps between runs, so PNG hashes are the byte-level comparison.",
    }
    (OUT / "comparison.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (OUT / "comparison.md").write_text(
        "# CLiMA dependency ablation (Phase 3B)\n\nGenerated by `python scripts/ablate_clima.py`. Image `" + cc.IMAGE +
        "`; `" + summary["pdflatex"] + "`; up to " + str(MAX_PASSES) + " passes per condition.\n\n" + table(rows, None) +
        "\n\nObservations (automated):\n\n" + "\n".join(f"- {k}: `{v}`" for k, v in summary["observations"].items()) +
        f"\n- baseline (Phase 3A) folder unchanged: `{summary['baseline_preserved']}`\n"
        f"- expected pattern (c1 ok, c2 fails with island.pdf not found, c3 ok) observed: `{summary['expected_pattern_observed']}`\n"
        f"- manifest sha256 `{manifest_sha}`; wrapper sha256 `{wrapper_sha}`\n", encoding="utf-8")
    print(f"[ablate] wrote {OUT}; baseline_preserved={summary['baseline_preserved']} expected_pattern={summary['expected_pattern_observed']}",
          file=sys.stderr)
    return 0 if summary["expected_pattern_observed"] and summary["baseline_preserved"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
